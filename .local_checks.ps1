$ErrorActionPreference = "Stop"
$RepositoryVenvPython = Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"
$PythonExe = if (Test-Path -LiteralPath $RepositoryVenvPython) {
    (Resolve-Path -LiteralPath $RepositoryVenvPython).Path
} else {
    (Get-Command python -ErrorAction Stop).Source
}
$env:PATH = "$(Split-Path -Parent $PythonExe);$env:PATH"

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)][string]$Label,
        [Parameter(Mandatory = $true)][scriptblock]$Command
    )
    Write-Host "--- $Label ---" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "$Label failed with exit code $LASTEXITCODE."
    }
}

Invoke-Checked "Build profiles" { & $PythonExe scripts/build_profiles.py }
Invoke-Checked "Generate manifest" { & $PythonExe scripts/generate_manifest.py }
Invoke-Checked "Validate generated schemas" { & $PythonExe scripts/validate_schema.py data/lmu }
Invoke-Checked "Generate compatibility data" { & $PythonExe scripts/downgrade_schema.py data down_data }
Invoke-Checked "Validate compatibility data" { & $PythonExe scripts/validate_legacy_schema.py down_data }
Invoke-Checked "Python tests" { & $PythonExe -m pytest -q }
Invoke-Checked "Pre-commit hooks" { pre-commit run --all-files }

Write-Host "All local checks passed." -ForegroundColor Green
