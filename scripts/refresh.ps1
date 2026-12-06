# Weekly refresh: re-run the pipeline for the last 12 months and commit site/data if it changed. Never pushes.
# Cached pages are reused, except the trailing 60 days (results arrive weeks after inclusion).
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$since = (Get-Date).AddDays(-365).ToString('yyyy-MM-dd')
$env:PYTHONIOENCODING = 'utf-8'
uv run python -m pncp_price.pipeline --since $since --out site/data --refresh-days 60
if ($LASTEXITCODE -ne 0) { throw "pipeline failed ($LASTEXITCODE)" }
git add site/data
if ($LASTEXITCODE -ne 0) { throw "git add failed ($LASTEXITCODE)" }
# meta.json changes on every run (generated_at), so ignore it when deciding whether data changed
git diff --cached --quiet -- site/data ':!site/data/meta.json'
if ($LASTEXITCODE -ne 0) {
    git commit -m "data: weekly refresh $(Get-Date -Format 'yyyy-MM-dd')" -- site/data
    if ($LASTEXITCODE -ne 0) { throw "git commit failed ($LASTEXITCODE)" }
    Write-Host "Committed. Review, then push yourself: git push"
} else {
    git reset -q -- site/data
    Write-Host "nothing to commit (only meta.json changed or no changes)."
}
