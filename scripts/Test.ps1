param([string[]]$Targets)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'DeploymentConfig.ps1')
$source=Join-Path (Split-Path $PSScriptRoot -Parent) 'skills'
if(!$Targets){$Targets=@('Unreal')+@($skillDestinations.Keys | Sort-Object)}
foreach($t in $Targets){if($t -notin @('Unreal','Hermes') -and !$skillDestinations.ContainsKey($t)){throw "Unknown destination: $t"}}
$skills=@(Get-ChildItem $source -Directory)
if($skills.Count -lt 10){throw 'Missing canonical skills'}
foreach($t in $Targets){
 if ($t -eq 'Unreal') { & (Join-Path $PSScriptRoot 'Publish-Skills.ps1') -CheckOnly; continue }
 if ($t -eq 'Hermes') {
   & (Join-Path $PSScriptRoot 'Publish-Skills.ps1') -CheckOnly
   $raw=(& hermes config get skills.external_dirs | Out-String).Trim()
   if($LASTEXITCODE -ne 0 -or !$raw.StartsWith('[')){throw 'Cannot read Hermes external_dirs'}
   $target=($deployment.Unreal).Replace('\','/')
   $dirs=@(ConvertFrom-Json -InputObject $raw | Where-Object {$_ -ne $null})
   if(@($dirs | Where-Object {$_.Replace('\','/').TrimEnd('/') -eq $target.TrimEnd('/')}).Count -eq 0){throw 'Missing Hermes external skill directory'}
   $listing=(& hermes skills list | Out-String)
   if($LASTEXITCODE -ne 0){throw 'Hermes skill listing failed'}
   foreach($s in $skills){if($listing -notmatch [regex]::Escape($s.Name)){throw "Hermes skill not listed: $($s.Name)"}}
   Write-Host "OK Hermes : $($skills.Count) skills listed; verify enabled status and runtime reads separately"
   continue
 }
 $p=Resolve-ClientSkillPath $skillDestinations[$t].Path $source
 $link=Get-Item -LiteralPath $p -Force
 $librarySkills=$deployment.Unreal
 if($link.LinkType -ne 'Junction' -or (@($link.Target) -notcontains $source -and @($link.Target) -notcontains $librarySkills)){throw "Wrong junction: $p"}
 $target=@($link.Target)[0]
 if((Get-TreeFingerprint $source) -ne (Get-TreeFingerprint $target)){throw "Skill tree mismatch: $p"}
 Write-Host "OK $t : $($skills.Count) skills"
}
