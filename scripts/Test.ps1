param([ValidateSet('Unreal','OpenCode','Pi','Hermes')][string[]]$Targets=@('Unreal','OpenCode','Pi'))
$ErrorActionPreference='Stop'
$source=Join-Path (Split-Path $PSScriptRoot -Parent) 'skills'
$paths=@{Unreal="$env:LOCALAPPDATA\UnrealAssetLibrary\skills";OpenCode="$env:USERPROFILE\.config\opencode\skills\unreal";Pi="$env:USERPROFILE\.pi\agent\skills\unreal"}
$skills=@(Get-ChildItem $source -Directory)
if($skills.Count -lt 10){throw 'Missing canonical skills'}
foreach($t in $Targets){
 if ($t -eq 'Unreal') { & (Join-Path $PSScriptRoot 'Publish-Skills.ps1') -CheckOnly; continue }
 if ($t -eq 'Hermes') {
   & (Join-Path $PSScriptRoot 'Publish-Skills.ps1') -CheckOnly
   $raw=(& hermes config get skills.external_dirs | Out-String).Trim()
   if($LASTEXITCODE -ne 0 -or !$raw.StartsWith('[')){throw 'Cannot read Hermes external_dirs'}
   $target=(Join-Path $env:LOCALAPPDATA 'UnrealAssetLibrary\skills').Replace('\','/')
   $dirs=@(ConvertFrom-Json -InputObject $raw | Where-Object {$_ -ne $null})
   if(@($dirs | Where-Object {$_.Replace('\','/').TrimEnd('/') -eq $target.TrimEnd('/')}).Count -eq 0){throw 'Missing Hermes external skill directory'}
   $listing=(& hermes skills list | Out-String)
   if($LASTEXITCODE -ne 0){throw 'Hermes skill listing failed'}
   foreach($s in $skills){if($listing -notmatch [regex]::Escape($s.Name)){throw "Hermes skill not listed: $($s.Name)"}}
   Write-Host "OK Hermes : $($skills.Count) skills listed; verify enabled status and runtime reads separately"
   continue
 }
 # Preserve a direct OpenCode skills-root junction; never create a nested link inside it.
 if ($t -eq 'OpenCode') {
   $direct=Get-Item -LiteralPath (Split-Path $paths[$t] -Parent) -Force -ErrorAction SilentlyContinue
   if ($direct -and ($direct.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
     $physical=Join-Path $env:LOCALAPPDATA 'UnrealAssetLibrary\skills'
     if ($direct.LinkType -ne 'Junction' -or @($direct.Target) -notcontains $physical) {throw "Unexpected OpenCode skills root link: $($direct.FullName)"}
     & (Join-Path $PSScriptRoot 'Publish-Skills.ps1') -CheckOnly
     Write-Host "OK OpenCode: direct skills root junction"
     continue
   }
 }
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
