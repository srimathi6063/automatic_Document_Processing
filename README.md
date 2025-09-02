# Document Processing Automation System

An intelligent document processing system that automatically processes documents using AWS Bedrock AI with **two distinct workflows**:

1. **Invoice Processing** - Extracts structured data from financial documents (invoices, purchase orders) and sends email notifications
2. **Summarization** - Creates comprehensive summaries of any document type

The system uses **folder-based classification** to automatically determine the appropriate workflow for each document.

## 🚀 Features

- **Dual Workflow System**: Supports both invoice processing and document summarization
- **Folder-Based Classification**: Automatically determines workflow based on upload location
- **Automatic File Monitoring**: Watches for new files in mounted S3 path (recursive monitoring)
- **AI-Powered Processing**: Uses AWS Bedrock Claude for intelligent data extraction and summarization
- **Multi-Format Support**: Handles PDF, DOCX, and TXT files
- **Concurrent Processing**: Processes multiple files simultaneously
- **Email Notifications**: Sends detailed notifications for invoice processing workflow
- **Structured Output**: Creates organized Excel files (invoice) or text summaries (summarization)
- **Error Handling**: Robust retry logic and error reporting

## 📋 Prerequisites

### 1. AWS Account & Bedrock Access
- AWS account with Bedrock service enabled
- IAM user/role with Bedrock permissions
- AWS credentials configured

### 2. Email Configuration
- Gmail account (or other SMTP server)
- App password for Gmail (if using 2FA)

### 3. Python Environment
- Python 3.7 or higher
- pip package manager

## 🛠️ Installation

### Step 1: Clone/Download the Project
```bash
# If using git
git clone <repository-url>
cd automation-implementation

# Or download and extract the files
```

### Step 2: Run Setup Script
```bash
python setup.py
```

This will:
- Install required packages
- Create necessary folders
- Check AWS and email configuration

### Step 3: Configure AWS Credentials
```bash
# Install AWS CLI (if not already installed)
# Download from: https://aws.amazon.com/cli/

# Configure credentials
aws configure
```

Enter your:
- AWS Access Key ID
- AWS Secret Access Key
- Default region (e.g., us-east-1)
- Default output format (json)

### Step 4: Configure Email Settings
Edit `config.py` and update:
```python
EMAIL_CONFIG = {
    'smtp_server': 'smtp.gmail.com',
    'smtp_port': 587,
    'sender_email': 'your-email@gmail.com',  # Your Gmail
    'sender_password': 'your-app-password',  # Gmail App Password
    'recipient_email': 'srimathi.s@uniware.net'
}
```

**For Gmail App Password:**
1. Enable 2-Factor Authentication
2. Go to Google Account Settings → Security
3. Generate App Password for "Mail"
4. Use this password in config.py

## 🚀 Usage

### Start the System
```bash
# New dual-workflow system
python document_processor.py

# Legacy single-workflow system (still supported)
python mail.py
```

The new system will:
1. Create workflow folders (`Invoice_process` and `Summarization`) if they don't exist
2. Monitor `C:\S3Mount` recursively for new files
3. Automatically classify files based on folder location
4. Process files using the appropriate workflow
5. Send email notifications (invoice processing only)
6. Create structured outputs (Excel for invoices, text for summaries)

### File Processing Workflows

#### Invoice Processing Workflow:
1. **Upload**: User uploads financial document to `C:\S3Mount\Invoice_process\`
2. **Detection**: System automatically detects new file
3. **Classification**: System identifies invoice processing workflow
4. **Extraction**: Text is extracted from document
5. **AI Processing**: AWS Bedrock extracts structured financial data
6. **Output**: Excel file created with multiple sheets (Document_Info, Line_Items, Raw_Text)
7. **Database**: Data stored in MySQL database
8. **Notification**: Email sent with summary and attachments
9. **Cleanup**: Original file moved to "Processed" folder

#### Summarization Workflow:
1. **Upload**: User uploads any document to `C:\S3Mount\Summarization\`
2. **Detection**: System automatically detects new file
3. **Classification**: System identifies summarization workflow
4. **Extraction**: Text is extracted from document
5. **AI Processing**: AWS Bedrock creates comprehensive summary
6. **Output**: Text file created with structured summary
7. **Cleanup**: Original file moved to "Processed" folder (no email notification)

## 📁 File Structure

```
Automation Implementation/
├── document_processor.py    # New main processing script with dual workflows
├── mail.py                  # Legacy processing script (single workflow)
├── config.py                # Configuration settings
├── setup.py                 # Setup and installation script
├── requirements.txt         # Python dependencies
├── README.md               # This file
├── WORKFLOW_CLASSIFICATION_GUIDE.md  # Detailed workflow guide
├── output/                 # Generated files (Excel + text summaries)
└── Processed/              # Processed original files
```

## 📁 S3Mount Folder Structure

```
C:\S3Mount\
├── Invoice_process\          # Invoice processing workflow
│   ├── invoice1.pdf
│   ├── po_document.docx
│   └── ...
└── Summarization\            # Summarization workflow
    ├── report1.pdf
    ├── document2.txt
    └── ...
```

## 📊 Output Formats

### Invoice Processing Output
The system creates Excel files with multiple sheets:

#### Document_Info Sheet
- Billing details (organization, address, contact)
- Shipping details
- Document identifiers (invoice number, dates)
- Financial summary (amounts, currency, taxes)

#### Line_Items Sheet
- Itemized list of products/services
- Quantities, unit prices, totals

#### Raw_Text Sheet
- Original extracted text for reference

### Summarization Output
The system creates structured text files with:

#### Document Overview
- Document type and purpose
- Key dates and identifiers
- Main parties involved

#### Key Information
- Important facts and figures
- Critical details and specifications
- Significant terms and conditions

#### Main Points
- Primary objectives or findings
- Key conclusions or outcomes
- Important recommendations

#### Additional Details
- Supporting information
- Context and background
- Related considerations

#### Summary
- Overall assessment
- Key takeaways
- Important implications

## 🔧 Configuration Options

Edit `config.py` to customize:

```python
# File paths
INPUT_FOLDER = r"C:\S3Mount"  # Monitor this folder
OUTPUT_FOLDER = "output"      # Excel files output
PROCESSED_FOLDER = "Processed" # Processed files

# AWS settings
AWS_REGION = "us-east-1"
BEDROCK_MODEL_ID = "anthropic.claude-3-sonnet-20240229-v1:0"

# Processing settings
MAX_WORKERS = 3        # Concurrent processors
MAX_RETRIES = 3        # Retry attempts
FILE_WAIT_TIME = 2     # Wait time for file completion
```

## 📧 Email Notifications

### Success Email Includes:
- File processing status
- Extracted data summary
- Excel file attachment
- Processing details

### Failure Email Includes:
- Error details
- Troubleshooting suggestions
- System logs reference

## 🐛 Troubleshooting

### Common Issues:

1. **AWS Credentials Error**
   ```
   ❌ Error calling Bedrock LLM: An error occurred (UnauthorizedOperation)
   ```
   **Solution**: Configure AWS credentials with `aws configure`

2. **Email Authentication Error**
   ```
   ❌ Failed to send email: (535, b'5.7.8 Username and Password not accepted')
   ```
   **Solution**: Use Gmail App Password, not regular password

3. **File Permission Error**
   ```
   ❌ Failed to process: [Errno 13] Permission denied
   ```
   **Solution**: Ensure file is not locked by another application

4. **Input Folder Not Found**
   ```
   ❌ Error: Input folder 'C:\S3Mount' does not exist!
   ```
   **Solution**: Create the folder or update INPUT_FOLDER in config.py

### Logs and Debugging:
- Check console output for detailed error messages
- Review generated Excel files for processing results
- Check email notifications for status updates

## 🔒 Security Considerations

- Store AWS credentials securely
- Use App Passwords for email (not regular passwords)
- Keep configuration files secure
- Monitor processed files for sensitive data

## 📈 Performance

- **Concurrent Processing**: Up to 3 files simultaneously
- **File Size**: Handles documents up to several MB
- **Processing Time**: 30-60 seconds per document (depending on size)
- **Memory Usage**: Minimal, processes files sequentially

## 🤝 Support

For issues or questions:
1. Check the troubleshooting section
2. Review console output for error messages
3. Verify AWS and email configuration
4. Ensure all prerequisites are met

## 📝 License

This project is for internal use at Uniwaresystems Pvt Ltd.

---

**Ready to process documents automatically! 🎉**
