param([string[]]$Targets,[switch]$Apply)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'DeploymentConfig.ps1')
$root=Split-Path $PSScriptRoot -Parent
$source=Join-Path $root 'skills'
if (!(Test-Path (Join-Path $source 'visual-review\SKILL.md'))) { throw 'Missing canonical skills' }
if(!$Targets){$Targets=$defaultAdapterIds+@($skillDestinations.Keys | Where-Object { $_ -ne "Pi" } | Sort-Object)}
foreach($t in $Targets){if(!$deploymentAdapters.ContainsKey($t) -and !$skillDestinations.ContainsKey($t)){throw "Unknown destination: $t"}}
foreach($t in $Targets){
 if ($deploymentAdapters.ContainsKey($t)) { & ($deploymentAdapters[$t].Install) $PSScriptRoot $deployment ([bool]$Apply) $null; continue }
 $p=Resolve-ClientSkillPath $skillDestinations[$t].Path $source
 $old=Get-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue
 if($old -and ($old.Attributes -band [IO.FileAttributes]::ReparsePoint)){
   if($old.LinkType -eq 'Junction' -and (@($old.Target) -contains $source -or @($old.Target) -contains $physicalSkillsPath)){Write-Host "Already linked: $p";continue}
   throw "Existing link requires manual review: $p"
 }
 $backup="$p.backup-$(Get-Date -Format yyyyMMdd-HHmmssfff)"
 Write-Host "$t : $p -> $source"
 if($old){Write-Host "Backup: $backup"}
 if(!$Apply){continue}
 New-Item -ItemType Directory -Force -Path (Split-Path $p -Parent) | Out-Null
 if($old){Move-Item -LiteralPath $p -Destination $backup}
 try {New-Item -ItemType Junction -Path $p -Target $source | Out-Null}
 catch {if($old -and !(Test-Path $p)){Move-Item -LiteralPath $backup -Destination $p};throw}
}
