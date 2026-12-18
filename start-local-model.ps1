param(
    [Parameter(Mandatory=$true)][string]$ServerExe,
    [Parameter(Mandatory=$true)][string]$ModelPath,
    [Parameter(Mandatory=$true)][string]$ProjectorPath,
    [Parameter(Mandatory=$true)][string]$Device,
    [int]$Port=8080,
    [int]$ContextSize=4096,
    [string]$ModelAlias='qwen3-vl-4b-local'
)
$ErrorActionPreference='Stop'
$server=(Resolve-Path -LiteralPath $ServerExe).Path
$weights=(Resolve-Path -LiteralPath $ModelPath).Path
$projector=(Resolve-Path -LiteralPath $ProjectorPath).Path
$logDir=Join-Path $PSScriptRoot '.local-server'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$serverArgs=@('-m',('"'+$weights+'"'),'--mmproj',('"'+$projector+'"'),
    '--device',$Device,'--mmproj-device',$Device,'--gpu-layers','99',
    '--ctx-size',"$ContextSize",'--parallel','1','--image-max-tokens','512',
    '--host','127.0.0.1','--port',"$Port",'--alias',$ModelAlias,'--no-webui')
$process=Start-Process -FilePath $server -ArgumentList $serverArgs -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $logDir 'stdout.log') -RedirectStandardError (Join-Path $logDir 'stderr.log')
@{pid=$process.Id;server=$server;port=$Port;started_utc_ticks=$process.StartTime.ToUniversalTime().Ticks} | ConvertTo-Json | Set-Content (Join-Path $logDir 'process.json')
Write-Host "Started local model server PID $($process.Id). Readiness: http://127.0.0.1:$Port/health"
Write-Host "Logs: $logDir"
