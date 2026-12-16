<#
.SYNOPSIS
  Register the daily local production run in Windows Task Scheduler.

.DESCRIPTION
  Run this once, from the production worktree (checked out on
  `main`), in a normal (non-admin) PowerShell window:

    powershell -NoProfile -ExecutionPolicy Bypass -File scripts\register-local-task.ps1

  The task runs scripts\run-local.ps1 -Live every day at the named
  local time. Settings chosen for a home PC:
    * StartWhenAvailable - if the PC was off at the scheduled time,
      run once as soon as it is back (catch-up, not a double run;
      run-local.ps1 also holds an exclusive lock);
    * WakeToRun - wake the PC from sleep for the run (a fully shut
      down PC cannot be woken this way);
    * allow starting/staying on battery power;
    * ignore a new instance if one is already running;
    * no automatic restart on failure - a failed run must be
      checked before re-running, so rows are never appended twice.

  The task runs as the current user, only while that user is
  logged on, so it can read the gitignored `.env` /
  `credentials.json` in this worktree. No password is stored.

  To inspect or remove it later:
    Get-ScheduledTaskInfo -TaskName OpportunityRadarDaily
    Unregister-ScheduledTask -TaskName OpportunityRadarDaily
#>
[CmdletBinding()]
param(
    [string]$TaskName = "OpportunityRadarDaily",
    [string]$DailyAt = "12:00"
)

$ErrorActionPreference = "Stop"

# Named policy values (one source of truth for this script).
$ExecutionTimeLimitMinutes = 45
$ProductionBranch = "main"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$RunnerScript = Join-Path $PSScriptRoot "run-local.ps1"

Set-Location $RepoRoot
$Branch = (git branch --show-current).Trim()
if ($Branch -ne $ProductionBranch) {
    throw "Register the task from the production worktree on '$ProductionBranch'; current branch is '$Branch'."
}
if (-not (Test-Path (Join-Path $RepoRoot ".env"))) {
    throw "No .env in $RepoRoot. Copy it from the development clone first (never commit it)."
}
if (-not (Test-Path (Join-Path $RepoRoot "credentials.json"))) {
    throw "No credentials.json in $RepoRoot. Copy it from the development clone first (never commit it)."
}

$Action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$RunnerScript`" -Live" `
    -WorkingDirectory $RepoRoot

$Trigger = New-ScheduledTaskTrigger -Daily -At $DailyAt

$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -WakeToRun `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes $ExecutionTimeLimitMinutes)

$Principal = New-ScheduledTaskPrincipal `
    -UserId $env:USERNAME `
    -LogonType Interactive `
    -RunLevel Limited

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Principal $Principal `
    -Description "Opportunity-Radar daily local production run (main worktree, Google Sheets SignalState backend)." `
    -Force | Out-Null

Write-Host "Registered '$TaskName': daily at $DailyAt local time, from $RepoRoot"
Get-ScheduledTaskInfo -TaskName $TaskName |
    Select-Object TaskName, LastRunTime, LastTaskResult, NextRunTime |
    Format-List
