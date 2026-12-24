param([ValidateSet('Unreal','OpenCode','Pi','Hermes')][string[]]$Targets=@('Unreal','OpenCode','Pi'),[switch]$Apply)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'DeploymentConfig.ps1')
$root=Split-Path $PSScriptRoot -Parent
$source=Join-Path $root 'skills'
if (!(Test-Path (Join-Path $source 'visual-review\SKILL.md'))) { throw 'Missing canonical skills' }
$paths=@{Unreal=$deployment.Unreal;OpenCode=$deployment.OpenCode;Pi=$deployment.Pi}
foreach($t in $Targets){
 if ($t -eq 'Unreal') { & (Join-Path $PSScriptRoot 'Publish-Skills.ps1') -Install -Apply:$Apply; continue }
 if ($t -eq 'Hermes') {
   $librarySkills=$deployment.Unreal
   if (!(Test-Path (Join-Path $librarySkills 'skill-maintenance\SKILL.md'))) {throw 'Publish physical Unreal skills first'}
   if (!(Get-Command hermes -ErrorAction SilentlyContinue)) {throw 'Hermes CLI not found'}
   $raw=(& hermes config get skills.external_dirs | Out-String).Trim()
   if($LASTEXITCODE -ne 0 -or !$raw.StartsWith('[')){throw 'Cannot read Hermes external_dirs; review manually'}
   $dirs=@(ConvertFrom-Json -InputObject $raw | Where-Object {$_ -ne $null})
   $target=$librarySkills.Replace('\','/')
   if(@($dirs | Where-Object { $_.Replace('\','/').TrimEnd('/') -eq $target.TrimEnd('/') }).Count -gt 0){Write-Host 'Hermes already configured';continue}
   $json=ConvertTo-Json -InputObject @($dirs + $target) -Compress
   Write-Host "Hermes external_dirs: $json"
   if($Apply){ & hermes config set skills.external_dirs $json; if($LASTEXITCODE -ne 0){throw 'Hermes configuration failed'} }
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
 $old=Get-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue
 if($old -and ($old.Attributes -band [IO.FileAttributes]::ReparsePoint)){
   if($old.LinkType -eq 'Junction' -and (@($old.Target) -contains $source -or @($old.Target) -contains $deployment.Unreal)){Write-Host "Already linked: $p";continue}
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
