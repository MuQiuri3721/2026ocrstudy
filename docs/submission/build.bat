@echo off
rem 编译全部提交材料（需要 TeX Live / MiKTeX，含 xelatex）
rem 用法：在 docs\submission 目录下执行 build.bat
setlocal
cd /d "%~dp0"
for %%F in (01-project-plan 02-design-innovation 03-technical-research 04-development-doc 05-test-doc 06-ai-interaction-record) do (
  echo [build] %%F
  xelatex -halt-on-error -interaction=nonstopmode %%F.tex > nul
  if errorlevel 1 exit /b 1
  xelatex -halt-on-error -interaction=nonstopmode %%F.tex > nul
  if errorlevel 1 exit /b 1
)
echo done.
endlocal
