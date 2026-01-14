# Download-SPFile.ps1
# Downloads a single file from SharePoint using SharePoint Client SDK
# Uses DPAPI encrypted password files for authentication

param(
    [Parameter(Mandatory=$true)]
    [string]$SiteUrl,

    [Parameter(Mandatory=$true)]
    [string]$FileServerRelativeUrl,

    [Parameter(Mandatory=$true)]
    [string]$OutputPath,

    [Parameter(Mandatory=$true)]
    [string]$UserName,

    [Parameter(Mandatory=$true)]
    [string]$PasswordFile
)

# Load SharePoint Client DLLs
$dllPath = "C:\Program Files\Common Files\Microsoft Shared\Web Server Extensions\16\ISAPI"
Add-Type -Path "$dllPath\Microsoft.SharePoint.Client.dll"
Add-Type -Path "$dllPath\Microsoft.SharePoint.Client.Runtime.dll"

try {
    # Read encrypted password
    $encryptedPassword = Get-Content $PasswordFile
    $securePassword = $encryptedPassword | ConvertTo-SecureString
    $credentials = New-Object Microsoft.SharePoint.Client.SharePointOnlineCredentials($UserName, $securePassword)

    # Connect to SharePoint
    $context = New-Object Microsoft.SharePoint.Client.ClientContext($SiteUrl)
    $context.Credentials = $credentials

    # Get file
    $file = $context.Web.GetFileByServerRelativeUrl($FileServerRelativeUrl)
    $context.Load($file)
    $context.ExecuteQuery()

    # Download file content
    $fileInfo = [Microsoft.SharePoint.Client.File]::OpenBinaryDirect($context, $FileServerRelativeUrl)

    # Ensure output directory exists
    $outputDir = Split-Path -Parent $OutputPath
    if (-not (Test-Path $outputDir)) {
        New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
    }

    # Write to file
    $fileStream = [System.IO.File]::Create($OutputPath)
    $fileInfo.Stream.CopyTo($fileStream)
    $fileStream.Close()

    Write-Output "SUCCESS:$OutputPath"
    exit 0
}
catch {
    Write-Error "FAILED:$($_.Exception.Message)"
    exit 1
}
finally {
    if ($context) {
        $context.Dispose()
    }
}
