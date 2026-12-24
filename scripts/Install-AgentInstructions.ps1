# Compatibility entry point; client-specific instruction adapters are optional.
[CmdletBinding()]
param([string[]]$Targets,[switch]$Apply)
$adapter=Join-Path (Split-Path $PSScriptRoot -Parent) 'integrations/windows/Install-LegacyAgentInstructions.ps1'
& $adapter @PSBoundParameters
