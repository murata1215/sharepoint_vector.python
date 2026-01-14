"""Configuration loader for SharePoint Downloader"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
env_path = Path(__file__).parent.parent.parent / '.env'
load_dotenv(env_path)

# Database configuration
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = int(os.getenv('DB_PORT', '5432'))
DB_NAME = os.getenv('DB_NAME', 'ragdb')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PASSWORD = os.getenv('DB_PASSWORD', '')

# SharePoint configuration
SP_SITE_URL = os.getenv('SP_SITE_URL', '')
SP_USER = os.getenv('SP_USER', '')
SP_PASSWORD = os.getenv('SP_PASSWORD', '')

# Target file extensions for vectorization
TARGET_EXTENSIONS = ['.xlsx', '.docx', '.pptx', '.pdf']

# Temp directory for downloads
TEMP_DIR = Path(__file__).parent.parent / 'temp'

# Batch size for processing
BATCH_SIZE = int(os.getenv('DOWNLOAD_BATCH_SIZE', '10'))
