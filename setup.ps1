$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path .venv\Scripts\python.exe)) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.11+ is required.' }
}
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
$cli = Get-Command agy -ErrorAction SilentlyContinue
$cliPath = if ($cli) { $cli.Source } else { Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe' }
if (-not (Test-Path -LiteralPath $cliPath) -and (Test-Path config.json)) {
    $existing = Get-Content config.json -Raw | ConvertFrom-Json
    if (Test-Path -LiteralPath $existing.cli_exe) { $cliPath = $existing.cli_exe }
}
if (-not (Test-Path -LiteralPath $cliPath)) {
    Write-Host 'Install Antigravity CLI from https://antigravity.google/docs/getting-started/ and run setup again.'
    exit 1
}
if (-not (Test-Path config.json)) {
    $config = Get-Content config.example.json -Raw | ConvertFrom-Json
    $config.cli_exe = $cliPath
    $config.mcp_command = @((Join-Path $PSScriptRoot '.venv\Scripts\mcp-for-blender.exe'))
    $config | ConvertTo-Json -Depth 8 | Set-Content -Encoding utf8 config.json
}
Write-Host 'Ready. Run the CLI login, vision probe, and Blender setup in README.md.'
