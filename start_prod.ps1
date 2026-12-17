<#
知阅启思 · 本地生产模式启动脚本（MySQL + Redis + Celery + AI + 前端生产构建）
不依赖 Docker；生产配置全部来自仓库根目录 .env（该文件不入库）。
用法：
  .\start_prod.ps1              启动（缺构建时自动构建）
  .\start_prod.ps1 -Stop        停止全部服务
  .\start_prod.ps1 -NoBrowser   启动但不自动打开浏览器
#>
param(
    [switch]$Stop,
    [switch]$NoBrowser,
    [switch]$ForceBuild
)
# 控制台统一 UTF-8：避免中文日志在 PowerShell 里显示成乱码
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8; chcp 65001 > $null } catch { }

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $Root ".prod_pids.json"
$LogDir = Join-Path $Root ".cache\prod"
$JarPath = Join-Path $Root "backend\target\zhiyue-backend-0.1.0.jar"
$DistDir = Join-Path $Root "frontend\dist"
function Stop-ProdServices {
    if (-not (Test-Path $PidFile)) {
        Write-Host "未检测到 .prod_pids.json，无需停止。"
        return
    }
    # 注意：PowerShell 5.1 的 ConvertFrom-Json 不解包顶层数组，
    # 若用 @( ) 包裹会把整个数组当成单个元素，导致只处理第一条记录。
    $records = Get-Content $PidFile -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($records -isnot [array]) { $records = @($records) }
    foreach ($rec in $records) {
        # 旧版纯数字记录没有进程身份信息；Windows 会回收并复用 PID，
        # 仅凭 PID 结束进程可能误杀系统服务（实测 svchost 曾占用已释放的 PID）。
        if ($rec -is [string] -or $rec -is [int] -or $rec -is [long]) {
            Write-Warning "PID 记录为旧格式（缺少进程身份信息），为避免误杀系统进程已跳过：PID=$rec。请手动确认并结束对应进程。"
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
        & taskkill /F /T /PID $targetPid 2>&1 | Out-Null
        Write-Host "[已停止] PID=$targetPid ($($proc.ProcessName) 及子进程)"
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}
if ($Stop) {
    Stop-ProdServices
    exit 0
}
# ---------- 读取 .env ----------
$EnvPath = Join-Path $Root ".env"
if (-not (Test-Path $EnvPath)) {
    throw "缺少根目录 .env，请先基于 .env.example 填写生产配置"
}
$EnvMap = @{}
Get-Content $EnvPath -Encoding UTF8 | ForEach-Object {
    if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$') {
        $EnvMap[$matches[1]] = $matches[2].Trim()
    }
}
function Get-Setting([string]$Key, [string]$Default = "") {
    if ($EnvMap.ContainsKey($Key) -and $EnvMap[$Key] -ne "") { return $EnvMap[$Key] }
    return $Default
}
$MysqlHost = Get-Setting "MYSQL_HOST" "127.0.0.1"
$MysqlPort = Get-Setting "MYSQL_PORT" "3306"
$MysqlDb = Get-Setting "MYSQL_DB" "zhiyue_qisi"
$MysqlUser = Get-Setting "MYSQL_USER" "zhiyue"
$MysqlPassword = Get-Setting "MYSQL_PASSWORD"
$RedisHost = Get-Setting "REDIS_HOST" "127.0.0.1"
$RedisPort = Get-Setting "REDIS_PORT" "6379"
$RedisPassword = Get-Setting "REDIS_PASSWORD"
$JwtSecret = Get-Setting "JWT_SECRET"
$InternalSecret = Get-Setting "INTERNAL_SIGN_SECRET"
$DataDir = Join-Path $Root "backend\data"
if (-not $MysqlPassword -or -not $JwtSecret -or -not $InternalSecret) {
    throw ".env 缺少 MYSQL_PASSWORD / JWT_SECRET / INTERNAL_SIGN_SECRET"
}
# ---------- 依赖检查 ----------
$mysqlCli = Get-ChildItem "C:\Program Files\MySQL" -Recurse -Filter "mysql.exe" -ErrorAction SilentlyContinue |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $mysqlCli) { throw "未找到 mysql.exe，请确认本机已安装 MySQL" }
$oldPwd = $env:MYSQL_PWD
$env:MYSQL_PWD = $MysqlPassword
try {
    & $mysqlCli --host=$MysqlHost --port=$MysqlPort --user=$MysqlUser --database=$MysqlDb -e "SELECT 1;" 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "MySQL 连接失败：请检查 .env 中 MYSQL_* 配置与本地 MySQL 服务" }
} finally {
    $env:MYSQL_PWD = $oldPwd
}
$redisCli = "C:\Program Files\Redis\redis-cli.exe"
if (Test-Path $redisCli) {
    $pong = & $redisCli -h $RedisHost -p $RedisPort ping 2>&1
    if ($pong -notmatch "PONG") { throw "Redis 不可用：请确认 Redis 服务已启动" }
} else {
    Write-Warning "未找到 redis-cli，跳过 Redis 探活"
}
# ---------- 数据库迁移（幂等，老库缺列/缺索引时自动补齐） ----------
# 事故背景：2026-12-16 之前的库缺 question.vlm_candidate_* 等 4 列，
# 回调落库 SQL 报错 500 → 解析任务卡在 GENERATING、数据不落库、导出接口全部失败。
# migrate.sql 只补缺失项，可重复执行，不改动已有数据。
$migrateSql = Join-Path $Root "deploy\migrate.sql"
if (Test-Path $migrateSql) {
    Write-Host "[迁移] 执行 deploy/migrate.sql（幂等）..."
    $oldPwd2 = $env:MYSQL_PWD
    $env:MYSQL_PWD = $MysqlPassword
    try {
        # 仓库路径含中文，mysql 客户端的 SOURCE 无法打开，改用 cmd 的字节级重定向
        $migrateCmd = '"' + $mysqlCli + '" --host=' + $MysqlHost + ' --port=' + $MysqlPort +
                      ' --user=' + $MysqlUser + ' --database=' + $MysqlDb +
                      ' --default-character-set=utf8mb4 < "' + $migrateSql + '"'
        $migrateOut = & cmd /c $migrateCmd 2>&1
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "迁移脚本执行返回非 0（可能是 mysql 警告）；请手工核对 deploy/migrate.sql"
            $migrateOut | Select-Object -First 5 | ForEach-Object { Write-Warning "  $_" }
        } else {
            $applied = @($migrateOut | Where-Object { $_ -match '[migrate]' })
            if ($applied.Count -gt 0) {
                $applied | ForEach-Object { Write-Host "  $_" }
            } else {
                Write-Host "  schema 已是最新，无需补列/补索引。"
            }
        }
    } finally {
        $env:MYSQL_PWD = $oldPwd2
    }
}
# ---------- 构建 ----------
$NeedJar = $ForceBuild -or (-not (Test-Path $JarPath))
if (-not $NeedJar) {
    $jarTime = (Get-Item $JarPath).LastWriteTimeUtc
    $newer = Get-ChildItem (Join-Path $Root "backend\src\main") -Recurse -File |
        Where-Object { $_.LastWriteTimeUtc -gt $jarTime } | Select-Object -First 1
    if ($newer) { $NeedJar = $true }
}
if ($NeedJar) {
    Write-Host "[构建] 后端打包..."
    Push-Location (Join-Path $Root "backend")
    try { & mvn -q -DskipTests package } finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { throw "后端构建失败" }
}
$NeedDist = $ForceBuild -or (-not (Test-Path $DistDir))
if (-not $NeedDist) {
    $distTime = (Get-Item $DistDir).LastWriteTimeUtc
    $newer = Get-ChildItem (Join-Path $Root "frontend\src") -Recurse -File |
        Where-Object { $_.LastWriteTimeUtc -gt $distTime } | Select-Object -First 1
    if ($newer) { $NeedDist = $true }
}
if ($NeedDist) {
    Write-Host "[构建] 前端生产构建..."
    Push-Location (Join-Path $Root "frontend")
    try { & npm.cmd run build } finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { throw "前端构建失败" }
}
# ---------- 启动 ----------
$started = @()
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$env:INLINE_EXEC_MODE = "false"
$env:DATA_DIR = $DataDir
$env:REDIS_HOST = $RedisHost
$env:REDIS_PORT = $RedisPort
$env:REDIS_PASSWORD = $RedisPassword
$env:INTERNAL_SIGN_SECRET = $InternalSecret
$env:JAVA_CALLBACK_URL = "http://127.0.0.1:8080/internal/callback"
$env:MINERU_EXE = Get-Setting "MINERU_EXE" ([Environment]::GetEnvironmentVariable('MINERU_EXE', 'User'))
$env:OCR_PROVIDER = Get-Setting "OCR_PROVIDER" "auto"
# 根 .env 的 UMI_OCR_BASE_URL 指向 Docker 内的 umi-ocr 主机名（umi-ocr:1224），
# 本机直跑时该主机名无法解析；显式置空让 auto 链直接走本地 PaddleOCR/RapidOCR，
# 避免每个任务都去探测一个不可达的容器地址。Docker 模式由 compose 注入，不受影响。
$env:UMI_OCR_BASE_URL = ""
$env:PYTHONIOENCODING = "utf-8"
$aiPython = Join-Path $Root "ai-service\.venv\Scripts\python.exe"
$backendEnv = @{
    MYSQL_HOST = $MysqlHost; MYSQL_PORT = $MysqlPort; MYSQL_DB = $MysqlDb;
    MYSQL_USER = $MysqlUser; MYSQL_PASSWORD = $MysqlPassword;
    REDIS_HOST = $RedisHost; REDIS_PORT = $RedisPort; REDIS_PASSWORD = $RedisPassword;
    JWT_SECRET = $JwtSecret; INTERNAL_SIGN_SECRET = $InternalSecret;
    AI_SERVICE_BASE_URL = "http://127.0.0.1:8000"; DATA_DIR = $DataDir
}
foreach ($k in $backendEnv.Keys) { Set-Item -Path "Env:$k" -Value $backendEnv[$k] }
Write-Host "[1/4] 启动 AI API (uvicorn, 生产队列模式)..."
$a = Start-Process -FilePath $aiPython -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") `
    -WorkingDirectory (Join-Path $Root "ai-service") -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $LogDir "ai-api.log") -RedirectStandardError (Join-Path $LogDir "ai-api.err.log")
$started += $a.Id
Write-Host "[2/4] 启动 Celery Worker (vision/agent 双队列)..."
$c = Start-Process -FilePath $aiPython -ArgumentList @("-m", "celery", "-A", "app.workers.celery_app.celery_app", "worker", "-Q", "vision,agent", "-c", "1", "--pool=solo", "-l", "info") `
    -WorkingDirectory (Join-Path $Root "ai-service") -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $LogDir "celery.log") -RedirectStandardError (Join-Path $LogDir "celery.err.log")
$started += $c.Id
Write-Host "[3/4] 启动 SpringBoot 后端 (MySQL + Redis)..."
$java = (Get-Command java.exe -ErrorAction SilentlyContinue).Source
if (-not $java) { $java = "C:\Program Files\Eclipse Adoptium\jdk-17.0.18.8-hotspot\bin\java.exe" }
$j = Start-Process -FilePath $java -ArgumentList @("-Xms256m", "-Xmx512m", "-jar", $JarPath, "--server.port=8080") `
    -WorkingDirectory (Join-Path $Root "backend") -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $LogDir "backend.log") -RedirectStandardError (Join-Path $LogDir "backend.err.log")
$started += $j.Id
Write-Host "[4/4] 启动前端生产预览 (vite preview)..."
$f = Start-Process -FilePath "npm.cmd" -ArgumentList @("run", "preview", "--", "--host", "127.0.0.1", "--port", "5173", "--strictPort") `
    -WorkingDirectory (Join-Path $Root "frontend") -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $LogDir "frontend.log") -RedirectStandardError (Join-Path $LogDir "frontend.err.log")
$started += $f.Id
# PID 记录附带进程名与启动时间；停止时据此校验进程身份，
# 避免 Windows 回收复用 PID 后 taskkill 误杀无关进程（如系统 svchost）。
$procRecords = foreach ($sp in $started) {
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
# ---------- 就绪等待 ----------
Write-Host "等待服务就绪..."
$deadline = (Get-Date).AddSeconds(120)
$okBackend = $false; $okAi = $false; $okFront = $false
while ((Get-Date) -lt $deadline) {
    if (-not $okBackend) {
        try { $r = Invoke-RestMethod "http://127.0.0.1:8080/api/health" -TimeoutSec 3; if ($r.code -eq 0) { $okBackend = $true } } catch { }
    }
    if (-not $okAi) {
        try { $r = Invoke-RestMethod "http://127.0.0.1:8000/health" -TimeoutSec 3; if ($r.status) { $okAi = $true } } catch { }
    }
    if (-not $okFront) {
        try { $r = Invoke-WebRequest "http://127.0.0.1:5173/login" -UseBasicParsing -TimeoutSec 3; if ($r.StatusCode -eq 200) { $okFront = $true } } catch { }
    }
    if ($okBackend -and $okAi -and $okFront) { break }
    Start-Sleep -Milliseconds 800
}
if ($okBackend -and $okAi -and $okFront) {
    Write-Host "全栈生产模式已就绪。" -ForegroundColor Green
} else {
    Write-Warning "服务未完全就绪：backend=$okBackend ai=$okAi frontend=$okFront，日志见 $LogDir"
}
Write-Host "访问：http://127.0.0.1:5173/login   账号：demo / demo1234"
Write-Host "停止：.\start_prod.ps1 -Stop"
if (-not $NoBrowser) { Start-Process "http://127.0.0.1:5173/login" }