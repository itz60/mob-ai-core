param(
    [string]$InputFile = (Join-Path $PSScriptRoot 'examples/intake.json'),
    [string]$AsOf
)
$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'opportunity_triage.py'
$resolvedInput = (Resolve-Path -LiteralPath $InputFile).Path
$pythonFlags = @($script, $resolvedInput)
if ($AsOf) { $pythonFlags += @('--as-of', $AsOf) }
$launcher = Get-Command py.exe -ErrorAction SilentlyContinue
if ($launcher) {
    & $launcher.Source -3 @pythonFlags
} else {
    $python = Get-Command python.exe -ErrorAction SilentlyContinue
    if (-not $python) { throw 'Python 3 is required. No packages are needed.' }
    & $python.Source @pythonFlags
}
if ($LASTEXITCODE -ne 0) { throw "Opportunity review failed (exit $LASTEXITCODE)." }
