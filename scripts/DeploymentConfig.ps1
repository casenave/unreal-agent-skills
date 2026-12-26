# Optional Windows integration configuration; core skills need no deployment.
$deployment=@{
 State=(Join-Path $env:LOCALAPPDATA 'UnrealAgentSkills')
 Remote='origin'; Branch='main'; ExpectedOrigin=''; TaskName='UnrealAgentSkills-Sync'
}
$repoRoot=Split-Path $PSScriptRoot -Parent
$integrationRoot=Join-Path $repoRoot 'integrations/windows'
. (Join-Path $integrationRoot 'LegacyDefaults.ps1')
foreach($key in $legacyDefaults.Keys){$deployment[$key]=$legacyDefaults[$key]}
$pathKeys=@('State',$physicalPathKey)+$legacyLinkIds+$legacyInstructionKeys
$config=Join-Path $repoRoot 'deployment.local.json'
$overrides=$null
if(Test-Path -LiteralPath $config){
 $overrides=Get-Content -LiteralPath $config -Raw | ConvertFrom-Json
 foreach($property in $overrides.PSObject.Properties){
  if($property.Name -eq 'Destinations'){continue}
  if(!$deployment.ContainsKey($property.Name) -or $property.Value -isnot [string] -or !$property.Value.Trim()){throw "Invalid deployment setting: $($property.Name)"}
  $deployment[$property.Name]=$property.Value
 }
}
foreach($key in $pathKeys){
 if($deployment[$key] -notmatch '^(?:[A-Za-z]:[\\/]|\\\\[^\\]+\\[^\\]+\\)'){throw "Absolute path required: $key"}
 $deployment[$key]=[IO.Path]::GetFullPath($deployment[$key]).TrimEnd('\','/')
}

# Reject nested/overlapping writable trees and inherited junctions.
function Test-Within([string]$Path,[string]$Parent) {
    return ($Path -eq $Parent -or $Path.StartsWith($Parent + '\',[StringComparison]::OrdinalIgnoreCase))
}
function Assert-RealAncestors([string]$Path) {
    $cursor=$Path
    while($cursor) {
        $item=Get-Item -LiteralPath $cursor -Force -ErrorAction SilentlyContinue
        if($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)){
            throw "Unexpected ancestor link: $cursor"
        }
        $cursor=Split-Path $cursor -Parent
    }
}
foreach($key in $pathKeys){
    $path=$deployment[$key]
    if(!$path -or $path -match '^[A-Za-z]:$|^\\\\[^\\]+\\[^\\]+$' -or
       (Test-Within $path $repoRoot) -or (Test-Within $repoRoot $path)){
        throw "Unsafe deployment path: $key"
    }
}
$keys=$pathKeys
for($i=0;$i -lt $keys.Count;$i++){
    for($j=$i+1;$j -lt $keys.Count;$j++){
        $a=$deployment[$keys[$i]]; $b=$deployment[$keys[$j]]
        if((Test-Within $a $b) -or (Test-Within $b $a)){throw 'Deployment paths must not overlap.'}
    }
}
Assert-RealAncestors $deployment.State
Assert-RealAncestors (Split-Path $deployment[$physicalPathKey] -Parent)
if($deployment.Remote -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$' -or
   $deployment.Branch -notmatch '^[A-Za-z0-9][A-Za-z0-9._/-]*$' -or
   $deployment.Branch -match '\.\.|//|/$|\.lock$' -or
   $deployment.TaskName -match '[\\/*?]'){throw 'Invalid remote, branch or task name.'}

function Resolve-ClientSkillPath([string]$Path,[string]$Source) {
    $parent=Get-Item -LiteralPath (Split-Path $Path -Parent) -Force -ErrorAction SilentlyContinue
    if($parent -and ($parent.Attributes -band [IO.FileAttributes]::ReparsePoint)){
        if($parent.LinkType -ne 'Junction' -or
           (@($parent.Target) -notcontains $deployment[$physicalPathKey] -and @($parent.Target) -notcontains $Source)){
            throw "Unexpected skills root link: $($parent.FullName)"
        }
        $Path=$parent.FullName
    }
    Assert-RealAncestors (Split-Path $Path -Parent)
    return $Path
}
# Enumerate all entries, including cache directories, to reject links before filtering.
function Get-SkillTreeFiles([string]$Path,[switch]$IncludePythonCache) {
    $dir=Get-Item -LiteralPath $Path -Force
    if (!$dir.PSIsContainer -or ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Expected real directory, not link: $Path"
    }
    $pending=New-Object 'System.Collections.Generic.Queue[string]'
    $pending.Enqueue($dir.FullName)
    while ($pending.Count -gt 0) {
        foreach ($child in Get-ChildItem -LiteralPath ($pending.Dequeue()) -Force) {
            if ($child.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected reparse point: $($child.FullName)" }
            if ($child.PSIsContainer) { $pending.Enqueue($child.FullName) }
            elseif ($IncludePythonCache -or $child.Extension -notin @('.pyc','.pyo')) {
                $child
            }
        }
    }
}
function Get-TreeFingerprint([string]$Path,[switch]$IncludePythonCache) {
    $dir=Get-Item -LiteralPath $Path -Force
    $entries=New-Object 'System.Collections.Generic.List[string]'
    foreach ($child in @(Get-SkillTreeFiles $Path -IncludePythonCache:$IncludePythonCache)) {
        $rel=$child.FullName.Substring($dir.FullName.Length+1).Replace('\','/')
        $entries.Add("$rel|$((Get-FileHash -LiteralPath $child.FullName -Algorithm SHA256).Hash)")
    }
    if ($entries.Count -eq 0) { throw "Empty skill tree: $Path" }
    $sha=[Security.Cryptography.SHA256]::Create()
    try {
        $bytes=[Text.Encoding]::UTF8.GetBytes((($entries | Sort-Object) -join [Environment]::NewLine))
        return [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','')
    } finally { $sha.Dispose() }
}

# Generic destination registry. Legacy names are compatibility aliases only.
$skillDestinations=@{}
foreach($key in $legacyLinkIds){
    $skillDestinations[$key]=@{Path=$deployment[$key];Mode='Junction'}
}

# Explicit destinations replace the legacy registry when supplied.
if($overrides -and $overrides.PSObject.Properties['Destinations']){
    if($overrides.Destinations -isnot [pscustomobject]){throw 'Destinations must be a JSON object.'}
    $skillDestinations=@{}
    foreach($entry in $overrides.Destinations.PSObject.Properties){
        $id=$entry.Name
        $value=$entry.Value
        if($id -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$' -or $id -in $adapterIds -or $skillDestinations.ContainsKey($id)){throw "Invalid destination ID: $id"}
        if($value -isnot [pscustomobject] -or $value.Mode -ne 'Junction' -or $value.Path -isnot [string] -or $value.Path -notmatch '^[A-Za-z]:[\\/]'){throw "Invalid destination: $id"}
        $path=[IO.Path]::GetFullPath($value.Path).TrimEnd('\','/')
        if($path -match '^[A-Za-z]:$' -or (Test-Within $path $repoRoot) -or (Test-Within $repoRoot $path)){throw "Unsafe destination: $id"}
        $protected=@($deployment.State,$deployment[$physicalPathKey])
        $protected+=@($legacyInstructionKeys | ForEach-Object {$deployment[$_]})
        $protected+=@($skillDestinations.Values | ForEach-Object {$_.Path})
        foreach($other in $protected){
            if((Test-Within $path $other) -or (Test-Within $other $path)){throw "Overlapping destination: $id"}
        }
        $skillDestinations[$id]=@{Path=$path;Mode='Junction'}
    }
}

$physicalSkillsPath=$deployment[$physicalPathKey]
. (Join-Path $integrationRoot 'LegacyAdapters.ps1')
