[CmdletBinding()]
param([ValidateSet('OpenCode','Pi')][string[]]$Targets=@('OpenCode','Pi'),[switch]$Apply)
$ErrorActionPreference='Stop'
$root=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
. (Join-Path $root 'scripts/DeploymentConfig.ps1')
$common=Get-Content -LiteralPath (Join-Path $root 'instructions/common.md') -Raw
$begin='<!-- unreal-agent-skills:begin -->'
$end='<!-- unreal-agent-skills:end -->'
$paths=@{OpenCode=$deployment.OpenCodeInstructions;Pi=$deployment.PiInstructions}
foreach($t in $Targets){
    $p=$paths[$t]
    Assert-RealAncestors (Split-Path $p -Parent)
    $adapter=Get-Content -LiteralPath (Join-Path $root ('instructions/'+$t.ToLowerInvariant()+'.md')) -Raw
    $block="$begin`r`n$($common.Trim())`r`n`r`n$($adapter.Trim())`r`n$end"
    $old=''
    if(Test-Path -LiteralPath $p){
        $item=Get-Item -LiteralPath $p -Force
        if($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw "Unexpected file type: $p"}
        $old=[IO.File]::ReadAllText($p)
    }
    $pattern='(?s)'+[regex]::Escape($begin)+'.*?'+[regex]::Escape($end)
    $n1=[regex]::Matches($old,[regex]::Escape($begin)).Count
    $n2=[regex]::Matches($old,[regex]::Escape($end)).Count
    if($n1 -ne $n2 -or $n1 -gt 1 -or ($n1 -eq 1 -and ![regex]::IsMatch($old,$pattern))){throw "Malformed managed block: $p"}
    if($n1 -eq 1){$new=[regex]::Replace($old,$pattern,[System.Text.RegularExpressions.MatchEvaluator]{param($m) $block})}
    else{$new=$old+ "`r`n`r`n"+$block+"`r`n"}
    if($new -eq $old){Write-Host "Already current: $p";continue}
    Write-Host "Would update managed block: $p"
    if(!$Apply){continue}
    New-Item -ItemType Directory -Force -Path (Split-Path $p -Parent) | Out-Null
    if(Test-Path -LiteralPath $p){
        if([IO.File]::ReadAllText($p) -cne $old){throw "File changed during preparation: $p"}
        Copy-Item -LiteralPath $p -Destination "$p.backup-$([Guid]::NewGuid().ToString('N'))"
    }
    [IO.File]::WriteAllText($p,$new,(New-Object System.Text.UTF8Encoding($false)))
    Write-Host "Updated: $p"
}

