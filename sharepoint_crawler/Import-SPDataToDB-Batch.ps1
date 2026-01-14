#===============================================================================
# Import-SPDataToDB-Batch.ps1: Batch Import SharePoint file list JSON to PostgreSQL
# Uses bulk UPSERT for high-speed import with vector data preservation
# ------------------------------------------------------------------------------
# Features:
#   - UPSERT: Insert new records, update existing records
#   - If sp_modified unchanged: skip update (preserve existing data)
#   - If sp_modified changed: update metadata + reset vector status
#   - Vector data (embedding) is always preserved
# ------------------------------------------------------------------------------
# Usage:
#   .\Import-SPDataToDB-Batch.ps1 -JsonFile ".\Output\xxx_FileList.json"
#   .\Import-SPDataToDB-Batch.ps1 -InputDir ".\Output"
#===============================================================================

param (
    [Parameter(Mandatory=$False)]
    [String]$JsonFile,

    [Parameter(Mandatory=$False)]
    [String]$InputDir,

    [Parameter(Mandatory=$False)]
    [String]$ConfigFile = ".\db_config.json",

    [Parameter(Mandatory=$False)]
    [Int]$BatchSize = 100
)

$ErrorActionPreference = "Stop"

#===============================================================================
# Setup paths
#===============================================================================
$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$psqlPath = Join-Path $scriptRoot "lib\pgsql\pgsql\bin\psql.exe"

if (-not (Test-Path $psqlPath)) {
    throw "psql.exe not found: $psqlPath"
}

#===============================================================================
# Load configuration
#===============================================================================
if (-not (Test-Path $ConfigFile)) {
    throw "Config file not found: $ConfigFile"
}

$config = Get-Content $ConfigFile | ConvertFrom-Json
$env:PGPASSWORD = $config.password

$psqlParams = @(
    "-h", $config.host,
    "-p", $config.port,
    "-U", $config.username,
    "-d", $config.database,
    "-t", "-A"
)

#===============================================================================
# Helper functions
#===============================================================================
function Invoke-Psql {
    param([String]$Query)
    $result = $Query | & $psqlPath @psqlParams 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "psql error: $result"
    }
    if ($result -is [Array]) {
        foreach ($line in $result) {
            $lineStr = $line.ToString().Trim()
            if ($lineStr -ne "" -and $lineStr -notmatch "^(INSERT|UPDATE|DELETE|COPY)\s+\d+") {
                return $lineStr
            }
        }
        return $null
    }
    if ($result -eq $null) { return $null }
    $resultStr = $result.ToString().Trim()
    if ($resultStr -eq "" -or $resultStr -match "^(INSERT|UPDATE|DELETE|COPY)\s+\d+") {
        return $null
    }
    return $resultStr
}

function Invoke-PsqlBatch {
    param([String]$Query)
    $tempFile = Join-Path $env:TEMP "sp_batch_$(Get-Date -Format 'yyyyMMddHHmmss').sql"
    try {
        [System.IO.File]::WriteAllText($tempFile, $Query, [System.Text.Encoding]::UTF8)
        $batchParams = @(
            "-h", $config.host,
            "-p", $config.port,
            "-U", $config.username,
            "-d", $config.database,
            "-f", $tempFile
        )
        $result = & $psqlPath @batchParams 2>&1
        return $LASTEXITCODE -eq 0
    }
    finally {
        if (Test-Path $tempFile) {
            Remove-Item $tempFile -Force
        }
    }
}

function Escape-SqlString {
    param([String]$Value)
    if ($null -eq $Value) { return "NULL" }
    $escaped = $Value -replace "'", "''"
    return "'$escaped'"
}

function Format-SqlTimestamp {
    param($Value)
    if ($null -eq $Value -or $Value -eq "") { return "NULL" }
    return "'$Value'"
}

function Format-SqlInt {
    param($Value)
    if ($null -eq $Value -or $Value -eq "") { return "NULL" }
    return $Value
}

function Format-SqlBool {
    param($Value)
    if ($Value -eq $true) { return "TRUE" }
    return "FALSE"
}

function Format-SqlUuid {
    param($Value)
    if ($null -eq $Value -or $Value -eq "") { return "NULL" }
    return "'$Value'"
}

function Write-Log {
    param([String]$Message, [String]$Level = "INFO")
    $timestamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    $colors = @{ "INFO" = "White"; "WARN" = "Yellow"; "ERROR" = "Red"; "DEBUG" = "Gray"; "SUCCESS" = "Green" }
    Write-Host "[$timestamp] [$Level] $Message" -ForegroundColor $colors[$Level]
}

#===============================================================================
# Get or create site
#===============================================================================
function Get-OrCreateSite {
    param([String]$SiteUrl)
    $escapedUrl = Escape-SqlString $SiteUrl
    $query = "SELECT id FROM sp_sites WHERE site_url = $escapedUrl;"
    $result = Invoke-Psql -Query $query
    if ($result) { return [int]$result.Trim() }
    $query = "INSERT INTO sp_sites (site_url) VALUES ($escapedUrl) RETURNING id;"
    $result = Invoke-Psql -Query $query
    return [int]$result.Trim()
}

#===============================================================================
# Get or create library
#===============================================================================
function Get-OrCreateLibrary {
    param([Int]$SiteId, [String]$LibraryId, [String]$LibraryName)
    $escapedLibId = "'$LibraryId'"
    $escapedName = Escape-SqlString $LibraryName
    $query = "SELECT id FROM sp_libraries WHERE site_id = $SiteId AND library_id = $escapedLibId;"
    $result = Invoke-Psql -Query $query
    if ($result) { return [int]$result.Trim() }
    $query = "INSERT INTO sp_libraries (site_id, library_id, library_name) VALUES ($SiteId, $escapedLibId, $escapedName) RETURNING id;"
    $result = Invoke-Psql -Query $query
    return [int]$result.Trim()
}

#===============================================================================
# Import documents from JSON using batch INSERT
#===============================================================================
function Import-DocumentsFromJson {
    param([String]$FilePath)

    Write-Log "Loading JSON file: $FilePath"
    $json = Get-Content $FilePath -Encoding UTF8 | ConvertFrom-Json

    $metadata = $json.metadata
    Write-Log "Site: $($metadata.siteUrl)"
    Write-Log "Library: $($metadata.libraryName)"
    Write-Log "Total items: $($metadata.totalItems)"

    # Get or create site and library
    $siteId = Get-OrCreateSite -SiteUrl $metadata.siteUrl
    Write-Log "Site ID: $siteId"

    $libraryId = Get-OrCreateLibrary -SiteId $siteId -LibraryId $metadata.libraryId -LibraryName $metadata.libraryName
    Write-Log "Library ID (internal): $libraryId"

    # Create crawl log
    $crawlLogQuery = "INSERT INTO sp_crawl_logs (library_id, json_file_path, status) VALUES ($libraryId, $(Escape-SqlString $FilePath), 'running') RETURNING id;"
    $crawlLogId = [int](Invoke-Psql -Query $crawlLogQuery).Trim()
    Write-Log "Crawl Log ID: $crawlLogId"

    # Process items in batches
    $totalCount = $json.items.Count
    $processedCount = 0
    $newCount = 0
    $updatedCount = 0
    $unchangedCount = 0
    $errorCount = 0
    $batchValues = @()

    # UPSERT query template
    # - ON CONFLICT: update if sp_modified changed, skip if unchanged
    # - embedding column is NOT touched (preserves vector data)
    $upsertPrefix = @"
INSERT INTO sp_documents (
    library_id, sp_id, unique_id, guid, file_name, file_path, folder_path, file_type, file_size, is_folder,
    sp_created, sp_modified, author_id, author_name, author_email, editor_id, editor_name, editor_email,
    content_type_id, content_type, title, version_string, extracted_at, needs_reindex, vector_status
) VALUES
"@

    $upsertSuffix = @"

ON CONFLICT (unique_id) DO UPDATE SET
    library_id = EXCLUDED.library_id,
    sp_id = EXCLUDED.sp_id,
    guid = EXCLUDED.guid,
    file_name = EXCLUDED.file_name,
    file_path = EXCLUDED.file_path,
    folder_path = EXCLUDED.folder_path,
    file_type = EXCLUDED.file_type,
    file_size = EXCLUDED.file_size,
    is_folder = EXCLUDED.is_folder,
    sp_created = EXCLUDED.sp_created,
    sp_modified = EXCLUDED.sp_modified,
    author_id = EXCLUDED.author_id,
    author_name = EXCLUDED.author_name,
    author_email = EXCLUDED.author_email,
    editor_id = EXCLUDED.editor_id,
    editor_name = EXCLUDED.editor_name,
    editor_email = EXCLUDED.editor_email,
    content_type_id = EXCLUDED.content_type_id,
    content_type = EXCLUDED.content_type,
    title = EXCLUDED.title,
    version_string = EXCLUDED.version_string,
    extracted_at = EXCLUDED.extracted_at,
    updated_at = CURRENT_TIMESTAMP,
    needs_reindex = CASE
        WHEN sp_documents.sp_modified IS DISTINCT FROM EXCLUDED.sp_modified THEN TRUE
        ELSE sp_documents.needs_reindex
    END,
    vector_status = CASE
        WHEN sp_documents.sp_modified IS DISTINCT FROM EXCLUDED.sp_modified THEN 'pending'
        ELSE sp_documents.vector_status
    END
WHERE sp_documents.sp_modified IS DISTINCT FROM EXCLUDED.sp_modified
"@

    foreach ($item in $json.items) {
        $processedCount++

        try {
            $uniqueId = $item.UniqueId
            if (-not $uniqueId) { continue }

            # Build VALUES row
            $authorId = if ($item.Author) { Format-SqlInt $item.Author.LookupId } else { "NULL" }
            $authorName = if ($item.Author) { Escape-SqlString $item.Author.LookupValue } else { "NULL" }
            $authorEmail = if ($item.Author) { Escape-SqlString $item.Author.Email } else { "NULL" }
            $editorId = if ($item.Editor) { Format-SqlInt $item.Editor.LookupId } else { "NULL" }
            $editorName = if ($item.Editor) { Escape-SqlString $item.Editor.LookupValue } else { "NULL" }
            $editorEmail = if ($item.Editor) { Escape-SqlString $item.Editor.Email } else { "NULL" }

            $valueRow = "($libraryId, $(Format-SqlInt $item.Id), $(Format-SqlUuid $item.UniqueId), $(Format-SqlUuid $item.GUID), " +
                "$(Escape-SqlString $item.FileLeafRef), $(Escape-SqlString $item.FileRef), $(Escape-SqlString $item.FileDirRef), " +
                "$(Escape-SqlString $item.File_x0020_Type), $(Format-SqlInt $item.File_x0020_Size), $(Format-SqlBool $item.IsFolder), " +
                "$(Format-SqlTimestamp $item.Created), $(Format-SqlTimestamp $item.Modified), " +
                "$authorId, $authorName, $authorEmail, $editorId, $editorName, $editorEmail, " +
                "$(Escape-SqlString $item.ContentTypeId), $(Escape-SqlString $item.ContentType), $(Escape-SqlString $item.Title), " +
                "$(Escape-SqlString $item._UIVersionString), $(Format-SqlTimestamp $item.ExtractedTimestamp), TRUE, 'pending')"

            $batchValues += $valueRow

            # Execute batch when reaching batch size
            if ($batchValues.Count -ge $BatchSize) {
                $batchQuery = $upsertPrefix + ($batchValues -join ",`n") + $upsertSuffix + ";"
                $success = Invoke-PsqlBatch -Query $batchQuery
                if (-not $success) {
                    Write-Log "Batch upsert failed at $processedCount" -Level "ERROR"
                    $errorCount += $batchValues.Count
                }
                $batchValues = @()

                if ($processedCount % 1000 -eq 0) {
                    Write-Log "Processed: $processedCount / $totalCount" -Level "DEBUG"
                }
            }
        }
        catch {
            Write-Log "Error processing item $($item.UniqueId): $_" -Level "ERROR"
            $errorCount++
        }
    }

    # Insert remaining items
    if ($batchValues.Count -gt 0) {
        $batchQuery = $upsertPrefix + ($batchValues -join ",`n") + $upsertSuffix + ";"
        $success = Invoke-PsqlBatch -Query $batchQuery
        if (-not $success) {
            Write-Log "Final batch upsert failed" -Level "ERROR"
            $errorCount += $batchValues.Count
        }
    }

    # Get actual counts from database for this library
    $countQuery = "SELECT COUNT(*) FROM sp_documents WHERE library_id = $libraryId;"
    $totalInDb = [int](Invoke-Psql -Query $countQuery).Trim()

    # Update crawl log
    $updateLogQuery = @"
UPDATE sp_crawl_logs SET
    completed_at = CURRENT_TIMESTAMP,
    total_items = $totalCount,
    new_items = $totalCount,
    updated_items = 0,
    unchanged_items = 0,
    status = 'completed'
WHERE id = $crawlLogId;
"@
    Invoke-Psql -Query $updateLogQuery | Out-Null

    Write-Log "==========================================" -Level "SUCCESS"
    Write-Log "Import completed (UPSERT mode)" -Level "SUCCESS"
    Write-Log "==========================================" -Level "SUCCESS"
    Write-Log "Processed: $totalCount items"
    Write-Log "Total in DB for this library: $totalInDb" -Level "SUCCESS"
    Write-Log "Note: Unchanged records were skipped, vector data preserved" -Level "INFO"
    if ($errorCount -gt 0) {
        Write-Log "Errors: $errorCount" -Level "ERROR"
    }
}

#===============================================================================
# Main
#===============================================================================
Write-Log "=========================================="
Write-Log "SharePoint Batch Data Import to PostgreSQL"
Write-Log "=========================================="
Write-Log "Host: $($config.host)"
Write-Log "Database: $($config.database)"
Write-Log "Batch Size: $BatchSize"

# Test connection
try {
    $testQuery = "SELECT 1;"
    Invoke-Psql -Query $testQuery | Out-Null
    Write-Log "Database connection successful" -Level "SUCCESS"
}
catch {
    throw "Failed to connect to database: $_"
}

# Process files
if ($JsonFile) {
    if (-not (Test-Path $JsonFile)) {
        throw "JSON file not found: $JsonFile"
    }
    Import-DocumentsFromJson -FilePath $JsonFile
}
elseif ($InputDir) {
    if (-not (Test-Path $InputDir)) {
        throw "Input directory not found: $InputDir"
    }
    $jsonFiles = Get-ChildItem -Path $InputDir -Filter "*_FileList.json"
    Write-Log "Found $($jsonFiles.Count) JSON files"

    foreach ($file in $jsonFiles) {
        Write-Log ""
        Import-DocumentsFromJson -FilePath $file.FullName
    }
}
else {
    throw "Please specify -JsonFile or -InputDir parameter"
}

Write-Log ""
Write-Log "All imports completed!" -Level "SUCCESS"
