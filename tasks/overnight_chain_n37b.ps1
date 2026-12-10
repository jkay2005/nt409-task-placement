# Overnight chain N37 L4 completion + N37b seeds (2026-12-09 -> 2026-12-10).
# Rescheduled to 2026-12-10 night after the Windows Update reboot: N36 tier 8 remainder, then N37b tiers 1..3.
# One QAOA process at a time, resumable, local commits only (push is done by Claude in the morning).
$ErrorActionPreference = 'Continue'
Set-Location 'E:\nt409-task-placement'
$py = 'C:/Users/dotha/anaconda3/envs/quantumlab/python.exe'
$wrap = 'tasks/scripts/noerrbox.py'
$env:PYTHONIOENCODING = 'utf-8'
$logDir = 'tasks\overnight_logs_n37b'
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir 'chain.log'
$deadline = Get-Date '2026-12-11T07:40:00'
$reserve = 25   # one L4 COBYLA run can take up to ~25 min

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
function Minutes-Left { [int](($deadline - (Get-Date)).TotalMinutes) - $reserve }

$n36 = 'data/reference_results/phase7_hard/n36_qaoa'
$n37b = 'data/reference_results/phase7_hard/n37b_seeds'

Write-Step 'CHAIN START'
# N36 tier 8: finish the remaining L4 COBYLA p1 runs (skips finished runs).
$left = Minutes-Left
if ($left -gt 5) { Invoke-Stage 'n36_tier8_resume' @('-m', 'experiments.hard2.campaign', 'run', '--tier', '8', '--max-minutes', "$left") }
Invoke-Stage 'n36_status' @('-m', 'experiments.hard2.campaign', 'status')
Invoke-Stage 'n36_summarize' @('-m', 'experiments.hard2.campaign', 'summarize')
Save-Progress 'data: N37 L4 COBYLA p1 completion (overnight)' @($n36, $logDir)

foreach ($tier in 1..3) {
    $left = Minutes-Left
    if ($left -le 5) { Write-Step "DEADLINE reached before N37b tier $tier"; break }
    Invoke-Stage "n37b_tier$tier" @('-m', 'experiments.n37b_extend', 'run', '--tier', "$tier", '--max-minutes', "$left")
    Save-Progress "data: N37b seeds tier $tier (overnight)" @($n37b, $logDir)
}
Invoke-Stage 'n37b_status' @('-m', 'experiments.n37b_extend', 'status')
Invoke-Stage 'n37b_summarize' @('-m', 'experiments.n37b_extend', 'summarize')
Save-Progress 'data: N37b seeds summary (overnight)' @($n37b, $logDir)
Invoke-Stage 'report' @('-m', 'experiments.hard2_report')
Invoke-Stage 'diagnose' @('-m', 'experiments.hard2_diagnose', '--runs', "$n37b/runs")
Save-Progress 'data: N36/N37 final report and 4-host diagnosis (overnight)' @('data/reference_results/phase7_hard/n36_report', 'figures/n37', 'figures/n36/diagnose_4host.png', 'figures/n36/diagnose_4host.svg', $logDir)
Write-Step 'CHAIN END'
