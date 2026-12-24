# Optional compatibility adapters. Only explicitly selected adapters execute external commands.
$deploymentAdapters=@{}

$deploymentAdapters['Unreal']=@{}
$deploymentAdapters['Hermes']=@{}
$deploymentAdapters.Unreal.Install={
 param($Scripts,$deployment,[bool]$Apply,$skills)
 & (Join-Path $Scripts 'Publish-Skills.ps1') -Install -Apply:$Apply
}
$deploymentAdapters.Hermes.Install={
 param($Scripts,$deployment,[bool]$Apply,$skills)
   $librarySkills=$deployment.Unreal
   if (!(Test-Path (Join-Path $librarySkills 'skill-maintenance\SKILL.md'))) {throw 'Publish physical Unreal skills first'}
   if (!(Get-Command hermes -ErrorAction SilentlyContinue)) {throw 'Hermes CLI not found'}
   $raw=(& hermes config get skills.external_dirs | Out-String).Trim()
   if($LASTEXITCODE -ne 0 -or !$raw.StartsWith('[')){throw 'Cannot read Hermes external_dirs; review manually'}
   $dirs=@(ConvertFrom-Json -InputObject $raw | Where-Object {$_ -ne $null})
   $target=$librarySkills.Replace('\','/')
   if(@($dirs | Where-Object { $_.Replace('\','/').TrimEnd('/') -eq $target.TrimEnd('/') }).Count -gt 0){Write-Host 'Hermes already configured';return}
   $json=ConvertTo-Json -InputObject @($dirs + $target) -Compress
   Write-Host "Hermes external_dirs: $json"
   if($Apply){ & hermes config set skills.external_dirs $json; if($LASTEXITCODE -ne 0){throw 'Hermes configuration failed'} }
   return
}

$deploymentAdapters.Unreal.Test={
 param($Scripts,$deployment,[bool]$Apply,$skills)
 & (Join-Path $Scripts 'Publish-Skills.ps1') -CheckOnly
}
$deploymentAdapters.Hermes.Test={
 param($Scripts,$deployment,[bool]$Apply,$skills)
   & (Join-Path $Scripts 'Publish-Skills.ps1') -CheckOnly
   $raw=(& hermes config get skills.external_dirs | Out-String).Trim()
   if($LASTEXITCODE -ne 0 -or !$raw.StartsWith('[')){throw 'Cannot read Hermes external_dirs'}
   $target=($deployment.Unreal).Replace('\','/')
   $dirs=@(ConvertFrom-Json -InputObject $raw | Where-Object {$_ -ne $null})
   if(@($dirs | Where-Object {$_.Replace('\','/').TrimEnd('/') -eq $target.TrimEnd('/')}).Count -eq 0){throw 'Missing Hermes external skill directory'}
   $listing=(& hermes skills list | Out-String)
   if($LASTEXITCODE -ne 0){throw 'Hermes skill listing failed'}
   foreach($s in $skills){if($listing -notmatch [regex]::Escape($s.Name)){throw "Hermes skill not listed: $($s.Name)"}}
   Write-Host "OK Hermes : $($skills.Count) skills listed; verify enabled status and runtime reads separately"
   return
}
