# reh-ai-review

Medical procedure classification system using Claude via Amazon Bedrock.

## Overview

This program classifies medical CPT (Current Procedural Terminology) codes into service line categories using Claude AI. The system processes procedure descriptions and determines which medical service categories they belong to, supporting both focused and comprehensive assessment modes.

## Features

- **Multi-mode Assessment**: Choose between single-mode (1 API call per CPT) or multi-mode (1 API call per category per CPT)
- **Category System**: 7 primary medical service categories (Neurology, Nephrology, Urology, Pulmonology, General Surgery, Medical Orthopedics, Orthopedic Surgery) plus 20 legacy categories
- **Parallel Processing**: Concurrent API calls with configurable workers and rate limiting
- **Progress Saving**: Optional intermediate result saving for long-running jobs
- **S3 Integration**: Automatic input/output handling with branch-based organization
- **IAM Authentication**: Secure AWS Bedrock access using IAM roles
- **Robust Error Handling**: Exponential backoff retry logic for API throttling and service errors

## Architecture

### Core Files

- **`ai_review_aws.py`**: Main processing script with parallel execution and AWS Bedrock integration
- **`category_definition.py`**: Medical service category descriptions and configuration
- **`utils/logging_util.py`**: Comprehensive logging setup (file + console output)
- **`utils/output_s3_by_branch.py`**: Git-branch-aware S3 uploads for result organization

### Processing Modes

**Single Mode** (default):
- 1 API call per CPT code
- Assesses all categories simultaneously in one prompt
- ~7x faster than multi-mode
- Can optionally include all 28 categories (new + legacy)

**Multi Mode**:
- 1 API call per category per CPT code (7 calls per CPT)
- Assesses each category independently
- More granular control, higher API usage

## Usage

### Basic Examples

```bash
# Process 50 test records with single mode (default)
python ai_review_aws.py

# Process all records
python ai_review_aws.py --full-processing

# Use multi-mode assessment
python ai_review_aws.py --mode multi

# Enable progress saving for long runs
python ai_review_aws.py --full-processing --save-progress

# Comprehensive assessment with all 28 categories
python ai_review_aws.py --mode single --all-categories

# Compare single vs multi mode performance
python ai_review_aws.py --compare-modes
```

### Command Line Options

```
--records, -r           Number of records to process for testing (default: 50)
--max-workers, -w       Parallel workers (2-6 recommended for Bedrock, default: 4)
--full-processing, -f   Process all records instead of test subset
--request-delay         Delay between API submissions in seconds (default: 0.1)
--save-progress         Save intermediate results during processing
--mode                  Processing mode: 'single' or 'multi' (default: single)
--all-categories        Use all 28 categories in single mode (new + legacy)
--compare-modes         Run 100-record comparison test between modes
```

## Requirements

- Python 3.7+
- AWS credentials configured (IAM role or credentials file)
- Access to Amazon Bedrock with Claude 3.5 Sonnet
- Required packages: pandas, numpy, boto3

## Input Data

Reads from S3 bucket (`test-ssh-python`):
- `input/Consolidated Code list.xlsx`: Complete CPT code list
- `input/215_cpt_rollup_analyze.xlsx`: CPT rollup data with claim counts

## Output

Results saved to S3 with branch-based organization:
- Excel files with category likelihood columns (1 = likely, 0 = unlikely, None = failed)
- Comprehensive logging files
- Progress snapshots (if `--save-progress` enabled)

## Categories

### Primary Categories (1-7)
1. Neurology
2. Nephrology
3. Urology
4. Pulmonology
5. General Surgery
6. Medical Orthopedics
7. Orthopedic Surgery

### Legacy Categories (9-28)
Includes behavioral health, cardiac, cardiovascular, dental, diagnostic imaging, emergency care, eye care, health screenings, infusion center, oncology, podiatry, and therapy services.

## Performance

- Single mode: ~1 API call/second throughput
- Multi mode: ~1 CPT code/second throughput (7 API calls per code)
- Automatic retry with exponential backoff for throttling
- Configurable rate limiting to avoid connection limits

## Error Recovery

- Automatic retry logic for transient failures
- Partial result saving on interruption (Ctrl+C)
- Error recovery saves on unexpected failures
- Detailed logging for debugging

## Development

Built with AWS Bedrock, optimized for production medical coding workflows with comprehensive error handling and result tracking.
