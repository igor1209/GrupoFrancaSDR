param(
    [Parameter(Mandatory=$true)][string]$ProjectPath,
    [Parameter(Mandatory=$true)][string]$DataPath,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
try {
    $python = Join-Path $ProjectPath '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Existing Python environment not found.' }
    $arguments = @((Join-Path $PSScriptRoot 'atualizar_instalacao.py'), '--project', $ProjectPath, '--data-dir', $DataPath)
    if ($Apply) { $arguments += '--apply' }
    & $python @arguments
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    exit 0
} catch {
    Write-Error 'Update failed. No success is implied. Review the backup and installation guide.'
    exit 1
}
