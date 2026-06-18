# Build portable NIDS on-site kit (Windows, offline-capable).
# Run from repo root: .\nids-onsite-kit\build_kit.ps1

$ErrorActionPreference = "Stop"
$KitRoot = $PSScriptRoot
$RepoRoot = Split-Path $KitRoot -Parent
$PythonVersion = "3.11.9"
$EmbedUrl = "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-embed-amd64.zip"
$PythonDir = Join-Path $KitRoot "python"
$WheelsDir = Join-Path $KitRoot "wheels"
$KitDir = Join-Path $KitRoot "kit"

Write-Host "=== NIDS On-Site Kit Builder ===" -ForegroundColor Cyan

# 1. Sync kit scripts and docs from repo
Write-Host "Syncing scripts and reference docs..."
$scriptsDest = Join-Path $KitDir "scripts"
New-Item -ItemType Directory -Force -Path $scriptsDest | Out-Null
Copy-Item -Recurse -Force (Join-Path $RepoRoot "scripts\onsite") (Join-Path $scriptsDest "onsite")
Copy-Item -Force (Join-Path $RepoRoot "scripts\onsite_validate.py") (Join-Path $scriptsDest "onsite_validate.py")

$docsDest = Join-Path $KitDir "shared_docs"
New-Item -ItemType Directory -Force -Path $docsDest | Out-Null
Copy-Item -Force (Join-Path $RepoRoot "shared_data\DATA_LAYER.md") $docsDest
New-Item -ItemType Directory -Force -Path (Join-Path $docsDest "official") | Out-Null
Copy-Item -Force (Join-Path $RepoRoot "shared_docs\official\description_master_registration.md") (Join-Path $docsDest "official")
Copy-Item -Force (Join-Path $RepoRoot "shared_docs\official\description_transaction_supply.md") (Join-Path $docsDest "official")

# Copy kit markdown docs into kit/ subfolder for email bundle
foreach ($doc in @("RUNBOOK.md", "QUESTIONS.md", "KNOWN_DRIFT.md", "REPORT_TEMPLATE.md", "QUESTIONS_ANSWERED.md", "README.md")) {
    $src = Join-Path $KitRoot $doc
    $dest = Join-Path $KitDir $doc
    if (Test-Path $src) {
        Copy-Item -Force $src $dest
    }
}

New-Item -ItemType Directory -Force -Path (Join-Path $KitRoot "data") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $KitRoot "reports") | Out-Null

# 2. Download embeddable Python (if missing)
if (-not (Test-Path (Join-Path $PythonDir "python.exe"))) {
    Write-Host "Downloading embeddable Python $PythonVersion..."
    New-Item -ItemType Directory -Force -Path $PythonDir | Out-Null
    $zipPath = Join-Path $env:TEMP "python-embed.zip"
    Invoke-WebRequest -Uri $EmbedUrl -OutFile $zipPath
    Expand-Archive -Path $zipPath -DestinationPath $PythonDir -Force
    Remove-Item $zipPath

    # Enable pip in embeddable distro
    $pthFile = Get-ChildItem $PythonDir -Filter "python*._pth" | Select-Object -First 1
    if ($pthFile) {
        $content = Get-Content $pthFile.FullName
        $content = $content -replace "#import site", "import site"
        $content += "`nLib\site-packages"
        Set-Content -Path $pthFile.FullName -Value $content
    }
    New-Item -ItemType Directory -Force -Path (Join-Path $PythonDir "Lib\site-packages") | Out-Null
}

$pythonExe = Join-Path $PythonDir "python.exe"
if (-not (Test-Path $pythonExe)) {
    throw "python.exe not found at $pythonExe"
}

# 3. Bootstrap pip if needed (embeddable distro ships without pip)
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $pythonExe -m pip --version 2>&1 | Out-Null
$hasPip = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $prevEap

if (-not $hasPip) {
    Write-Host "Bootstrapping pip..."
    $getPip = Join-Path $env:TEMP "get-pip.py"
    Invoke-WebRequest -Uri "https://bootstrap.pypa.io/get-pip.py" -OutFile $getPip
    & $pythonExe $getPip --no-warn-script-location
    if ($LASTEXITCODE -ne 0) { throw "pip bootstrap failed" }
}

# 4. Download wheels for offline install
Write-Host "Downloading wheels to $WheelsDir ..."
New-Item -ItemType Directory -Force -Path $WheelsDir | Out-Null
$reqFile = Join-Path $KitDir "requirements-onsite.txt"
& $pythonExe -m pip download -r $reqFile -d $WheelsDir

# 5. Install into embeddable site-packages
Write-Host "Installing packages (offline-capable copy)..."
& $pythonExe -m pip install --no-index --find-links $WheelsDir -r $reqFile --target (Join-Path $PythonDir "Lib\site-packages")

Write-Host ""
Write-Host "Build complete." -ForegroundColor Green
Write-Host "  Python: $pythonExe"
Write-Host "  Wheels: $WheelsDir"
Write-Host "  Run:    $KitRoot\run.bat --smoke"
Write-Host ""
Write-Host "Zip the entire nids-onsite-kit folder for email delivery."
