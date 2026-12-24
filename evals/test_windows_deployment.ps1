# Isolated Windows fixture; no installed Unreal, agent, or scheduled task required.
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$temp=Join-Path ([IO.Path]::GetTempPath()) ('skill-deploy-'+[Guid]::NewGuid().ToString('N'))
$checkout=Join-Path $temp 'checkout'
$oldHome=$env:USERPROFILE
$oldLocal=$env:LOCALAPPDATA
function Expect-Failure([scriptblock]$Action) {
    $failed=$false
    try { & $Action } catch { $failed=$true }
    if(!$failed){throw 'Expected command to refuse unsafe deployment'}
}
try {
    New-Item -ItemType Directory -Path $checkout -Force | Out-Null
    foreach($name in @('scripts','skills','.gitignore')){
        Copy-Item -LiteralPath (Join-Path $root $name) -Destination $checkout -Recurse
    }
    & git -C $checkout init -q -b fixture
    & git -C $checkout add .
    & git -C $checkout -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm fixture
    if($LASTEXITCODE -ne 0){throw 'Fixture Git commit failed'}
    $env:USERPROFILE=Join-Path $temp 'profile'
    $env:LOCALAPPDATA=Join-Path $temp 'local'
    New-Item -ItemType Directory -Path $env:USERPROFILE,$env:LOCALAPPDATA -Force | Out-Null
    $dest=Join-Path $temp 'published/skills'
    $config=@{Unreal=$dest;State=(Join-Path $temp 'state');Branch='fixture'}
    $configPath=Join-Path $checkout 'deployment.local.json'
    $config | ConvertTo-Json | Set-Content -LiteralPath $configPath -Encoding UTF8
    $scripts=Join-Path $checkout 'scripts'
    & "$scripts/Install.ps1" -Targets Unreal
    if(Test-Path $dest){throw 'Preview modified deployment'}
    & "$scripts/Install.ps1" -Targets Unreal -Apply
    & "$scripts/Test.ps1" -Targets Unreal
    $client=Join-Path $env:USERPROFILE '.config/opencode/skills'
    New-Item -ItemType Directory -Path (Split-Path $client -Parent) -Force | Out-Null
    New-Item -ItemType Junction -Path $client -Target $dest | Out-Null
    & "$scripts/Install.ps1" -Targets OpenCode,Pi -Apply
    & "$scripts/Test.ps1" -Targets Unreal,OpenCode,Pi
    if(Test-Path (Join-Path $dest 'unreal')){throw 'Unexpected nested skill directory'}
    $file=Join-Path $dest 'pcg-validation-optimization/scripts/validation_toolkit.py'
    Add-Content -LiteralPath $file -Value '# local edit'
    Expect-Failure { & "$scripts/Test.ps1" -Targets OpenCode }
    Expect-Failure { & "$scripts/Publish-Skills.ps1" -Install -Apply }
    if(!(Select-String -LiteralPath $file -Pattern '# local edit' -Quiet)){throw 'Local edits lost'}
    $config.State=$dest
    $config | ConvertTo-Json | Set-Content -LiteralPath $configPath -Encoding UTF8
    Expect-Failure { & "$scripts/Install.ps1" -Targets Unreal }
    Write-Host 'OK: preview, physical publication, direct and nested junctions, resources, local edits, path overlap'
} finally {
    # Remove fixture junctions without following them (including on Windows PowerShell 5.1).
    foreach($link in @((Join-Path $temp 'profile/.config/opencode/skills'),(Join-Path $temp 'profile/.pi/agent/skills/unreal'))){
        $item=Get-Item -LiteralPath $link -Force -ErrorAction SilentlyContinue
        if($item -and $item.LinkType -eq 'Junction'){[IO.Directory]::Delete($item.FullName)}
    }
    $env:USERPROFILE=$oldHome
    $env:LOCALAPPDATA=$oldLocal
    if(Test-Path $temp){Remove-Item -LiteralPath $temp -Recurse -Force}
}
