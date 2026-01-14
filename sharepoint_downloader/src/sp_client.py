"""SharePoint client for file downloads using PowerShell and SharePoint Client SDK"""
import subprocess
from pathlib import Path
from typing import Optional

from . import config

# Path to PowerShell download script
PS_SCRIPT_PATH = Path(__file__).parent.parent / 'Download-SPFile.ps1'

# Path to password files (in sharepoint_crawler directory)
CRAWLER_PATH = Path(__file__).parent.parent.parent / 'sharepoint_crawler'


class SharePointClient:
    """SharePoint Online client using PowerShell for downloads"""

    def __init__(self, site_url: Optional[str] = None):
        """
        Initialize SharePoint client

        Args:
            site_url: SharePoint site URL (uses config default if not provided)
        """
        self.site_url = site_url or config.SP_SITE_URL
        self.username = config.SP_USER
        self.password_file = CRAWLER_PATH / f'pass_{self.username.split("@")[0]}.txt'

        # Check if password file exists
        if not self.password_file.exists():
            # Try default password file
            self.password_file = CRAWLER_PATH / 'pass_TestUser05.txt'

    def connect(self) -> bool:
        """
        Verify connection settings (doesn't actually connect)

        Returns:
            True if settings are valid
        """
        if not self.username:
            print("Error: SP_USER must be set in .env")
            return False

        if not self.password_file.exists():
            print(f"Error: Password file not found: {self.password_file}")
            return False

        if not PS_SCRIPT_PATH.exists():
            print(f"Error: PowerShell script not found: {PS_SCRIPT_PATH}")
            return False

        print(f"SharePoint client ready: {self.site_url}")
        print(f"  User: {self.username}")
        print(f"  Password file: {self.password_file}")
        return True

    def download_file(
        self,
        file_path: str,
        local_path: Path,
        site_url: Optional[str] = None
    ) -> bool:
        """
        Download a file from SharePoint using PowerShell

        Args:
            file_path: Server-relative file path (e.g., /sites/xxx/Documents/file.xlsx)
            local_path: Local path to save the file
            site_url: Optional site URL override

        Returns:
            True if download successful
        """
        target_site = site_url or self.site_url

        # Ensure local directory exists
        local_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            # Build PowerShell command
            cmd = [
                'powershell.exe',
                '-ExecutionPolicy', 'Bypass',
                '-File', str(PS_SCRIPT_PATH),
                '-SiteUrl', target_site,
                '-FileServerRelativeUrl', file_path,
                '-OutputPath', str(local_path),
                '-UserName', self.username,
                '-PasswordFile', str(self.password_file)
            ]

            # Execute PowerShell script
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120  # 2 minute timeout per file
            )

            if result.returncode == 0:
                return True
            else:
                error_msg = result.stderr.strip() if result.stderr else result.stdout.strip()
                print(f"PowerShell error: {error_msg}")
                return False

        except subprocess.TimeoutExpired:
            print(f"Download timeout for {file_path}")
            return False
        except Exception as e:
            print(f"Download failed: {e}")
            return False

    def disconnect(self):
        """Close SharePoint connection (no-op for PowerShell-based client)"""
        print("SharePoint client closed")

    @staticmethod
    def extract_site_url_from_path(file_path: str) -> Optional[str]:
        """
        Extract site URL from server-relative file path

        Args:
            file_path: Server-relative path (e.g., /sites/30g_00002/Documents/file.xlsx)

        Returns:
            Site URL or None
        """
        parts = file_path.split('/')
        if len(parts) >= 3 and parts[1] == 'sites':
            site_name = parts[2]
            return f"https://atg1935.sharepoint.com/sites/{site_name}/"
        return None
