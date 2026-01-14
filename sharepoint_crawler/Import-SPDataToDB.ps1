#===============================================================================
# Import-SPDataToDB.ps1: Import SharePoint file list JSON to PostgreSQL
# ------------------------------------------------------------------------------
# Usage:
#   .\Import-SPDataToDB.ps1 -JsonFile ".\Output\xxx_FileList.json"
#   .\Import-SPDataToDB.ps1 -InputDir ".\Output"
#===============================================================================

param (
    [Parameter(Mandatory=$False)]
    [String]$JsonFile,

    [Parameter(Mandatory=$False)]
    [String]$InputDir,

    [Parameter(Mandatory=$False)]
    [String]$ConfigFile = ".\db_config.json"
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
    # Handle array result
    if ($result -is [Array]) {
        $dataLines = @()
        foreach ($line in $result) {
            $lineStr = $line.ToString().Trim()
            # Skip empty lines and PostgreSQL command tags (INSERT 0 1, UPDATE 1, etc.)
            if ($lineStr -ne "" -and $lineStr -notmatch "^(INSERT|UPDATE|DELETE)\s+\d+\s*\d*$") {
                $dataLines += $lineStr
            }
        }
        if ($dataLines.Count -gt 0) {
            return $dataLines[0]
        }
        return $null
    }
    # Single result
    if ($result -eq $null) { return $null }
    $resultStr = $result.ToString().Trim()
    if ($resultStr -eq "" -or $resultStr -match "^(INSERT|UPDATE|DELETE)\s+\d+\s*\d*$") {
        return $null
    }
    return $resultStr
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

    # Check if exists
    $query = "SELECT id FROM sp_sites WHERE site_url = $escapedUrl;"
    $result = Invoke-Psql -Query $query

    if ($result) {
        return [int]$result.Trim()
    }

    # Insert new
    $query = "INSERT INTO sp_sites (site_url) VALUES ($escapedUrl) RETURNING id;"
    $result = Invoke-Psql -Query $query
    return [int]$result.Trim()
}

#===============================================================================
# Get or create library
#===============================================================================
function Get-OrCreateLibrary {
    param(
        [Int]$SiteId,
        [String]$LibraryId,
        [String]$LibraryName
    )

    $escapedLibId = Format-SqlUuid $LibraryId
    $escapedName = Escape-SqlString $LibraryName

    # Check if exists
    $query = "SELECT id FROM sp_libraries WHERE site_id = $SiteId AND library_id = $escapedLibId;"
    $result = Invoke-Psql -Query $query

    if ($result) {
        return [int]$result.Trim()
    }

    # Insert new
    $query = "INSERT INTO sp_libraries (site_id, library_id, library_name) VALUES ($SiteId, $escapedLibId, $escapedName) RETURNING id;"
    $result = Invoke-Psql -Query $query
    return [int]$result.Trim()
}

#===============================================================================
# Import documents from JSON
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

    # Process items
    $newCount = 0
    $updatedCount = 0
    $unchangedCount = 0
    $errorCount = 0
    $totalCount = $json.items.Count
    $processedCount = 0

    foreach ($item in $json.items) {
        $processedCount++

        if ($processedCount % 500 -eq 0) {
            Write-Log "Processing: $processedCount / $totalCount" -Level "DEBUG"
        }

        try {
            $uniqueId = $item.UniqueId
            if (-not $uniqueId) { continue }

            # Check if document exists and get current sp_modified
            $checkQuery = "SELECT id, sp_modified, vector_status FROM sp_documents WHERE library_id = $libraryId AND unique_id = $(Format-SqlUuid $uniqueId);"
            $existing = Invoke-Psql -Query $checkQuery

            # Extract author/editor info
            $authorId = if ($item.Author) { Format-SqlInt $item.Author.LookupId } else { "NULL" }
            $authorName = if ($item.Author) { Escape-SqlString $item.Author.LookupValue } else { "NULL" }
            $authorEmail = if ($item.Author) { Escape-SqlString $item.Author.Email } else { "NULL" }
            $editorId = if ($item.Editor) { Format-SqlInt $item.Editor.LookupId } else { "NULL" }
            $editorName = if ($item.Editor) { Escape-SqlString $item.Editor.LookupValue } else { "NULL" }
            $editorEmail = if ($item.Editor) { Escape-SqlString $item.Editor.Email } else { "NULL" }

            if (-not $existing) {
                # INSERT new document
                $insertQuery = @"
INSERT INTO sp_documents (
    library_id, sp_id, unique_id, guid,
    file_name, file_path, folder_path, file_type, file_size, is_folder,
    sp_created, sp_modified,
    author_id, author_name, author_email,
    editor_id, editor_name, editor_email,
    content_type_id, content_type, title, version_string,
    extracted_at, needs_reindex, vector_status
) VALUES (
    $libraryId, $(Format-SqlInt $item.Id), $(Format-SqlUuid $item.UniqueId), $(Format-SqlUuid $item.GUID),
    $(Escape-SqlString $item.FileLeafRef), $(Escape-SqlString $item.FileRef), $(Escape-SqlString $item.FileDirRef), $(Escape-SqlString $item.File_x0020_Type), $(Format-SqlInt $item.File_x0020_Size), $(Format-SqlBool $item.IsFolder),
    $(Format-SqlTimestamp $item.Created), $(Format-SqlTimestamp $item.Modified),
    $authorId, $authorName, $authorEmail,
    $editorId, $editorName, $editorEmail,
    $(Escape-SqlString $item.ContentTypeId), $(Escape-SqlString $item.ContentType), $(Escape-SqlString $item.Title), $(Escape-SqlString $item._UIVersionString),
    $(Format-SqlTimestamp $item.ExtractedTimestamp), TRUE, 'pending'
);
"@
                Invoke-Psql -Query $insertQuery | Out-Null
                $newCount++
            }
            else {
                # Parse existing record
                $parts = $existing.Trim() -split "\|"
                $existingId = $parts[0]
                $existingModified = $parts[1]
                $existingVectorStatus = $parts[2]

                $newModified = $item.Modified

                # Compare modified dates
                if ($existingModified -eq $newModified) {
                    # No change
                    $unchangedCount++
                }
                else {
                    # Document updated - reset vector status
                    $updateQuery = @"
UPDATE sp_documents SET
    sp_id = $(Format-SqlInt $item.Id),
    file_name = $(Escape-SqlString $item.FileLeafRef),
    file_path = $(Escape-SqlString $item.FileRef),
    folder_path = $(Escape-SqlString $item.FileDirRef),
    file_type = $(Escape-SqlString $item.File_x0020_Type),
    file_size = $(Format-SqlInt $item.File_x0020_Size),
    is_folder = $(Format-SqlBool $item.IsFolder),
    sp_created = $(Format-SqlTimestamp $item.Created),
    sp_modified = $(Format-SqlTimestamp $item.Modified),
    author_id = $authorId, author_name = $authorName, author_email = $authorEmail,
    editor_id = $editorId, editor_name = $editorName, editor_email = $editorEmail,
    content_type_id = $(Escape-SqlString $item.ContentTypeId),
    content_type = $(Escape-SqlString $item.ContentType),
    title = $(Escape-SqlString $item.Title),
    version_string = $(Escape-SqlString $item._UIVersionString),
    extracted_at = $(Format-SqlTimestamp $item.ExtractedTimestamp),
    needs_reindex = TRUE,
    vector_status = 'pending',
    embedding = NULL
WHERE id = $existingId;
"@
                    Invoke-Psql -Query $updateQuery | Out-Null
                    $updatedCount++
                }
            }
        }
        catch {
            Write-Log "Error processing item $($item.UniqueId): $_" -Level "ERROR"
            $errorCount++
        }
    }

    # Update crawl log
    $updateLogQuery = @"
UPDATE sp_crawl_logs SET
    completed_at = CURRENT_TIMESTAMP,
    total_items = $totalCount,
    new_items = $newCount,
    updated_items = $updatedCount,
    unchanged_items = $unchangedCount,
    status = 'completed'
WHERE id = $crawlLogId;
"@
    Invoke-Psql -Query $updateLogQuery | Out-Null

    Write-Log "==========================================" -Level "SUCCESS"
    Write-Log "Import completed" -Level "SUCCESS"
    Write-Log "==========================================" -Level "SUCCESS"
    Write-Log "Total: $totalCount"
    Write-Log "New: $newCount" -Level "SUCCESS"
    Write-Log "Updated: $updatedCount"
    Write-Log "Unchanged: $unchangedCount"
    if ($errorCount -gt 0) {
        Write-Log "Errors: $errorCount" -Level "ERROR"
    }
}

#===============================================================================
# Main
#===============================================================================
Write-Log "=========================================="
Write-Log "SharePoint Data Import to PostgreSQL"
Write-Log "=========================================="
Write-Log "Host: $($config.host)"
Write-Log "Database: $($config.database)"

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
