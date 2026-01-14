$psqlPath = "D:\My Programs\sharepoint\lib\pgsql\pgsql\bin\psql.exe"
$env:PGPASSWORD = "Tisa1984$"

$query = @"
SELECT 'Documents: ' || COUNT(*) FROM sp_documents;
SELECT 'Sites: ' || COUNT(*) FROM sp_sites;
SELECT 'Libraries: ' || COUNT(*) FROM sp_libraries;
SELECT 'Crawl Logs: ' || COUNT(*) FROM sp_crawl_logs;
"@

$query | & $psqlPath -h 10.20.249.224 -p 5432 -U sharepoint -d sharepointdb -t
