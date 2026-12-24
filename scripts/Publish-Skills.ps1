[CmdletBinding()]
param([switch]$Install,[switch]$Apply,[switch]$FromSync,[switch]$CheckOnly,[string]$GitExe='git')
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'DeploymentConfig.ps1')
$root=Split-Path $PSScriptRoot -Parent
$source=Join-Path $root 'skills'
$dest=$deployment.Unreal
$library=Split-Path $dest -Parent
$state=$deployment.State
$manifest=Join-Path $state 'deployed-skills.json'
$lock=$null
function Get-TreeFingerprint([string]$Path) {
    $dir=Get-Item -LiteralPath $Path -Force
    if (!$dir.PSIsContainer -or ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Expected real directory, not link: $Path"
    }
    $pending=New-Object 'System.Collections.Generic.Queue[string]'
    $pending.Enqueue($dir.FullName)
    $entries=New-Object 'System.Collections.Generic.List[string]'
    while ($pending.Count -gt 0) {
        foreach ($child in Get-ChildItem -LiteralPath ($pending.Dequeue()) -Force) {
            if ($child.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected reparse point: $($child.FullName)" }
            if ($child.PSIsContainer) { $pending.Enqueue($child.FullName) }
            else {
                $rel=$child.FullName.Substring($dir.FullName.Length+1).Replace('\','/')
                $entries.Add("$rel|$((Get-FileHash -LiteralPath $child.FullName -Algorithm SHA256).Hash)")
            }
        }
    }
    if ($entries.Count -eq 0) { throw "Empty skill tree: $Path" }
    $sha=[Security.Cryptography.SHA256]::Create()
    try {
        $bytes=[Text.Encoding]::UTF8.GetBytes((($entries | Sort-Object) -join [Environment]::NewLine))
        return [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','')
    } finally { $sha.Dispose() }
}
if (!$Install -and !$CheckOnly -and !(Test-Path -LiteralPath $manifest)) { return }
if (!$FromSync -and ($Apply -or $CheckOnly)) {
    New-Item -ItemType Directory -Force -Path $state | Out-Null
    try { $lock=[IO.File]::Open((Join-Path $state 'sync.lock'),'OpenOrCreate','ReadWrite','None') }
    catch [IO.IOException] { throw 'Synchronization in progress; retry shortly.' }
}
try {
    $branch=& $GitExe -C $root rev-parse --abbrev-ref HEAD
    if ($LASTEXITCODE -ne 0 -or $branch -ne $deployment.Branch) { throw 'Publish from clean main only.' }
    $dirty=& $GitExe -C $root status --porcelain --untracked-files=normal
    if ($LASTEXITCODE -ne 0 -or $dirty) { throw 'Publish from clean main only.' }
    $revision=& $GitExe -C $root rev-parse HEAD
    if ($LASTEXITCODE -ne 0) { throw 'Cannot identify source revision.' }
    $wanted=Get-TreeFingerprint $source
    $lib=Get-Item -LiteralPath $library -Force -ErrorAction SilentlyContinue
    if ($lib -and (!$lib.PSIsContainer -or ($lib.Attributes -band [IO.FileAttributes]::ReparsePoint))) {
        throw 'UnrealAssetLibrary itself must be a real directory.'
    }
    $old=Get-Item -LiteralPath $dest -Force -ErrorAction SilentlyContinue
    $managed=Test-Path -LiteralPath $manifest
    $record=$null
    if ($managed) {
        $record=Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
        if (!$old) { throw 'Managed skills directory is missing. Inspect before reinstalling.' }
        $actual=Get-TreeFingerprint $dest
        if ($actual -ne $record.fingerprint) { throw 'Deployed skills have local changes. Preserve and reconcile before publishing.' }
        if ($actual -eq $wanted) {
            if ($CheckOnly) { Write-Host "OK: real Unreal skills match $revision"; return }
            if (($Apply -or $FromSync) -and $record.revision -ne $revision) {
                @{fingerprint=$wanted;revision=$revision} | ConvertTo-Json | Set-Content -LiteralPath $manifest -Encoding UTF8
            }
            return
        }
        if ($CheckOnly) { throw 'Deployed skills are stale. Run Sync.ps1.' }
    } elseif ($CheckOnly) {
        throw 'No physical deployment. Run Publish-Skills.ps1 -Install -Apply.'
    } elseif ($old -and ($old.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        if ($old.LinkType -ne 'Junction' -or @($old.Target) -notcontains $source) {
            throw 'Unexpected link at skills; refusing to replace it.'
        }
    }
    if ($Install -and !$Apply) {
        Write-Host "Would publish real files: $source -> $dest"
        if ($old) { Write-Host 'Original skills directory preserved on first migration.' }
        return
    }
    if (!$Apply -and !$FromSync) { throw 'Use -Install -Apply for first deployment.' }
    if (!$managed -and !$Install) { throw 'Explicit first deployment required.' }
    New-Item -ItemType Directory -Force -Path $library,$state | Out-Null
    $id=[Guid]::NewGuid().ToString('N')
    $stage=Join-Path $library "skills.stage-$id"
    $backup=Join-Path $library "skills-backup-$id"
    $newManifest=Join-Path $state "manifest-$id.json"
    New-Item -ItemType Directory -Path $stage | Out-Null
    $moved=$false
    $installed=$false
    try {
        foreach ($entry in Get-ChildItem -LiteralPath $source -Force) {
            Copy-Item -LiteralPath $entry.FullName -Destination $stage -Recurse -Force
        }
        if ((Get-TreeFingerprint $stage) -ne $wanted) { throw 'Staged copy mismatch.' }
        if ((Get-TreeFingerprint $source) -ne $wanted) { throw 'Source changed during staging.' }
        @{fingerprint=$wanted;revision=$revision} | ConvertTo-Json | Set-Content -LiteralPath $newManifest -Encoding UTF8
        if ($old) {
            if ($managed -and (Get-TreeFingerprint $dest) -ne $record.fingerprint) { throw 'Deployed skills changed during staging.' }
            [IO.Directory]::Move($dest,$backup)
            $moved=$true
        }
        [IO.Directory]::Move($stage,$dest)
        $installed=$true
        Move-Item -LiteralPath $newManifest -Destination $manifest -Force
    } catch {
        if ($installed -and (Test-Path -LiteralPath $dest)) { [IO.Directory]::Move($dest,$stage) }
        if ($moved -and !(Test-Path -LiteralPath $dest)) { [IO.Directory]::Move($backup,$dest) }
        throw
    } finally {
        if (Test-Path -LiteralPath $stage) {
            if (@(Get-ChildItem -LiteralPath $stage -Force).Count -gt 0) { Get-TreeFingerprint $stage | Out-Null }
            Remove-Item -LiteralPath $stage -Recurse -Force
        }
        if (Test-Path -LiteralPath $newManifest) { Remove-Item -LiteralPath $newManifest -Force }
    }
    if ($moved -and $managed) {
        if ((Get-TreeFingerprint $backup) -eq $record.fingerprint) { Remove-Item -LiteralPath $backup -Recurse -Force }
    } elseif ($moved) { Write-Host "Preserved original installation: $backup" }
    Write-Host "Published real skill files: $revision"
} finally { if ($lock) { $lock.Dispose() } }
