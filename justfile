set windows-shell := ["powershell.exe", "-NoLogo", "-Command"]

default:
    @just --list

# Verification gate
verify:
    uv run python scripts/verify.py

verify-all:
    uv run python scripts/verify.py all

task id mode="gated":
    powershell -ExecutionPolicy Bypass -File scripts/task.ps1 -Id "{{id}}" -Mode "{{mode}}"

# Copy local handoff template if missing
init-handoff:
    @if (-not (Test-Path HANDOFF.md)) { Copy-Item HANDOFF.example.md HANDOFF.md; Write-Host 'Created HANDOFF.md' } else { Write-Host 'HANDOFF.md already exists' }