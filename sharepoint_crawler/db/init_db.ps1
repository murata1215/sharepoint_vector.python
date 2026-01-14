#===============================================================================
# Initialize SharePoint Database
# Run schema.sql to create tables using psql
#===============================================================================

$ErrorActionPreference = "Stop"

$scriptRoot = $PSScriptRoot
if (-not $scriptRoot) { $scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path }
$projectRoot = Split-Path -Parent $scriptRoot

$configFile = Join-Path $projectRoot "db_config.json"
$schemaFile = Join-Path $scriptRoot "schema.sql"
$psqlPath = Join-Path $projectRoot "lib\pgsql\pgsql\bin\psql.exe"

# Validate files exist
if (-not (Test-Path $configFile)) {
    throw "Config file not found: $configFile"
}
if (-not (Test-Path $schemaFile)) {
    throw "Schema file not found: $schemaFile"
}
if (-not (Test-Path $psqlPath)) {
    throw "psql.exe not found: $psqlPath"
}

# Load config
$config = Get-Content $configFile | ConvertFrom-Json
$env:PGPASSWORD = $config.password

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "SharePoint Database Initialization" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "Host: $($config.host)"
Write-Host "Database: $($config.database)"
Write-Host "User: $($config.username)"
Write-Host ""

# Test connection
Write-Host "Testing connection..." -ForegroundColor Cyan
$testResult = & $psqlPath -h $config.host -p $config.port -U $config.username -d $config.database -t -A -c "SELECT 1;"
if ($LASTEXITCODE -ne 0) {
    throw "Failed to connect to database"
}
Write-Host "Connection successful!" -ForegroundColor Green
Write-Host ""

# Execute schema
Write-Host "Executing schema.sql..." -ForegroundColor Cyan
& $psqlPath -h $config.host -p $config.port -U $config.username -d $config.database -f $schemaFile

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "==========================================" -ForegroundColor Cyan
    Write-Host "Database initialization completed!" -ForegroundColor Green
    Write-Host "==========================================" -ForegroundColor Cyan
}
else {
    Write-Host ""
    Write-Host "Database initialization failed!" -ForegroundColor Red
    exit 1
}
