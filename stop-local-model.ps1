$ErrorActionPreference='Stop'
$recordPath=Join-Path $PSScriptRoot '.local-server\process.json'
if (-not (Test-Path -LiteralPath $recordPath)) { throw 'No local server launch record exists.' }
$record=Get-Content -LiteralPath $recordPath -Raw | ConvertFrom-Json
$process=Get-Process -Id $record.pid -ErrorAction SilentlyContinue
if (-not $process) { Write-Host 'The recorded server is already stopped.'; exit 0 }
if ($process.Path -ne $record.server -or $process.StartTime.ToUniversalTime().Ticks -ne $record.started_utc_ticks) {
    throw 'PID ownership check failed; refusing to stop an unrelated process.'
}
Stop-Process -Id $process.Id
Write-Host 'Stopped the local model server.'
