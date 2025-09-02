import os

# File Paths
INPUT_FOLDER = r"C:\S3Mount"
OUTPUT_FOLDER = "output"
PROCESSED_FOLDER = "Processed"

# AWS Bedrock Configuration
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MODEL_ID = "us.anthropic.claude-opus-4-1-20250805-v1:0"

# AWS Textract Configuration
TEXTRACT_MAX_RETRIES = 20  # Maximum retries for Textract job (reduced for faster response)
TEXTRACT_WAIT_SECONDS = 3  # Seconds to wait between retries (reduced for faster response)

# Email Configuration
EMAIL_CONFIG = {
    'smtp_server': 'smtp.gmail.com',  # Gmail SMTP server
    'smtp_port': 587,
    'sender_email': 'uniwareaitest@gmail.com',  # Change to your Gmail email
    'sender_password': 'ywem uvbk fvbg yqzr',  # Change to your Gmail App Password
    'recipient_email': 'srimathi.s@uniware.net'  # Default recipient
}

# Processing Configuration
MAX_WORKERS = 6  # Number of concurrent file processors
MAX_RETRIES = 3  # Number of retries for failed processing
FILE_WAIT_TIME = 2  # Seconds to wait for file to be fully written
QUEUE_TIMEOUT = 1  # Seconds to wait for files in queue

# Supported File Types
SUPPORTED_EXTENSIONS = ['.txt', '.pdf', '.docx']

# LLM Configuration
MAX_TOKENS = 4000
ANTHROPIC_VERSION = "bedrock-2023-05-31"
