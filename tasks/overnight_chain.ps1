# Overnight chain: N33 QAOA -> N33b RL -> N34 (if built). One process at a time.
# Rerun-safe: every stage resumes from its ledger/checkpoints. Local commits only, never push.
$ErrorActionPreference = 'Continue'
Set-Location 'E:\nt409-task-placement'
$py = 'C:/Users/dotha/anaconda3/envs/quantumlab/python.exe'
$env:PYTHONIOENCODING = 'utf-8'
$logDir = 'tasks\overnight_logs'
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir 'chain.log'

function Write-Step($msg) { "$(Get-Date -Format s) $msg" | Out-File -Append -Encoding utf8 $log }
function Invoke-Stage($name, [string[]]$cmdArgs) {
    Write-Step "START $name : $($cmdArgs -join ' ')"
    & $py @cmdArgs *>> (Join-Path $logDir "$name.log")
    Write-Step "END $name exit=$LASTEXITCODE"
}
function Save-Progress($msg, [string[]]$paths) {
    git add -- @paths 2>> $log
    git commit -q -m "$msg`n`nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" 2>> $log
    Write-Step "COMMIT $msg -> $(git rev-parse --short HEAD)"
}

Write-Step 'CHAIN START'

# N33 QAOA: tiers 1..5 in priority order, cap 300 minutes, then summarize
Invoke-Stage 'n33_run' @('-m', 'experiments.hard.qaoa_campaign', 'run', '--max-minutes', '300', '--tier', '5')
Invoke-Stage 'n33_status' @('-m', 'experiments.hard.qaoa_campaign', 'status')
Invoke-Stage 'n33_summarize' @('-m', 'experiments.hard.qaoa_campaign', 'summarize')
Save-Progress 'data: N33 QAOA campaign results (overnight)' @('data/reference_results/phase7_hard/n33_qaoa', 'tasks/overnight_logs')

# N33b RL: freeze (refuses overwrite if already frozen), train 9 runs, cap 240 minutes, evaluate
if (-not (Test-Path 'data/reference_results/phase7_hard/n33b_rl/protocol.json')) {
    Invoke-Stage 'n33b_freeze' @('-m', 'experiments.rl_hard.official', 'freeze')
}
Invoke-Stage 'n33b_run' @('-m', 'experiments.rl_hard.official', 'run', '--max-minutes', '240')
Invoke-Stage 'n33b_status' @('-m', 'experiments.rl_hard.official', 'status')
Invoke-Stage 'n33b_evaluate' @('-m', 'experiments.rl_hard.official', 'evaluate')
Save-Progress 'data: N33b RL training and evaluation (overnight)' @('data/reference_results/phase7_hard/n33b_rl', 'tasks/overnight_logs')

# N34 tractability, only if its module was built and committed before this point
if (Test-Path 'experiments/hard/tractability.py') {
    Invoke-Stage 'n34_run' @('-m', 'experiments.hard.tractability', 'run')
    Save-Progress 'data: N34 tractability sweep (overnight)' @('data/reference_results/phase7_hard/n34_tractability', 'figures/n34', 'tasks/overnight_logs')
}

Write-Step 'CHAIN END'
