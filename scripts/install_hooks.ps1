Param()

$root = Resolve-Path -Path "$(Split-Path -Parent $MyInvocation.MyCommand.Path)\.."
Set-Location $root

Write-Host "Configuring Git to use .githooks as hooks path..."
git config core.hooksPath .githooks
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to set core.hooksPath. Ensure git is installed and on PATH."
    exit 1
}

Write-Host "Making sure .githooks/pre-commit is executable (for environments supporting it)..."
if (Test-Path .githooks/pre-commit) {
    try { icacls .githooks\pre-commit /grant "$(whoami)":F | Out-Null } catch { }
}

Write-Host "Done. Pre-commit hook will run sync_docs.py before each commit."
Write-Host "If you use Windows-only environment, ensure 'python' is on PATH."
