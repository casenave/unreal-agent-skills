# Optional Windows integration configuration; core skills need no deployment.
$deployment=@{
 State=(Join-Path $env:LOCALAPPDATA 'UnrealAgentSkills')
 Unreal=(Join-Path $env:LOCALAPPDATA 'UnrealAssetLibrary/skills')
 OpenCode=(Join-Path $env:USERPROFILE '.config/opencode/skills/unreal')
 Pi=(Join-Path $env:USERPROFILE '.pi/agent/skills/unreal')
 OpenCodeInstructions=(Join-Path $env:USERPROFILE '.config/opencode/AGENTS.md')
 PiInstructions=(Join-Path $env:USERPROFILE '.pi/agent/AGENTS.md')
 Remote='origin'; Branch='main'; ExpectedOrigin=''; TaskName='UnrealAgentSkills-Sync'
}
$config=Join-Path (Split-Path $PSScriptRoot -Parent) 'deployment.local.json'
if(Test-Path -LiteralPath $config){
 $overrides=Get-Content -LiteralPath $config -Raw | ConvertFrom-Json
 foreach($property in $overrides.PSObject.Properties){
  if(!$deployment.ContainsKey($property.Name) -or $property.Value -isnot [string] -or !$property.Value.Trim()){throw "Invalid deployment setting: $($property.Name)"}
  $deployment[$property.Name]=$property.Value
 }
}
foreach($key in @('State','Unreal','OpenCode','Pi','OpenCodeInstructions','PiInstructions')){
 if(![IO.Path]::IsPathRooted($deployment[$key])){throw "Absolute path required: $key"}
 $deployment[$key]=[IO.Path]::GetFullPath($deployment[$key])
}
