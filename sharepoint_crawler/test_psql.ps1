$psqlPath = "D:\My Programs\sharepoint\lib\pgsql\pgsql\bin\psql.exe"
$env:PGPASSWORD = "Tisa1984$"

Write-Host "Testing PostgreSQL connection..." -ForegroundColor Cyan

$result = & $psqlPath -h 10.20.249.224 -p 5432 -U sharepoint -d sharepointdb -c "SELECT version();"

if ($LASTEXITCODE -eq 0) {
    Write-Host "Connection successful!" -ForegroundColor Green
    Write-Host $result
} else {
    Write-Host "Connection failed!" -ForegroundColor Red
    exit 1
}
