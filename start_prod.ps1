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
    $pids = Get-Content $PidFile -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($p in $pids) {
        $proc = Get-Process -Id $p -ErrorAction SilentlyContinue
        if ($proc) {
            & taskkill /F /T /PID $p 2>&1 | Out-Null
            Write-Host "[已停止] PID=$p ($($proc.ProcessName) 及子进程)"
        }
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
$started | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8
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