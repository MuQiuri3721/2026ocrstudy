"""MinerU 精档适配器的单元测试（不依赖真实 MinuU 环境）。"""
from __future__ import annotations

import json
from pathlib import Path

from app.pipelines.mineru_adapter import MineruAdapter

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
