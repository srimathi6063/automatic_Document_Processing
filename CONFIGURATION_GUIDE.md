# Configuration Guide

## Environment Variables

Create a `.env` file in your project root with the following variables:

```bash
# Document Processing Configuration
INPUT_FOLDER=C:\S3Mount
OUTPUT_FOLDER=output
PROCESSED_FOLDER=Processed

# AWS Configuration
AWS_REGION=us-east-1
BEDROCK_MODEL_ID=us.anthropic.claude-opus-4-1-20250805-v1:0

# Textract Settings
TEXTRACT_MAX_RETRIES=30
TEXTRACT_WAIT_SECONDS=3

# Processing Settings
MAX_WORKERS=4
MAX_RETRIES=3
FILE_WAIT_TIME=2
QUEUE_TIMEOUT=5
MAX_TOKENS=4000
ANTHROPIC_VERSION=bedrock-2023-05-31

# Email Configuration
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SENDER_EMAIL=your-email@gmail.com
SENDER_PASSWORD=your-app-password
RECIPIENT_EMAIL=srimathi.s@uniware.net

# Server Configuration
SERVER_NAME=127.0.0.1
SERVER_PORT=9000

# Cache and Storage
CACHE_DIR=data/cache
CACHE_EXPIRE_DAYS=7
CHROMA_DB_PATH=data/chroma_db
```

## Key Configuration Options

### Document Processing
- `INPUT_FOLDER`: Path to monitor for new files (default: `C:\S3Mount`)
- `OUTPUT_FOLDER`: Where Excel files are saved (default: `output`)
- `PROCESSED_FOLDER`: Where processed files are moved (default: `Processed`)

### AWS Services
- `AWS_REGION`: AWS region for Bedrock and Textract (default: `us-east-1`)
- `BEDROCK_MODEL_ID`: Claude model to use (default: Claude Opus 4.1)
- `TEXTRACT_MAX_RETRIES`: Maximum retries for Textract jobs (default: 30)
- `TEXTRACT_WAIT_SECONDS`: Wait time between Textract checks (default: 3)

### Performance
- `MAX_WORKERS`: Number of concurrent file processors (default: 4)
- `MAX_RETRIES`: Retry attempts for file processing (default: 3)
- `FILE_WAIT_TIME`: Wait time for file stability (default: 2)
- `QUEUE_TIMEOUT`: Queue timeout in seconds (default: 5)

### Email Settings
- `SMTP_SERVER`: SMTP server (default: `smtp.gmail.com`)
- `SMTP_PORT`: SMTP port (default: `587`)
- `SENDER_EMAIL`: Your email address
- `SENDER_PASSWORD`: Your app password (for Gmail)
- `RECIPIENT_EMAIL`: Where to send notifications

## Setup Instructions

1. **Copy the example above** to a `.env` file in your project root
2. **Update the values** according to your setup
3. **Install dependencies**: `pip install -r requirements.txt`
4. **Run the system**: `python mail.py`

## Database Configuration

The MySQL database configuration is in `utils/db_utils.py`. Update the connection details:

```python
dbconfig = {
    "host": "your-mysql-host",
    "database": "your-database-name",
    "user": "your-username",
    "password": "your-password",
    "port": "3306",
    # ... other settings
}
```

## Logging

The system uses structured logging with colored output. Log levels:
- `INFO`: General processing information
- `WARNING`: Non-critical issues
- `ERROR`: Processing failures
- `DEBUG`: Detailed debugging information

## Security Notes

- Never commit your `.env` file to version control
- Use app passwords for Gmail (not your regular password)
- Ensure AWS credentials are properly configured
- Keep database credentials secure
