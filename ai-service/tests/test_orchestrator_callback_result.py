import cv2
import numpy as np
from PIL import Image, ImageDraw

from app.pipelines.orchestrator import get_default_pipeline


def _write_paper(path):
    image = Image.new("RGB", (800, 1000), "white")
    draw = ImageDraw.Draw(image)
    draw.line((760, 128, 804, 172), fill="red", width=6)
    draw.line((804, 128, 760, 172), fill="red", width=6)
    draw.line([(756, 350), (776, 370), (806, 322)], fill="red", width=6)
    buffer = cv2.imencode(".png", cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR))[1]
    path.write_bytes(buffer.tobytes())


def test_offline_pipeline_returns_callback_result(tmp_path):
    paper = tmp_path / "paper.png"
    _write_paper(paper)

    result = get_default_pipeline().run({"filePath": str(paper), "taskNo": "T-UNIT-RESULT"}, None)
    payload = result["result"]

    assert len(payload["pages"]) == 1
    assert payload["pages"][0]["layout"] == "single_column"
    assert len(payload["questions"]) == 3
    assert [question["markType"] for question in payload["questions"]] == ["wrong", "correct", "none"]
    assert payload["questions"][0]["score"] == 0
    assert payload["questions"][1]["score"] == 6
    assert len(payload["analyses"]) == 3
    assert all(analysis["citations"] for analysis in payload["analyses"])
    assert payload["variants"]
    assert payload["summary"].startswith("本次识别 3 道题")
    assert payload["model"] == "mock"
    assert payload["promptVer"] == "v1"
    assert result["status"] in {"SUCCEEDED", "PARTIAL"}
