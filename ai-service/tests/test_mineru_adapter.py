"""MinerU 精档适配器的单元测试（不依赖真实 MinuU 环境）。"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from app.pipelines.mineru_adapter import MineruAdapter, html_table_to_text

MIDDLE = {
    "pdf_info": [
        {
            "page_idx": 0,
            "para_blocks": [
                {
                    "type": "text",
                    "bbox": [10, 10, 300, 60],
                    "lines": [
                        {"bbox": [10, 10, 300, 40], "spans": [{"content": "1.已知函数", "score": 0.97}]},
                        {"bbox": [10, 45, 300, 60], "spans": [{"content": "求单调区间", "score": 0.95}]},
                    ],
                },
                {
                    "type": "interline_equation",
                    "bbox": [10, 70, 200, 90],
                    "lines": [
                        {"bbox": [10, 70, 200, 90], "spans": [{"content": "$ x^2 - 4x + 3 $", "score": 0.9}]},
                    ],
                },
                {"type": "image", "bbox": [0, 100, 100, 200], "lines": []},
            ],
        }
    ]
}


def _write_middle(tmp_path: Path) -> Path:
    path = tmp_path / "page_001_middle.json"
    path.write_text(json.dumps(MIDDLE, ensure_ascii=False), encoding="utf-8")
    return path


def test_to_result_flattens_lines_and_keeps_latex(tmp_path: Path) -> None:
    adapter = MineruAdapter(exe=tmp_path / "missing.exe", cache_dir=tmp_path)
    result = adapter._to_result(_write_middle(tmp_path))

    texts = [block.text for block in result.blocks]
    assert texts == ["1.已知函数", "求单调区间", "$ x^2 - 4x + 3 $"]
    assert result.provider == "mineru"
    # 以行为单位，bbox 取行框而不是段落框
    assert result.blocks[1].bbox == (10.0, 45.0, 300.0, 60.0)
    # 公式块保留 latex 语义
    assert result.blocks[2].latex == "$ x^2 - 4x + 3 $"
    assert all(block.page_no == 1 for block in result.blocks)


def test_available_reflects_exe_presence(tmp_path: Path) -> None:
    assert MineruAdapter(exe=tmp_path / "missing.exe", cache_dir=tmp_path).available() is False
    exe = tmp_path / "mineru.exe"
    exe.write_bytes(b"stub")
    assert MineruAdapter(exe=exe, cache_dir=tmp_path).available() is True


def test_parse_copies_image_into_workdir_and_runs(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "sample.png"
    source.write_bytes(b"fake-image")
    adapter = MineruAdapter(exe=tmp_path / "mineru.exe", cache_dir=tmp_path / "cache")
    captured: dict[str, Path] = {}

    def fake_run(workdir: Path, targets: list[Path]):
        captured["target"] = targets[0]
        assert targets[0].exists()
        middle = workdir / f"{targets[0].stem}_middle.json"
        middle.write_text(json.dumps(MIDDLE, ensure_ascii=False), encoding="utf-8")
        return [adapter._to_result(middle)]

    monkeypatch.setattr(adapter, "_run", fake_run)
    result = adapter.parse(str(source))

    assert result.provider == "mineru"
    assert result.blocks[0].text == "1.已知函数"
    # 复制进工作目录后再交给 MinerU，不直接操作原文件
    assert captured["target"].parent != source.parent
    assert not captured["target"].parent.exists()


def test_to_result_keeps_table_captions_inline_math_and_figure_caption(tmp_path: Path) -> None:
    middle = {
        "pdf_info": [
            {
                "page_idx": 0,
                "para_blocks": [
                    {
                        "type": "table",
                        "bbox": [0, 0, 300, 200],
                        "blocks": [
                            {
                                "type": "table_caption",
                                "bbox": [0, 0, 300, 20],
                                "lines": [
                                    {"bbox": [0, 0, 300, 20], "spans": [{"content": "表1 成绩统计", "score": 0.9}]}
                                ],
                            },
                            {
                                "type": "table_body",
                                "bbox": [0, 20, 300, 180],
                                "lines": [
                                    {
                                        "bbox": [0, 20, 300, 180],
                                        "spans": [
                                            {
                                                "type": "table",
                                                "html": "<table><tr><th>姓名</th><th>分数</th></tr>"
                                                "<tr><td>张三</td><td>95</td></tr></table>",
                                            }
                                        ],
                                    }
                                ],
                            },
                            {
                                "type": "table_footnote",
                                "bbox": [0, 180, 300, 200],
                                "lines": [
                                    {"bbox": [0, 180, 300, 200], "spans": [{"content": "注：满分100", "score": 0.9}]}
                                ],
                            },
                        ],
                    },
                    {
                        "type": "text",
                        "bbox": [0, 210, 300, 240],
                        "lines": [
                            {
                                "bbox": [0, 210, 300, 240],
                                "spans": [
                                    {"type": "text", "content": "已知"},
                                    {"type": "inline_equation", "content": "x^2+1", "score": 0.95},
                                ],
                            }
                        ],
                    },
                    {
                        "type": "image",
                        "bbox": [0, 250, 300, 400],
                        "blocks": [
                            {"type": "image_body", "bbox": [0, 250, 300, 380], "lines": []},
                            {
                                "type": "image_caption",
                                "bbox": [0, 380, 300, 400],
                                "lines": [
                                    {"bbox": [0, 380, 300, 400], "spans": [{"content": "图1 函数图像", "score": 0.9}]}
                                ],
                            },
                        ],
                    },
                ],
            }
        ]
    }
    path = tmp_path / "page_002_middle.json"
    path.write_text(json.dumps(middle, ensure_ascii=False), encoding="utf-8")
    adapter = MineruAdapter(exe=tmp_path / "missing.exe", cache_dir=tmp_path)
    result = adapter._to_result(path)
    texts = [block.text for block in result.blocks]

    assert "表1 成绩统计" in texts
    assert any("姓名 | 分数" in text and "张三 | 95" in text for text in texts)
    assert "已知$x^2+1$" in texts
    assert "图1 函数图像" in texts
    assert "注：满分100" in texts
    # 纯图片本体不进入文本流
    assert all("image_body" not in text for text in texts)


def test_html_table_to_text_handles_malformed_markup() -> None:
    assert "A | B" in html_table_to_text("<table><tr><td>A</td><td>B</td></tr></table>")
    assert html_table_to_text("<table><tr><td>A") == "A"
    assert html_table_to_text("") == ""


def test_parse_many_reuses_content_cache(tmp_path: Path, monkeypatch) -> None:
    adapter = MineruAdapter(exe=tmp_path / "missing.exe", cache_dir=tmp_path / "cache")
    calls = {"count": 0}

    def fake_run(workdir: Path, targets: list[Path]):
        calls["count"] += 1
        results = []
        for target in targets:
            middle = workdir / f"{target.stem}_middle.json"
            middle.write_text(json.dumps(MIDDLE, ensure_ascii=False), encoding="utf-8")
            results.append(adapter._to_result(middle))
        return results

    monkeypatch.setattr(adapter, "_run", fake_run)
    image = np.full((30, 40, 3), 255, dtype=np.uint8)
    first = adapter.parse_many([image])
    second = adapter.parse_many([image.copy()])

    assert calls["count"] == 1
    assert [b.text for b in second[0].blocks] == [b.text for b in first[0].blocks]
    assert second[0].blocks[0].confidence == first[0].blocks[0].confidence
