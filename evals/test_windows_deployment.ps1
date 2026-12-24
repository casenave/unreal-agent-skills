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
    foreach($name in @('scripts','skills','integrations','instructions','.gitignore')){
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
    # Every mandatory reference must physically exist in both the published catalog and OpenCode's linked library.
    foreach($reference in @(Get-ChildItem (Join-Path $checkout 'skills') -Filter *.md -Recurse |
        Where-Object { $_.FullName -match '[\\/]references[\\/]' })) {
        $relative=$reference.FullName.Substring((Join-Path $checkout 'skills').Length + 1)
        $deployed=Join-Path $dest $relative
        $linked=Join-Path $client $relative
        if(!(Test-Path -LiteralPath $deployed) -or !(Test-Path -LiteralPath $linked)){
            throw "Reference missing from deployed catalog: $relative"
        }
        $wanted=(Get-FileHash -LiteralPath $reference.FullName -Algorithm SHA256).Hash
        if((Get-FileHash -LiteralPath $deployed -Algorithm SHA256).Hash -ne $wanted -or
           (Get-FileHash -LiteralPath $linked -Algorithm SHA256).Hash -ne $wanted){
            throw "Reference content differs from source: $relative"
        }
    }
    if(Test-Path (Join-Path $dest 'unreal')){throw 'Unexpected nested skill directory'}
    # Explicit, arbitrary destination ID uses the generic path without an installed harness.
    $custom=Join-Path $temp 'custom/skills'
    $config.Destinations=@{'custom-agent'=@{Path=$custom;Mode='Junction'}}
    $config | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $configPath -Encoding UTF8
    & "$scripts/Install.ps1" -Targets custom-agent -Apply
    & "$scripts/Test.ps1" -Targets custom-agent
    Expect-Failure { & "$scripts/Test.ps1" -Targets unknown-agent }
    $config.Remove('Destinations')
    $config | ConvertTo-Json | Set-Content -LiteralPath $configPath -Encoding UTF8
    # Exercise non-default branch/remote and a real fast-forward from an isolated Git remote.
    $remote=(Join-Path $temp 'remote.git').Replace('\','/')
    & git clone --quiet --bare $checkout $remote
    if($LASTEXITCODE -ne 0){throw 'Bare remote creation failed'}
    & git -C $checkout remote add fixture-remote $remote
    if($LASTEXITCODE -ne 0){throw 'Adding fixture remote failed'}
    $config.Remote='fixture-remote'
    $config.ExpectedOrigin=$remote
    $config | ConvertTo-Json | Set-Content -LiteralPath $configPath -Encoding UTF8
    & "$scripts/Sync.ps1"
    if(!(Test-Path (Join-Path $config.State 'sync-source.json'))){throw 'Sync source not pinned'}
    $writer=Join-Path $temp 'writer'
    & git clone --quiet $remote $writer
    if($LASTEXITCODE -ne 0){throw 'Writer clone failed'}
    $relative='pcg-validation-optimization/scripts/validation_toolkit.py'
    Add-Content -LiteralPath (Join-Path $writer "skills/$relative") -Value '# fixture update'
    & git -C $writer add .
    & git -C $writer -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm update
    if($LASTEXITCODE -ne 0){throw 'Writer commit failed'}
    & git -C $writer push --quiet origin fixture
    if($LASTEXITCODE -ne 0){throw 'Writer push failed'}
    & "$scripts/Sync.ps1"
    & "$scripts/Test.ps1" -Targets Unreal,OpenCode,Pi
    if(!(Select-String -LiteralPath (Join-Path $dest $relative) -Pattern '# fixture update' -Quiet)){throw 'Sync did not publish update'}
    $config.ExpectedOrigin='https://example.invalid/wrong.git'
    $config | ConvertTo-Json | Set-Content -LiteralPath $configPath -Encoding UTF8
    Expect-Failure { & "$scripts/Sync.ps1" }
    $config.ExpectedOrigin=$remote
    $config | ConvertTo-Json | Set-Content -LiteralPath $configPath -Encoding UTF8
    $file=Join-Path $dest 'pcg-validation-optimization/scripts/validation_toolkit.py'
    Add-Content -LiteralPath $file -Value '# local edit'
    Expect-Failure { & "$scripts/Test.ps1" -Targets OpenCode }
    Expect-Failure { & "$scripts/Publish-Skills.ps1" -Install -Apply }
    if(!(Select-String -LiteralPath $file -Pattern '# local edit' -Quiet)){throw 'Local edits lost'}
    $config.State=$dest
    $config | ConvertTo-Json | Set-Content -LiteralPath $configPath -Encoding UTF8
    Expect-Failure { & "$scripts/Install.ps1" -Targets Unreal }
    Write-Host 'OK: preview, physical publication, direct and nested junctions, resources, local edits, path overlap, custom Git remote/branch, fast-forward and invalid origin'
} finally {
    # Remove fixture junctions without following them (including on Windows PowerShell 5.1).
    foreach($link in @((Join-Path $temp 'profile/.config/opencode/skills'),(Join-Path $temp 'profile/.pi/agent/skills/unreal'),(Join-Path $temp 'custom/skills'))){
        $item=Get-Item -LiteralPath $link -Force -ErrorAction SilentlyContinue
        if($item -and $item.LinkType -eq 'Junction'){[IO.Directory]::Delete($item.FullName)}
    }
    $env:USERPROFILE=$oldHome
    $env:LOCALAPPDATA=$oldLocal
    if(Test-Path $temp){Remove-Item -LiteralPath $temp -Recurse -Force}
}
