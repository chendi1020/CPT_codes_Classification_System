import os
import pandas as pd
import boto3 
import json
import io
from datetime import datetime
from secret_config import Secret_access_key, Access_key_ID
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import logging
import argparse


# =================================================================
# LOGGING CONFIGURATION
# =================================================================

def setup_logging(log_level=logging.INFO):
    """
    Setup comprehensive logging with file output and console output
    """
    # Create logs directory if it doesn't exist
    os.makedirs('logs', exist_ok=True)
    
    # Generate timestamped log filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = f"logs/medical_coding_processing_{timestamp}.log"
    
    # Create logger
    logger = logging.getLogger('medical_coding')
    logger.setLevel(log_level)
    
    # Clear any existing handlers
    logger.handlers.clear()
    
    # Create formatters
    detailed_formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(funcName)-20s| %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    
    # File handler (detailed logging)
    file_handler = logging.FileHandler(log_filename, mode='w', encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(detailed_formatter)
    logger.addHandler(file_handler)
    
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(detailed_formatter)
    
    logger.addHandler(stream_handler)
    
 
    # Store log filename for later S3 upload
    logger.log_filename = log_filename
    
    logger.info("="*80)
    logger.info("MEDICAL CODING PROCESSING STARTED")
    logger.info("="*80)
    
    return logger

# Initialize logger
logger = setup_logging()


# read xlsx from S3
def read_xlsx_s3(object_key,bucket_name= "test-ssh-python"):
    s3 = boto3.client('s3')
    obj = s3.get_object(Bucket=bucket_name, Key=object_key)
    excel_data = obj['Body'].read()
    return io.BytesIO(excel_data)

# Initiate a bedrock session

bedrock_runtime = boto3.client("bedrock-runtime",
                               region_name = "us-east-1",
                               aws_access_key_id = Access_key_ID,
                               aws_secret_access_key = Secret_access_key)


def get_input_data():

    complete_list = pd.read_excel(read_xlsx_s3(object_key="input/Consolidated Code list.xlsx"), sheet_name="Consolidated Code List",
                    skiprows=27, header=0 )
    complete_list["CPT Code"] = complete_list["CPT Code"].astype(str).str.strip()
    review_list = pd.read_excel(read_xlsx_s3(object_key= "input/2025_R3_Hospital Outpatient Service Lines.xlsx"), sheet_name="R3")
    review_list["proc_code"] = review_list["proc_code"].astype(str).str.strip()

    complete_list_merge = complete_list.merge(review_list,left_on='CPT Code', right_on='proc_code', how='outer', indicator=True)

    complete_list_merge['_merge'].unique()

    t = complete_list_merge[(complete_list_merge['_merge']== 'right_only') & (complete_list_merge['Proc_desc'] != '# CODE NOT VALID IN 2025')].copy()
    logger.info(f"there are {len(t)} codes in the review list that are not in the complete list")

    input = complete_list_merge[(complete_list_merge['_merge']== 'left_only')]
    cols_keep = complete_list.columns.tolist() 
    input = input[cols_keep].copy()
    return input




system_prompt = """You are a medical coding assistant. Your task is to classify medical procedures based on their most appropriate service line, and return two pieces of information using the following JSON template: 
<json>
{
    "outpatient_classification": <string>,
    "multiple_outpatient_classification": <integer>
}
</json>

<outpatient_classification>
Given a CPT code and the long descriptions, assign the procedure to one of the following service lines. Assign procedures related to anesthesia or conscious sedation to "Other". If the procedure clearly belongs to more than one specialty, choose the most specific or most directly involved specialty.
1 = Outpatient General Surgery - a procedure performed by a general surgeon in an ambulatory surgery center setting or another outpatient type setting such as an outpatient clinic or hospital outpatient surgery area;
2 = Outpatient Orthopedic Surgery - a procedure performed by an orthopedic surgeon in an ambulatory surgery center setting or another outpatient type setting such as an outpatient clinic or hospital outpatient surgery area. Do not include anesthesia or conscious sedation codes. Example procedures may include arthroscopic surgeries and repairs, fractures and stress fractures, biopsy, casting,  ligament and tendon reconstruction, knee and hip replacement surgeries;
3 = Outpatient Sports Medicine - a procedure performed in an ambulatory outpatient clinic or hospital outpatient sports medicine setting by a physician, nurse practitioner, physician assistant, or appropriate specialty technician. Do not include any services identified as Orthopedic Surgery. Example procedures may include cortisone or corticosteroid injections, custom orthotics, kinesiotaping, shockwave therapy, splinting, regenerative therapies, strengthening and movement assessments;
4 = Outpatient Pulmonology - a procedure performed in the pulmonology services areas in an ambulatory outpatient clinic or hospital outpatient setting by a physician, nurse practitioner, physician assistant, or appropriate specialty technician; 
5 = Outpatient Urology - a procedure performed in the urology services areas in an ambulatory outpatient clinic or hospital outpatient setting by a physician, nurse practitioner, physician assistant, or appropriate specialty technician; 
6 = Outpatient Nephrology - a procedure performed in the nephrology services areas in an ambulatory outpatient clinic or hospital outpatient setting by a physician, nurse practitioner, physician assistant, or appropriate specialty technician; 
7 = Outpatient Neurology - a procedure performed in the neurology services areas in an ambulatory outpatient clinic or hospital outpatient setting by a physician, nurse practitioner, physician assistant, or appropriate specialty technician; 
8 = Other -  a procedure that does not clearly belong to any of the above service lines
</outpatient_classification>

<multiple_outpatient_classification>
Assign a 1 if the procedure clearly belong to more than one of the listed specialties other than "other", or 0 if it clearly belongs to only one service line.
</multiple_outpatient_classification>

"""




# function to run run_claude on each row of input file
def apply_run_claude(row):
    try:
        return run_claude_with_retry(row['CPT Code'],row['Long'])
    except Exception as e:
        logger.warning(f"Error: {e}")
        return (None, None)


def add_group(output,suffix):
    try:
        output[['outpatient_classification',
            'multiple_outpatient_classification']] = output.apply(apply_run_claude, axis=1, result_type='expand')

        today = datetime.now().strftime("%Y-%m-%d")
        output.to_excel( f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx", index=False)
        s3 = boto3.client('s3')
        s3.upload_file(f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx", "test-ssh-python", f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx")
    except Exception as e:
        logger.warning(f"Error during processing: {e}")
        today = datetime.now().strftime("%Y-%m-%d")
        s3.upload_file(f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx", "test-ssh-python", f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx")



# Enhanced run_claude with retry logic
def run_claude_with_retry(cpt_code, desc_long, max_retries=5):
    """Enhanced version of run_claude with retry logic and better error handling"""
    
    instructions = f"""Here is the CPT code: <cpt_code>{cpt_code}</cpt_code>. 
    Here is the long procedure description: <long_description>{desc_long}</long_description>.
    """

    messages = [
        {"role": "user", 
         "content": [{"text": instructions}]},
        {"role": "assistant", 
         "content": [{"text": "{"}] # initialize the JSON response to avoid preamble
        }]
    
    for attempt in range(max_retries):
        try:
            response = bedrock_runtime.converse(
                modelId="us.anthropic.claude-3-5-sonnet-20241022-v2:0",
                system=[{"text": system_prompt}],
                messages=messages,
                inferenceConfig={
                    "maxTokens": 1000,
                    "temperature": 0
                },
            )

            response_text = response['output']['message']['content'][0]['text']
            json_output = json.loads("{" + response_text.split("}", 1)[0] + "}")

            return json_output['outpatient_classification'], json_output['multiple_outpatient_classification']
            
        except Exception as e:
            error_str = str(e)
            
            # Handle specific AWS errors with longer delays
            if "ServiceUnavailableException" in error_str or "Too many connections" in error_str:
                wait_time = (2 ** attempt) + 2  # Exponential backoff starting at 3 seconds
                logger.warning(f"Connection limit hit for CPT {cpt_code}, attempt {attempt + 1}/{max_retries}. Waiting {wait_time}s...")
                time.sleep(wait_time)
            elif "ThrottlingException" in error_str or "TooManyRequestsException" in error_str:
                wait_time = (2 ** attempt) + 1  # Exponential backoff for throttling
                logger.warning(f"Throttling detected for CPT {cpt_code}, attempt {attempt + 1}/{max_retries}. Waiting {wait_time}s...")
                time.sleep(wait_time)
            else:
                # For other errors, shorter delay
                wait_time = 1 * (attempt + 1)
                logger.warning(f"Attempt {attempt + 1}/{max_retries} failed for CPT {cpt_code}: {e}")
                if attempt < max_retries - 1:
                    time.sleep(wait_time)
            
            if attempt == max_retries - 1:
                logger.error(f"All {max_retries} retries failed for CPT {cpt_code}. Final error: {e}")
                return (None, None)

def process_single_row(row_data):
    """Process a single row - thread-safe version"""
    index, cpt_code, desc_long = row_data
    try:
        result = run_claude_with_retry(cpt_code, desc_long)
        return index, result[0], result[1]
    except Exception as e:
        logger.warning(f"Error processing row {index}: {e}")
        return index, None, None

def apply_run_claude_parallel(df, max_workers=4, progress_interval=5, request_delay=0.1):
    """
    Parallel version of the apply_run_claude function with rate limiting
    
    Args:
        df: DataFrame 
        max_workers: Number of concurrent API calls (2-6 recommended for Bedrock)
        progress_interval: How often to show progress updates
        request_delay: Delay between submitting requests (seconds)
    
    Returns:
        Two lists: (outpatient_classification, multiple_outpatient_classification)
    """
    logger.info(f"Processing {len(df)} rows with {max_workers} parallel workers...")
    logger.info(f"Rate limiting: {request_delay}s delay between request submissions")
    
    # Reset the DataFrame index to ensure sequential indices starting from 0
    df_reset = df.reset_index(drop=True)
    
    # Prepare data for parallel processing using reset indices
    row_data = [(idx, row['CPT Code'], row['Long']) for idx, row in df_reset.iterrows()]
    
    # Initialize result arrays
    outpatient_results = [None] * len(df_reset)
    multiple_results = [None] * len(df_reset)
    
    start_time = time.time()
    completed = 0
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit tasks with delay to avoid overwhelming the service
        future_to_index = {}
        for i, data in enumerate(row_data):
            if i > 0 and request_delay > 0:
                time.sleep(request_delay)  # Rate limiting
            
            future = executor.submit(process_single_row, data)
            future_to_index[future] = data[0]
            
            # Log submission progress for large batches
            if len(row_data) > 20 and (i + 1) % 10 == 0:
                logger.info(f"Submitted {i + 1}/{len(row_data)} requests...")
        
        logger.info(f"All {len(row_data)} requests submitted. Processing...")
        
        # Collect results as they complete
        for future in as_completed(future_to_index):
            index, outpatient_class, multiple_class = future.result()
            
            # Store results in correct position
            if 0 <= index < len(outpatient_results):
                outpatient_results[index] = outpatient_class
                multiple_results[index] = multiple_class
            else:
                logger.error(f"Index {index} out of range for results list of length {len(outpatient_results)}")
            
            completed += 1
            
            # Show progress
            if completed % progress_interval == 0 or completed == len(df_reset):
                elapsed = time.time() - start_time
                rate = completed / elapsed if elapsed > 0 else 0
                remaining_time = (len(df_reset) - completed) / rate if rate > 0 else 0
                
                logger.info(f"Progress: {completed}/{len(df_reset)} ({completed/len(df_reset)*100:.1f}%) "
                      f"- Rate: {rate:.1f} calls/sec - ETA: {remaining_time:.0f}s")
    
    total_time = time.time() - start_time
    success_count = sum(1 for x in outpatient_results if x is not None)
    
    logger.info(f"Completed! {success_count}/{len(df_reset)} successful in {total_time:.1f}s "
          f"({len(df_reset)/total_time:.1f} rows/sec)")
    
    return outpatient_results, multiple_results


def add_group_parallel_simple(output, suffix, max_workers=4, request_delay=0.1):
    """
    Drop-in replacement for add_group function with parallel processing
    """
    # Initialize S3 client outside try block to avoid UnboundLocalError
    s3 = boto3.client('s3')
    
    try:
        logger.info(f"Starting parallel processing of {len(output)} medical codes...")
        
        # Use parallel processing instead of serial apply
        outpatient_class, multiple_class = apply_run_claude_parallel(
            output, max_workers=max_workers, request_delay=request_delay
        )
        
        # Add results to DataFrame
        output['outpatient_classification'] = outpatient_class
        output['multiple_outpatient_classification'] = multiple_class

        # Save and upload (same as the original code)
        today = datetime.now().strftime("%Y-%m-%d")
        filename = f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx"
        output.to_excel(filename, index=False)
        
        s3.upload_file(filename, "test-ssh-python", filename)
        
        logger.info(f"Successfully saved {filename} and uploaded to S3")
        
    except Exception as e:
        logger.warning(f"Error during processing: {e}")
        # Save partial results if there's an error
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            filename = f"procedure_service_line_group_AI_review_{today}_{suffix}_partial.xlsx"
            output.to_excel(filename, index=False)
            s3.upload_file(filename, "test-ssh-python", filename)
            logger.info(f"Saved partial results to {filename}")
        except Exception as save_error:
            logger.error(f"Failed to save partial results: {save_error}")


def test_run_parallel_simple(n_rcd=10, max_workers=4):
    """Parallel version of the test_run function"""
    starttime = datetime.now()
    
    # Use existing input DataFrame
    output = input.head(n_rcd).copy() 
    
    # Replace the serial apply with parallel version
    outpatient_class, multiple_class = apply_run_claude_parallel(output, max_workers=max_workers)
    
    output['outpatient_classification'] = outpatient_class
    output['multiple_outpatient_classification'] = multiple_class
    
    endtime = datetime.now()
    seconds = endtime - starttime
    logger.info(f"Parallel test run completed in: {seconds.total_seconds():.1f} seconds")
    
    return output



# QUICK PERFORMANCE TEST
def quick_comparison_test(input, n_records=5, max_workers=4):
    """Quick test to compare serial vs parallel performance"""
    
    test_df = input.head(n_records).copy()
    
    logger.info(f"=== Performance Comparison ({n_records} records) ===")
    
    # Serial version (original)
    logger.info("\n1. Serial processing:")
    start = time.time()
    serial_results = test_df.apply(apply_run_claude, axis=1, result_type='expand')
    serial_time = time.time() - start
    logger.info(f"Serial time: {serial_time:.2f} seconds")
    
    # Parallel version  
    logger.info(f"\n2. Parallel processing ({max_workers} workers):")
    start = time.time()
    parallel_results = apply_run_claude_parallel(test_df, max_workers=max_workers)
    parallel_time = time.time() - start
    logger.info(f"Parallel time: {parallel_time:.2f} seconds")
    
    # Calculate speedup
    speedup = serial_time / parallel_time if parallel_time > 0 else 0
    logger.info(f"\nSpeedup: {speedup:.2f}x faster with parallel processing")
    
    return speedup


def parse_arguments():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description='Medical Coding Processing with AWS Bedrock',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    parser.add_argument(
        '--records', '-r',
        type=int,
        default=50,
        help='Number of records to process for testing'
    )
    
    parser.add_argument(
        '--max-workers', '-w',
        type=int,
        default=4,
        help='Maximum number of parallel workers for API calls (recommended: 2-6 for Bedrock)'
    )
    
    parser.add_argument(
        '--comparison-test', '-c',
        action='store_true',
        help='Run performance comparison test between serial and parallel processing'
    )
    
    parser.add_argument(
        '--full-processing', '-f',
        action='store_true',
        default=False,
        help='Process all records (not just the test subset). Default: False - processes only test records'
    )
    
    parser.add_argument(
        '--request-delay',
        type=float,
        default=0.1,
        help='Delay between API request submissions in seconds (helps avoid connection limits)'
    )
    
    return parser.parse_args()


if __name__ == "__main__":
    # Parse command line arguments
    args = parse_arguments()
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    logger.info(f"Configuration: records={args.records}, max_workers={args.max_workers}, request_delay={args.request_delay}s")
    
    # Load input data
    input_df = get_input_data()
    logger.info(f"Total records available: {len(input_df)}")
    
    # Run comparison test if requested
    if args.comparison_test:
        quick_comparison_test(input_df, args.records, args.max_workers)
    
    # Process records
    if args.full_processing:
        logger.info("Processing ALL records...")
        add_group_parallel_simple(
            input_df, 
            "parallel_aws_full", 
            max_workers=args.max_workers,
            request_delay=args.request_delay
        )
    else:
        logger.info(f"Processing {args.records} records for testing...")
        add_group_parallel_simple(
            input_df.head(args.records).copy(), 
            f"parallel_aws_test_{args.records}", 
            max_workers=args.max_workers,
            request_delay=args.request_delay
        )
    
    # Upload log file
    s3_log_key = f"logs/medical_coding_processing_{timestamp}.log"
    logger.info(f"Uploading log file to S3: s3://test-ssh-python/{s3_log_key}")
    s3 = boto3.client('s3')
    s3.upload_file(logger.log_filename, "test-ssh-python", s3_log_key)