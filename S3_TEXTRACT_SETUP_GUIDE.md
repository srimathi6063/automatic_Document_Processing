# S3 and Textract Setup Guide

## Overview
This guide will help you set up AWS S3 and Textract for optimal document processing in your automation system.

## Prerequisites
- AWS Account with appropriate permissions
- AWS CLI configured with credentials
- Python environment with boto3 installed

## Step 1: Create S3 Bucket

### 1.1 Create the S3 Bucket
```bash
aws s3 mb s3://idp-automation --region ap-south-1
```

### 1.2 Configure Bucket Settings
```bash
# Enable versioning (optional but recommended)
aws s3api put-bucket-versioning --bucket idp-automation --versioning-configuration Status=Enabled

# Configure lifecycle policy for temp files
aws s3api put-bucket-lifecycle-configuration --bucket idp-automation --lifecycle-configuration '{
  "Rules": [
    {
      "ID": "DeleteTempFiles",
      "Status": "Enabled",
      "Filter": {
        "Prefix": "temp-uploads/"
      },
      "Expiration": {
        "Days": 1
      }
    }
  ]
}'
```

## Step 2: Configure IAM Permissions

### 2.1 Create IAM Policy for Textract and S3
Create a file named `textract-s3-policy.json`:

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "textract:StartDocumentAnalysis",
                "textract:GetDocumentAnalysis",
                "textract:StartDocumentTextDetection",
                "textract:GetDocumentTextDetection"
            ],
            "Resource": "*"
        },
        {
            "Effect": "Allow",
            "Action": [
                "s3:GetObject",
                "s3:PutObject",
                "s3:DeleteObject",
                "s3:ListBucket"
            ],
            "Resource": [
                "arn:aws:s3:::idp-automation",
                "arn:aws:s3:::idp-automation/*"
            ]
        },
        {
            "Effect": "Allow",
            "Action": [
                "s3:GetObject"
            ],
            "Resource": "arn:aws:s3:::idp-automation/*"
        }
    ]
}
```

### 2.2 Create and Attach the Policy
```bash
# Create the policy
aws iam create-policy --policy-name DocumentProcessingPolicy --policy-document file://textract-s3-policy.json

# Attach to your user or role
aws iam attach-user-policy --user-name YOUR_USERNAME --policy-arn arn:aws:iam::YOUR_ACCOUNT_ID:policy/DocumentProcessingPolicy
```

## Step 3: Update Configuration

### 3.1 Update Environment Variables
Add these to your `.env` file or environment:

```bash
# AWS Configuration
AWS_REGION=ap-south-1
BEDROCK_REGION=us-east-1
S3_BUCKET_NAME=idp-automation

# Optional: Set AWS credentials if not using IAM roles
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
```

### 3.2 Update Settings
In `configs/settings.py`, the S3 bucket name should be automatically picked up from environment variables.

## Step 4: Test the Setup

### 4.1 Test S3 Access
```python
import boto3

s3 = boto3.client('s3')
try:
    s3.head_bucket(Bucket='idp-automation')
    print("✅ S3 bucket access successful")
except Exception as e:
    print(f"❌ S3 bucket access failed: {e}")
```

### 4.2 Test Textract Access
```python
import boto3

textract = boto3.client('textract')
try:
    # This will test if Textract is accessible
    response = textract.list_document_analysis_jobs()
    print("✅ Textract access successful")
except Exception as e:
    print(f"❌ Textract access failed: {e}")
```

## Step 5: Folder Structure

### 5.1 Create Workflow Folders in S3
```bash
# Create workflow folders
aws s3 mkdir s3://idp-automation/Invoice_process
aws s3 mkdir s3://idp-automation/Summarization
aws s3 mkdir s3://idp-automation/temp-uploads
```

### 5.2 Local S3Mount Structure
Your local `C:\S3Mount` folder should mirror the S3 structure:

```
C:\S3Mount\
├── Invoice_process\
├── Summarization\
└── temp-uploads\
```

## Troubleshooting

### Common Issues

#### 1. S3 Access Denied
- Check IAM permissions
- Verify bucket name and region
- Ensure credentials are properly configured

#### 2. Textract Job Fails
- Check if the document format is supported
- Verify the S3 object exists and is accessible
- Check Textract service limits

#### 3. Timeout Issues
- The system now has improved timeout handling
- Check network connectivity to AWS services

### Debug Commands

#### Check S3 Object
```bash
aws s3 ls s3://idp-automation/Invoice_process/
```

#### Check Textract Jobs
```bash
aws textract list-document-analysis-jobs
```

#### Monitor CloudWatch Logs
```bash
aws logs describe-log-groups --log-group-name-prefix /aws/textract
```

## Performance Optimization

### 1. Textract Settings
- Use `TABLES` and `FORMS` features for better extraction
- Configure appropriate timeouts
- Use async processing for large documents

### 2. S3 Optimization
- Use temp-uploads folder for temporary processing
- Implement automatic cleanup
- Use appropriate storage classes

### 3. Error Handling
- Implement retry logic with exponential backoff
- Use fallback to PyPDF2 when Textract fails
- Log all errors for debugging

## Security Best Practices

### 1. IAM Least Privilege
- Only grant necessary permissions
- Use IAM roles instead of access keys when possible
- Regularly rotate credentials

### 2. S3 Security
- Enable bucket encryption
- Use bucket policies to restrict access
- Enable access logging

### 3. Data Protection
- Implement automatic cleanup of temporary files
- Use secure file transfer methods
- Monitor access patterns

## Cost Optimization

### 1. Textract Pricing
- Textract charges per page processed
- Use appropriate feature types
- Monitor usage with CloudWatch

### 2. S3 Costs
- Use lifecycle policies to delete temp files
- Choose appropriate storage classes
- Monitor data transfer costs

## Support

If you encounter issues:
1. Check AWS CloudWatch logs
2. Verify IAM permissions
3. Test with AWS CLI commands
4. Review the error messages in the application logs

## Next Steps

After setup:
1. Test with sample documents
2. Monitor performance and costs
3. Adjust settings based on your needs
4. Set up monitoring and alerting
