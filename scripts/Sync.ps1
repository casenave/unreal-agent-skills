$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$status=git -C $root status --porcelain
if($LASTEXITCODE -ne 0){throw 'git status failed'}
if($status){throw 'Working tree is dirty; review and commit changes first'}
git -C $root pull --ff-only
if($LASTEXITCODE -ne 0){throw 'git pull failed'}
