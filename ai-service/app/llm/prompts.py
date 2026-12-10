from __future__ import annotations

from app.pipelines.subject_templates import subject_label
from app.rag.index_reader import RetrievedChunk

PROMPT_VERSION = "v1"

SYSTEM_PROMPT = (
    "你是{label}教研助手。只依据给定的知识卡片回答，不得编造未提供的知识点或引用。"
    "必须输出严格 JSON，不要输出 Markdown 代码块。"
)

JSON_SCHEMA_HINT = """输出 JSON 结构：
{
  "error_type": "计算失误|概念混淆|方法缺失|审题偏差|待确认",
  "analysis": [{"claim_id": "c1", "text": "归因与讲解"}],
  "citations": [{"claim_id": "c1", "chunk_codes": ["CHK-0001"]}],
  "variants": [{"stem": "变式题干", "answer": "答案", "explanation": "解析"}]
}
要求：
1. 每条 analysis 必须绑定至少一个 citation；
2. chunk_codes 只能取自下方知识卡片的 chunk_code；
3. variants 恰好 3 道，且与题目同一知识点。"""


def build_user_prompt(stem: str, retrievals: list[RetrievedChunk],
                      subject: str | None = None) -> str:
    cards = "\n".join(
        f"[{item.chunk_code}] ({item.kp_code}) {item.content}" for item in retrievals
    )
    system = SYSTEM_PROMPT.format(label=subject_label(subject))
    return f"{system}\n\n题目：{stem}\n\n可用知识卡片：\n{cards}\n\n{JSON_SCHEMA_HINT}"


def build_retry_prompt(stem: str, retrievals: list[RetrievedChunk], errors: list[str],
                       subject: str | None = None) -> str:
    base = build_user_prompt(stem, retrievals, subject)
    detail = "\n".join(f"- {error}" for error in errors)
    return f"{base}\n\n上次输出存在以下问题，请严格修正后重新输出 JSON：\n{detail}"
