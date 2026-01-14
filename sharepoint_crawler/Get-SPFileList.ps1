#===============================================================================
# Get-SPFileList.ps1: Get SharePoint document library file list as JSON
# Using SharePoint CSOM (same as existing scripts)
# ------------------------------------------------------------------------------
# Usage:
#   # Auto-generated filename (timestamp + library name)
#   .\Get-SPFileList.ps1 -SiteUrl "https://atg1935.sharepoint.com/sites/xxx/" `
#                        -LibraryName "ドキュメント" `
#                        -OutputPath ".\Output"
#
#   # Specify output filename
#   .\Get-SPFileList.ps1 -SiteUrl "https://atg1935.sharepoint.com/sites/xxx/" `
#                        -LibraryName "ドキュメント" `
#                        -OutputFile ".\Output\myfile.json"
#===============================================================================

param (
    [Parameter(Mandatory=$True)]
    [String]$SiteUrl,

    [Parameter(Mandatory=$True)]
    [String]$LibraryName,

    [Parameter(Mandatory=$False)]
    [String]$OutputPath = ".\Output",

    [Parameter(Mandatory=$False)]
    [String]$OutputFile,

    [Parameter(Mandatory=$False)]
    [Switch]$IncludeVersions,

    [Parameter(Mandatory=$False)]
    [Int]$BatchSize = 5000,

    [Parameter(Mandatory=$False)]
    [String]$PasswordFile = "D:\pass_O365.txt",

    [Parameter(Mandatory=$False)]
    [String]$UserName = "SharePointAdmin@atg1935.onmicrosoft.com"
)

#===============================================================================
# Initialize
#===============================================================================
$ErrorActionPreference = "Stop"
$ProgressPreference = "Continue"

# Execution datetime
$ExecutionDateTime = Get-Date
$ExecutionDateTimeString = $ExecutionDateTime.ToString("yyyyMMdd_HHmmss")

#===============================================================================
# Load CSOM DLLs (same path as existing scripts)
#===============================================================================
Write-Host "[INFO] Loading SharePoint CSOM DLLs..." -ForegroundColor Cyan

$CSOMPath = "C:\Program Files\Common Files\Microsoft Shared\Web Server Extensions\16\ISAPI"
Add-Type -Path "$CSOMPath\Microsoft.SharePoint.Client.dll"
Add-Type -Path "$CSOMPath\Microsoft.SharePoint.Client.Runtime.dll"

Write-Host "[INFO] DLL loaded successfully" -ForegroundColor Green

#===============================================================================
# Logging function
#===============================================================================
function Write-Log {
    param(
        [Parameter(Mandatory=$True)]
        [String]$Message,

        [Parameter(Mandatory=$False)]
        [ValidateSet("INFO", "WARN", "ERROR", "DEBUG")]
        [String]$Level = "INFO"
    )

    $timestamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    $logMessage = "[$timestamp] [$Level] $Message"

    switch ($Level) {
        "INFO"  { Write-Host $logMessage -ForegroundColor White }
        "WARN"  { Write-Host $logMessage -ForegroundColor Yellow }
        "ERROR" { Write-Host $logMessage -ForegroundColor Red }
        "DEBUG" { Write-Host $logMessage -ForegroundColor Gray }
    }

    # Output to log file
    if ($script:LogFilePath) {
        Add-Content -Path $script:LogFilePath -Value $logMessage -Encoding UTF8
    }
}

#===============================================================================
# SharePoint connection function (same pattern as Include-O365Connect.ps1)
#===============================================================================
function Connect-SharePointOnline {
    param(
        [Parameter(Mandatory=$True)]
        [String]$Url,

        [Parameter(Mandatory=$True)]
        [String]$UserName,

        [Parameter(Mandatory=$True)]
        [String]$PasswordFile
    )

    Write-Log "Connecting to SharePoint Online: $Url"

    # Decrypt password file (same as existing pattern)
    if (-not (Test-Path $PasswordFile)) {
        throw "Password file not found: $PasswordFile"
    }

    $securePassWord = Get-Content $PasswordFile | ConvertTo-SecureString
    $BSTR = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassWord)
    $password_key = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($BSTR)
    $SecurePassword = ConvertTo-SecureString -AsPlainText -Force $password_key

    # Clear password from memory
    [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($BSTR)
    Remove-Variable password_key

    # Create context
    $Context = New-Object Microsoft.SharePoint.Client.ClientContext($Url)
    $Credentials = New-Object Microsoft.SharePoint.Client.SharePointOnlineCredentials($UserName, $SecurePassword)
    $Context.Credentials = $Credentials

    # Force TLS 1.2 (same as existing pattern)
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

    # Test connection
    $web = $Context.Web
    $Context.Load($web)
    $Context.ExecuteQuery()

    Write-Log "Connected successfully: $($web.Title)"

    return $Context
}

#===============================================================================
# User info extraction function
#===============================================================================
function Get-SPUserInfo {
    param(
        [Parameter(Mandatory=$False)]
        $UserValue
    )

    if ($null -eq $UserValue) {
        return $null
    }

    if ($UserValue -is [Microsoft.SharePoint.Client.FieldUserValue]) {
        return [ordered]@{
            "LookupId"    = $UserValue.LookupId
            "LookupValue" = $UserValue.LookupValue
            "Email"       = $UserValue.Email
        }
    }

    return $UserValue.ToString()
}

#===============================================================================
# File property conversion function
#===============================================================================
function Convert-SPItemToObject {
    param(
        [Parameter(Mandatory=$True)]
        [Microsoft.SharePoint.Client.ListItem]$Item,

        [Parameter(Mandatory=$True)]
        [Microsoft.SharePoint.Client.ClientContext]$Context,

        [Parameter(Mandatory=$False)]
        [Switch]$IncludeVersions
    )

    $isFolder = $Item.FileSystemObjectType -eq [Microsoft.SharePoint.Client.FileSystemObjectType]::Folder

    # Get all fields
    $fileInfo = [ordered]@{
        # Identity
        "Id"                    = $Item.Id
        "UniqueId"              = if ($Item["UniqueId"]) { $Item["UniqueId"].ToString() } else { $null }
        "GUID"                  = if ($Item["GUID"]) { $Item["GUID"].ToString() } else { $null }

        # File info
        "FileLeafRef"           = $Item["FileLeafRef"]
        "FileRef"               = $Item["FileRef"]
        "FileDirRef"            = $Item["FileDirRef"]
        "File_x0020_Type"       = $Item["File_x0020_Type"]
        "File_x0020_Size"       = $Item["File_x0020_Size"]
        "IsFolder"              = $isFolder

        # Datetime
        "Created"               = if ($Item["Created"]) { ([DateTime]$Item["Created"]).ToString("yyyy-MM-ddTHH:mm:ssZ") } else { $null }
        "Modified"              = if ($Item["Modified"]) { ([DateTime]$Item["Modified"]).ToString("yyyy-MM-ddTHH:mm:ssZ") } else { $null }

        # Author/Editor
        "Author"                = Get-SPUserInfo -UserValue $Item["Author"]
        "Editor"                = Get-SPUserInfo -UserValue $Item["Editor"]

        # Content type
        "ContentTypeId"         = if ($Item["ContentTypeId"]) { $Item["ContentTypeId"].ToString() } else { $null }
        "ContentType"           = $Item["ContentType"]

        # Metadata
        "Title"                 = $Item["Title"]
        "CheckoutUser"          = Get-SPUserInfo -UserValue $Item["CheckoutUser"]

        # Version info
        "_UIVersionString"      = $Item["_UIVersionString"]
        "_Level"                = $Item["_Level"]
        "_IsCurrentVersion"     = $Item["_IsCurrentVersion"]

        # URL
        "ServerRedirectedEmbedUrl" = $Item["ServerRedirectedEmbedUrl"]

        # Extraction timestamp
        "ExtractedTimestamp"    = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ssZ")
    }

    # Version history (optional)
    if ($IncludeVersions -and -not $isFolder) {
        try {
            $file = $Item.File
            $Context.Load($file)
            $Context.Load($file.Versions)
            $Context.ExecuteQuery()

            $versions = @()
            foreach ($version in $file.Versions) {
                $versions += [ordered]@{
                    "VersionId"       = $version.ID
                    "VersionLabel"    = $version.VersionLabel
                    "Created"         = $version.Created.ToString("yyyy-MM-ddTHH:mm:ssZ")
                    "Size"            = $version.Size
                    "Url"             = $version.Url
                }
            }
            $fileInfo["Versions"] = $versions
        }
        catch {
            $fileInfo["Versions"] = @()
        }
    }

    return [PSCustomObject]$fileInfo
}

#===============================================================================
# Recursive file list function
#===============================================================================
function Get-SPFilesRecursive {
    param(
        [Parameter(Mandatory=$True)]
        [Microsoft.SharePoint.Client.ClientContext]$Context,

        [Parameter(Mandatory=$True)]
        [Microsoft.SharePoint.Client.List]$List,

        [Parameter(Mandatory=$False)]
        [Int]$BatchSize = 5000,

        [Parameter(Mandatory=$False)]
        [Switch]$IncludeVersions
    )

    Write-Log "Starting file list retrieval (batch size: $BatchSize)"

    # CAML query (recursive all items)
    $camlQuery = New-Object Microsoft.SharePoint.Client.CamlQuery
    $camlQuery.ViewXml = @"
<View Scope='RecursiveAll'>
    <Query>
        <OrderBy>
            <FieldRef Name='FileDirRef'/>
            <FieldRef Name='FileLeafRef'/>
        </OrderBy>
    </Query>
    <RowLimit Paged='TRUE'>$BatchSize</RowLimit>
</View>
"@

    $allItems = @()
    $pageCount = 0

    do {
        $pageCount++
        Write-Log "Fetching page $pageCount ..." -Level "DEBUG"

        $listItems = $List.GetItems($camlQuery)
        $Context.Load($listItems)
        $Context.ExecuteQuery()

        Write-Log "Page $pageCount : $($listItems.Count) items" -Level "DEBUG"

        foreach ($item in $listItems) {
            $itemObject = Convert-SPItemToObject -Item $item -Context $Context -IncludeVersions:$IncludeVersions
            $allItems += $itemObject
        }

        $camlQuery.ListItemCollectionPosition = $listItems.ListItemCollectionPosition

    } while ($null -ne $listItems.ListItemCollectionPosition)

    Write-Log "File list retrieval completed: Total $($allItems.Count) items"

    return $allItems
}

#===============================================================================
# Folder structure function
#===============================================================================
function Build-FolderStructure {
    param(
        [Parameter(Mandatory=$True)]
        [Array]$Items
    )

    $structure = @{}

    foreach ($item in $Items) {
        $folderPath = $item.FileDirRef

        if (-not $structure.ContainsKey($folderPath)) {
            $structure[$folderPath] = [ordered]@{
                "path"       = $folderPath
                "name"       = Split-Path $folderPath -Leaf
                "fileCount"  = 0
                "folderCount"= 0
                "totalSize"  = 0
            }
        }

        if ($item.IsFolder) {
            $structure[$folderPath].folderCount++
        } else {
            $structure[$folderPath].fileCount++
            if ($item.File_x0020_Size) {
                $structure[$folderPath].totalSize += [long]$item.File_x0020_Size
            }
        }
    }

    return $structure
}

#===============================================================================
# Main process
#===============================================================================
try {
    # Create output directory
    if (-not (Test-Path $OutputPath)) {
        New-Item -ItemType Directory -Path $OutputPath -Force | Out-Null
    }

    # Set log file path
    $script:LogFilePath = Join-Path $OutputPath "${ExecutionDateTimeString}_GetSPFileList.log"

    Write-Log "=========================================="
    Write-Log "SharePoint File List Extraction - Start"
    Write-Log "=========================================="
    Write-Log "Site URL: $SiteUrl"
    Write-Log "Library Name: $LibraryName"
    Write-Log "Output Path: $OutputPath"
    Write-Log "Include Versions: $IncludeVersions"

    # Connect to SharePoint
    $Context = Connect-SharePointOnline -Url $SiteUrl -UserName $UserName -PasswordFile $PasswordFile

    # Get library
    Write-Log "Getting library: $LibraryName"
    $web = $Context.Web
    $list = $web.Lists.GetByTitle($LibraryName)
    $Context.Load($list)
    $Context.Load($list.RootFolder)
    $Context.ExecuteQuery()

    Write-Log "Library retrieved: $($list.Title)"

    # Get file list
    $items = Get-SPFilesRecursive -Context $Context -List $list -BatchSize $BatchSize -IncludeVersions:$IncludeVersions

    # Calculate statistics
    $fileItems = $items | Where-Object { -not $_.IsFolder }
    $folderItems = $items | Where-Object { $_.IsFolder }
    $totalSize = ($fileItems | Measure-Object -Property File_x0020_Size -Sum).Sum
    if ($null -eq $totalSize) { $totalSize = 0 }

    # Build folder structure
    $folderStructure = Build-FolderStructure -Items $items

    # Build output object
    $output = [ordered]@{
        "metadata" = [ordered]@{
            "extractionDate"  = $ExecutionDateTime.ToString("yyyy-MM-ddTHH:mm:ssZ")
            "siteUrl"         = $SiteUrl
            "libraryName"     = $LibraryName
            "libraryId"       = $list.Id.ToString()
            "totalItems"      = $items.Count
            "totalFiles"      = $fileItems.Count
            "totalFolders"    = $folderItems.Count
            "totalSizeBytes"  = $totalSize
            "totalSizeHuman"  = "{0:N2} MB" -f ($totalSize / 1MB)
            "scriptVersion"   = "1.0.0"
            "includesVersions"= $IncludeVersions.IsPresent
        }
        "items"           = $items
        "folderStructure" = $folderStructure
    }

    # Determine output file path
    if ($OutputFile) {
        # Use specified output file path
        $outputFilePath = $OutputFile
        # Ensure parent directory exists
        $outputDir = Split-Path -Parent $outputFilePath
        if ($outputDir -and -not (Test-Path $outputDir)) {
            New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
        }
    } else {
        # Auto-generate filename (original behavior)
        $safeLibraryName = $LibraryName -replace '[\\/:*?"<>|]', '_'
        $outputFileName = "${ExecutionDateTimeString}_${safeLibraryName}_FileList.json"
        $outputFilePath = Join-Path $OutputPath $outputFileName
    }

    Write-Log "Writing JSON file: $outputFilePath"

    $output | ConvertTo-Json -Depth 10 -Compress:$false | Out-File -FilePath $outputFilePath -Encoding UTF8

    Write-Log "=========================================="
    Write-Log "Process completed"
    Write-Log "=========================================="
    Write-Log "Total items: $($items.Count)"
    Write-Log "Files: $($fileItems.Count)"
    Write-Log "Folders: $($folderItems.Count)"
    Write-Log "Total size: $("{0:N2} MB" -f ($totalSize / 1MB))"
    Write-Log "Output file: $outputFilePath"

    # Exit success
    exit 0
}
catch {
    Write-Log "Error occurred: $($_.Exception.Message)" -Level "ERROR"
    Write-Log "Stack trace: $($_.ScriptStackTrace)" -Level "ERROR"
    exit 1
}
finally {
    # Cleanup context
    if ($Context) {
        $Context.Dispose()
        Write-Log "SharePoint connection closed" -Level "DEBUG"
    }
}
