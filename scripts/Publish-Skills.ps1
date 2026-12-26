[CmdletBinding()]
param([switch]$Install,[switch]$Apply,[switch]$FromSync,[switch]$CheckOnly,[string]$GitExe='git')
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'DeploymentConfig.ps1')
$root=Split-Path $PSScriptRoot -Parent
$source=Join-Path $root 'skills'
$dest=$physicalSkillsPath
$library=Split-Path $dest -Parent
$state=$deployment.State
$manifest=Join-Path $state 'deployed-skills.json'
$lock=$null
if (!$Install -and !$CheckOnly -and !(Test-Path -LiteralPath $manifest)) { return }
if (!$FromSync -and ($Apply -or $CheckOnly)) {
    New-Item -ItemType Directory -Force -Path $state | Out-Null
    try { $lock=[IO.File]::Open((Join-Path $state 'sync.lock'),'OpenOrCreate','ReadWrite','None') }
    catch [IO.IOException] { throw 'Synchronization in progress; retry shortly.' }
}
try {
    $branch=& $GitExe -C $root rev-parse --abbrev-ref HEAD
    if ($LASTEXITCODE -ne 0 -or $branch -ne $deployment.Branch) { throw 'Publish from the configured clean deployment branch only.' }
    $dirty=& $GitExe -C $root status --porcelain --untracked-files=normal
    if ($LASTEXITCODE -ne 0 -or $dirty) { throw 'Publish from the configured clean deployment branch only.' }
    $revision=& $GitExe -C $root rev-parse HEAD
    if ($LASTEXITCODE -ne 0) { throw 'Cannot identify source revision.' }
    $wanted=Get-TreeFingerprint $source
    $lib=Get-Item -LiteralPath $library -Force -ErrorAction SilentlyContinue
    if ($lib -and (!$lib.PSIsContainer -or ($lib.Attributes -band [IO.FileAttributes]::ReparsePoint))) {
        throw 'Deployment parent must be a real directory.'
    }
    $old=Get-Item -LiteralPath $dest -Force -ErrorAction SilentlyContinue
    $managed=Test-Path -LiteralPath $manifest
    $record=$null
    if ($managed) {
        $record=Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
        if (($record.source -and $record.source -ne $source) -or ($record.destination -and $record.destination -ne $dest)) {
            throw 'Manifest belongs to another deployment. Use a separate State directory.'
        }
        if (!$old) { throw 'Managed skills directory is missing. Inspect before reinstalling.' }
        $actual=Get-TreeFingerprint $dest
        $legacy = !$record.PSObject.Properties['fingerprintVersion']
        if (!$legacy -and $record.fingerprintVersion -ne 2) { throw 'Unknown deployment fingerprint version.' }
        $matches = $actual -eq $record.fingerprint
        if ($legacy -and !$matches) {
            # Legacy manifests included volatile Python bytecode. Accept only if the
            # old full hash still matches OR the useful tree equals the clean source.
            # If both differ, preserve the deployment and require reconciliation.
            $matches = ($actual -eq $wanted) -or ((Get-TreeFingerprint $dest -IncludePythonCache) -eq $record.fingerprint)
        }
        if (!$matches) { throw 'Deployed skills have local changes. Preserve and reconcile before publishing.' }
        if ($actual -eq $wanted) {
            if ($CheckOnly) { Write-Host "OK: real Unreal skills match $revision"; return }
            if (($Apply -or $FromSync) -and ($legacy -or $record.revision -ne $revision -or !$record.source -or !$record.destination)) {
                if ((Get-TreeFingerprint $dest) -ne $wanted -or (Get-TreeFingerprint $source) -ne $wanted) {
                    throw 'Skill tree changed during manifest reconciliation.'
                }
                $migration = Join-Path $state ("manifest-" + [Guid]::NewGuid().ToString('N') + ".json")
                try {
                    @{fingerprintVersion=2;fingerprint=$wanted;revision=$revision;source=$source;destination=$dest} | ConvertTo-Json | Set-Content -LiteralPath $migration -Encoding UTF8
                    $previousManifest="$migration.previous"
                    [IO.File]::Replace($migration,$manifest,$previousManifest)
                    if (!$legacy) { Remove-Item -LiteralPath $previousManifest -Force }
                    else { Write-Host "Preserved legacy deployment manifest: $previousManifest" }
                } finally {
                    if (Test-Path -LiteralPath $migration) { Remove-Item -LiteralPath $migration -Force }
                }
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
        foreach ($entry in @(Get-SkillTreeFiles $source)) {
            $relative=$entry.FullName.Substring($source.Length+1)
            $target=Join-Path $stage $relative
            New-Item -ItemType Directory -Force -Path (Split-Path $target -Parent) | Out-Null
            Copy-Item -LiteralPath $entry.FullName -Destination $target -Force
        }
        if ((Get-TreeFingerprint $stage) -ne $wanted) { throw 'Staged copy mismatch.' }
        if ((Get-TreeFingerprint $source) -ne $wanted) { throw 'Source changed during staging.' }
        @{fingerprintVersion=2;fingerprint=$wanted;revision=$revision;source=$source;destination=$dest} | ConvertTo-Json | Set-Content -LiteralPath $newManifest -Encoding UTF8
        if ($old) {
            if ($managed -and (Get-TreeFingerprint $dest) -ne $actual) { throw 'Deployed skills changed during staging.' }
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
        if ((Get-TreeFingerprint $backup) -eq $actual) { Remove-Item -LiteralPath $backup -Recurse -Force }
    } elseif ($moved) { Write-Host "Preserved original installation: $backup" }
    Write-Host "Published real skill files: $revision"
} finally { if ($lock) { $lock.Dispose() } }
