<#
PowerShell helper to run the MFDI test GUI inside the project's venv.
Usage:
  .\tools\run_gui.ps1 <PI_BASE_URL>
Example:
  .\tools\run_gui.ps1 http://192.168.1.50:8000/api/v1
If PI_BASE_URL is omitted the script will try $env:SMARTCHECKER_PI or fallback to http://127.0.0.1:8000/api/v1
#>
param(
    [string]$PiBaseUrl
)

# Ensure we are in repo root
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location -Path (Resolve-Path "$ScriptDir\..")

# Activate venv
$venvActivate = ".\.venv\Scripts\Activate.ps1"
if (-not (Test-Path $venvActivate)) {
    Write-Host "Virtual environment activate script not found at $venvActivate`nRun .\tools\setup_venv.ps1 first to create the venv." -ForegroundColor Yellow
    exit 1
}

# Temporarily relax policy for this session to allow Activate.ps1
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process -Force
. $venvActivate

# Determine PI base URL
if (-not $PiBaseUrl) {
    if ($env:SMARTCHECKER_PI) { $PiBaseUrl = $env:SMARTCHECKER_PI } else { $PiBaseUrl = 'http://127.0.0.1:8000/api/v1' }
}

Write-Host "Launching MFDI GUI -> target: $PiBaseUrl"
python .\run_mfdi_test.py $PiBaseUrl
