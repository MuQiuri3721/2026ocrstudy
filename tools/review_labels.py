"""把视觉基准结果导出成一份可离线打开的人工核对页面。

用法：
    python tools/review_labels.py                       # 读 data/benchmark/results.json
    python tools/review_labels.py --out docs/review.html

打开生成的 HTML，逐页看图：每道题的 GT 框（灰）与检出框（蓝/红）叠在卷面上，
按 1=确认、2=需修正、3=丢弃；右上角「导出」把结果存成 labels_review.json，
可直接喂回 benchmark 作为人工确认后的标签。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RESULTS = ROOT / "data" / "benchmark" / "results.json"
DEFAULT_OUT = ROOT / "docs" / "review.html"

TEMPLATE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>视觉基准人工核对</title>
<style>
:root{--ink:#15130f;--muted:#6c6459;--line:#d8d2c6;--paper:#faf7f0;--accent:#1f6feb;--bad:#c0392b;--ok:#1f7a4d}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font-family:"Noto Serif SC","Songti SC",serif}
header{position:sticky;top:0;z-index:9;display:flex;gap:16px;align-items:center;padding:12px 20px;background:#fffdf8;border-bottom:1px solid var(--line)}
header h1{font-size:16px;margin:0;font-weight:600}
header .meta{font-size:12px;color:var(--muted);font-family:ui-monospace,monospace}
header .grow{flex:1}
button{font:inherit;font-size:13px;padding:6px 14px;border:1px solid var(--ink);background:#fff;cursor:pointer;border-radius:2px}
button.primary{background:var(--ink);color:#fff}
main{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:20px;padding:20px}
.stage{position:relative;border:1px solid var(--line);background:#fff;overflow:auto;max-height:calc(100vh - 140px)}
.stage img{display:block;width:100%;height:auto}
.box{position:absolute;border:2px solid var(--accent);pointer-events:none}
.box.gt{border:1px dashed #9a9284}
.box.hit{border-color:var(--ok)}
.box.miss{border-color:var(--bad)}
.tag{position:absolute;top:-20px;left:-2px;font:600 11px/1.4 ui-monospace,monospace;background:var(--accent);color:#fff;padding:1px 5px;white-space:nowrap}
.tag.gt{background:#9a9284}
.tag.miss{background:var(--bad)}
aside{font-size:13px;line-height:1.7}
aside h2{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:0 0 8px}
table{width:100%;border-collapse:collapse;font-size:12px}
td{padding:4px 6px;border-bottom:1px solid var(--line)}
tr.cur{background:#fff3d6}
.kbd{font-family:ui-monospace,monospace;border:1px solid var(--line);border-radius:3px;padding:0 4px;background:#fff}
.pill{display:inline-block;font-size:11px;padding:1px 6px;border-radius:999px;border:1px solid var(--line)}
</style></head>
<body>
<header>
  <h1>视觉基准 · 人工核对</h1>
  <span class="meta" id="meta"></span>
  <span class="grow"></span>
  <button id="btn-ok">1 确认</button>
  <button id="btn-fix">2 需修正</button>
  <button id="btn-drop">3 丢弃</button>
  <button class="primary" id="btn-export">导出结果</button>
</header>
<main>
  <div class="stage" id="stage"></div>
  <aside>
    <h2>本页题目</h2>
    <table id="qtable"></table>
    <p style="margin-top:16px;color:var(--muted)">
      灰虚线=人工给的真值框，实线=系统检出。<span class="kbd">←</span><span class="kbd">→</span> 翻页，
      <span class="kbd">1</span>/<span class="kbd">2</span>/<span class="kbd">3</span> 给当前页打标。
    </p>
  </aside>
</main>
<script>
const DATA = __DATA__;
let pageIndex = 0;
const verdicts = JSON.parse(localStorage.getItem('zhiyue_review') || '{}');

function qidList(row) { return (row.marks_gt || []).map((_, i) => 'Q' + (i + 1)); }

function render() {
  const row = DATA.rows[pageIndex];
  document.getElementById('meta').textContent =
    `${pageIndex + 1}/${DATA.rows.length} · ${row.file} · 题数 ${row.pred_count ?? '?'} · 用时 ${(row.seconds || 0).toFixed(2)}s`;
  const stage = document.getElementById('stage');
  stage.innerHTML = '';
  const img = document.createElement('img');
  img.src = row.image;
  img.onload = () => drawBoxes(row, img);
  stage.appendChild(img);

  const tb = document.getElementById('qtable');
  tb.innerHTML = '';
  qidList(row).forEach((qid, i) => {
    const tr = document.createElement('tr');
    if (verdicts[row.file] && verdicts[row.file].focus === i) tr.className = 'cur';
    const gt = (row.marks_gt || [])[i] ?? '-';
    const pred = (row.marks_pred || [])[i] ?? '-';
    const ok = gt === pred;
    tr.innerHTML = `<td>${qid}</td><td>${gt}</td><td>${pred}</td>
      <td><span class="pill" style="color:${ok ? 'var(--ok)' : 'var(--bad)'}">${ok ? '一致' : '不一致'}</span></td>`;
    tb.appendChild(tr);
  });
}

function drawBoxes(row, img) {
  const stage = document.getElementById('stage');
  const w = img.clientWidth, h = img.clientHeight;
  (row.gt_boxes || []).forEach((b, i) => {
    const [x1, y1, x2, y2] = b;
    const d = document.createElement('div');
    d.className = 'box gt';
    d.style.cssText = `left:${x1 * w}px;top:${y1 * h}px;width:${(x2 - x1) * w}px;height:${(y2 - y1) * h}px`;
    const t = document.createElement('div');
    t.className = 'tag gt';
    t.textContent = `GT Q${i + 1}`;
    d.appendChild(t);
    stage.appendChild(d);
  });
  (row.pred_boxes || []).forEach((b, i) => {
    const [x1, y1, x2, y2] = b;
    const d = document.createElement('div');
    d.className = 'box hit';
    d.style.cssText = `left:${x1 * w}px;top:${y1 * h}px;width:${(x2 - x1) * w}px;height:${(y2 - y1) * h}px`;
    const t = document.createElement('div');
    t.className = 'tag';
    t.textContent = `P${i + 1}`;
    d.appendChild(t);
    stage.appendChild(d);
  });
}

function mark(kind) {
  const row = DATA.rows[pageIndex];
  verdicts[row.file] = { verdict: kind, at: new Date().toISOString() };
  localStorage.setItem('zhiyue_review', JSON.stringify(verdicts));
  next();
}

function next() { if (pageIndex < DATA.rows.length - 1) { pageIndex += 1; render(); } }

document.getElementById('btn-ok').onclick = () => mark('ok');
document.getElementById('btn-fix').onclick = () => mark('fix');
document.getElementById('btn-drop').onclick = () => mark('drop');
document.getElementById('btn-export').onclick = () => {
  const blob = new Blob([JSON.stringify(verdicts, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'labels_review.json';
  a.click();
};
document.addEventListener('keydown', (e) => {
  if (e.key === 'ArrowRight') next();
  if (e.key === 'ArrowLeft') { pageIndex = Math.max(0, pageIndex - 1); render(); }
  if (e.key === '1') mark('ok');
  if (e.key === '2') mark('fix');
  if (e.key === '3') mark('drop');
});
render();
</script>
</body></html>
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default=str(DEFAULT_RESULTS))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()

    results_path = Path(args.results)
    payload = json.loads(results_path.read_text(encoding="utf-8"))

    rows = []
    for row in payload.get("rows", []):
        image_path = Path(row.get("image", ""))
        if not image_path.is_absolute():
            image_path = (results_path.parent / "images" / image_path.name).resolve()
        rows.append(
            {
                "file": row.get("file"),
                "image": image_path.as_uri() if image_path.exists() else "",
                "pred_count": row.get("pred_count"),
                "seconds": row.get("seconds"),
                "gt_boxes": row.get("gt_boxes", []),
                "pred_boxes": row.get("pred_boxes", []),
                "marks_gt": row.get("marks_gt", []),
                "marks_pred": row.get("marks_pred", []),
            }
        )

    data = {"generated_at": payload.get("generated_at"), "mode": payload.get("mode"), "rows": rows}
    html = TEMPLATE.replace("__DATA__", json.dumps(data, ensure_ascii=False))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"review page -> {out} ({len(rows)} pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
