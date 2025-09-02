import os
import time
import shutil
import json
import pandas as pd
import threading
from queue import Queue, Empty
from concurrent.futures import ThreadPoolExecutor, as_completed
import boto3
from botocore.config import Config
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import uuid
from datetime import datetime

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from PyPDF2 import PdfReader
from docx import Document
# Import centralized settings and logging
from configs.settings import settings
from utils.logging import logger

# Configuration from centralized settings
INPUT_FOLDER = settings.INPUT_FOLDER
OUTPUT_FOLDER = settings.OUTPUT_FOLDER
PROCESSED_FOLDER = settings.PROCESSED_FOLDER
INVOICE_PROCESS_FOLDER = settings.INVOICE_PROCESS_FOLDER
SUMMARIZATION_FOLDER = settings.SUMMARIZATION_FOLDER
AWS_REGION = settings.AWS_REGION  # S3 and Textract region (ap-south-1)
BEDROCK_REGION = settings.BEDROCK_REGION  # Bedrock region (us-east-1)
BEDROCK_MODEL_ID = settings.BEDROCK_MODEL_ID

# S3 Configuration
S3_BUCKET_NAME = settings.S3_BUCKET_NAME

# Initialize AWS Textract client with timeout configuration
textract = boto3.client(
    'textract', 
    region_name=AWS_REGION,
    config=Config(
        connect_timeout=60,
        read_timeout=120,
        retries={'max_attempts': 3}
    )
)

# Import database utilities
try:
    from utils.db_utils import insert_invoice_data, parse_llm_json_response, DatabaseError, ValidationError
    DB_AVAILABLE = True
    logger.info("✅ Database utilities imported successfully")
except ImportError as e:
    logger.warning(f"⚠️ Database utilities not available: {e}")
    DB_AVAILABLE = False

# LLM Extraction Prompt for Invoice Processing
INVOICE_EXTRACTION_PROMPT = """
You are an expert AI specialized in extracting structured data from diverse financial documents such as invoices or purchase orders.

Your Goal:
Extract all **explicitly mentioned** information from the given invoice or purchase order text and return a structured JSON. Do not guess or infer missing fields.

**Billing Details:**
- "billing_organization_name": Billed by, Vendor, Supplier, From:, Company Name
- "billing_address": Bill To, Billing Address, Supplier Address, Invoice Address
- "billing_contact_information": contact details, emails, names, etc.
- "billing_phone_number": contact phone of billing party
- "billing_gst_number": GSTIN, GST Number of billing party
- "shipping_organization_name": Shipped by, Ship To, To:, Company Name
- "shipping_address": Ship To, Shipping Address, Shipping To, Invoice Address
- "shipping_contact_information": contact details, emails, names, etc.
- "shipping_phone_number": contact phone of shipping party
- "shipping_gst_number": GSTIN, GST Number of shipping party
- "shipping_hsn_number": HSN Code of shipping party

**Document Identifiers:**
- "invoice_number": invoice no, document no, inv #
- "invoice_date": invoice date, issue date, billing date
- "due_date": due date, payment due
- "po_number": purchase order, PO #, order number
- "payment_terms": net 30, due in 15 days, etc.

**Financial Summary:**
- "currency": extract ₹, $, €, or currency code
- "subtotal": amount before tax or discount
- "discount": any applied discount
- "tax_amount": sum of GST/CGST/SGST/IGST/VAT/sales tax, etc.
- "total_amount": grand total / final payable

**Line Items:**
Extract details for all items with:
- "S.NO": serial number (starting from 1)
- "description": item/service name
- "quantity": number of units
- "unit_price": per unit cost
- "total_per_product": line total (qty × unit price)

----------------------------------------------------
📌 Data Extraction Rules:
----------------------------------------------------
1. Do not infer or guess. Mark as "NA" if not present.
2. Extract numeric values only from amounts (no currency symbols).
3. Maintain date formats as-is.
4. Combine multi-line addresses or names into single lines.
5. Sum all tax components into `tax_amount`.
6. Return structured JSON with ALL fields exactly as defined.

----------------------------------------------------
🎯 Output JSON Format:
----------------------------------------------------

{{
    "billing_organization_name": "",
    "billing_address": "",
    "billing_contact_information": "",
    "billing_phone_number": "",
    "billing_gst_number": "",
    "billing_hsn_number": "",
    "shipping_organization_name": "",
    "shipping_address": "",
    "shipping_contact_information": "",
    "shipping_phone_number": "",
    "shipping_gst_number": "",
    "shipping_hsn_number": "",
  "invoice_number": "",
  "invoice_date": "",
  "due_date": "",
  "po_number": "",
  "payment_terms": "",
  "delivery_date": "",
  "currency": "",
  "subtotal": "",
  "discount": "",
  "tax_amount": "",
  "total_amount": "",
  "terms_conditions": "",
  "notes": "",
  "line_items": [
    {{
      "S.NO": 1,
      "description": "",
      "quantity": "",
      "unit_price": "",
      "total_per_product": ""
    }}
  ]
}}

Invoice Text:
{extracted_text}

Respond only with the JSON above and nothing else.
"""

# LLM Summarization Prompt
SUMMARIZATION_PROMPT = """
You are an expert AI specialized in creating comprehensive, well-structured summaries of documents.

Your Goal:
Create a detailed, professional summary of the given document text that captures all key information, main points, and important details.

----------------------------------------------------
📌 Summarization Guidelines:
----------------------------------------------------
1. **Structure**: Organize the summary with clear sections and bullet points
2. **Completeness**: Include all important facts, figures, dates, names, and key points
3. **Clarity**: Use clear, professional language that's easy to understand
4. **Accuracy**: Maintain factual accuracy and preserve important details
5. **Length**: Create a comprehensive summary (aim for 20-30% of original length)
6. **Format**: Use proper formatting with sections, bullet points, and clear organization

----------------------------------------------------
🎯 Summary Structure:
----------------------------------------------------
**Document Overview**
- Document type and purpose
- Key dates and identifiers
- Main parties involved

**Key Information**
- Important facts and figures
- Critical details and specifications
- Significant terms and conditions

**Main Points**
- Primary objectives or findings
- Key conclusions or outcomes
- Important recommendations

**Additional Details**
- Supporting information
- Context and background
- Related considerations

**Summary**
- Overall assessment
- Key takeaways
- Important implications

Document Text:
{extracted_text}

Create a comprehensive, well-structured summary following the guidelines above.
"""

# LLM Summarization Prompt
SUMMARIZATION_PROMPT = """
You are an expert AI specialized in creating comprehensive, well-structured summaries of documents.

Your Goal:
Create a detailed, professional summary of the given document text that captures all key information, main points, and important details.

----------------------------------------------------
📌 Summarization Guidelines:
----------------------------------------------------
1. **Structure**: Organize the summary with clear sections and bullet points
2. **Completeness**: Include all important facts, figures, dates, names, and key points
3. **Clarity**: Use clear, professional language that's easy to understand
4. **Accuracy**: Maintain factual accuracy and preserve important details
5. **Length**: Create a comprehensive summary (aim for 20-30% of original length)
6. **Format**: Use proper formatting with sections, bullet points, and clear organization

----------------------------------------------------
🎯 Summary Structure:
----------------------------------------------------
**Document Overview**
- Document type and purpose
- Key dates and identifiers
- Main parties involved

**Key Information**
- Important facts and figures
- Critical details and specifications
- Significant terms and conditions

**Main Points**
- Primary objectives or findings
- Key conclusions or outcomes
- Important recommendations

**Additional Details**
- Supporting information
- Context and background
- Related considerations

**Summary**
- Overall assessment
- Key takeaways
- Important implications

Document Text:
{extracted_text}

Create a comprehensive, well-structured summary following the guidelines above.
"""

# Thread-safe queue for file processing
file_queue = Queue()
# Set to track files being processed to avoid duplicates
processing_files = set()
processing_lock = threading.Lock()

def determine_workflow_type(filepath):
    """Determine workflow type based on file location"""
    try:
        # Check if file is in a specific workflow folder
        if INVOICE_PROCESS_FOLDER in filepath:
            return "invoice"
        elif SUMMARIZATION_FOLDER in filepath:
            return "summarization"
        else:
            # Default to invoice processing for files in root S3Mount
            return "invoice"
    except Exception as e:
        logger.warning(f"⚠️ Could not determine workflow type for {filepath}: {e}")
        return "invoice"  # Default fallback

def extract_text_from_s3(bucket, key, max_retries=30, wait_seconds=3):
    """Extract text from S3 document using AWS Textract"""
    try:
        logger.info(f"⏳ [Textract] Starting async analysis for: {bucket}/{key}")
        
        # First, verify the S3 object exists and is accessible
        try:
            s3_client = boto3.client('s3', region_name=AWS_REGION)  # Use S3 region (ap-south-1)
            s3_client.head_object(Bucket=bucket, Key=key)
            logger.info(f"✅ S3 object verified: {bucket}/{key}")
        except Exception as s3_error:
            logger.error(f"❌ S3 object not accessible: {bucket}/{key} - {s3_error}")
            raise Exception(f"S3 object not accessible: {s3_error}")
        
        # Start Textract analysis
        response = textract.start_document_analysis(
            DocumentLocation={'S3Object': {'Bucket': bucket, 'Name': key}},
            FeatureTypes=['TABLES', 'FORMS']  # Added FORMS for better extraction
        )
        job_id = response['JobId']
        logger.info(f"🧑‍💻 Textract async job id: {job_id}")
        
        # Wait for completion with better error handling
        for attempt in range(max_retries):
            try:
                result = textract.get_document_analysis(JobId=job_id)
                status = result['JobStatus']
                logger.info(f"🔄 Attempt {attempt + 1}/{max_retries} - {status}")
                
                if status == 'SUCCEEDED':
                    logger.info(f"✅ Textract job completed successfully")
                    break
                elif status == 'FAILED':
                    error_message = result.get('StatusMessage', 'Unknown error')
                    raise Exception(f'Textract job failed: {error_message}')
                elif status == 'IN_PROGRESS':
                    time.sleep(wait_seconds)
                else:
                    logger.warning(f"⚠️ Unknown status: {status}")
                    time.sleep(wait_seconds)
                    
            except KeyboardInterrupt:
                logger.info("🛑 Textract processing interrupted by user")
                raise
            except Exception as e:
                if attempt == max_retries - 1:
                    raise
                logger.warning(f"⚠️ Attempt {attempt + 1} failed, retrying: {e}")
                time.sleep(wait_seconds)
        else:
            raise TimeoutError('Textract job timeout')

        # Extract all blocks
        all_blocks = []
        next_token = None
        while True:
            if next_token:
                result = textract.get_document_analysis(JobId=job_id, NextToken=next_token)
            else:
                result = textract.get_document_analysis(JobId=job_id)
            all_blocks.extend(result['Blocks'])
            next_token = result.get('NextToken')
            if not next_token:
                break

        extracted_parts = []

        # Extract lines as plain text for context
        for block in all_blocks:
            if block['BlockType'] == 'LINE':
                extracted_parts.append(block['Text'])

        # Extract tables by reconstructing full rows from CELL blocks
        table_cells_map = {}

        for block in all_blocks:
            if block['BlockType'] == 'CELL':
                table_id = block.get('EntityId', block.get('Id', 'default'))
                row_idx = block['RowIndex']
                col_idx = block['ColumnIndex']
                text = block.get('Text', '')
                if table_id not in table_cells_map:
                    table_cells_map[table_id] = {}
                table_cells_map[table_id][(row_idx, col_idx)] = text

        for table_id, cells in table_cells_map.items():
            max_row = max(r for r, c in cells.keys())
            max_col = max(c for r, c in cells.keys())
            for r in range(1, max_row + 1):
                row_values = [cells.get((r, c), '').strip() for c in range(1, max_col + 1)]
                # Skip rows where all cells are empty
                if any(row_values):
                    extracted_parts.append(" | ".join(row_values))

        final_text = "\n".join(extracted_parts)
        logger.info(f"✅ Textract extracted {len(final_text)} characters")
        
        # 💾 Save to extract.txt for debugging
        with open("extract.txt", "w", encoding="utf-8") as f:
            f.write(final_text.strip())
        logger.info("📁 Saved extracted text to extract.txt")
        return final_text.strip()

    except Exception as e:
        logger.error(f"❌ Textract extraction error: {e}")
        raise

def extract_text_from_file(filepath):
    """Extract text from various file types"""
    # Check if file exists
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")
    
    ext = os.path.splitext(filepath)[1].lower()
    
    # For PDF files, try Textract first, then fallback to PyPDF2
    if ext == ".pdf":
        try:
            # Check if file is in S3 mount (assuming S3 structure)
            if filepath.startswith(r"C:\S3Mount"):
                # For local files in S3Mount, upload to S3 and use Textract
                logger.info(f"📤 Local file detected, uploading to S3 for Textract processing: {filepath}")
                return upload_file_to_s3_and_extract(filepath, os.path.basename(filepath))
                    
        except Exception as e:
            logger.warning(f"⚠️ Textract failed, falling back to PyPDF2: {e}")
        
        # Fallback to PyPDF2
        logger.info(f"📄 Using PyPDF2 fallback for: {filepath}")
        reader = PdfReader(filepath)
        text = ""
        for page in reader.pages:
            text += page.extract_text()
        return text
    
    elif ext == ".txt":
        with open(filepath, "r", encoding="utf-8") as f:
            return f.read()
    elif ext == ".docx":
        doc = Document(filepath)
        return "\n".join([para.text for para in doc.paragraphs])
    else:
        raise ValueError(f"Unsupported file type: {ext}")

def upload_file_to_s3_and_extract(filepath, filename):
    """Upload local file to S3 and extract using Textract"""
    try:
        import uuid
        
        # Check if file exists before attempting upload
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"File not found: {filepath}")
        
        # Generate a unique key for S3
        file_extension = os.path.splitext(filename)[1]
        unique_key = f"temp-uploads/{uuid.uuid4()}{file_extension}"
        
        logger.info(f"📤 Uploading {filename} to S3: {S3_BUCKET_NAME}/{unique_key}")
        
        # Upload file to S3
        s3_client = boto3.client('s3', region_name=AWS_REGION)  # Use S3 region (ap-south-1)
        s3_client.upload_file(filepath, S3_BUCKET_NAME, unique_key)
        
        logger.info(f"✅ File uploaded successfully to S3")
        
        # Extract using Textract
        extracted_text = extract_text_from_s3(S3_BUCKET_NAME, unique_key)
        
        # Clean up - delete the temporary file from S3
        try:
            s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=unique_key)
            logger.info(f"🧹 Cleaned up temporary S3 file: {unique_key}")
        except Exception as cleanup_error:
            logger.warning(f"⚠️ Failed to cleanup S3 file: {cleanup_error}")
        
        return extracted_text
        
    except Exception as e:
        logger.error(f"❌ Failed to upload to S3 and extract: {e}")
        raise

def call_bedrock_llm(extracted_text, workflow_type="invoice"):
    """Call AWS Bedrock Claude model for document processing"""
    try:
        # Initialize Bedrock client with timeout configuration
        bedrock = boto3.client(
            service_name='bedrock-runtime',
            region_name=BEDROCK_REGION,  # Use Bedrock region (us-east-1)
            config=Config(
                connect_timeout=60,
                read_timeout=120,
                retries={'max_attempts': 3}
            )
        )
        
        # Choose prompt based on workflow type
        if workflow_type == "invoice":
            prompt = INVOICE_EXTRACTION_PROMPT.format(extracted_text=extracted_text)
        else:  # summarization
            prompt = SUMMARIZATION_PROMPT.format(extracted_text=extracted_text)
        
        # Prepare the request body for Claude Opus 4.1
        request_body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 4000,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        }
        
        # Call Bedrock
        response = bedrock.invoke_model(
            modelId=BEDROCK_MODEL_ID,
            contentType="application/json",
            accept="application/json",
            body=json.dumps(request_body)
        )
        
        # Parse response
        response_body = json.loads(response.get('body').read())
        content = response_body['content'][0]['text']
        
        if workflow_type == "invoice":
            # Try to extract JSON from response
            try:
                # Find JSON in the response
                start_idx = content.find('{')
                end_idx = content.rfind('}') + 1
                if start_idx != -1 and end_idx != 0:
                    json_str = content[start_idx:end_idx]
                    return json.loads(json_str)
                else:
                    raise ValueError("No JSON found in response")
            except json.JSONDecodeError as e:
                logger.error(f"❌ Failed to parse JSON from LLM response: {e}")
                logger.error(f"Raw response: {content}")
                return {"error": "Failed to parse LLM response", "raw_response": content}
        else:
            # For summarization, return the text directly
            return content
            
    except Exception as e:
        logger.error(f"❌ Error calling Bedrock LLM: {e}")
        return {"error": f"LLM processing failed: {str(e)}"}

def store_in_database(extracted_data, filename, filepath):
    """Store extracted data in MySQL database"""
    if not DB_AVAILABLE:
        logger.warning("⚠️ Database not available, skipping database storage")
        return False
    
    try:
        # Generate a unique submission ID
        submission_id = str(uuid.uuid4())
        
        # Parse the LLM response if it's a string
        if isinstance(extracted_data, str):
            parsed_data = parse_llm_json_response(extracted_data)
        elif isinstance(extracted_data, dict):
            parsed_data = extracted_data
        else:
            logger.error("❌ Invalid extracted data format for database storage")
            return False
        
        # Extract line items
        line_items = parsed_data.get('line_items', [])
        if isinstance(line_items, str):
            try:
                line_items = json.loads(line_items)
            except:
                line_items = []
        
        # Store in database
        success = insert_invoice_data(
            billing_organization_name=parsed_data.get('billing_organization_name', ''),
            billing_address=parsed_data.get('billing_address', ''),
            billing_contact_information=parsed_data.get('billing_contact_information', ''),
            billing_phone_number=parsed_data.get('billing_phone_number', ''),
            billing_gst_number=parsed_data.get('billing_gst_number', ''),
            billing_hsn_number=parsed_data.get('billing_hsn_number', ''),
            shipping_organization_name=parsed_data.get('shipping_organization_name', ''),
            shipping_address=parsed_data.get('shipping_address', ''),
            shipping_contact_information=parsed_data.get('shipping_contact_information', ''),
            shipping_phone_number=parsed_data.get('shipping_phone_number', ''),
            shipping_gst_number=parsed_data.get('shipping_gst_number', ''),
            shipping_hsn_number=parsed_data.get('shipping_hsn_number', ''),
            invoice_number=parsed_data.get('invoice_number', ''),
            invoice_date=parsed_data.get('invoice_date', ''),
            due_date=parsed_data.get('due_date', ''),
            po_number=parsed_data.get('po_number', ''),
            payment_terms=parsed_data.get('payment_terms', ''),
            delivery_date=parsed_data.get('delivery_date', ''),
            currency=parsed_data.get('currency', 'INR'),
            subtotal=parsed_data.get('subtotal', '0'),
            discount=parsed_data.get('discount', '0'),
            tax_amount=parsed_data.get('tax_amount', '0'),
            total_amount=parsed_data.get('total_amount', '0'),
            terms_conditions=parsed_data.get('terms_conditions', ''),
            notes=parsed_data.get('notes', ''),
            line_items=line_items,
            submission_id=submission_id,
            verification_status="VERIFIED",
            file_path=filepath
        )
        
        if success:
            logger.info(f"✅ Data stored in database with submission ID: {submission_id}")
            return True
        else:
            logger.error("❌ Failed to store data in database")
            return False
            
    except DatabaseError as e:
        logger.error(f"❌ Database error: {e}")
        return False
    except ValidationError as e:
        logger.error(f"❌ Validation error: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ Unexpected error storing in database: {e}")
        return False

def write_to_excel(extracted_data, filename):
    """Write processed structured data to Excel file"""
    try:
        if isinstance(extracted_data, dict) and "error" not in extracted_data:
            # Create Excel writer
            output_path = os.path.join(OUTPUT_FOLDER, filename + ".xlsx")
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                
                # Main document info
                main_data = []
                for key, value in extracted_data.items():
                    if key != "line_items":
                        main_data.append({"Field": key, "Value": value})
                
                main_df = pd.DataFrame(main_data)
                main_df.to_excel(writer, sheet_name='Document_Info', index=False)
                
                # Line items
                if "line_items" in extracted_data and extracted_data["line_items"]:
                    line_items_df = pd.DataFrame(extracted_data["line_items"])
                    line_items_df.to_excel(writer, sheet_name='Line_Items', index=False)
                
                # Raw extracted text (if available)
                if "raw_text" in extracted_data:
                    raw_df = pd.DataFrame({"Raw_Text": [extracted_data["raw_text"]]})
                    raw_df.to_excel(writer, sheet_name='Raw_Text', index=False)
            
            logger.info(f"✅ Created structured Excel file: {output_path}")
            return output_path
        else:
            # Fallback for errors or non-structured data
            error_data = {"Error": [str(extracted_data)]}
            df = pd.DataFrame(error_data)
            output_path = os.path.join(OUTPUT_FOLDER, filename + "_error.xlsx")
            df.to_excel(output_path, index=False)
            logger.warning(f"⚠️ Created error Excel file: {output_path}")
            return output_path
            
    except Exception as e:
        logger.error(f"❌ Error writing Excel file: {e}")
        # Create simple error file
        error_df = pd.DataFrame({"Error": [f"Failed to write Excel: {str(e)}"]})
        output_path = os.path.join(OUTPUT_FOLDER, filename + "_error.xlsx")
        error_df.to_excel(output_path, index=False)
        return output_path

def write_summary_to_file(summary_text, filename):
    """Write summary text to file"""
    try:
        text_path = os.path.join(OUTPUT_FOLDER, filename + "_summary.txt")
        
        # Handle case where summary_text might be a dict (error case)
        if isinstance(summary_text, dict):
            if "error" in summary_text:
                summary_content = f"Error: {summary_text['error']}"
            else:
                summary_content = str(summary_text)
        else:
            summary_content = str(summary_text)
        
        with open(text_path, "w", encoding="utf-8") as f:
            f.write("DOCUMENT SUMMARIZATION\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"Original File: {filename}\n")
            f.write(f"Processing Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 50 + "\n\n")
            f.write(summary_content)
            
        logger.info(f"📄 Summary file created: {text_path}")
        return text_path
        
    except Exception as e:
        logger.error(f"❌ Error writing summary file: {e}")
        return None

def send_mail(status, filename, workflow_type="invoice", user_email=None, excel_file_path=None, extracted_data=None, input_file_path=None, db_status=None, summary_file_path=None):
    """Send email notification about file processing status with input and output attachments"""
    try:
        # Use default recipient if none provided
        recipient = user_email or settings.EMAIL_CONFIG['recipient_email']
        
        # Create message
        msg = MIMEMultipart()
        msg['From'] = settings.EMAIL_CONFIG['sender_email']
        msg['To'] = recipient
        
        # Set subject based on workflow type
        if workflow_type == "summarization":
            msg['Subject'] = f"Document Summarization {status.upper()}: {filename}"
        else:
            msg['Subject'] = f"Document Processing {status.upper()}: {filename}"
        
        # Email body - Customized as requested
        if status.lower() == 'success':
            if workflow_type == "summarization":
                body = f"""Hi,

The document has been successfully summarized. Please find the input and output files attached for your reference.

📄 Processed File: {filename}
✅ Status: Successfully summarized with AI

📊 Summary Information:
• Document Type: Summary generated
• Processing Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
• Workflow: Document Summarization

The AI has created a comprehensive summary of your document with all key information, main points, and important details.

Thanks,
Uniware systems support team"""
            else:
                # Database status message
                db_status_msg = ""
                if db_status is not None:
                    if db_status:
                        db_status_msg = "✅ Database: Successfully stored in MySQL"
                    else:
                        db_status_msg = "⚠️ Database: Failed to store in MySQL (Excel file still available)"
                elif not DB_AVAILABLE:
                    db_status_msg = "ℹ️ Database: Not available (Excel file available)"
            
            body = f"""Hi,

The document has been successfully processed. Please find the input and output files attached for your reference.

📄 Processed File: {filename}
✅ Status: Successfully processed with AI extraction

📊 Extracted Data Summary:
• Invoice Number: {extracted_data.get('invoice_number', 'N/A') if extracted_data else 'N/A'}
• Billing Organization: {extracted_data.get('billing_organization_name', 'N/A') if extracted_data else 'N/A'}
• Total Amount: {extracted_data.get('total_amount', 'N/A') if extracted_data else 'N/A'} {extracted_data.get('currency', '') if extracted_data else ''}
• Invoice Date: {extracted_data.get('invoice_date', 'N/A') if extracted_data else 'N/A'}
• Line Items: {len(extracted_data.get('line_items', [])) if extracted_data else 0} items

💾 Storage Status:
{db_status_msg}

Thanks,
Uniware systems support team"""
        else:
            if workflow_type == "summarization":
                body = f"""Hi,

The document summarization failed. Please check the details below.

📄 File: {filename}
❌ Status: Summarization failed
🔍 Error: Please check the system logs for details

The document could not be summarized. This might be due to:
• Unsupported file format
• Corrupted file
• AI processing error
• System configuration issue

Please review the file and try again.

Thanks,
Uniware systems support team"""
            else:
                body = f"""Hi,

The document processing failed. Please check the details below.

📄 File: {filename}
❌ Status: Processing failed
🔍 Error: Please check the system logs for details

The document could not be processed. This might be due to:
• Unsupported file format
• Corrupted file
• AI processing error
• System configuration issue

Please review the file and try again.

Thanks,
Uniware systems support team"""
        
        msg.attach(MIMEText(body, 'plain'))
        
        # Attach input file (original document)
        if input_file_path and os.path.exists(input_file_path):
            try:
                with open(input_file_path, "rb") as attachment:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(attachment.read())
                
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename= "INPUT_{filename}"'
                )
                msg.attach(part)
                logger.info(f"📎 Attached input file: {filename}")
            except Exception as e:
                logger.warning(f"⚠️ Failed to attach input file: {e}")
        
        # Attach output file (Excel with extracted data or Summary text file)
        if status.lower() == 'success':
            if workflow_type == "summarization" and summary_file_path and os.path.exists(summary_file_path):
                try:
                    with open(summary_file_path, "rb") as attachment:
                        part = MIMEBase('application', 'octet-stream')
                        part.set_payload(attachment.read())
                    
                    encoders.encode_base64(part)
                    part.add_header(
                        'Content-Disposition',
                        f'attachment; filename= "OUTPUT_{os.path.basename(summary_file_path)}"'
                    )
                    msg.attach(part)
                    logger.info(f"📎 Attached summary file: {os.path.basename(summary_file_path)}")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to attach summary file: {e}")
            elif excel_file_path and os.path.exists(excel_file_path):
                try:
                    with open(excel_file_path, "rb") as attachment:
                        part = MIMEBase('application', 'octet-stream')
                        part.set_payload(attachment.read())
                    
                    encoders.encode_base64(part)
                    part.add_header(
                        'Content-Disposition',
                        f'attachment; filename= "OUTPUT_{os.path.basename(excel_file_path)}"'
                    )
                    msg.attach(part)
                    logger.info(f"📎 Attached output file: {os.path.basename(excel_file_path)}")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to attach output file: {e}")
        
        # Send email
        server = smtplib.SMTP(settings.EMAIL_CONFIG['smtp_server'], settings.EMAIL_CONFIG['smtp_port'])
        server.starttls()
        server.login(settings.EMAIL_CONFIG['sender_email'], settings.EMAIL_CONFIG['sender_password'])
        text = msg.as_string()
        server.sendmail(settings.EMAIL_CONFIG['sender_email'], recipient, text)
        server.quit()
        
        logger.info(f"📧 Email notification sent for {filename} ({status})")
        return True
        
    except Exception as e:
        logger.error(f"❌ Failed to send email for {filename}: {e}")
        return False

def process_single_file(filepath, filename, name_no_ext):
    """Process a single file with retry logic"""
    logger.info(f"🚀 Starting to process: {filename}")
    
    # Determine workflow type
    workflow_type = determine_workflow_type(filepath)
    logger.info(f"📋 Workflow type determined: {workflow_type}")
    
    max_retries = 3
    for attempt in range(max_retries):
        try:
            # Wait a bit for file to be fully written and released
            time.sleep(2)
            
            # Check if file still exists before processing
            if not os.path.exists(filepath):
                logger.warning(f"⚠️ File no longer exists: {filepath}")
                # Remove from processing set
                with processing_lock:
                    if filename in processing_files:
                        processing_files.remove(filename)
                return False
            
            # Extract text from file
            try:
                text = extract_text_from_file(filepath)
                logger.info(f"📄 Extracted text from {filename} ({len(text)} characters)")
            except Exception as extract_error:
                logger.warning(f"⚠️ Local extraction failed, trying S3 upload method: {extract_error}")
                # Try uploading to S3 and extracting with Textract
                try:
                    text = upload_file_to_s3_and_extract(filepath, filename)
                    logger.info(f"📄 Extracted text via S3 upload from {filename} ({len(text)} characters)")
                except FileNotFoundError as s3_file_error:
                    logger.error(f"❌ File not found during S3 upload: {s3_file_error}")
                    # Remove from processing set and return
                    with processing_lock:
                        if filename in processing_files:
                            processing_files.remove(filename)
                    return False
            
            # Process with AWS Bedrock LLM
            logger.info(f"🤖 Processing with AWS Bedrock LLM for {workflow_type} workflow...")
            llm_result = call_bedrock_llm(text, workflow_type)
            
            if workflow_type == "invoice":
                # Add raw text to result for reference
                if isinstance(llm_result, dict) and "error" not in llm_result:
                    llm_result["raw_text"] = text[:1000] + "..." if len(text) > 1000 else text
                
                logger.info(f"✅ LLM processing completed for {workflow_type} workflow")
                
                # Write to Excel
                excel_path = write_to_excel(llm_result, name_no_ext)
                
                # Store in MySQL database
                db_success = store_in_database(llm_result, filename, filepath)
                
                # Send success email with both input and output attachments (BEFORE moving the file)
                send_mail('success', filename, workflow_type, excel_file_path=excel_path, extracted_data=llm_result, input_file_path=filepath, db_status=db_success)
                
            else:  # summarization workflow
                logger.info(f"✅ LLM processing completed for {workflow_type} workflow")
                
                # Write summary to text file
                summary_path = write_summary_to_file(llm_result, name_no_ext)
                
                # Send success email with both input and output attachments (BEFORE moving the file)
                send_mail('success', filename, workflow_type, summary_file_path=summary_path, input_file_path=filepath)
            
            # Move file to processed folder (AFTER sending email)
            try:
                shutil.move(filepath, os.path.join(PROCESSED_FOLDER, filename))
                logger.info(f"📁 Moved {filename} to processed folder")
            except PermissionError:
                shutil.copy2(filepath, os.path.join(PROCESSED_FOLDER, filename))
                logger.info(f"📁 Copied {filename} to processed folder (could not move due to permissions)")
            
            logger.info(f"🎉 Successfully processed: {filename} using {workflow_type} workflow")
            
            # Clear workflow folders after successful processing
            clear_workflow_folders()
            
            return True
            
        except PermissionError as pe:
            if attempt < max_retries - 1:
                logger.warning(f"⚠️ Permission error on attempt {attempt + 1} for {filename}, retrying in 3 seconds...")
                time.sleep(3)
            else:
                logger.error(f"❌ Failed to process {filename} after {max_retries} attempts: {pe}")
                # Send failure email with input file attachment
                send_mail('fail', filename, workflow_type, input_file_path=filepath)
                # Remove from processing set
                with processing_lock:
                    if filename in processing_files:
                        processing_files.remove(filename)
                return False
        except Exception as e:
            logger.error(f"❌ Attempt {attempt + 1} failed for {filename}: {e}")
            if attempt == max_retries - 1:
                # Final attempt failed, send failure email
                send_mail('fail', filename, workflow_type, input_file_path=filepath)
                logger.error(f"💥 All retry attempts failed for {filename}")
                # Remove from processing set
                with processing_lock:
                    if filename in processing_files:
                        processing_files.remove(filename)
            return False
            time.sleep(2 ** attempt)  # Exponential backoff
    
    return False

def file_processor_worker():
    """Worker thread that processes files from the queue"""
    with ThreadPoolExecutor(max_workers=settings.MAX_WORKERS) as executor:
        while True:
            try:
                # Get file info from queue
                file_info = file_queue.get(timeout=1)
                if file_info is None:  # Shutdown signal
                    break
                
                filepath, filename, name_no_ext = file_info
                
                # Submit task to thread pool
                future = executor.submit(process_single_file, filepath, filename, name_no_ext)
                
                # Wait for completion and handle result
                try:
                    success = future.result(timeout=300)  # 5 minute timeout
                    if success:
                        logger.info(f"🎉 File {filename} completed successfully")
                    else:
                        logger.error(f"💥 File {filename} failed to process")
                except Exception as e:
                    logger.error(f"💥 Exception in processing {filename}: {e}")
                
                # Mark task as done
                file_queue.task_done()
                
            except Empty:
                # Queue timeout - this is normal when no files are being processed
                continue
            except Exception as e:
                    logger.error(f"Worker thread error: {e}")

class ConcurrentWatcher(FileSystemEventHandler):
    def on_created(self, event):
        if not event.is_directory and any(event.src_path.lower().endswith(ext) for ext in settings.SUPPORTED_EXTENSIONS):
            try:
                filepath = event.src_path
                filename = os.path.basename(filepath)
                name_no_ext = os.path.splitext(filename)[0]
                
                # Wait a moment for file to be fully written
                time.sleep(1)
                
                # Check if file exists and is accessible
                if not os.path.exists(filepath):
                    logger.warning(f"⚠️ File {filename} was detected but no longer exists, skipping...")
                    return
                
                # Check if file is already being processed
                with processing_lock:
                    if filename in processing_files:
                        logger.warning(f"⚠️ File {filename} is already being processed, skipping...")
                        return
                    processing_files.add(filename)
                
                logger.info(f"📁 Detected new file: {filename}")
                
                # Add to processing queue
                file_queue.put((filepath, filename, name_no_ext))
                logger.info(f"📋 Added {filename} to processing queue (Queue size: {file_queue.qsize()})")
                
            except Exception as e:
                logger.error(f"❌ Error handling file creation event: {e}")

def cleanup_processing_files():
    """Clean up the processing files set"""
    with processing_lock:
        processing_files.clear()

def clear_workflow_folders():
    """Clear files from workflow folders after processing (don't delete folders)"""
    try:
        # Clear Invoice_process folder
        invoice_folder = os.path.join(INPUT_FOLDER, INVOICE_PROCESS_FOLDER)
        if os.path.exists(invoice_folder):
            for filename in os.listdir(invoice_folder):
                file_path = os.path.join(invoice_folder, filename)
                try:
                    if os.path.isfile(file_path):
                        os.remove(file_path)
                        logger.info(f"🧹 Cleared file from Invoice_process: {filename}")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to clear file {filename}: {e}")
        
        # Clear Summarization folder
        summarization_folder = os.path.join(INPUT_FOLDER, SUMMARIZATION_FOLDER)
        if os.path.exists(summarization_folder):
            for filename in os.listdir(summarization_folder):
                file_path = os.path.join(summarization_folder, filename)
                try:
                    if os.path.isfile(file_path):
                        os.remove(file_path)
                        logger.info(f"🧹 Cleared file from Summarization: {filename}")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to clear file {filename}: {e}")
        
        logger.info("✅ Workflow folders cleared successfully")
        
    except Exception as e:
        logger.error(f"❌ Error clearing workflow folders: {e}")

if __name__ == "__main__":
    # Check if input folder exists
    if not os.path.exists(INPUT_FOLDER):
        logger.error(f"❌ Error: Input folder '{INPUT_FOLDER}' does not exist!")
        logger.error("Please create the folder or check the path.")
        exit(1)
    
    # Create output and processed folders
    for folder in [OUTPUT_FOLDER, PROCESSED_FOLDER]:
        os.makedirs(folder, exist_ok=True)
        logger.info(f"📁 Created/verified folder: {folder}")
    
    # Create workflow-specific folders in S3Mount if they don't exist
    invoice_folder = os.path.join(INPUT_FOLDER, INVOICE_PROCESS_FOLDER)
    summarization_folder = os.path.join(INPUT_FOLDER, SUMMARIZATION_FOLDER)
    
    for folder in [invoice_folder, summarization_folder]:
        os.makedirs(folder, exist_ok=True)
        logger.info(f"📁 Created/verified workflow folder: {folder}")
    
    # Create temp-uploads folder in S3Mount for temporary processing
    temp_uploads_folder = os.path.join(INPUT_FOLDER, "temp-uploads")
    os.makedirs(temp_uploads_folder, exist_ok=True)
    logger.info(f"📁 Created/verified temp-uploads folder: {temp_uploads_folder}")
    
    # Start file processor worker thread
    worker_thread = threading.Thread(target=file_processor_worker, daemon=True)
    worker_thread.start()
    logger.info("🚀 Started concurrent file processor worker")
    
    # Set up file watcher
    event_handler = ConcurrentWatcher()
    observer = Observer()
    observer.schedule(event_handler, INPUT_FOLDER, recursive=True)
    observer.start()
    
    logger.info(f"👀 Monitoring '{INPUT_FOLDER}' for new files (recursive)...")
    logger.info(f"📁 Invoice processing folder: {invoice_folder}")
    logger.info(f"📁 Summarization folder: {summarization_folder}")
    logger.info(f"📁 Temp uploads folder: {temp_uploads_folder}")
    logger.info("💡 You can now upload multiple files simultaneously!")
    logger.info("🔧 Textract will be used for all PDF processing")
    logger.info("🧹 Workflow folders will be cleared after processing")
    logger.info(f"🔄 Files will be processed concurrently (up to {settings.MAX_WORKERS} at a time)")
    logger.info("⏹️ Press Ctrl+C to stop monitoring")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("\n🛑 Shutting down...")
        observer.stop()
        
        # Send shutdown signal to worker
        file_queue.put(None)
        
        # Wait for remaining tasks to complete with timeout
        print("⏳ Waiting for remaining tasks to complete...")
        try:
            # Wait for up to 30 seconds for tasks to complete
            import threading
            def timeout_join():
                file_queue.join()
            
            join_thread = threading.Thread(target=timeout_join)
            join_thread.daemon = True
            join_thread.start()
            join_thread.join(timeout=30)
            
            if join_thread.is_alive():
                print("⚠️ Some tasks may still be running, but shutting down anyway...")
            else:
                print("✅ All tasks completed successfully")
                
        except Exception as e:
            logger.warning(f"⚠️ Error during shutdown: {e}")
        
        # Clean up
        cleanup_processing_files()
        
    observer.join()
    print("✅ Shutdown complete!")
