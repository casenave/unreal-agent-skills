param([ValidateSet('Unreal','OpenCode','Pi')][string[]]$Targets=@('Unreal','OpenCode','Pi'))
$ErrorActionPreference='Stop'
$source=Join-Path (Split-Path $PSScriptRoot -Parent) 'skills'
$paths=@{Unreal="$env:LOCALAPPDATA\UnrealAssetLibrary\skills";OpenCode="$env:USERPROFILE\.config\opencode\skills\unreal";Pi="$env:USERPROFILE\.pi\agent\skills\unreal"}
$skills=@(Get-ChildItem $source -Directory)
if($skills.Count -lt 10){throw 'Missing canonical skills'}
foreach($t in $Targets){
 if ($t -eq 'Unreal') { & (Join-Path $PSScriptRoot 'Publish-Skills.ps1') -CheckOnly; continue }
 $p=$paths[$t]
 $link=Get-Item -LiteralPath $p -Force
 $librarySkills=Join-Path $env:LOCALAPPDATA 'UnrealAssetLibrary\skills'
 if($link.LinkType -ne 'Junction' -or (@($link.Target) -notcontains $source -and @($link.Target) -notcontains $librarySkills)){throw "Wrong junction: $p"}
 foreach($s in $skills){
 $a=Join-Path $s.FullName 'SKILL.md'
 $b=Join-Path (Join-Path $p $s.Name) 'SKILL.md'
 if((Get-FileHash $a).Hash -ne (Get-FileHash $b).Hash){throw "Mismatch: $b"}
 }
 Write-Host "OK $t : $($skills.Count) skills"
}
