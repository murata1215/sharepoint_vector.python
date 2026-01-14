#===============================================================================
# Reset SharePoint Database
# Drop all tables and recreate
#===============================================================================

$ErrorActionPreference = "Stop"

$scriptRoot = $PSScriptRoot
if (-not $scriptRoot) { $scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path }
$projectRoot = Split-Path -Parent $scriptRoot

$configFile = Join-Path $projectRoot "db_config.json"
$psqlPath = Join-Path $projectRoot "lib\pgsql\pgsql\bin\psql.exe"

# Load config
$config = Get-Content $configFile | ConvertFrom-Json
$env:PGPASSWORD = $config.password

Write-Host "Dropping existing tables..." -ForegroundColor Yellow

$dropSql = @"
DROP TABLE IF EXISTS sp_crawl_logs CASCADE;
DROP TABLE IF EXISTS sp_documents CASCADE;
DROP TABLE IF EXISTS sp_libraries CASCADE;
DROP TABLE IF EXISTS sp_sites CASCADE;
DROP FUNCTION IF EXISTS update_updated_at_column() CASCADE;
"@

$dropSql | & $psqlPath -h $config.host -p $config.port -U $config.username -d $config.database

if ($LASTEXITCODE -eq 0) {
    Write-Host "Tables dropped successfully!" -ForegroundColor Green
} else {
    Write-Host "Failed to drop tables!" -ForegroundColor Red
    exit 1
}
