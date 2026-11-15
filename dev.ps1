param(
    [ValidateSet("start", "stop")]
    [string]$Action = "start"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$PidFile = Join-Path $ProjectRoot ".realgen-dev-pids.json"

if ($Action -eq "stop") {
    if (Test-Path -LiteralPath $PidFile) {
        $Processes = Get-Content -LiteralPath $PidFile | ConvertFrom-Json
        foreach ($ProcessId in $Processes) {
            Stop-Process -Id ([int]$ProcessId) -Force -ErrorAction SilentlyContinue
        }
        Remove-Item -LiteralPath $PidFile -Force
    }
    exit 0
}

$Python = Join-Path $ProjectRoot "apps\api\venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) {
    throw "API virtual environment not found. Create it and install apps/api/requirements.txt first."
}
if (-not (Test-Path -LiteralPath (Join-Path $ProjectRoot "node_modules\.bin\next.cmd"))) {
    throw "Web dependencies not found. Run npm install from the project root first."
}

$Processes = @()
$env:PYTHONPATH = Join-Path $ProjectRoot "apps\api"
$Processes += (Start-Process -FilePath $Python -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") -WorkingDirectory (Join-Path $ProjectRoot "apps\api") -PassThru -WindowStyle Hidden).Id
$Processes += (Start-Process -FilePath $Python -ArgumentList @("-m", "celery", "-A", "app.workers.celery_app.celery_app", "worker", "--loglevel=info", "--pool=solo") -WorkingDirectory (Join-Path $ProjectRoot "apps\api") -PassThru -WindowStyle Hidden).Id
$Processes += (Start-Process -FilePath "cmd.exe" -ArgumentList @("/c", "`"$($ProjectRoot)\node_modules\.bin\next.cmd`" dev -p 3000") -WorkingDirectory (Join-Path $ProjectRoot "apps\web") -PassThru -WindowStyle Hidden).Id
$Processes | ConvertTo-Json | Set-Content -LiteralPath $PidFile
Write-Output "RealGen started: web http://localhost:3000, API http://localhost:8000/docs"
Write-Output "Stop with: .\dev.ps1 stop"
