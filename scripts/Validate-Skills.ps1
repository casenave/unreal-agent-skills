$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    $skills = @(Get-ChildItem skills -Directory)
    if ($skills.Count -lt 10) { throw 'Missing skills' }
    foreach ($s in $skills) {
      $body = Get-Content (Join-Path $s.FullName SKILL.md) -Raw
      if ($body -notmatch ('(?m)^name: '+[regex]::Escape($s.Name)+'\s*$') -or $body -notmatch '(?m)^description: ') { throw "Invalid skill $s" }
      $portableBody = $body -replace 'references/[A-Za-z0-9._/-]+\.md', 'references/file.md'
      if ($portableBody -match '(?i)\b(functions\.exec|ChatGPT|OpenCode|ImageGen)\b') { throw "Harness-dependent instruction in $s" }
      foreach ($m in [regex]::Matches($body, '\]\((references/[^)]+)\)')) {
        if (!(Test-Path (Join-Path $s.FullName $m.Groups[1].Value))) { throw "Missing reference in $s" }
      }
    }
    Get-ChildItem -Path scripts,integrations -Filter *.ps1 -Recurse | ForEach-Object {
      $tokens=$null; $errors=$null
      [System.Management.Automation.Language.Parser]::ParseFile($_.FullName,[ref]$tokens,[ref]$errors) | Out-Null
      if ($errors) { throw ($errors | Out-String) }
    }
    Write-Host "OK: $($skills.Count) skills and PowerShell syntax"
} finally {
    Pop-Location
}
