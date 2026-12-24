param([string[]]$Targets)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'DeploymentConfig.ps1')
$source=Join-Path (Split-Path $PSScriptRoot -Parent) 'skills'
if(!$Targets){$Targets=$defaultAdapterIds+@($skillDestinations.Keys | Where-Object { $_ -ne "Pi" } | Sort-Object)}
foreach($t in $Targets){if(!$deploymentAdapters.ContainsKey($t) -and !$skillDestinations.ContainsKey($t)){throw "Unknown destination: $t"}}
$skills=@(Get-ChildItem $source -Directory)
if($skills.Count -lt 10){throw 'Missing canonical skills'}
foreach($t in $Targets){
 if ($deploymentAdapters.ContainsKey($t)) { & ($deploymentAdapters[$t].Test) $PSScriptRoot $deployment $false $skills; continue }
 $p=Resolve-ClientSkillPath $skillDestinations[$t].Path $source
 $link=Get-Item -LiteralPath $p -Force
 $librarySkills=$physicalSkillsPath
 if($link.LinkType -ne 'Junction' -or (@($link.Target) -notcontains $source -and @($link.Target) -notcontains $librarySkills)){throw "Wrong junction: $p"}
 $target=@($link.Target)[0]
 if((Get-TreeFingerprint $source) -ne (Get-TreeFingerprint $target)){throw "Skill tree mismatch: $p"}
 Write-Host "OK $t : $($skills.Count) skills"
}
