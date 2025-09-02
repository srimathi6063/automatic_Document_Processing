import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from a .env file (if present)
load_dotenv()

class Settings:
    # Cache directory path where processed document chunks will be stored
    CACHE_DIR: Path = Path(os.getenv("CACHE_DIR", "data/cache"))

    # Cache expiration time in days after which cached files are invalid
    CACHE_EXPIRE_DAYS: int = int(os.getenv("CACHE_EXPIRE_DAYS", "7"))

    # Chroma DB persistence directory for vector store
    CHROMA_DB_PATH: Path = Path(os.getenv("CHROMA_DB_PATH", "data/chroma_db"))

    # IBM WatsonX API credentials and endpoint
    WATSONX_API_KEY: str = "AExyU5Ew-Dwz_Hp4c9tY4gmOqOPeEyTdVHkNm_dp4SLM"
    WATSONX_PROJECT_ID: str = "79cf7869-659f-44c9-a032-bee40ed4d204"
    WATSONX_API_URL: str = "https://us-south.ml.cloud.ibm.com"

    # Server host and port for deployment (used in app.py)
    SERVER_NAME: str = os.getenv("SERVER_NAME", "127.0.0.1")
    SERVER_PORT: int = int(os.getenv("SERVER_PORT", "9000"))

    OCR_DPI = 200  # Balance between speed and accuracy
    MAX_OCR_PAGES = 10  # Don't attempt OCR on large scanned documents
    ENABLE_TABLE_EXTRACTION = True  # Can disable if tables aren't needed

    # Document Processing Settings
    INPUT_FOLDER: str = os.getenv("INPUT_FOLDER", r"C:\S3Mount")
    OUTPUT_FOLDER: str = os.getenv("OUTPUT_FOLDER", "output")
    PROCESSED_FOLDER: str = os.getenv("PROCESSED_FOLDER", "Processed")
    
    # Folder Classification Settings
    INVOICE_PROCESS_FOLDER: str = os.getenv("INVOICE_PROCESS_FOLDER", "Invoice_process")
    SUMMARIZATION_FOLDER: str = os.getenv("SUMMARIZATION_FOLDER", "Summarization")
    
    # AWS Settings
    AWS_REGION: str = os.getenv("AWS_REGION", "ap-south-1")  # S3 bucket region
    BEDROCK_REGION: str = os.getenv("BEDROCK_REGION", "us-east-1")  # Bedrock region
    BEDROCK_MODEL_ID: str = os.getenv("BEDROCK_MODEL_ID", "us.anthropic.claude-opus-4-1-20250805-v1:0")
    S3_BUCKET_NAME: str = os.getenv("S3_BUCKET_NAME", "idp-automation")
    
    # Textract Settings
    TEXTRACT_MAX_RETRIES: int = int(os.getenv("TEXTRACT_MAX_RETRIES", "30"))
    TEXTRACT_WAIT_SECONDS: int = int(os.getenv("TEXTRACT_WAIT_SECONDS", "3"))
    
    # Processing Settings
    MAX_WORKERS: int = int(os.getenv("MAX_WORKERS", "4"))
    MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", "3"))
    FILE_WAIT_TIME: int = int(os.getenv("FILE_WAIT_TIME", "2"))
    QUEUE_TIMEOUT: int = int(os.getenv("QUEUE_TIMEOUT", "5"))
    SUPPORTED_EXTENSIONS: list = [".pdf", ".txt", ".docx"]
    MAX_TOKENS: int = int(os.getenv("MAX_TOKENS", "4000"))
    ANTHROPIC_VERSION: str = os.getenv("ANTHROPIC_VERSION", "bedrock-2023-05-31")
    
    # Email Settings
    EMAIL_CONFIG: dict = {
        'smtp_server': os.getenv("SMTP_SERVER", "smtp.gmail.com"),
        'smtp_port': int(os.getenv("SMTP_PORT", "587")),
        'sender_email': os.getenv("SENDER_EMAIL", "uniwareaitest@gmail.com"),
        'sender_password': os.getenv("SENDER_PASSWORD", "ywem uvbk fvbg yqzr"),
        'recipient_email': os.getenv("RECIPIENT_EMAIL", "srimathi.s@uniware.net")
    }

# Create a singleton settings instance
settings = Settings()
