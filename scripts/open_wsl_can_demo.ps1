# WSL: can_demo, python-can, can0. Paths with spaces: use wsl --cd, or bash -c with quoted path.
# Run: powershell -ExecutionPolicy Bypass -File "...\scripts\open_wsl_can_demo.ps1"
# Or: open_wsl_can_demo.cmd
param(
  [string]$WslDistro = "",
  [switch]$SetupOnly
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$CanDemo = Join-Path $ProjectRoot "can_demo"
if (-not (Test-Path -LiteralPath $CanDemo)) {
  Write-Error "Missing can_demo: $CanDemo"
}

$resolved = (Resolve-Path -LiteralPath $CanDemo).Path
if ($resolved -notmatch '^([A-Za-z]):\\(.*)$') {
  Write-Error "Bad Windows path: $resolved"
}
$drive = $Matches[1].ToLower()
$rest = $Matches[2] -replace '\\', '/'
$wslPath = "/mnt/$drive/$rest"

$setupCmd = "bash ./wsl_setup_env.sh"
if (-not $SetupOnly) {
  $setupCmd += "; exec bash -l"
}

$wslPrefix = @()
if ($WslDistro) {
  $wslPrefix = @("-d", $WslDistro)
}

Write-Host "WSL -> $wslPath" -ForegroundColor Cyan

$helpText = ""
try {
  $helpArgs = @($wslPrefix) + @("--help")
  $helpText = & wsl.exe @helpArgs 2>&1 | Out-String
} catch {
  $helpText = ""
}
$useCd = $helpText -match '--cd'

if ($useCd) {
  $allArgs = @($wslPrefix) + @("--cd", $resolved, "-e", "bash", "-lc", $setupCmd)
  & wsl.exe @allArgs
  exit $LASTEXITCODE
}

# Older WSL: bash -c with path in bash single quotes (each ' -> '\'' )
# PS 5.1: use char[] for Concat; String.Concat(char,...) can throw ArgumentNullException
$bashQuoteEscape = [string]::new([char[]](39, 92, 39, 39))
$escaped = $wslPath.Replace("'", $bashQuoteEscape)
$bashPath = "'" + $escaped + "'"
$inner = "cd " + $bashPath + " && " + $setupCmd
Write-Host 'Hint: wsl --update enables wsl --cd (cleaner for long paths).' -ForegroundColor DarkGray
$allArgs = @($wslPrefix) + @("-e", "bash", "-l", "-c", $inner)
& wsl.exe @allArgs
exit $LASTEXITCODE
