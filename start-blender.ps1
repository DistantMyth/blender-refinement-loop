param([Parameter(Mandatory=$true)][string]$BlenderExe, [int]$Port = 9877)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path -LiteralPath $BlenderExe)) { throw 'Blender executable not found.' }
$pythonPath = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$addonPath = & $pythonPath -c "from pathlib import Path; import blender_mcp; print(Path(blender_mcp.__file__).parent/'bundled'/'addon.py')"
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $addonPath)) { throw 'Run setup.ps1 first.' }
$env:CHAIR_ADDON_PATH = $addonPath
$env:CHAIR_MCP_PORT = "$Port"
# A separate disposable Blender instance. Factory startup does not save over user preferences.
Start-Process -FilePath $BlenderExe -ArgumentList @('--factory-startup','--python',('"' + (Join-Path $PSScriptRoot 'start_blender.py') + '"')) -WindowStyle Hidden
Write-Host "Started a disposable Blender instance on MCP port $Port. Do not run another server on that port."
