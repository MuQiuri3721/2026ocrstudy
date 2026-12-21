#!/usr/bin/env bash
# 编译全部提交材料（需要 TeX Live / MiKTeX，含 xelatex）
# 用法：bash build.sh
set -e
cd "$(dirname "$0")"
for f in 01-project-plan 02-design-innovation 03-technical-research 04-development-doc 05-test-doc 06-ai-interaction-record; do
  echo "[build] $f"
  xelatex -halt-on-error -interaction=nonstopmode "$f.tex" > /dev/null
  xelatex -halt-on-error -interaction=nonstopmode "$f.tex" > /dev/null
done
echo "done."
