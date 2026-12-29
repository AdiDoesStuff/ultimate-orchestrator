param(
    [Parameter(Mandatory = $true)]
    [string]$Id,

    [ValidateSet("guided", "gated", "auto")]
    [string]$Mode = "gated",

    [switch]$SkipIssueCheck,

    [switch]$ResetHerdr
)

$ErrorActionPreference = "Stop"

# 0. Always stop the Herdr server first (-ResetHerdr is now redundant)
if ($env:HERDR_ENV -eq "1") {
    # Stopping the server from inside a Herdr pane would kill this script too
    Write-Host "[error] Run this from a normal terminal, not from inside Herdr." -ForegroundColor Red
    exit 1
}
Write-Host "[info] Stopping Herdr server..." -ForegroundColor Yellow
$ErrorActionPreference = "Continue"   # "no server running" is fine, not fatal
herdr server stop *> $null
$ErrorActionPreference = "Stop"
Start-Sleep -Seconds 2

$RequestedMode = $Mode.ToLower()
$EffectiveMode = $RequestedMode
$Downgraded = $false
$DowngradeReasons = @()

# 1. Validate & Safety Downgrade Check via GitHub CLI + src/safety.py
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$IssueTitle = "Task $Id"
$IssueBody = ""
$LabelNames = @()
$IssueCheckSucceeded = $false

if ($SkipIssueCheck) {
    Write-Host "[warn] -SkipIssueCheck specified. Skipping GitHub issue lookup." -ForegroundColor Yellow
    if ($RequestedMode -eq "auto") {
        $DowngradeReasons += "issue check skipped (fail-closed)"
        $EffectiveMode = "gated"
        $Downgraded = $true
        Write-Host "[SAFETY DOWNGRADE] -SkipIssueCheck used with 'auto' mode; failing closed to 'gated'." -ForegroundColor Red
    }
} else {
    $PrevEAP = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $IssueJson = gh issue view $Id --json title,body,labels 2>$null
    $GhExit = $LASTEXITCODE
    $ErrorActionPreference = $PrevEAP

    if ($GhExit -ne 0 -or [string]::IsNullOrWhiteSpace($IssueJson)) {
        Write-Host "[warn] Issue #$Id not found via 'gh issue view'. Proceeding with local dry-run defaults." -ForegroundColor Yellow
        if ($RequestedMode -eq "auto") {
            $DowngradeReasons += "gh issue check failed (fail-closed)"
            $EffectiveMode = "gated"
            $Downgraded = $true
            Write-Host "[SAFETY DOWNGRADE] 'gh issue view' failed for #$Id in 'auto' mode; failing closed to 'gated'." -ForegroundColor Red
        }
    } else {
        $Issue = $IssueJson | ConvertFrom-Json
        $IssueTitle = [string]$Issue.title
        $IssueBody = [string]$Issue.body
        $LabelNames = @($Issue.labels | ForEach-Object { [string]$_.name })
        $IssueCheckSucceeded = $true
    }
}

if ($RequestedMode -eq "auto" -and $IssueCheckSucceeded) {
    $SafetyPayload = @{
        title  = $IssueTitle
        body   = $IssueBody
        labels = $LabelNames
    } | ConvertTo-Json -Depth 4 -Compress

    $PrevEAP = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $SafetyOutput = $SafetyPayload | uv run --project $ProjectRoot python -m src.safety 2>$null
    $SafetyExit = $LASTEXITCODE
    $ErrorActionPreference = $PrevEAP

    if ($SafetyExit -ne 0 -or [string]::IsNullOrWhiteSpace($SafetyOutput)) {
        $DowngradeReasons += "safety check error (fail-closed)"
        $EffectiveMode = "gated"
        $Downgraded = $true
        Write-Host "[SAFETY DOWNGRADE] Safety check failed for #$Id; failing closed to 'gated'." -ForegroundColor Red
    } else {
        try {
            $RawReasons = $SafetyOutput | ConvertFrom-Json
            $ParsedReasons = @()
            foreach ($Reason in $RawReasons) {
                if (-not [string]::IsNullOrWhiteSpace([string]$Reason)) {
                    $ParsedReasons += [string]$Reason
                }
            }
            if ($ParsedReasons.Count -gt 0) {
                $DowngradeReasons = $ParsedReasons
                $EffectiveMode = "gated"
                $Downgraded = $true
                Write-Host "[SAFETY DOWNGRADE] Issue #$Id matched: $($DowngradeReasons -join ', ')" -ForegroundColor Red
                Write-Host "[SAFETY DOWNGRADE] Forcing execution mode from 'auto' to 'gated'." -ForegroundColor Red
            }
        } catch {
            $DowngradeReasons += "safety check parse error (fail-closed)"
            $EffectiveMode = "gated"
            $Downgraded = $true
            Write-Host "[SAFETY DOWNGRADE] Could not parse safety check output for #$Id; failing closed to 'gated'." -ForegroundColor Red
        }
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

# 5b. Pre-trust this worktree for agy
$AgySettings = Join-Path $HOME ".gemini\antigravity-cli\settings.json"
if (Test-Path $AgySettings) {
    $Cfg = Get-Content $AgySettings -Raw -Encoding UTF8 | ConvertFrom-Json
    $Trusted = @($Cfg.trustedWorkspaces | Where-Object { $_ })
    if ($Trusted -notcontains $WorktreePath) {
        $Cfg | Add-Member -NotePropertyName trustedWorkspaces -NotePropertyValue @($Trusted + $WorktreePath) -Force
        # WriteAllText avoids the BOM that PowerShell 5.1 adds
        [IO.File]::WriteAllText($AgySettings, ($Cfg | ConvertTo-Json -Depth 20))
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

# 8. Open Worktree in Herdr, Split Panes, & Launch Agents

$ErrorActionPreference = "Continue"   # handle herdr failures by exit code

function Start-HerdrIfNeeded {
    herdr workspace list *> $null
    if ($LASTEXITCODE -eq 0) { return }
    Start-Process herdr -ArgumentList "server" -WindowStyle Hidden
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 500
        herdr workspace list *> $null
        if ($LASTEXITCODE -eq 0) { return }
    }
    Write-Host "[warn] herdr server did not start within 10s." -ForegroundColor Yellow
}

# Runs a herdr command and returns the .result object, or $null on failure.
# stderr is kept out of the JSON so a warning line can't break parsing.
function Invoke-HerdrJson {
    param([string[]]$Arguments)

    $All = & herdr @Arguments 2>&1
    $Code = $LASTEXITCODE
    if ($Code -ne 0) {
        Write-Host "[warn] 'herdr $($Arguments -join ' ')' failed (exit $Code): $($All | Out-String)" -ForegroundColor Red
        return $null
    }
    $StdOut = $All | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] } | Out-String
    try {
        return ($StdOut | ConvertFrom-Json).result
    } catch {
        Write-Host "[warn] Could not parse output of 'herdr $($Arguments -join ' ')': $StdOut" -ForegroundColor Red
        return $null
    }
}

function Start-AgentInPane {
    param($Pane, [string]$Command)

    # Never type into a pane that already has an agent running
    if ($Pane.agent) {
        Write-Host "[info] $($Pane.pane_id) already runs '$($Pane.agent)'; leaving it alone." -ForegroundColor Cyan
        return
    }

    # Wait (up to 15s) for a shell prompt ending in '>'; try anyway on timeout
    herdr pane wait-output $Pane.pane_id --regex '>\s*$' --timeout 15000 *> $null

    herdr pane run $Pane.pane_id $Command | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[warn] Failed to launch '$Command' in $($Pane.pane_id)" -ForegroundColor Yellow
    } else {
        Write-Host "[info] Sent '$Command' to $($Pane.pane_id)" -ForegroundColor Cyan
    }
}

Start-HerdrIfNeeded

$Open = Invoke-HerdrJson @("worktree", "open", "--cwd", $RepoRoot, "--branch", $BranchName, "--label", "task-$Id", "--focus")

if ($Open) {
    $WorkspaceId = $Open.workspace.workspace_id
    $List = Invoke-HerdrJson @("pane", "list", "--workspace", $WorkspaceId)
    $Panes = @($List.panes | Where-Object { $_ })

    # Pane 1 = the root pane (fall back to the first pane listed)
    $First = $Panes | Where-Object { $_.pane_id -eq $Open.root_pane.pane_id } | Select-Object -First 1
    if (-not $First) { $First = $Panes | Select-Object -First 1 }

    if (-not $First) {
        Write-Host "[warn] No panes found in workspace $WorkspaceId." -ForegroundColor Red
    } else {
        # Pane 2 = an existing neighbour in the same tab, otherwise split one
        $Second = $Panes |
            Where-Object { $_.tab_id -eq $First.tab_id -and $_.pane_id -ne $First.pane_id } |
            Select-Object -First 1

        if (-not $Second) {
            $Split = Invoke-HerdrJson @("pane", "split", $First.pane_id, "--direction", "right", "--cwd", $WorktreePath, "--no-focus")
            $Second = $Split.pane
        }

        # On Windows, npm installs opencode as a shim; call the .cmd one explicitly
        $OpenCodeCmd = if (Get-Command "opencode.cmd" -ErrorAction SilentlyContinue) { "opencode.cmd" } else { "opencode" }

        Start-AgentInPane -Pane $First -Command "agy"

        if ($Second) {
            Start-AgentInPane -Pane $Second -Command $OpenCodeCmd
        }
    }
}

if ($env:HERDR_ENV -ne "1") { Start-Process herdr }   # opens in its own window

# 9. Dispatch the gated prompt once both agents are ready
function Wait-AgentReady {
    param([string]$PaneId, [int]$TimeoutSec = 180)
    $Deadline = (Get-Date).AddSeconds($TimeoutSec)
    $Warned = $false
    while ((Get-Date) -lt $Deadline) {
        $Status = $null
        $Raw = herdr agent get $PaneId 2>$null
        if ($LASTEXITCODE -eq 0) { $Status = ($Raw | Out-String | ConvertFrom-Json).result.agent.agent_status }
        $Asking = (herdr pane read $PaneId --source visible 2>$null | Out-String) -match "Do you trust"

        if ($Status -in "idle", "done" -and -not $Asking) { return $true }
        if (($Status -eq "blocked" -or $Asking) -and -not $Warned) {
            Write-Host "[action] $PaneId is asking something. Answer it in the Herdr window." -ForegroundColor Yellow
            $Warned = $true
        }
        Start-Sleep -Seconds 2
    }
    return $false
}

$PromptPath = Join-Path $WorktreePath "prompts\gated-run.md"
if ($EffectiveMode -eq "gated") {
    if (-not $IssueCheckSucceeded) {
        Write-Host "[warn] Issue not verified; prompt not sent." -ForegroundColor Yellow
    } elseif (-not (Test-Path $PromptPath)) {
        Write-Host "[warn] $PromptPath missing; prompt not sent." -ForegroundColor Yellow
    } elseif (-not $First -or -not $Second) {
        Write-Host "[warn] Panes not set up; prompt not sent." -ForegroundColor Yellow
    } elseif (-not (Wait-AgentReady $First.pane_id) -or -not (Wait-AgentReady $Second.pane_id)) {
        Write-Host "[warn] Agents not ready after waiting; prompt not sent." -ForegroundColor Yellow
    } else {
        herdr agent prompt $First.pane_id "/plan issue #$Id. Follow prompts/gated-run.md with ISSUE=$Id and PANE2_ID=$($Second.pane_id)."
        if ($LASTEXITCODE -ne 0) {
            Write-Host "[warn] Failed to send the prompt." -ForegroundColor Red
        }
    }
}

$CodeCmd = if (Get-Command "code.cmd" -ErrorAction SilentlyContinue) { "code.cmd" }
           elseif (Get-Command "code" -ErrorAction SilentlyContinue) { "code" }
           else { $null }
if ($CodeCmd) {
    Start-Process -FilePath $CodeCmd -ArgumentList "`"$WorktreePath`""
} else {
    Write-Host "[warn] 'code' CLI not found on PATH; skipping editor launch." -ForegroundColor Yellow
}
