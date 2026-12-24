[CmdletBinding()]
param(
    [ValidateRange(1,1440)][int]$IntervalMinutes = 5,
    [switch]$Apply,
    [switch]$Uninstall
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'DeploymentConfig.ps1')
$root = Split-Path $PSScriptRoot -Parent
$sync = Join-Path $PSScriptRoot 'Sync.ps1'
$name = $deployment.TaskName
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$existing = Get-ScheduledTask -TaskName $name -TaskPath '\' -ErrorAction SilentlyContinue
if ($existing -and @($existing.Actions | Where-Object { $_.Arguments -notlike "*$sync*" }).Count -gt 0) {
    throw 'Existing task points to another installation. Inspect it before changing it.'
}
if ($Uninstall) {
    if (!$existing) { Write-Host 'No task installed.'; return }
    if (!$Apply) { Write-Host "Would unregister $name; use -Uninstall -Apply."; return }
    Unregister-ScheduledTask -TaskName $name -TaskPath '\' -Confirm:$false
    Write-Host "Removed $name. Skills remain installed."
    return
}
if (!(Test-Path -LiteralPath $sync)) { throw 'Sync.ps1 not found.' }
$git = (Get-Command git.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
$ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
if (!(Test-Path -LiteralPath $ps)) { throw 'Windows PowerShell not found.' }
$wscript = Join-Path $env:SystemRoot 'System32\wscript.exe'
$launcher = Join-Path $PSScriptRoot 'Sync-Hidden.vbs'
if (!(Test-Path -LiteralPath $wscript) -or !(Test-Path -LiteralPath $launcher)) { throw 'Hidden sync launcher unavailable; existing task not changed.' }
$branch = & $git -C $root rev-parse --abbrev-ref HEAD
if ($LASTEXITCODE -ne 0 -or $branch -ne $deployment.Branch) { throw 'Install from the deployment checkout on the configured branch.' }
# The trigger uses a persistent repetition interval (no end duration).
$arguments = '//B //NoLogo "' + $launcher + '" "' + $ps + '" "' + $sync + '" "' + $git + '"'
Write-Host "Task: $name | User: $user | Interval: $IntervalMinutes minutes, plus logon"
Write-Host "Checkout: $root"
Write-Host "Log: $($deployment.State)\sync.log"
if (!$Apply) { Write-Host 'Preview only. Add -Apply to register.'; return }
$action = New-ScheduledTaskAction -Execute $wscript -Argument $arguments -WorkingDirectory $root
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$repeat = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 4)
Register-ScheduledTask -TaskName $name -TaskPath '\' -Action $action -Trigger @($logon,$repeat) -Principal $principal -Settings $settings -Description 'Fast-forward clean Unreal shared skills from the configured deployment branch' -Force | Out-Null
Start-ScheduledTask -TaskName $name -TaskPath '\'
Write-Host 'Registered and requested initial run. Inspect task status and sync.log.'
