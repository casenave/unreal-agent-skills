[CmdletBinding()]
param([string]$GitExe = 'git')
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'DeploymentConfig.ps1')
$root = Split-Path $PSScriptRoot -Parent
$state = $deployment.State
New-Item -ItemType Directory -Force -Path $state | Out-Null
$log = Join-Path $state 'sync.log'
$statusFile = Join-Path $state 'sync-status.txt'
$previousMessage = ''
$lock = $null
function Write-Status {
    param([string]$Message, [switch]$LogEvent)
    $Message = $Message -replace '[\r\n]+', ' '
    $stamp = Get-Date -Format o
    $line = "$stamp $Message"
    $isError = $Message.StartsWith('ERROR:')
    $wasError = $previousMessage.StartsWith('ERROR:')
    # Always replace the one-line status, but only append meaningful changes.
    Set-Content -LiteralPath $statusFile -Value $line -Encoding UTF8
    if ($LogEvent -or ($isError -and $Message -ne $previousMessage) -or (!$isError -and $wasError)) {
        if (!$isError -and $wasError) {
            Add-Content -LiteralPath $log -Value "$stamp Recovered: $Message" -Encoding UTF8
        } else {
            Add-Content -LiteralPath $log -Value $line -Encoding UTF8
        }
    }
    Write-Host $line
}
function Invoke-GitChecked {
    param([string[]]$GitArgs)
    # Capture diagnostics rather than persist raw Git output (which may contain remote URLs).
    $ErrorActionPreference = 'Continue'
    $result = & $GitExe -C $root @GitArgs 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Git $($GitArgs[0]) failed (exit $LASTEXITCODE). Check Git authentication/network manually." }
    return $result
}
function Assert-CleanMain {
    $branch = Invoke-GitChecked -GitArgs @('rev-parse','--abbrev-ref','HEAD')
    if ($branch -ne $deployment.Branch) { throw 'Deployment checkout is not on the configured branch. No files updated.' }
    $dirty = Invoke-GitChecked -GitArgs @('status','--porcelain','--untracked-files=normal')
    if ($dirty) { throw 'Deployment checkout is dirty. Review changes manually. No files updated.' }
}
$oldPrompt = $env:GIT_TERMINAL_PROMPT
$oldInteractive = $env:GCM_INTERACTIVE
$oldSsh = $env:GIT_SSH_COMMAND
try {
    try {
        $lock = [IO.File]::Open((Join-Path $state 'sync.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    } catch [IO.IOException] {
        Write-Host 'Another sync holds the lock; skipping.'
        return
    }
    if (Test-Path -LiteralPath $statusFile) {
        $parts = (Get-Content -LiteralPath $statusFile -Raw).TrimEnd() -split ' ', 2
        if ($parts.Count -eq 2) { $previousMessage = $parts[1] }
    }
    if ((Test-Path -LiteralPath $log) -and (Get-Item -LiteralPath $log).Length -gt 1MB) {
        Move-Item -LiteralPath $log -Destination "$log.previous" -Force
    }
    Assert-CleanMain
    $origin = Invoke-GitChecked -GitArgs @('remote','get-url',$deployment.Remote)
    if ($deployment.ExpectedOrigin -and $origin -cne $deployment.ExpectedOrigin) { throw 'Configured origin mismatch.' }
    # Require explicit pinning for non-network remotes; never invoke external helpers.
    if ($origin -notmatch '^(https://|ssh://|[A-Za-z0-9._-]+@[A-Za-z0-9.-]+:)' -and
        (!$deployment.ExpectedOrigin -or $origin -notmatch '^[A-Za-z]:[/\\]')) {
        throw 'Unsupported remote transport; configure a trusted HTTPS/SSH remote.'
    }
    if ($origin -match '::|[\r\n]|^https://[^/]*@') { throw 'Unsupported remote transport.' }
    $sha=[Security.Cryptography.SHA256]::Create()
    try { $originHash=[BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes([string]$origin))) }
    finally { $sha.Dispose() }
    $pinFile=Join-Path $state 'sync-source.json'
    if(Test-Path -LiteralPath $pinFile){
        $pin=Get-Content -LiteralPath $pinFile -Raw | ConvertFrom-Json
        if($pin.checkout -ne $root -or $pin.remote -cne $deployment.Remote -or
           $pin.branch -cne $deployment.Branch -or $pin.originHash -cne $originHash){
            throw 'Sync source changed; review configuration and use a separate State directory.'
        }
    }
    $env:GIT_TERMINAL_PROMPT = '0'
    $env:GCM_INTERACTIVE = 'Never'
    if ($origin -match '^(ssh://|[A-Za-z0-9._-]+@[A-Za-z0-9.-]+:)') {
        if ($oldSsh) { throw 'Custom SSH command configured; automatic SSH sync requires manual review.' }
        $env:GIT_SSH_COMMAND = 'ssh -o BatchMode=yes -o StrictHostKeyChecking=yes'
    }
    $before = Invoke-GitChecked -GitArgs @('rev-parse','HEAD')
    Invoke-GitChecked -GitArgs @('fetch','--no-tags','--no-recurse-submodules',$deployment.Remote,$deployment.Branch) | Out-Null
    $target = Invoke-GitChecked -GitArgs @('rev-parse','FETCH_HEAD')
    Assert-CleanMain
    $current = Invoke-GitChecked -GitArgs @('rev-parse','HEAD')
    if ($current -ne $before) { throw 'HEAD changed during fetch; refusing to merge.' }
    if ($before -ne $target) {
        $ErrorActionPreference = 'Continue'
        & $GitExe -C $root merge-base --is-ancestor $before $target 2>&1 | Out-Null
        $code = $LASTEXITCODE
        $ErrorActionPreference = 'Stop'
        if ($code -ne 0) { throw 'Local branch is ahead of or diverged from the configured remote branch; refusing to merge.' }
        Invoke-GitChecked -GitArgs @('merge','--ff-only','--no-edit',$target) | Out-Null
        $after = Invoke-GitChecked -GitArgs @('rev-parse','HEAD')
        if ($after -ne $target) { throw 'Unexpected HEAD after merge; inspect repository.' }
    }
    & (Join-Path $PSScriptRoot 'Publish-Skills.ps1') -FromSync -GitExe $GitExe
    if(!(Test-Path -LiteralPath $pinFile)){
        @{checkout=$root;remote=$deployment.Remote;branch=$deployment.Branch;originHash=$originHash} |
            ConvertTo-Json | Set-Content -LiteralPath $pinFile -Encoding UTF8
    }
    if ($before -eq $target) { Write-Status "Already current: $before" }
    else { Write-Status "Updated: $before -> $target" -LogEvent }
} catch {
    if ($lock) { Write-Status "ERROR: $($_.Exception.Message)" }
    throw
} finally {
    $env:GIT_TERMINAL_PROMPT = $oldPrompt
    $env:GCM_INTERACTIVE = $oldInteractive
    $env:GIT_SSH_COMMAND = $oldSsh
    if ($lock) { $lock.Dispose() }
}
