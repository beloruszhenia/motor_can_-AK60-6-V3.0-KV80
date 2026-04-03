#Requires -Version 5.1
<#
.SYNOPSIS
  usbipd: bind + attach CANable (gs_usb) до WSL за VID:PID.

.DESCRIPTION
  Потрібні права адміністратора. Якщо скрипт запущено без них — відкриється нове вікно UAC.

  За замовчуванням: canable 1d50:606f (перевірте: usbipd list).

.EXAMPLE
  .\usbipd_canable.ps1
  .\usbipd_canable.ps1 -HardwareId 1d50:606f -WslDistro Ubuntu
  .\usbipd_canable.ps1 -AutoAttach
#>
[CmdletBinding()]
param(
    [string] $HardwareId = '1d50:606f',
    [string] $WslDistro = '',
    [switch] $AutoAttach,
    [switch] $NoPause
)

$ScriptPath = $PSCommandPath
$LogFile = Join-Path $env:TEMP 'usbipd_canable_last.log'

function Write-Step {
    param([string]$Message)
    $line = "[$(Get-Date -Format 'HH:mm:ss')] $Message"
    Write-Host $line
    try { Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8 } catch {}
}

function Test-Administrator {
    $p = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    return $p.IsInRole([Security.Principal.WindowsBuiltinRole]::Administrator)
}

function Request-AdministratorRestart {
    $argList = @(
        '-NoProfile', '-ExecutionPolicy', 'Bypass',
        '-File', "`"$ScriptPath`"",
        '-HardwareId', $HardwareId
    )
    if ($WslDistro) { $argList += @('-WslDistro', $WslDistro) }
    if ($AutoAttach) { $argList += '-AutoAttach' }
    if ($NoPause) { $argList += '-NoPause' }

    $shell = if (Get-Command pwsh -ErrorAction SilentlyContinue) { 'pwsh' } else { 'powershell' }
    Write-Host "Administrator rights required. Approve UAC - a NEW window will open with the result." -ForegroundColor Yellow
    Write-Host "If that window closes too fast, run this script from an already elevated PowerShell." -ForegroundColor DarkYellow
    $proc = Start-Process -FilePath $shell -Verb RunAs -ArgumentList $argList -Wait -PassThru
    $code = if ($null -ne $proc.ExitCode) { $proc.ExitCode } else { 0 }
    Write-Host "Elevated process finished with exit code $code. See also: $LogFile" -ForegroundColor Cyan
    if (-not $NoPause) { $null = Read-Host 'Press Enter to close this window' }
    exit $code
}

if (-not (Test-Administrator)) {
    Request-AdministratorRestart
    exit
}

try {
    "=== usbipd_canable $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') Admin=$(Test-Administrator) ===" |
        Out-File -LiteralPath $LogFile -Encoding UTF8 -Force
} catch {}

Write-Step "usbipd_canable.ps1 - bind + attach to WSL"
Write-Step "HardwareId=$HardwareId WslDistro=$WslDistro AutoAttach=$AutoAttach"

$cmd = Get-Command usbipd -ErrorAction SilentlyContinue
$exe = $null
if ($cmd) { $exe = $cmd.Path }
if (-not $exe) {
    # Не використовувати "${env:ProgramFiles(x86)}..." — у PS 5.1 це ламає парсер.
    $candidates = @(
        (Join-Path $env:ProgramFiles 'usbipd-win\usbipd.exe'),
        (Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'usbipd-win\usbipd.exe')
    )
    foreach ($c in $candidates) {
        if (Test-Path -LiteralPath $c) { $exe = $c; break }
    }
}
if (-not $exe) {
    Write-Error "usbipd not found. Install: winget install dorssel.usbipd-win (then restart PowerShell)."
    exit 1
}

Write-Step "=== usbipd bind --hardware-id $HardwareId ==="
& $exe bind --hardware-id $HardwareId
$bindRc = $LASTEXITCODE
Write-Step "bind exit code: $bindRc"
if ($bindRc -ne 0) {
    Write-Warning "bind exited with code $bindRc (maybe already Shared; run: usbipd list)"
}

# usbipd attach needs a running WSL 2 VM. If no WSL session is open, attach fails with:
# "There is no WSL 2 distribution running". Warm up the default (or -WslDistro) distro first.
Write-Step "=== wsl warm-up (start WSL 2 before attach) ==="
$wslCmd = Get-Command wsl.exe -ErrorAction SilentlyContinue
if (-not $wslCmd) {
    Write-Warning "wsl.exe not in PATH. Open Ubuntu from the Start menu, then re-run attach."
} else {
    $warmArgs = @()
    if ($WslDistro) { $warmArgs += '-d', $WslDistro }
    $warmArgs += '-e', 'sh', '-c', 'exit 0'
    & wsl.exe @warmArgs
    $warmRc = $LASTEXITCODE
    Write-Step "wsl warm-up exit code: $warmRc"
    if ($warmRc -ne 0) {
        Write-Warning "WSL did not start. Install WSL 2, open a distro once (wsl), then run this script again."
    }
}

$attachArgs = @('attach', '--wsl', '--hardware-id', $HardwareId)
if ($WslDistro) {
    $attachArgs = @('attach', '--wsl', $WslDistro, '--hardware-id', $HardwareId)
}
if ($AutoAttach) {
    $attachArgs += '--auto-attach'
}

Write-Step "=== usbipd $($attachArgs -join ' ') ==="
& $exe @attachArgs
$exit = $LASTEXITCODE
Write-Step "attach exit code: $exit"

Write-Host "`nLog saved: $LogFile" -ForegroundColor DarkGray
Write-Host "`nNext in WSL (sudo password if asked):" -ForegroundColor Green
Write-Host "  sudo ip link set can0 up type can bitrate 1000000"
Write-Host "  ip link show can0"
$proj = '/mnt/c/RND/Projects/motor_can_ AK60-6 V3.0 KV80/can_demo'
Write-Host "  cd `"$proj`" && python3 demo_two_motors.py --channel can0 --mode init_only"

Write-Host "`n[Done] exit code: $exit" -ForegroundColor $(if ($exit -eq 0) { 'Green' } else { 'Red' })
if ($exit -ne 0) {
    Write-Host "`nIf attach failed (no WSL 2 running / wrong distro):" -ForegroundColor Yellow
    Write-Host "  Open a WSL terminal first, or run: wsl" -ForegroundColor Yellow
    Write-Host "  Or specify distro: .\usbipd_canable.ps1 -WslDistro Ubuntu" -ForegroundColor Yellow
    Write-Host "  Then re-run attach: usbipd attach --wsl --hardware-id $HardwareId" -ForegroundColor Yellow
}
if (-not $NoPause) {
    Write-Host "`n(Window stays open - read messages above.)" -ForegroundColor DarkGray
    $null = Read-Host 'Press Enter to close'
}
exit $exit
