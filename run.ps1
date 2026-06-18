# NIDS on-site validation launcher (PowerShell)
$KitRoot = $PSScriptRoot
$Python = Join-Path $KitRoot "python\python.exe"
$Scripts = Join-Path $KitRoot "kit\scripts"
$DataDir = Join-Path $KitRoot "data"
$OutputDir = Join-Path $KitRoot "reports"

if (-not (Test-Path $Python)) {
    Write-Error "Portable Python not found. Run build_kit.ps1 first."
    exit 1
}

$env:PYTHONPATH = "$(Join-Path $KitRoot 'kit');$Scripts;$env:PYTHONPATH"
$env:PYTHONUNBUFFERED = "1"

if ($args -contains "--smoke") {
    & $Python (Join-Path $Scripts "onsite_validate.py") --smoke --output $OutputDir
    exit $LASTEXITCODE
}

if ($args.Count -eq 0) {
    & $Python (Join-Path $Scripts "onsite_validate.py") `
        --data-dir $DataDir `
        --output $OutputDir `
        --tier auto
} else {
    & $Python (Join-Path $Scripts "onsite_validate.py") @args
}
exit $LASTEXITCODE
