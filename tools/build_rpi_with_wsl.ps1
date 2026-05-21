<#
.SYNOPSIS
  Invoke the Raspberry Pi build script inside WSL.

DESCRIPTION
  This helper converts the current Windows path to a WSL-accessible path and
  runs `pi/rpi_service/build_exe.sh` inside the user's default WSL distro.
  It requires WSL to be installed and the repo to be available under the
  Windows filesystem (e.g. C:\...).

USAGE
  From the repository root in PowerShell:
    .\tools\build_rpi_with_wsl.ps1
#>
param()

function Convert-PathToWsl([string]$path) {
    # Convert C:\foo\bar to /mnt/c/foo/bar
    if ($path -match '^[A-Za-z]:\\') {
        $drive = $path.Substring(0,1).ToLower()
        $rest = $path.Substring(2) -replace '\\','/'
        return "/mnt/$drive/$rest"
    }
    throw "Unsupported path format: $path"
}

try {
    $repo = (Get-Location).Path
    $wslPath = Convert-PathToWsl $repo
    Write-Host "Detected repo: $repo"
    Write-Host "WSL path: $wslPath"

    # Ensure wsl.exe exists
    $wsl = Get-Command wsl -ErrorAction SilentlyContinue
    if (-not $wsl) {
        throw "WSL not found. Install WSL or run the build inside a Linux environment (WSL/Docker/RPi)."
    }

    $cmd = "cd '$wslPath/pi/rpi_service' && ./build_exe.sh"
    Write-Host "Running inside WSL: $cmd"
    wsl bash -lc $cmd
}
catch {
    Write-Error $_.Exception.Message
    exit 1
}
