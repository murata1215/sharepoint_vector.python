Get-OdbcDriver | Where-Object { $_.Name -like '*PostgreSQL*' -or $_.Name -like '*postgres*' } | Format-Table Name, Platform
