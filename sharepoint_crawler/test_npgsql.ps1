$ErrorActionPreference = "Continue"

$npgsqlDir = "D:\My Programs\sharepoint\lib\npgsql4\lib\net451"

try {
    # Load dependencies explicitly first
    Write-Host "Loading dependencies..." -ForegroundColor Cyan

    $unsafeDll = "$npgsqlDir\System.Runtime.CompilerServices.Unsafe.dll"
    if (Test-Path $unsafeDll) {
        [System.Reflection.Assembly]::LoadFrom($unsafeDll) | Out-Null
        Write-Host "  System.Runtime.CompilerServices.Unsafe OK" -ForegroundColor Green
    }

    $tasksDll = "$npgsqlDir\System.Threading.Tasks.Extensions.dll"
    if (Test-Path $tasksDll) {
        [System.Reflection.Assembly]::LoadFrom($tasksDll) | Out-Null
        Write-Host "  System.Threading.Tasks.Extensions OK" -ForegroundColor Green
    }

    Write-Host "Loading Npgsql 4.0.14..." -ForegroundColor Cyan
    [System.Reflection.Assembly]::LoadFrom("$npgsqlDir\Npgsql.dll") | Out-Null
    Write-Host "  OK" -ForegroundColor Green

    Write-Host ""
    Write-Host "Testing connection..." -ForegroundColor Cyan

    $connString = "Host=10.20.249.224;Port=5432;Database=sharepointdb;Username=sharepoint;Password=Tisa1984$"
    $conn = New-Object Npgsql.NpgsqlConnection($connString)
    $conn.Open()
    Write-Host "Connected to PostgreSQL!" -ForegroundColor Green

    $cmd = $conn.CreateCommand()
    $cmd.CommandText = "SELECT version();"
    $version = $cmd.ExecuteScalar()
    Write-Host "Server: $version" -ForegroundColor Cyan

    $conn.Close()
    Write-Host "Connection closed." -ForegroundColor Green
}
catch [System.Reflection.ReflectionTypeLoadException] {
    Write-Host "ReflectionTypeLoadException occurred" -ForegroundColor Red
    $ex = $_.Exception
    Write-Host "LoaderExceptions:" -ForegroundColor Yellow
    $ex.LoaderExceptions | Select-Object -Unique | ForEach-Object {
        Write-Host "  - $($_.Message)" -ForegroundColor Gray
    }
}
catch {
    Write-Host "Error: $($_.Exception.GetType().FullName)" -ForegroundColor Red
    Write-Host "Message: $($_.Exception.Message)" -ForegroundColor Red
    if ($_.Exception.InnerException) {
        Write-Host "Inner: $($_.Exception.InnerException.Message)" -ForegroundColor DarkRed
    }
}
