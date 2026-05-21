<#
Local PowerShell script to render all `.mmd` Mermaid sources to SVG using `npx mmdc`.

Requirements:
- Node.js (npx available)
- Optionally install mermaid-cli globally: `npm install -g @mermaid-js/mermaid-cli`

Usage:
  powershell -ExecutionPolicy Bypass -File .\doc_myself\host_client_docs\assets\render_mermaid.ps1
#>

Param()

Push-Location $PSScriptRoot
try {
    $files = Get-ChildItem -Path $PSScriptRoot -Filter *.mmd -File -ErrorAction SilentlyContinue
    if (-not $files) {
        Write-Host "No .mmd files found in $PSScriptRoot"
        exit 0
    }

    if (-not (Get-Command npx -ErrorAction SilentlyContinue)) {
        Write-Host "npx is not available. Install Node.js and ensure npx is on PATH." -ForegroundColor Yellow
        Write-Host "You can also run: npm install -g @mermaid-js/mermaid-cli"
        exit 1
    }

    foreach ($f in $files) {
        $in = $f.FullName
        $out = [System.IO.Path]::ChangeExtension($in, '.svg')
        Write-Host "Rendering $in -> $out"
        & npx --yes mmdc -i "$in" -o "$out"
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Render failed for $in" -ForegroundColor Red
        }
    }
}
finally {
    Pop-Location
}
