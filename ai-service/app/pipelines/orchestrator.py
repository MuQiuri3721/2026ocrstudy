from __future__ import annotations

import json
import logging
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from app.core.config import settings
from app.llm.client import LlmClient
from app.llm.guard import analyze_with_guard
from app.pipelines.mark_detect import (
    MARK_CORRECT,
    MARK_HALF,
    MARK_WRONG,
    QuestionBox,
    detect_red_marks,
)
from app.pipelines.ocr_adapter import (
    OcrBlock,
    PaperParserAdapter,
    build_configured_adapter,
    is_formula_only,
)
from app.pipelines.pdf_loader import load_pdf
from app.pipelines.preprocess import preprocess, detect_document_quad, mask_pii
from app.pipelines.structure import TextLine, analyze_page, question_number
from app.pipelines.subject_templates import DEMO_BBOXES, demo_questions, subject_label
from app.pipelines.vlm_fallback import precise_read_questions
from app.pipelines.vlm_fallback import OpenAIVisionVlmClient
from app.pipelines.mineru_adapter import MineruAdapter
from app.rag.embedder import Embedder, get_embedder
from app.rag.index_reader import ChunkIndex, RetrievedChunk
from app.rag.prerequisite import trace_root_causes
from app.rag.retriever import MultiSubjectRetriever, default_subjects_root

logger = logging.getLogger(__name__)

Emit = Callable[[str, int], None]

DEFAULT_SUBJECT = "math_high"
MOCK_CONFIDENCES = (0.95, 0.81, 0.58)


@dataclass
class OfflinePipeline:
    index: ChunkIndex | None
    embedder: Embedder
    llm: LlmClient
    adapter: PaperParserAdapter
    data_dir: Path
    retriever: MultiSubjectRetriever | None = None
    vlm: OpenAIVisionVlmClient | None = None
    mineru: "MineruAdapter | None" = None

    def run(self, payload: dict, emit: Emit | None = None) -> dict:
        def notify(stage: str, progress: int) -> None:
            if emit:
                emit(stage, progress)

        subject = _normalize_subject(payload.get("subject"))
        parse_mode = _resolve_parse_mode(payload)
        self._resolve_index(subject)  # 尽早校验索引/分片可用性

        notify("PARSING", 20)
        pages_out = []
        all_questions: list[dict] = []
        detections: dict[str, str | None] = {}
        vlm_summary = {"enabled": bool(self.vlm and self.vlm.enabled), "checked": 0, "adopted": 0, "review_flagged": 0}
        precise_stats = {"checked": 0, "adopted": 0}
        first_layout = "single_column"

        preset_questions = payload.get("questions")
        if payload.get("mode") == "agent_only" and isinstance(preset_questions, list) and preset_questions:
            # 免 OCR 重新归因：直接消费后端传入的校对后题干/作答/批改，跳过图像处理与 OCR/VLM
            pages_out = [dict(p) for p in (payload.get("pages") or []) if isinstance(p, dict)]
            if pages_out and pages_out[0].get("layout"):
                first_layout = str(pages_out[0]["layout"])
            mark_reverse = {"wrong": MARK_WRONG, "correct": MARK_CORRECT, "half": MARK_HALF}
            for idx, q in enumerate(preset_questions):
                if not isinstance(q, dict):
                    continue
                qid = str(q.get("qid") or f"Q{idx + 1}")
                raw_bbox = q.get("bbox")
                if isinstance(raw_bbox, str):
                    try:
                        raw_bbox = json.loads(raw_bbox)
                    except Exception:
                        raw_bbox = None
                bbox = raw_bbox if isinstance(raw_bbox, list) and len(raw_bbox) == 4 else [0, 0, 100, 100]
                mark_type = str(q.get("markType") or "none")
                detections[qid] = mark_reverse.get(mark_type)
                all_questions.append(
                    {
                        "qid": qid,
                        "pageNo": int(q.get("pageNo") or 1),
                        "bbox": bbox,
                        "bboxCoord": q.get("bboxCoord") or "processed",
                        "text": str(q.get("stem") or ""),
                        "original_stem": q.get("originalStem") or q.get("stem") or "",
                        "answer": q.get("answerText") or "",
                        "original_answer": q.get("originalAnswer") or q.get("answerText") or None,
                        "confidence": float(q.get("ocrConfidence") if q.get("ocrConfidence") is not None else 0.9),
                        "markType": mark_type,
                        "score": q.get("score"),
                        "fullScore": q.get("fullScore"),
                        "vlm_candidate_stem": q.get("vlmCandidateStem"),
                        "vlm_candidate_answer": q.get("vlmCandidateAnswer"),
                        "needs_review": bool(q.get("needsReview")),
                        "review_reason": q.get("reviewReason"),
                        "vlm_edit_ratio": q.get("vlmEditRatio"),
                        "_preset_mark": True,
                    }
                )
        else:
            raw_path_str = payload.get("filePath", "")
            raw_pages = self._load_pages(raw_path_str, payload.get("pageRange"))

            # 预处理只做一次（脱敏图、矫正图后面都要复用），避免精档重复算
            # 自适应透视矫正：先 detect_document_quad，发现明显纸张四边形 (>30% 整图)
            # 就开启 warp；标准印刷体/扫描件不会触发，避免无谓变换引入噪声
            prepared_pages = []
            import threading
            remaining_vlm_budget = [max(0, int(getattr(settings, "precise_vlm_max_questions", 30)))]
            vlm_budget_lock = threading.Lock()
            for idx, (page_no, raw_image) in enumerate(raw_pages):
                enable_warp = detect_document_quad(raw_image) is not None
                prepared_pages.append(
                    (idx, page_no, raw_image, preprocess(raw_image, do_warp=enable_warp))
                )

            # MinerU 模型加载约 60 秒，多页必须一次性进同一个进程，否则每页都要重付一次
            mineru_results: dict[int, object] = {}
            if parse_mode == "precise" and self.mineru is not None and self.mineru.available():
                try:
                    batch = self.mineru.parse_many([item[3].masked for item in prepared_pages])
                    mineru_results = {item[1]: result for item, result in zip(prepared_pages, batch)}
                    logger.info("MinerU 精档完成 %d 页", len(mineru_results))
                except Exception as exc:
                    logger.warning("MinerU 批量精档失败，逐页回退: %s", exc)

            def process_page(item: tuple[int, int, np.ndarray, object]) -> tuple:
                idx, page_no, raw_image, pre = item
                # 脱敏副本与送入 OCR/VLM 的页面默认使用 pre.masked；仅在本地 OCR 检出 4.8%–8% 处确为题干而非姓名学号时缩窄页眉遮罩
                masked_img, header_y2 = _refine_masked_image_for_local_ocr(pre, self.adapter)
                processed_path = self._save_processed_copy(raw_path_str, page_no, masked_img)
                page_questions_raw, page_layout, page_vlm = self._ocr_and_structure_page(
                    masked_img, raw_path_str, page_no, subject, parse_mode=parse_mode,
                    mineru_result=mineru_results.get(page_no),
                )
                normalized = []
                for q in page_questions_raw:
                    global_qid = q["qid"] if len(raw_pages) == 1 else f"P{page_no}-{q['qid']}"
                    question = dict(q)
                    question["qid"] = global_qid
                    question["pageNo"] = page_no
                    normalized.append(question)
                page_precise = {"checked": 0, "adopted": 0}
                if (
                    parse_mode == "precise"
                    and self.vlm is not None
                    and self.vlm.enabled
                    and normalized
                ):
                    vlm_boxes = _build_precise_vlm_boxes(
                        normalized,
                        page_layout,
                        masked_img.shape[1],
                        masked_img.shape[0],
                        header_y2,
                    )
                    with vlm_budget_lock:
                        page_budget = min(len(vlm_boxes), remaining_vlm_budget[0])
                        remaining_vlm_budget[0] -= page_budget
                    reads = (
                        precise_read_questions(
                            self.vlm, masked_img, vlm_boxes, max_questions=page_budget
                        )
                        if page_budget > 0
                        else []
                    )
                    adopted = 0
                    attempted = page_budget
                    existing_qids = {q["qid"] for q in normalized}
                    for question, read in zip(normalized, reads):
                        if not read:
                            continue
                        vlm_text = (read.get("stem") or "").strip()
                        vlm_answer = (read.get("answer") or "").strip()
                        if vlm_text and len(vlm_text) >= 8:
                            # 精读结果覆盖题干时保留原 OCR 文本与 VLM 候选，供人工仲裁
                            if not question.get("original_stem"):
                                question["original_stem"] = question.get("text") or ""
                            question["vlm_candidate_stem"] = vlm_text
                            question["text"] = vlm_text
                            question["precise"] = True
                            adopted += 1
                            num = question_number(vlm_text)
                            if num is not None and num > 0:
                                candidate_qid = f"Q{num}" if len(raw_pages) == 1 else f"P{page_no}-Q{num}"
                                if candidate_qid != question["qid"] and candidate_qid not in existing_qids:
                                    existing_qids.discard(question["qid"])
                                    question["qid"] = candidate_qid
                                    existing_qids.add(candidate_qid)
                        if vlm_answer:
                            # 手写作答：OCR 常常只识出零散字符，精读结果优先，原 OCR 作答留档并保留 VLM 候选供校对
                            ocr_answer = (question.get("answer") or "").strip()
                            if ocr_answer and not question.get("original_answer"):
                                question["original_answer"] = ocr_answer
                            question["vlm_candidate_answer"] = vlm_answer
                            question["answer"] = vlm_answer
                            question["precise"] = True
                    page_precise = {"checked": attempted, "adopted": adopted}
                boxes = [
                    QuestionBox(
                        item_q["qid"],
                        *_expand_box(item_q["bbox"], pre.masked.shape[1], pre.masked.shape[0]),
                    )
                    for item_q in normalized
                ]
                detections_page = {
                    det.qid: det.mark
                    for det in detect_red_marks(pre.processed, boxes, layout=page_layout)
                }
                page_width, page_height = pre.raw_size
                processed_width, processed_height = pre.processed_size
                confs = [q["confidence"] for q in page_questions_raw]
                page_out = {
                    "pageNo": page_no,
                    "rawImagePath": raw_path_str,
                    "processedImagePath": processed_path,
                    "layout": page_layout,
                    "rawWidth": page_width,
                    "rawHeight": page_height,
                    "processedWidth": processed_width,
                    "processedHeight": processed_height,
                    "avgConfidence": round(sum(confs) / len(confs), 3) if confs else None,
                }
                return idx, page_out, normalized, page_layout, page_vlm, detections_page, page_precise

            # 云端 OCR 适配器按页 2 路并发；本地 RapidOCR/mock 保持串行，避免单进程模型竞争
            adapter_name = getattr(self.adapter, "name", "")
            page_workers = 2 if adapter_name in {"baidu_paper", "baidu_general", "umi_ocr"} else 1
            page_workers = max(1, min(page_workers, len(raw_pages)))
            with ThreadPoolExecutor(max_workers=page_workers) as pool:
                page_results = list(pool.map(process_page, prepared_pages))

            mineru_pages = 0
            for idx, page_out, normalized, page_layout, page_vlm, detections_page, page_precise in page_results:
                if idx == 0:
                    first_layout = page_layout
                if page_vlm.get("mineru"):
                    mineru_pages += 1
                vlm_summary["checked"] += int(page_vlm.get("checked", 0))
                vlm_summary["adopted"] += int(page_vlm.get("adopted", 0))
                vlm_summary["review_flagged"] += int(page_vlm.get("review_flagged", 0))
                # 在工作线程外聚合精档统计，避免多页并发 += 竞争
                precise_stats["checked"] += int(page_precise.get("checked", 0))
                precise_stats["adopted"] += int(page_precise.get("adopted", 0))
                all_questions.extend(normalized)
                detections.update(detections_page)
                pages_out.append(page_out)
            if parse_mode == "precise":
                # 精档逐题 VLM 精读同样属于视觉复核，并入总 VLM 统计
                vlm_summary["checked"] += precise_stats["checked"]
                vlm_summary["adopted"] += precise_stats["adopted"]
                precise_stats["engine"] = "mineru" if mineru_pages > 0 else "ocr_vlm"
            elif parse_mode == "fast":
                precise_stats["engine"] = "fast"

        notify("RETRIEVING", 55)
        analyses = []
        questions_out = []
        analyses_out = []
        variants_out = []
        covered_kps: set[str] = set()
        weak_points: list[str] = []
        mastery_samples: dict[str, list[float]] = {}
        root_cause_flags: list[bool] = []
        refused = 0
        def analyze_one(question: dict) -> dict:
            retrievals = self.search(subject, question["text"], top_k=5)
            kp_code = retrievals[0].kp_code if retrievals else None
            outcome = analyze_with_guard(
                self.llm, self.embedder, question["text"], retrievals, subject=subject
            )
            result_payload = outcome.payload if (not outcome.is_refused and isinstance(outcome.payload, dict)) else {}
            analysis = {
                "qid": question["qid"],
                "kp_code": kp_code,
                "is_refused": outcome.is_refused,
                "attempts": outcome.attempts,
                "min_support_sim": round(outcome.min_support_sim, 4),
                "reason": outcome.reason,
                "payload": outcome.payload,
            }
            preset_mark = bool(question.get("_preset_mark"))
            full_score = (
                question["fullScore"]
                if preset_mark and question.get("fullScore") is not None
                else _full_score_from_stem(question["text"])
            )
            mark_type = (
                str(question.get("markType") or "none")
                if preset_mark
                else _mark_type(detections.get(question["qid"]))
            )
            score = (
                question["score"]
                if preset_mark and question.get("score") is not None
                else _mark_score(detections.get(question["qid"]), full_score)
            )
            low_conf = float(question.get("confidence") or 0) < 0.80
            needs_review = bool(question.get("needs_review") or low_conf)
            review_reason = question.get("review_reason") or ("low_confidence" if low_conf else None)
            question_out = {
                "qid": question["qid"],
                "pageNo": question.get("pageNo", 1),
                "bbox": question["bbox"],
                "bboxCoord": question.get("bboxCoord") or "processed",
                "stem": question["text"],
                "originalStem": question.get("original_stem") or question["text"],
                "answerText": question.get("answer") or None,
                "originalAnswer": question.get("original_answer") or question.get("answer") or None,
                "markType": mark_type,
                "score": score,
                "fullScore": full_score,
                "ocrConfidence": question["confidence"],
                "needsReview": needs_review,
                "vlmCandidateStem": question.get("vlm_candidate_stem"),
                "vlmCandidateAnswer": question.get("vlm_candidate_answer"),
                "reviewReason": review_reason,
                "vlmEditRatio": question.get("vlm_edit_ratio"),
                "kpCodes": [kp_code] if kp_code else [],
            }
            analysis_out = {
                "qid": question["qid"],
                "kpCode": kp_code,
                # 错因只对批改过的错题有意义：正确/未批改的题不输出 errorType，
                # 否则报告里会出现「正确 · 归因：方法缺失」这种自相矛盾的标签
                "errorType": result_payload.get("error_type") if mark_type in (MARK_WRONG, MARK_HALF) else None,
                "claims": result_payload.get("analysis") or [],
                "citations": result_payload.get("citations") or [],
                "rootCauseChain": [],
                "minSupportSim": round(outcome.min_support_sim, 4),
                "isRefused": outcome.is_refused,
            }
            # 模型偶发把 variants 写成字符串数组（或非 dict），这里统一归一化，
            # 否则整条任务会因 AttributeError 直接 FAILED
            variants = []
            for variant in result_payload.get("variants") or []:
                if isinstance(variant, str):
                    variant = {"stem": variant}
                if not isinstance(variant, dict):
                    continue
                raw_diff = variant.get("difficulty")
                try:
                    diff_val = float(raw_diff) if raw_diff is not None else 1.0
                except (TypeError, ValueError):
                    diff_val = 1.0
                variants.append(
                    {
                        "qid": question["qid"],
                        "kpCode": kp_code,
                        "difficulty": diff_val,
                        "stem": variant.get("stem", ""),
                        "answer": variant.get("answer", ""),
                        "explanation": variant.get("explanation", ""),
                    }
                )
            if len(variants) >= 2 and len({round(v["difficulty"], 2) for v in variants}) == 1:
                ladder = (0.8, 1.0, 1.2)
                for idx, v in enumerate(variants):
                    v["difficulty"] = ladder[min(idx, len(ladder) - 1)]
            return {
                "question": question,
                "outcome": outcome,
                "kp_code": kp_code,
                "analysis": analysis,
                "question_out": question_out,
                "analysis_out": analysis_out,
                "variants": variants,
            }

        # 按 07 风险清单的并发预算：单题归因最多 4 路并发，结果按题目顺序回填
        workers = max(1, min(4, len(all_questions)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            analyzed_items = list(pool.map(analyze_one, all_questions))

        for item in analyzed_items:
            question = item["question"]
            outcome = item["outcome"]
            kp_code = item["kp_code"]
            analyses.append(item["analysis"])
            questions_out.append(item["question_out"])
            analyses_out.append(item["analysis_out"])
            variants_out.extend(item["variants"])
            if outcome.is_refused:
                refused += 1
            if kp_code:
                covered_kps.add(kp_code)
                mark = detections.get(question["qid"])
                mastery_samples.setdefault(kp_code, []).append(_mastery_estimate(mark))
                if (
                    mark in (MARK_WRONG, MARK_HALF)
                    or outcome.is_refused
                    or outcome.min_support_sim < 0.45
                ) and kp_code not in weak_points:
                    weak_points.append(kp_code)
            root_cause_flags.append(
                detections.get(question["qid"]) in (MARK_WRONG, MARK_HALF) or outcome.is_refused
            )

        mastery_observed = {
            code: round(sum(vals) / len(vals), 4)
            for code, vals in mastery_samples.items()
            if vals
        }

        _fill_root_causes(
            analyses_out,
            root_cause_flags,
            mastery_observed,
            self._load_prerequisites(subject),
            self._load_taxonomy_meta(subject),
        )

        notify("GENERATING", 80)
        if len(questions_out) == 0:
            summary = "未识别出有效题目，建议切换精档重试或检查图片清晰度。"
        else:
            summary = (
                f"本次识别 {len(questions_out)} 道题，拒答 {refused} 道，"
                f"覆盖知识点 {len(covered_kps)} 个。"
            )
        q_total = len(questions_out)
        vlm_checked = int(vlm_summary.get("checked", 0) or 0)
        vlm_trigger_rate = round(min(1.0, vlm_checked / q_total), 4) if q_total > 0 else 0.0
        citation_violations = sum(
            1 for a in analyses_out if not a.get("isRefused") and not (a.get("citations") or [])
        )
        citation_violation_rate = (
            round(citation_violations / len(analyses_out), 4) if analyses_out else 0.0
        )
        refusal_rate = round(refused / q_total, 4) if q_total > 0 else 0.0
        result_payload = {
            "subject": subject,
            "subjectLabel": subject_label(subject),
            "ocrProvider": getattr(self.adapter, "name", "unknown"),
            "parseMode": parse_mode,
            "preciseStats": precise_stats,
            "vlmStats": vlm_summary,
            "vlmTriggerRate": vlm_trigger_rate,
            "citationViolationRate": citation_violation_rate,
            "refusalRate": refusal_rate,
            "pages": pages_out,
            "questions": questions_out,
            "analyses": analyses_out,
            "variants": variants_out,
            "summary": summary,
            "weakPoints": weak_points,
            "model": "mock" if getattr(self.llm, "mock", True) else getattr(self.llm, "model", "unknown"),
            "promptVer": "v1",
        }
        return {
            "layout": first_layout,
            "questions": all_questions,
            "analyses": analyses,
            "refused": refused,
            "ocr_provider": getattr(self.adapter, "name", "unknown"),
            "vlm_stats": vlm_summary,
            "parseMode": parse_mode,
            "precise": precise_stats,
            "status": "SUCCEEDED" if (len(questions_out) > 0 and refused < max(1, len(analyses))) else "PARTIAL",
            "result": result_payload,
        }

    def _ocr_and_structure_page(
        self,
        processed_image: np.ndarray,
        raw_path_str: str,
        page_no: int,
        subject: str,
        parse_mode: str = "fast",
        mineru_result: object | None = None,
    ) -> tuple[list[dict], str, dict]:
        # 精档优先走 MinerU（版面 + 公式 + 表格的专用流水线）；不可用时退回「OCR + VLM 精读」
        if parse_mode == "precise" and self.mineru is not None and self.mineru.available():
            try:
                parsed = mineru_result if mineru_result is not None else self.mineru.parse_image(processed_image, page_no=page_no)
                lines = [_to_text_line(block) for block in parsed.blocks]
                lines = _filter_page_noise(lines, processed_image.shape[0])
                page = analyze_page(lines, page_width=processed_image.shape[1])
                # MinerU 版面解析不计入 VLM 外呼统计，避免把版面块数误报成视觉复核数
                stats = {
                    "checked": 0,
                    "adopted": 0,
                    "review_flagged": 0,
                    "mineru": True,
                    "mineru_blocks": len(parsed.blocks),
                    "mineru_questions": len(page["questions"]),
                }
                return page["questions"], page["layout"], stats
            except Exception as exc:  # 精档失败不能拖垮整单，退回普通 OCR
                logger.warning("MinerU 精档解析失败，回退普通 OCR: %s", exc)

        if getattr(self.adapter, "name", "") == "mock_demo":
            lines = [
                TextLine(text, *DEMO_BBOXES[index % len(DEMO_BBOXES)],
                         confidence=MOCK_CONFIDENCES[index % len(MOCK_CONFIDENCES)])
                for index, text in enumerate(demo_questions(subject))
            ]
            page = analyze_page(lines, page_width=processed_image.shape[1])
            return page["questions"], page["layout"], {"checked": 0, "adopted": 0, "review_flagged": 0}

        if hasattr(self.adapter, "parse_image"):
            parsed = self.adapter.parse_image(processed_image, page_no=page_no)
        else:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                tmp_path = Path(tmp.name)
            try:
                ok, encoded = cv2.imencode(".png", processed_image)
                if ok:
                    tmp_path.write_bytes(encoded.tobytes())
                    parsed = self.adapter.parse(str(tmp_path))
                else:
                    parsed = self.adapter.parse(raw_path_str)
            finally:
                tmp_path.unlink(missing_ok=True)

        # Pix2Tex 公式增强（条件导入，未安装时空操作）
        try:
            from app.pipelines.ocr_adapter import enhance_formula_blocks
            enhance_formula_blocks(processed_image, parsed.blocks)
        except ImportError:
            pass

        blocks = list(parsed.blocks)
        vlm_stats: dict = {"checked": 0, "adopted": 0, "review_flagged": 0}
        if self.vlm is not None and self.vlm.enabled and blocks:
            blocks, vlm_stats = self.vlm.refine_blocks_sync(processed_image, blocks)

        lines = [_to_text_line(block) for block in blocks]
        lines = _filter_page_noise(lines, processed_image.shape[0])
        # 小字号题号在整页 OCR 里常被丢掉，这里对左侧窄条放大一次补回锚点
        try:
            from app.pipelines.number_recovery import attach_numbers, recover_anchors
            from app.pipelines.structure import question_number

            # 只有「题号序列出现断号」时才值得再跑一遍左侧窄条：
            # 合成卷题号连续，跑一次纯属浪费；真卷常有 Q5/Q7 被 OCR 吞掉。
            detected = sorted(
                {num for num in (question_number(line.text) for line in lines) if num}
            )
            has_gap = any(
                detected[index + 1] - detected[index] > 1 for index in range(len(detected) - 1)
            )
            anchors = (
                recover_anchors(processed_image, self.adapter, processed_image.shape[1])
                if has_gap
                else []
            )
            if anchors:
                lines, recovered = attach_numbers(lines, anchors, processed_image.shape[1])
                if recovered:
                    vlm_stats = {**vlm_stats, "numbers_recovered": recovered}
        except Exception as exc:  # 补号失败不影响主流程
            logger.debug("题号找回失败：%s", exc)

        page = analyze_page(lines, page_width=processed_image.shape[1])
        return page["questions"], page["layout"], vlm_stats

    def _resolve_file_path(self, file_path: str) -> Path | None:
        if not file_path:
            return None
        candidate = Path(file_path)
        if not candidate.is_absolute():
            candidate = self.data_dir / file_path
        return candidate if candidate.exists() else None

    def _load_pages(self, file_path: str, page_range: str | None = None) -> list[tuple[int, np.ndarray]]:
        resolved = self._resolve_file_path(file_path)
        if resolved and resolved.suffix.lower() == ".pdf":
            try:
                pdf_pages = load_pdf(resolved, page_range=page_range)
                if pdf_pages:
                    return [(p.page_no, p.image) for p in pdf_pages]
            except Exception as exc:
                if getattr(self.adapter, "name", "") != "mock_demo":
                    raise ValueError("PDF 解析失败，请检查文件是否损坏或页码范围是否有效") from exc
                logger.warning("演示 PDF 解析失败，使用演示占位页: %s", exc)
            else:
                if getattr(self.adapter, "name", "") != "mock_demo":
                    raise ValueError("PDF 页码范围内没有可解析页面")
        return [(1, self._load_image(file_path))]

    def _save_processed_copy(self, file_path: str, page_no: int, processed: np.ndarray) -> str | None:
        """为 data_dir 下的真实上传文件（含 PDF 渲染页）保存矫正脱敏副本，绝不覆写原文件。"""
        resolved = self._resolve_file_path(file_path)
        if not resolved:
            return None
        try:
            rel_parent = resolved.resolve().relative_to(self.data_dir.resolve())
        except ValueError:
            return None
        try:
            is_pdf = resolved.suffix.lower() == ".pdf"
            suffix = f"_p{page_no}_processed.png" if (page_no > 1 or is_pdf) else "_processed.png"
            out_path = resolved.with_name(f"{resolved.stem}{suffix}")
            ok, encoded = cv2.imencode(".png", processed)
            if not ok:
                return None
            out_path.write_bytes(encoded.tobytes())
            return str(rel_parent.with_name(out_path.name)).replace("\\", "/")
        except Exception as exc:
            logger.debug("保存预处理副本失败（不影响主流程）: %s", exc)
            return None

    def _resolve_index(self, subject: str) -> ChunkIndex:
        if self.retriever is not None:
            return self.retriever.get(subject)
        if self.index is not None:
            return self.index
        raise ValueError("未配置知识索引：需要 index 或 retriever")

    def search(self, subject: str, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        """多学科分片启用 BM25 混合检索；单索引模式保持纯向量检索。"""
        if self.retriever is not None:
            return self.retriever.search(subject, query, top_k=top_k, hybrid=True)
        return self._resolve_index(subject).search(query, top_k=top_k)

    def _load_prerequisites(self, subject: str) -> dict[str, list[str]]:
        repo_data = Path(__file__).resolve().parents[3] / "data" / "knowledge"
        candidates = [
            self.data_dir / "knowledge" / "subjects" / subject / "taxonomy.json",
            repo_data / "subjects" / subject / "taxonomy.json",
        ]
        if subject == DEFAULT_SUBJECT:
            candidates.append(self.data_dir / "knowledge" / "math_taxonomy.json")
            candidates.append(repo_data / "math_taxonomy.json")
        for path in candidates:
            if not path.exists():
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            return {
                point["code"]: list(point.get("prerequisites") or [])
                for point in data.get("points", [])
            }
        return {}

    def _load_taxonomy_meta(self, subject: str) -> dict[str, dict[str, str]]:
        repo_data = Path(__file__).resolve().parents[3] / "data" / "knowledge"
        candidates = [
            self.data_dir / "knowledge" / "subjects" / subject / "taxonomy.json",
            repo_data / "subjects" / subject / "taxonomy.json",
        ]
        if subject == DEFAULT_SUBJECT:
            candidates.append(self.data_dir / "knowledge" / "math_taxonomy.json")
            candidates.append(repo_data / "math_taxonomy.json")
        for path in candidates:
            if not path.exists():
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            return {
                point["code"]: {
                    "name": str(point.get("name") or point["code"]),
                    "chapter": str(point.get("chapter") or point.get("module") or "对应学科章节"),
                }
                for point in data.get("points", [])
                if point.get("code")
            }
        return {}

    def _load_image(self, file_path: str) -> np.ndarray:
        candidate = Path(file_path) if file_path else None
        if candidate and not candidate.is_absolute():
            candidate = self.data_dir / file_path
        if candidate and candidate.is_file():
            data = np.fromfile(str(candidate), dtype=np.uint8)
            image = cv2.imdecode(data, cv2.IMREAD_COLOR)
            if image is not None:
                return image
        # 只有显式演示管线允许空白页；真实任务必须失败并提示用户，不能伪装识别成功。
        if getattr(self.adapter, "name", "") != "mock_demo":
            raise ValueError("上传原图不存在或无法解码，请检查文件与存储配置")
        logger.warning("演示原图不存在或无法解码，使用演示占位页: %s", candidate)
        return np.full((1400, 1000, 3), 255, dtype=np.uint8)


def _normalize_subject(subject: str | None) -> str:
    return (subject or DEFAULT_SUBJECT).strip() or DEFAULT_SUBJECT


def _resolve_parse_mode(payload: dict) -> str:
    """产品主打手写卷：未指定或非法档位一律按精档（逐题 VLM 读题干+手写作答）。"""
    mode = str(payload.get("parseMode") or "precise").strip().lower()
    return mode if mode in {"fast", "precise"} else "precise"


def _mastery_estimate(mark: str | None) -> float:
    return {MARK_WRONG: 0.2, MARK_HALF: 0.45, MARK_CORRECT: 0.9}.get(mark, 0.6)


def _fill_root_causes(
    analyses_out: list[dict],
    flags: list[bool],
    observed: dict[str, float],
    prerequisites: dict[str, list[str]],
    taxonomy_meta: dict[str, dict[str, str]] | None = None,
) -> None:
    """对错题/半对题沿学科先修图 BFS 回溯疑似根因；输出含目标节点(depth=0)与真实名称的有序链。"""
    if not prerequisites:
        return
    meta = taxonomy_meta or {}
    mastery = {code: 0.5 for code in prerequisites}
    mastery.update(observed)
    for entry, need in zip(analyses_out, flags):
        target_code = entry.get("kpCode")
        if not need or not target_code:
            continue
        raw_nodes = trace_root_causes(
            target_code, mastery, prerequisites, threshold=0.65, max_depth=3
        )
        if not raw_nodes:
            entry["rootCauseChain"] = []
            continue
        # trace_root_causes 按深度降序排列；转为由目标(depth=0)到最深根因(depth=max)的有序结构化列表
        ordered = sorted(raw_nodes, key=lambda n: (n.get("depth", 1), n.get("mastery", 0.5)))
        max_depth = max((n.get("depth", 1) for n in ordered), default=1)
        target_info = meta.get(target_code, {})
        chain = [
            {
                "code": target_code,
                "name": target_info.get("name", target_code),
                "chapter": target_info.get("chapter", "对应学科章节"),
                "depth": 0,
                "mastery": round(float(mastery.get(target_code, 0.5)), 3),
                "isTarget": True,
                "isRootCause": False,
            }
        ]
        for idx, node in enumerate(ordered):
            code = str(node.get("code") or "")
            info = meta.get(code, {})
            d = int(node.get("depth", 1))
            chain.append(
                {
                    "code": code,
                    "name": info.get("name", code),
                    "chapter": info.get("chapter", "对应学科章节"),
                    "depth": d,
                    "mastery": round(float(node.get("mastery", 0.5)), 3),
                    "isTarget": False,
                    "isRootCause": d == max_depth and idx == len(ordered) - 1,
                }
            )
        entry["rootCauseChain"] = chain



def _expand_box(bbox, page_width: int, page_height: int) -> tuple[int, int, int, int]:
    """批改痕迹常画在题目框右侧或下方，检测时向外扩一圈，避免红勾红叉落在框外。"""
    x1, y1, x2, y2 = (float(v) for v in bbox)
    pad_x = page_width * 0.08
    pad_y = page_height * 0.06
    return (
        max(0, int(x1 - pad_x)),
        max(0, int(y1)),
        min(page_width, int(x2 + pad_x)),
        min(page_height, int(y2 + pad_y)),
    )


_HEADER_PII_RE = re.compile(r"姓名|学号|准考证|班级|院.{0,2}系|考号|学校|考场|座位|阅卷|密封线")


def _refine_masked_image_for_local_ocr(pre, adapter) -> tuple[np.ndarray, int]:
    """用本地 OCR 复核 4.8%–8% 窄带：含隐私词维持 8% 遮罩，确为首题题干则保留并缩窄到 4.8%。"""
    header_y2 = max(
        (int(m.y2) for m in getattr(pre, "masks", []) if getattr(m, "reason", "") == "header"),
        default=0,
    )
    if getattr(adapter, "name", "") not in {"rapidocr", "paddleocr"} or not hasattr(adapter, "parse_image"):
        return pre.masked, header_y2

    h = pre.processed.shape[0]
    y_min = int(h * 0.048)
    y_max = int(h * 0.08)
    if y_max - y_min < 12:
        return pre.masked, header_y2

    try:
        parsed = adapter.parse_image(pre.processed[y_min:y_max, :], page_no=1)
        blocks = getattr(parsed, "blocks", []) or []
    except Exception:  # noqa: BLE001 - 本地 OCR 探测异常时直接沿用 8% 脱敏图
        return pre.masked, header_y2

    joined = " ".join((getattr(b, "text", "") or "").strip() for b in blocks).strip()
    if not joined or _HEADER_PII_RE.search(joined):
        return pre.masked, header_y2

    compact = re.sub(r"\s+", "", joined)
    if len(compact) >= 6 or any(question_number(getattr(b, "text", "")) is not None for b in blocks):
        refined_masked, refined_boxes = mask_pii(pre.processed, header_ratio=0.048)
        new_header_y2 = max(
            (int(m.y2) for m in refined_boxes if m.reason == "header"),
            default=y_min,
        )
        return refined_masked, new_header_y2
    return pre.masked, header_y2


def _build_precise_vlm_boxes(
    normalized: list[dict],
    page_layout: str,
    img_w: int,
    img_h: int,
    header_y2: int = 0,
) -> list[tuple[int, int, int, int]]:
    """为精档逐题 VLM 扩展裁切框：补回页眉下被吸收的首题题干与题间手写作答空白，不改动原 q['bbox']。"""
    boxes: list[tuple[int, int, int, int]] = []
    for i, q in enumerate(normalized):
        x1, y1, x2, y2 = (int(v) for v in q["bbox"])
        if page_layout == "single_column":
            x1 = min(x1, int(img_w * 0.04))
            x2 = max(x2, int(img_w * 0.94))
        if i == 0 and (q.get("preamble") or y1 > header_y2 + 24):
            y1 = min(y1, header_y2)

        col = q.get("column", 0)
        next_y1 = next(
            (int(normalized[j]["bbox"][1]) for j in range(i + 1, len(normalized)) if normalized[j].get("column", 0) == col),
            None,
        )
        if next_y1 is not None and next_y1 > y2:
            y2 = max(y2, next_y1 - 2)
        else:
            y2 = min(img_h, y2 + 24)

        x1 = max(0, min(img_w, x1))
        x2 = max(x1 + 1, min(img_w, x2))
        y1 = max(0, min(img_h, y1))
        y2 = max(y1 + 1, min(img_h, y2))
        boxes.append((x1, y1, x2, y2))
    return boxes


_FULL_SCORE_PATTERNS = (
    re.compile(r"本小题\s*(\d{1,3})\s*分"),
    re.compile(r"本题\s*(\d{1,3})\s*分"),
    re.compile(r"[(（]\s*(\d{1,3})\s*分\s*[)）]"),
)


def _full_score_from_stem(stem: str | None, default: int = 6) -> int:
    """从题干里读「本小题 15 分」这类分值；读不到才回退默认 6 分。"""
    if not stem:
        return default
    head = stem[:120]
    for pattern in _FULL_SCORE_PATTERNS:
        found = pattern.search(head)
        if found:
            value = int(found.group(1))
            if 1 <= value <= 200:
                return value
    return default


def _mark_type(mark: str | None) -> str:
    return {MARK_WRONG: "wrong", MARK_CORRECT: "correct", MARK_HALF: "half"}.get(mark, "none")


def _mark_score(mark: str | None, full_score: int = 6) -> int | None:
    """已批改返回得分；未批改/无红笔痕迹返回 None，避免前端把未批改卷显示成 0 分。"""
    if mark == MARK_WRONG:
        return 0
    if mark == MARK_HALF:
        return full_score // 2
    if mark == MARK_CORRECT:
        return full_score
    return None


_PAGE_NOISE_RE = re.compile(
    r"^\s*(?:第\s*\d{1,3}\s*页(?:\s*[／/,，]?\s*共\s*\d{1,3}\s*页)?|[-—–]?\s*\d{1,3}\s*[-—–]?|\d{1,3}\s*/\s*\d{1,3}|page\s*\d+(?:\s*of\s*\d+)?)\s*$",
    re.I,
)


def _filter_page_noise(lines: list[TextLine], page_height: int, edge_ratio: float = 0.08) -> list[TextLine]:
    """参考 Marker 的 IgnoreText 思路：只清理页眉/页脚边缘区域里的纯页码噪声，不动正文行。"""
    if page_height <= 0 or not lines:
        return lines
    margin = page_height * edge_ratio
    kept: list[TextLine] = []
    for line in lines:
        center_y = (line.y1 + line.y2) / 2
        at_edge = center_y <= margin or center_y >= page_height - margin
        if at_edge and _PAGE_NOISE_RE.match(line.text or ""):
            continue
        kept.append(line)
    return kept


def _to_text_line(block: OcrBlock) -> TextLine:
    """把 OcrBlock 转成 TextLine：纯公式片段才用 latex 顶替，中文题干保留 OCR 原文。"""
    display = block.text
    latex = (block.latex or "").strip()
    if latex and "$" not in display and is_formula_only(display):
        display = latex if "$" in latex else f"${latex}$"
    ocr_raw = block.ocr_raw_text
    if display != block.text and ocr_raw is None:
        ocr_raw = block.text
    return TextLine(
        display,
        *block.bbox,
        confidence=block.confidence,
        vlm_candidate=block.vlm_candidate,
        ocr_raw_text=ocr_raw,
        needs_review=block.needs_review,
        review_reason=block.review_reason,
        vlm_edit_ratio=block.vlm_edit_ratio,
        latex=block.latex,
    )


def _build_default() -> OfflinePipeline:
    data_dir = Path(settings.data_dir)
    embedder = get_embedder()

    retriever: MultiSubjectRetriever | None = None
    index: ChunkIndex | None = None
    subjects_root = default_subjects_root()
    if (subjects_root / "registry.json").exists():
        retriever = MultiSubjectRetriever(subjects_root=subjects_root, embedder=embedder)
    else:
        chunks_path = data_dir / "knowledge" / "chunks.json"
        if not chunks_path.exists():
            chunks_path = Path(__file__).resolve().parents[3] / "data" / "knowledge" / "chunks.json"
        index = ChunkIndex.load(chunks_path, embedder=embedder)

    llm = LlmClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout=settings.llm_timeout_sec,
    )
    adapter = build_configured_adapter(
        settings.ocr_provider,
        baidu_api_key=settings.baidu_ocr_api_key,
        baidu_secret_key=settings.baidu_ocr_secret_key,
        umi_base_url=settings.umi_ocr_base_url,
        timeout=settings.ocr_timeout_sec,
        paddleocr_lang=settings.paddleocr_lang,
        paddleocr_device=settings.paddleocr_device,
        paddleocr_version=settings.paddleocr_version,
        paddleocr_det_model=settings.paddleocr_det_model,
        paddleocr_rec_model=settings.paddleocr_rec_model,
        paddleocr_enable_mkldnn=settings.paddleocr_enable_mkldnn,
    )
    vlm_api_key = (settings.vlm_api_key or settings.llm_api_key or "").strip()
    vlm = OpenAIVisionVlmClient(
        base_url=settings.vlm_base_url,
        api_key=vlm_api_key,
        model=settings.vlm_model,
        timeout=settings.vlm_timeout_sec,
        max_crops=settings.vlm_max_crops_per_task,
        max_crops_per_page=settings.vlm_max_crops_per_page,
        formula_enhance=settings.vlm_formula_enhance,
        max_tokens=settings.vlm_max_tokens,
    )
    mineru_enabled = bool(settings.mineru_enabled) and os.environ.get("MINERU_ENABLED", "1") != "0"
    mineru = (
        MineruAdapter(
            exe=settings.mineru_exe.strip() or None,
            cache_dir=settings.mineru_cache_dir.strip() or None,
            timeout=settings.mineru_timeout_sec,
            model_source=settings.mineru_model_source,
        )
        if mineru_enabled
        else None
    )
    return OfflinePipeline(
        index=index, embedder=embedder, llm=llm, adapter=adapter,
        data_dir=data_dir, retriever=retriever, vlm=vlm,
        mineru=mineru,
    )


@lru_cache
def get_default_pipeline() -> OfflinePipeline:
    return _build_default()


def load_taxonomy(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
