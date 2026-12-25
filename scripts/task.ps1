param(
    [Parameter(Mandatory = $true)]
    [string]$Id,

    [ValidateSet("guided", "gated", "auto")]
    [string]$Mode = "gated",

    [switch]$SkipIssueCheck
)

$ErrorActionPreference = "Stop"
$RequestedMode = $Mode.ToLower()
$EffectiveMode = $RequestedMode
$Downgraded = $false
$DowngradeReasons = @()

# 1. Validate & Safety Downgrade Check via GitHub CLI
$IssueTitle = "Task $Id"
$IssueText = ""

if (-not $SkipIssueCheck) {
    $PrevEAP = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $IssueJson = gh issue view $Id --json title,body,labels 2>$null
    $GhExit = $LASTEXITCODE
    $ErrorActionPreference = $PrevEAP

    if ($GhExit -ne 0 -or [string]::IsNullOrWhiteSpace($IssueJson)) {
        Write-Host "[warn] Issue #$Id not found via 'gh issue view'. Proceeding with local dry-run defaults." -ForegroundColor Yellow
    } else {
        $Issue = $IssueJson | ConvertFrom-Json
        $IssueTitle = $Issue.title
        $LabelNames = ($Issue.labels | ForEach-Object { $_.name }) -join " "
        $IssueText = "$($Issue.title) $($Issue.body) $LabelNames"
    }
} 

$SafetyPatterns = @{
    "auth/session/crypto" = '\b(auth|authentication|oauth|jwt|session|crypto|cryptographic)\b'
    "secrets/credentials" = '\b(secret|secrets|api[_\s-]?key|token|credential|password|\.env)\b'
    "data deletion/db"    = '\b(delete|deletion|drop\s+table|migration|truncate)\b'
    "dependencies"        = '\b(dep|deps|dependency|dependencies|lockfile|pyproject\.toml|package\.json)\b'
    "CI/workflows"        = '\b(ci|cd|workflow|github\s+actions|ruleset)\b'
}

if ($RequestedMode -eq "auto" -and $IssueText) {
    foreach ($Category in $SafetyPatterns.Keys) {
        if ($IssueText -match $SafetyPatterns[$Category]) {
            $DowngradeReasons += $Category
        }
    }

    if ($DowngradeReasons.Count -gt 0) {
        $EffectiveMode = "gated"
        $Downgraded = $true
        Write-Host "[SAFETY DOWNGRADE] Issue #$Id matched: $($DowngradeReasons -join ', ')" -ForegroundColor Red
        Write-Host "[SAFETY DOWNGRADE] Forcing execution mode from 'auto' to 'gated'." -ForegroundColor Red
    }
}

# 2. Prepare Isolated Git Worktree
$RepoRoot = (git rev-parse --show-toplevel).Trim()
$RepoName = Split-Path -Leaf $RepoRoot
$ParentDir = Split-Path -Parent $RepoRoot
$BranchName = "task/$Id"
$WorktreePath = Join-Path $ParentDir "$RepoName-task-$Id"

if (-not (Test-Path $WorktreePath)) {
    git worktree add $WorktreePath -b $BranchName
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create git worktree at $WorktreePath"
    }
} else {
    Write-Host "[info] Worktree already exists at $WorktreePath; reusing it." -ForegroundColor Cyan
}

# 3. Copy HANDOFF.example.md -> HANDOFF.md (gitignored files don't carry over)
$HandoffExample = Join-Path $RepoRoot "HANDOFF.example.md"
$HandoffTarget = Join-Path $WorktreePath "HANDOFF.md"
if ((Test-Path $HandoffExample) -and -not (Test-Path $HandoffTarget)) {
    Copy-Item -Path $HandoffExample -Destination $HandoffTarget
}

# 4. Allocate Collision-Free Ports & Write .env
$NumericId = 0
[void][int]::TryParse($Id, [ref]$NumericId)
$Offset = $NumericId % 1000
$AppPort = 8000 + $Offset
$ApiPort = 9000 + $Offset

$EnvFile = Join-Path $WorktreePath ".env"
if (-not (Test-Path $EnvFile)) {
    @"
TASK_ID=$Id
TASK_MODE=$EffectiveMode
APP_PORT=$AppPort
API_PORT=$ApiPort
"@ | Set-Content -Path $EnvFile -Encoding UTF8
}

# 5. Create Isolated Python Virtualenv via uv
$VenvDir = Join-Path $WorktreePath ".venv"
if (-not (Test-Path $VenvDir)) {
    Push-Location $WorktreePath
    try {
        uv venv
    } finally {
        Pop-Location
    }
}

# 6. Record Stage & Metadata in .task-state.json
$StateFile = Join-Path $WorktreePath ".task-state.json"
$State = [ordered]@{
    issue_id          = $Id
    title             = $IssueTitle
    requested_mode    = $RequestedMode
    effective_mode    = $EffectiveMode
    downgraded        = $Downgraded
    downgrade_reasons = $DowngradeReasons
    stage             = "orchestrated"
    branch            = $BranchName
    worktree_path     = $WorktreePath
    app_port          = $AppPort
    api_port          = $ApiPort
    retry_count       = 0
    created_at        = (Get-Date).ToUniversalTime().ToString("o")
}
$State | ConvertTo-Json -Depth 4 | Set-Content -Path $StateFile -Encoding UTF8

# 7. Output Summary
Write-Host ""
Write-Host "=== Task #$Id Ready ===" -ForegroundColor Green
Write-Host "Worktree : $WorktreePath"
Write-Host "Branch   : $BranchName"
Write-Host "Mode     : $EffectiveMode (requested: $RequestedMode)"
Write-Host "Ports    : APP_PORT=$AppPort, API_PORT=$ApiPort"
Write-Host "Venv     : $VenvDir"
Write-Host "State    : $StateFile"
Write-Host ""

if ($EffectiveMode -eq "auto") {
    Write-Host "[next] Auto mode requires a sandbox. Launch Antigravity CLI inside its native Windows sandbox." -ForegroundColor Yellow
} else {
    Write-Host "[next] Open '$WorktreePath' inside herdr and start your driver agent in '$EffectiveMode' mode." -ForegroundColor Cyan
}