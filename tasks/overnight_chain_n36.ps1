# Overnight chain N36/N37 (2026-12-08). One process at a time, resumable, local commits only, never push.
$ErrorActionPreference = 'Continue'
Set-Location 'E:\nt409-task-placement'
$py = 'C:/Users/dotha/anaconda3/envs/quantumlab/python.exe'
$wrap = 'tasks/scripts/noerrbox.py'
$env:PYTHONIOENCODING = 'utf-8'
$logDir = 'tasks\overnight_logs_n36'
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir 'chain.log'
$deadline = Get-Date '2026-12-09T07:40:00'

function Write-Step($msg) { "$(Get-Date -Format s) $msg" | Out-File -Append -Encoding utf8 $log }
function Invoke-Stage($name, [string[]]$cmdArgs) {
    Write-Step "START $name : $($cmdArgs -join ' ')"
    & $py $wrap @cmdArgs 2>&1 | Out-File -Append -Encoding utf8 (Join-Path $logDir "$name.log")
    Write-Step "END $name exit=$LASTEXITCODE"
}
function Save-Progress($msg, [string[]]$paths) {
    git add -- @paths 2>&1 | Out-File -Append -Encoding utf8 $log
    git commit -q -m "$msg`n`nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" 2>&1 | Out-File -Append -Encoding utf8 $log
    Write-Step "COMMIT $msg -> $(git rev-parse --short HEAD)"
}
$qaoa = 'data/reference_results/phase7_hard/n36_qaoa'

Write-Step 'CHAIN START'
Invoke-Stage 'v1_sampler' @('-m', 'experiments.hard2.baselines', '--v1-sampler')
Save-Progress 'data: N36 exact p=0 sampler for v1 L3/L4 (overnight)' @('data/reference_results/phase7_hard', $logDir)

foreach ($tier in 1..8) {
    $left = [int](($deadline - (Get-Date)).TotalMinutes)
    if ($left -le 2) { Write-Step "DEADLINE reached before tier $tier"; break }
    Invoke-Stage "tier$tier" @('-m', 'experiments.hard2.campaign', 'run', '--tier', "$tier", '--max-minutes', "$left")
    Save-Progress "data: N36 QAOA tier $tier (overnight)" @($qaoa, $logDir)
}
Invoke-Stage 'status' @('-m', 'experiments.hard2.campaign', 'status')
Invoke-Stage 'summarize' @('-m', 'experiments.hard2.campaign', 'summarize')
Save-Progress 'data: N36 QAOA summary (overnight)' @($qaoa, $logDir)
Write-Step 'CHAIN END'
