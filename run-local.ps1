$ErrorActionPreference = 'Stop'
$runtime = Get-Content -LiteralPath "$HOME/.cache/codex-runtimes/codex-primary-runtime/selected-framework"
$python = Join-Path $runtime 'dependencies/python/python.exe'
Push-Location -LiteralPath $PSScriptRoot
try {
    & $python -B -m @args
    if ($LASTEXITCODE -ne 0) { throw "Python exited with code $LASTEXITCODE" }
} finally {
    Pop-Location
}
