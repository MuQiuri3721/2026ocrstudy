param(
    [switch]$SkipAi,
    [switch]$Stop,
    [switch]$NoBrowser
)
# 控制台统一 UTF-8：避免中文日志在 PowerShell 里显示成乱码
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8; chcp 65001 > $null } catch { }

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $Root ".demo_pids.json"
function Stop-DemoServices {
    if (Test-Path $PidFile) {
        try {
            # 注意：PowerShell 5.1 的 ConvertFrom-Json 不解包顶层数组，
            # 若用 @( ) 包裹会把整个数组当成单个元素，导致只处理第一条记录。
            $records = Get-Content $PidFile -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($records -isnot [array]) { $records = @($records) }
            foreach ($rec in $records) {
                # 旧版纯数字记录没有进程身份信息；Windows 会回收并复用 PID，
                # 仅凭 PID 结束进程可能误杀系统服务（实测 svchost 曾占用已释放的 PID）。
                # 无法校验身份时一律不自动结束，交由人工确认。
                if ($rec -is [string] -or $rec -is [int] -or $rec -is [long]) {
                    Write-Warning "PID 记录为旧格式（缺少进程身份信息），为避免误杀系统进程已跳过：PID=$rec。请手动关闭对应终端窗口。"
                    continue
                }
                $targetPid = [int]$rec.pid
                $proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
                if (-not $proc) { continue }
                # 三重校验：PID + 进程名 + 启动时间，任一不符即判定为 PID 复用并跳过
                $nameOk = ([string]$rec.name -eq $proc.ProcessName)
                $startOk = $true
                if ($rec.startTime) {
                    try {
                        $expected = [datetime]::Parse([string]$rec.startTime)
                        $startOk = ([Math]::Abs(($proc.StartTime - $expected).TotalSeconds) -le 2)
                    } catch { $startOk = $true }
                }
                if (-not ($nameOk -and $startOk)) {
                    Write-Warning ("PID={0} 当前为 '{1}'（记录期望 '{2}'），疑似 PID 复用，已跳过以免误杀，请手动确认。" -f $targetPid, $proc.ProcessName, $rec.name)
                    continue
                }
                # 连子进程一起结束，避免只关掉 PowerShell 窗口、java/uvicorn/node 残留占端口
                & taskkill /F /T /PID $targetPid 2>&1 | Out-Null
                Write-Host "[已停止] PID=$targetPid ($($proc.ProcessName) 及子进程)"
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
# 1. 检查后端 JAR（不存在或源码比 JAR 新时重新打包，避免改完代码仍跑旧包）
$BackendDir = Join-Path $Root "backend"
$JarPath = Join-Path $BackendDir "target\zhiyue-backend-0.1.0.jar"
$NeedBuild = -not (Test-Path $JarPath)
if (-not $NeedBuild) {
    $JarTime = (Get-Item $JarPath).LastWriteTimeUtc
    $NewerSource = Get-ChildItem (Join-Path $BackendDir "src\main") -Recurse -File |
        Where-Object { $_.LastWriteTimeUtc -gt $JarTime } | Select-Object -First 1
    if ($NewerSource) { $NeedBuild = $true }
}
if ($NeedBuild) {
    Write-Host "[1/3] 后端源码有更新或缺少 JAR，正在编译打包..."
    # jacoco:check 绑在 test 阶段，-DskipTests 下读不到新的覆盖数据必然判不达标，
    # 演示打包统一跳过覆盖率门禁（覆盖率由 mvn test 单独把关）。
    & mvn -f (Join-Path $BackendDir "pom.xml") "-DskipTests" "-Djacoco.skip=true" -q package
    if ($LASTEXITCODE -ne 0) {
        throw "后端 Maven 打包失败，请检查 JDK 17 与 Maven 环境。"
    }
}
# 精档 MinerU 可执行文件：优先当前进程，其次用户级环境变量（无需改仓库脚本）
if (-not $env:MINERU_EXE) {
    $UserMineru = [Environment]::GetEnvironmentVariable('MINERU_EXE', 'User')
    if ($UserMineru) { $env:MINERU_EXE = $UserMineru }
}
if ($env:MINERU_EXE -and (Test-Path $env:MINERU_EXE)) {
    Write-Host "[选项] 精档 MinerU 已启用：$env:MINERU_EXE"
} else {
    Write-Host "[选项] 未检测到 MINERU_EXE，精档将自动回退 OCR + VLM 精读"
}
$StartedPids = @()
# 2. 启动 SpringBoot Demo 后端（文件型 H2，重启不丢数据；首次启动自动建表 + 灌种子）
# 注意：仓库根 .env 里的 AI_SERVICE_BASE_URL 是容器内地址 ai-api:8000，本机直跑必须覆盖成 localhost，
# 否则 Java 调 AI 会解析不到 ai-api 主机名，建任务直接 503。
New-Item -ItemType Directory -Force -Path (Join-Path $BackendDir "data\demo\h2") | Out-Null
Write-Host "[1/3] 启动 SpringBoot 业务后端 (http://127.0.0.1:8080, profile=demo)..."
$BackendCmd = "Set-Location '$BackendDir'; `$env:AI_SERVICE_BASE_URL='http://localhost:8000'; java -Xms128m -Xmx256m -jar '$JarPath' --spring.profiles.active=demo --server.port=8080"
$BackendProc = Start-Process powershell -ArgumentList "-NoExit", "-Command", $BackendCmd -PassThru
$StartedPids += $BackendProc.Id
# 3. 可选启动 FastAPI AI 服务（INLINE_EXEC_MODE=true）
$AiDir = Join-Path $Root "ai-service"
$AiPython = Join-Path $AiDir ".venv\Scripts\python.exe"
if (-not $SkipAi -and (Test-Path $AiPython)) {
    Write-Host "[2/3] 启动 FastAPI AI 服务 (http://127.0.0.1:8000, INLINE_EXEC_MODE=true)..."
    # DATA_DIR 必须指向 Java demo 真正落盘的上传目录（backend/data/demo），
    # 否则 AI 按默认 /app/data 找不到文件，会回退空白页导致任务成功但 0 题。
    $AiDataDir = Join-Path $BackendDir "data\demo"
    # 内部签名密钥以仓库根 .env 为准（Docker 与本地同一套契约）；
    # ai-service/.env 里可能残留旧密钥，不一致会让 /internal/* 全部 401。
    $SignSecret = ''
    $RootEnv = Join-Path $Root ".env"
    if (Test-Path $RootEnv) {
        $hit = Select-String -Path $RootEnv -Pattern '^\s*INTERNAL_SIGN_SECRET\s*=\s*(.+)$' | Select-Object -First 1
        if ($hit) { $SignSecret = $hit.Matches[0].Groups[1].Value.Trim() }
    }
    $AiCmd = "Set-Location '$AiDir'; `$env:INLINE_EXEC_MODE='true'; `$env:DATA_DIR='$AiDataDir'; `$env:INTERNAL_SIGN_SECRET='$SignSecret'; & '$AiPython' -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
    $AiProc = Start-Process powershell -ArgumentList "-NoExit", "-Command", $AiCmd -PassThru
    $StartedPids += $AiProc.Id
} else {
    Write-Host "[2/3] 跳过 AI 独立进程（Java 后端内置完整确定性兜底引擎，演示功能全可用）。"
}
# 4. 启动 Vue 3 前端工作台（缺少 node_modules 时先安装依赖）
$FrontendDir = Join-Path $Root "frontend"
if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "[3/3] 未找到前端依赖，正在执行 npm install..."
    Push-Location $FrontendDir
    try { npm install | Out-Null } finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { throw "前端 npm install 失败，请检查 Node.js 环境。" }
}
Write-Host "[3/3] 启动 Vue 3 前端开发服务器..."
# Windows 会把部分端口划进 Hyper-V 动态保留区间（netsh interface ipv4 show excludedportrange），
# 落在区间里的端口绑定会直接 EACCES，所以按候选列表探测第一个真正可绑定的端口。
function Find-BindablePort([int[]]$Candidates) {
    foreach ($p in $Candidates) {
        $listener = $null
        try {
            $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $p)
            $listener.Start()
            $listener.Stop()
            return $p
        } catch {
            if ($listener) { try { $listener.Stop() } catch { } }
        }
    }
    return 0
}
$FrontPort = Find-BindablePort @(5173, 5300, 5310, 8081)
if ($FrontPort -eq 0) { throw "5173/5300/5310/8081 均不可绑定，请手动指定前端端口。" }
Write-Host "[3/3] 前端端口：$FrontPort"
$FrontCmd = "Set-Location '$FrontendDir'; npm run dev -- --host 127.0.0.1 --port $FrontPort"
$FrontProc = Start-Process powershell -ArgumentList "-NoExit", "-Command", $FrontCmd -PassThru
$StartedPids += $FrontProc.Id
# PID 记录附带进程名与启动时间；停止时据此校验进程身份，
# 避免 Windows 回收复用 PID 后 taskkill 误杀无关进程（如系统 svchost）。
$procRecords = foreach ($sp in $StartedPids) {
    $spProc = Get-Process -Id $sp -ErrorAction SilentlyContinue
    if ($spProc) {
        [PSCustomObject]@{
            pid       = $sp
            name      = $spProc.ProcessName
            startTime = $spProc.StartTime.ToString("o")
        }
    }
}
$procRecords | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8
# 5. 等服务真正就绪再打开页面（后端冷启动可能要十几秒）
Write-Host ""
Write-Host "已拉起全部进程，等待服务就绪..." -ForegroundColor Green
$Deadline = (Get-Date).AddSeconds(90)
$BackendReady = $false
$AiReady = $SkipAi -or (-not (Test-Path $AiPython))
while ((Get-Date) -lt $Deadline) {
    if (-not $BackendReady) {
        try {
            $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8080/api/health" -TimeoutSec 3
            if ($resp.code -eq 0) { $BackendReady = $true }
        } catch { }
    }
    if (-not $AiReady) {
        try {
            $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 3
            if ($resp.status) { $AiReady = $true }
        } catch { }
    }
    if ($BackendReady -and $AiReady) { break }
    Start-Sleep -Milliseconds 800
}
if (-not $BackendReady) {
    Write-Warning "后端 90 秒内未就绪，请查看弹出的后端终端窗口日志。"
} elseif (-not $AiReady) {
    Write-Warning "AI 服务 90 秒内未就绪，后端会使用确定性兜底引擎，主流程仍可用。"
} else {
    Write-Host "后端与 AI 服务均已就绪。" -ForegroundColor Green
}
if (-not $NoBrowser) {
    Start-Process "http://127.0.0.1:$FrontPort/login"
    Write-Host "浏览器已打开：http://127.0.0.1:$FrontPort/login" -ForegroundColor Green
} else {
    Write-Host "已跳过自动打开浏览器（-NoBrowser）。前端地址：http://127.0.0.1:$FrontPort/login" -ForegroundColor Green
}
Write-Host "演示账号：demo / 密码：demo1234（确认关闭离线演示开关，直连实时后端）"
Write-Host "停止服务：.\start_demo.ps1 -Stop"