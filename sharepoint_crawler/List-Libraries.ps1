# List SharePoint Libraries
Add-Type -Path "C:\Program Files\Common Files\Microsoft Shared\Web Server Extensions\16\ISAPI\Microsoft.SharePoint.Client.dll"
Add-Type -Path "C:\Program Files\Common Files\Microsoft Shared\Web Server Extensions\16\ISAPI\Microsoft.SharePoint.Client.Runtime.dll"

$passwordfile = "D:\My Programs\sharepoint\pass_TestUser05.txt"
$securePassWord = Get-Content $passwordfile | ConvertTo-SecureString
$BSTR = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassWord)
$password_key = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($BSTR)
$SecurePassword = ConvertTo-SecureString -AsPlainText -Force $password_key

$Url = "https://atg1935.sharepoint.com/sites/30g_00002/"
$Context = New-Object Microsoft.SharePoint.Client.ClientContext($Url)
$Credentials = New-Object Microsoft.SharePoint.Client.SharePointOnlineCredentials("SharePointTestUser05@atg1935.onmicrosoft.com", $SecurePassword)
$Context.Credentials = $Credentials
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$lists = $Context.Web.Lists
$Context.Load($lists)
$Context.ExecuteQuery()

Write-Host "Available Document Libraries:"
Write-Host "=============================="
foreach ($list in $lists) {
    if ($list.BaseTemplate -eq 101) {
        Write-Host "  - $($list.Title)"
    }
}
