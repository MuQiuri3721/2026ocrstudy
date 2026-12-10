param(
    [switch]$SkipAi,
    [switch]$Stop
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $Root ".demo_pids.json"

function Stop-DemoServices {
    if (Test-Path $PidFile) {
        try {
            $pids = Get-Content $PidFile -Raw -Encoding UTF8 | ConvertFrom-Json
            foreach ($p in $pids) {
                $proc = Get-Process -Id $p -ErrorAction SilentlyContinue
                if ($proc) {
                    Stop-Process -Id $p -Force -ErrorAction SilentlyContinue
                    Write-Host "[已停止] PID=$p ($($proc.ProcessName))"
                }
            }
        } catch {
            Write-Warning "读取 PID 记录失败，请手动关闭弹出的终端窗口。"
        }
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    } else {
        Write-Host "未检测到 .demo_pids.json，无需停止。"
    }
}

if ($Stop) {
    Stop-DemoServices
    exit 0
}

Write-Host "=== 知阅启思 · 全栈本地演示一键启动 ===" -ForegroundColor Cyan

# 1. 检查后端 JAR
$BackendDir = Join-Path $Root "backend"
$JarPath = Join-Path $BackendDir "target\zhiyue-backend-0.1.0.jar"
if (-not (Test-Path $JarPath)) {
    Write-Host "[1/3] 未找到后端 JAR，正在编译打包..."
    & mvn -f (Join-Path $BackendDir "pom.xml") -DskipTests -q package
    if ($LASTEXITCODE -ne 0) {
        throw "后端 Maven 打包失败，请检查 JDK 17 与 Maven 环境。"
    }
}

$StartedPids = @()

# 2. 启动 SpringBoot Demo 后端（H2 内存库 + 完整多学科种子）
Write-Host "[1/3] 启动 SpringBoot 业务后端 (http://127.0.0.1:8080, profile=demo)..."
$BackendCmd = "Set-Location '$BackendDir'; java -Xms128m -Xmx256m -jar '$JarPath' --spring.profiles.active=demo --server.port=8080"
$BackendProc = Start-Process powershell -ArgumentList "-NoExit", "-Command", $BackendCmd -PassThru
$StartedPids += $BackendProc.Id

# 3. 可选启动 FastAPI AI 服务（INLINE_EXEC_MODE=true）
$AiDir = Join-Path $Root "ai-service"
$AiPython = Join-Path $AiDir ".venv\Scripts\python.exe"
if (-not $SkipAi -and (Test-Path $AiPython)) {
    Write-Host "[2/3] 启动 FastAPI AI 服务 (http://127.0.0.1:8000, INLINE_EXEC_MODE=true)..."
    $AiCmd = "Set-Location '$AiDir'; `$env:INLINE_EXEC_MODE='true'; & '$AiPython' -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
    $AiProc = Start-Process powershell -ArgumentList "-NoExit", "-Command", $AiCmd -PassThru
    $StartedPids += $AiProc.Id
} else {
    Write-Host "[2/3] 跳过 AI 独立进程（Java 后端内置完整确定性兜底引擎，演示功能全可用）。"
}

# 4. 启动 Vue 3 前端工作台
$FrontendDir = Join-Path $Root "frontend"
Write-Host "[3/3] 启动 Vue 3 前端开发服务器 (http://127.0.0.1:5173)..."
$FrontCmd = "Set-Location '$FrontendDir'; npm run dev -- --host 127.0.0.1 --port 5173"
$FrontProc = Start-Process powershell -ArgumentList "-NoExit", "-Command", $FrontCmd -PassThru
$StartedPids += $FrontProc.Id

$StartedPids | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

Write-Host ""
Write-Host "已拉起全部进程，等待服务就绪（约 6 秒）..." -ForegroundColor Green
Start-Sleep -Seconds 6

Start-Process "http://127.0.0.1:5173/login"
Write-Host "浏览器已打开：http://127.0.0.1:5173/login" -ForegroundColor Green
Write-Host "演示账号：demo / 密码：demo1234（确认关闭离线演示开关，直连实时后端）"
Write-Host "停止服务：.\start_demo.ps1 -Stop"
