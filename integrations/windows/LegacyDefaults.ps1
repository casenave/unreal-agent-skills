# Compatibility profile for existing Windows installations.
# Generic deployment code consumes only the keys and registry provided here.
$legacyDefaults=@{
 Unreal=(Join-Path $env:LOCALAPPDATA 'UnrealAssetLibrary/skills')
 OpenCode=(Join-Path $env:USERPROFILE '.config/opencode/skills/unreal')
 Pi=(Join-Path $env:USERPROFILE '.pi/agent/skills/unreal')
 OpenCodeInstructions=(Join-Path $env:USERPROFILE '.config/opencode/AGENTS.md')
 PiInstructions=(Join-Path $env:USERPROFILE '.pi/agent/AGENTS.md')
}
$legacyLinkIds=@('OpenCode','Pi')
$legacyInstructionKeys=@('OpenCodeInstructions','PiInstructions')
$physicalPathKey='Unreal'
$defaultAdapterIds=@('Unreal')
$adapterIds=@('Unreal','Hermes')
