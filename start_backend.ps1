$ErrorActionPreference = 'Continue'
$ProjectRoot = $PSScriptRoot
$LogDir = Join-Path $ProjectRoot 'logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$OutLog = Join-Path $LogDir 'backend_stdout.log'
$ErrLog = Join-Path $LogDir 'backend_stderr.log'

# 清理可能残留的系统级失效 Key，确保完全以项目 .env 为准
Remove-Item Env:DEEPSEEK_API_KEY -ErrorAction SilentlyContinue
Set-Location $ProjectRoot

# 若 8001 已在监听则不重复启动
$existing = Get-NetTCPConnection -LocalPort 8001 -State Listen -ErrorAction SilentlyContinue
if ($existing) {
    exit 0
}

$PythonExe = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
while ($true) {
    $ts = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')
    Add-Content -Path $OutLog -Value "[$ts] Starting uvicorn on 0.0.0.0:8001..."
    $proc = Start-Process -FilePath $PythonExe `
        -ArgumentList '-m', 'uvicorn', 'api.main:app', '--host', '0.0.0.0', '--port', '8001' `
        -WorkingDirectory $ProjectRoot `
        -WindowStyle Hidden `
        -RedirectStandardOutput $OutLog `
        -RedirectStandardError $ErrLog `
        -PassThru `
        -Wait
    $ts2 = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')
    Add-Content -Path $OutLog -Value "[$ts2] Uvicorn exited with code $($proc.ExitCode), restarting in 3s..."
    Start-Sleep -Seconds 3
}
