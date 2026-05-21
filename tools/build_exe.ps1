<#
PowerShell helper to create a one-file Windows exe for the PC GUI using PyInstaller.

Usage (PowerShell):
  ./tools/build_exe.ps1

Notes:
- This script creates a virtual environment `.venv` under the repo root, installs PyInstaller
  and known Python deps, then runs PyInstaller with sensible defaults.
- You may need to adjust --add-data entries to include non-Python assets.
#>

param(
    [string]$VenvDir = ".venv",
    [string]$Entry = "launch_pc_gui.py",
    [string]$DistDir = "dist",
    [switch]$Clean
)

if ($Clean) {
    Write-Host "Removing build artifacts..."
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue "build" "dist" "__pycache__" "${Entry}.spec" "$VenvDir" |
        Out-Null
}

if (-not (Test-Path $VenvDir)) {
    Write-Host "Creating virtual environment in $VenvDir..."
    python -m venv $VenvDir
}

Write-Host "Activating venv..."
. "$PWD\$VenvDir\Scripts\Activate.ps1"

Write-Host "Upgrading pip and installing build deps..."
python -m pip install --upgrade pip
python -m pip install pyinstaller

# Install known runtime deps used by the GUI if a requirements file exists
if (Test-Path "host_client/requirements.txt") {
    Write-Host "Installing host_client requirements..."
    python -m pip install -r host_client/requirements.txt
}

Write-Host "Running PyInstaller (onefile, windowed)..."

# Add-data: include host_client and gui packages so they're bundled
$addDataHostClient = "host_client;host_client"
$addDataGui = "gui;gui"

pyinstaller --noconfirm --onefile --windowed `
    --add-data $addDataHostClient `
    --add-data $addDataGui `
    --hidden-import gui.pc.mf_tab_tk `
    $Entry

if ($LASTEXITCODE -eq 0) {
    Write-Host "Build complete. Executable is in the 'dist' folder."
} else {
    Write-Host "PyInstaller failed with exit code $LASTEXITCODE" -ForegroundColor Red
    exit $LASTEXITCODE
}
