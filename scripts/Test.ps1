param([ValidateSet('Unreal','OpenCode','Pi','Hermes')][string[]]$Targets=@('Unreal','OpenCode','Pi'))
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'DeploymentConfig.ps1')
$source=Join-Path (Split-Path $PSScriptRoot -Parent) 'skills'
$paths=@{Unreal=$deployment.Unreal;OpenCode=$deployment.OpenCode;Pi=$deployment.Pi}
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
 $p=$paths[$t]
 if ($t -eq 'OpenCode') {
   $parent=Get-Item -LiteralPath (Split-Path $p -Parent) -Force -ErrorAction SilentlyContinue
   if ($parent -and ($parent.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
     if (@($parent.Target) -notcontains $deployment.Unreal -and @($parent.Target) -notcontains $source) {throw 'Unexpected skills root link; configure OpenCode explicitly.'}
     $p=$parent.FullName
   }
 }
 $link=Get-Item -LiteralPath $p -Force
 $librarySkills=$deployment.Unreal
 if($link.LinkType -ne 'Junction' -or (@($link.Target) -notcontains $source -and @($link.Target) -notcontains $librarySkills)){throw "Wrong junction: $p"}
 foreach($s in $skills){
 $a=Join-Path $s.FullName 'SKILL.md'
 $b=Join-Path (Join-Path $p $s.Name) 'SKILL.md'
 if((Get-FileHash $a).Hash -ne (Get-FileHash $b).Hash){throw "Mismatch: $b"}
 }
 Write-Host "OK $t : $($skills.Count) skills"
}
