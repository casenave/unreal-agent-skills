param([ValidateSet('Unreal','OpenCode','Pi')][string[]]$Targets=@('Unreal','OpenCode','Pi'),[switch]$Apply)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$source=Join-Path $root 'skills'
if (!(Test-Path (Join-Path $source 'visual-review\SKILL.md'))) { throw 'Missing canonical skills' }
$paths=@{Unreal="$env:LOCALAPPDATA\UnrealAssetLibrary\skills";OpenCode="$env:USERPROFILE\.config\opencode\skills\unreal";Pi="$env:USERPROFILE\.pi\agent\skills\unreal"}
foreach($t in $Targets){
 if ($t -eq 'Unreal') { & (Join-Path $PSScriptRoot 'Publish-Skills.ps1') -Install -Apply:$Apply; continue }
 $p=$paths[$t]
 $old=Get-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue
 if($old -and ($old.Attributes -band [IO.FileAttributes]::ReparsePoint)){
   if($old.LinkType -eq 'Junction' -and @($old.Target) -contains $source){Write-Host "Already linked: $p";continue}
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
