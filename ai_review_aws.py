import os
import pandas as pd
import numpy as np
import boto3 
import json
import io
from datetime import datetime
from secret_config import Secret_access_key, Access_key_ID
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import logging
import argparse
from category_definition import get_single_mode_category_text, CATEGORY_DESCRIPTIONS, CATEGORY_NAMES, CATEGORY_DESCRIPTIONS_OLD, CATEGORY_NAMES_OLD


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


# =================================================================
# AWS CONFIGURATION
# =================================================================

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


# =================================================================
# DATA LOADING
# =================================================================

def get_input_data():
    """
    Load and filter input data, excluding records based on specific criteria:
    1. Codes present in only one file but not the other
    2. Codes with claim count of 0, missing, or 'Masked'
    
    Returns filtered DataFrame with detailed logging of exclusions
    """
    logger.info("=== LOADING AND FILTERING INPUT DATA ===")
    
    # Load complete list
    logger.info("Loading Consolidated Code List...")
    complete_list = pd.read_excel(read_xlsx_s3(object_key="input/Consolidated Code list.xlsx"), sheet_name="Consolidated Code List",
                    skiprows=27, header=0 )
    complete_list["CPT Code"] = complete_list["CPT Code"].astype(str).str.strip()
    logger.info(f"Loaded {len(complete_list)} records from Consolidated Code List")
    
    # Load CPT rollup data  
    logger.info("Loading CPT rollup data...")
    cpt_rollup = pd.read_excel(read_xlsx_s3(object_key="input/215_cpt_rollup_analyze.xlsx"), sheet_name="cp_ffs")
    cpt_rollup["HCPCS_CD"] = cpt_rollup["HCPCS_CD"].astype(str).str.strip()
    logger.info(f"Loaded {len(cpt_rollup)} records from CPT rollup data")
    cpt_rollup = cpt_rollup[cpt_rollup['in_sl_file'] == 0] # Filter to only CPT codes that aren't already assigned to one of the 'old' SLs
    logger.info(f"{len(cpt_rollup)} records remain after filtering out codes already in old SLs")
    
    # Merge datasets with indicator to track source
    logger.info("Merging datasets...")
    complete_list_merge = complete_list.merge(cpt_rollup, left_on='CPT Code', right_on='HCPCS_CD', how='outer', indicator=True)
    logger.info(f"Merged dataset contains {len(complete_list_merge)} total records")
    
    # Initialize exclusion tracking
    exclusion_counts = {
        'only_in_complete_list': 0,
        'only_in_cpt_rollup': 0, 
        'zero_claim_count': 0,
        'low_claim_count': 0,
        'missing_claim_count': 0,
        'masked_claim_count': 0
    }
    
    excluded_codes = {
        'only_in_complete_list': [],
        'only_in_cpt_rollup': [],
        'zero_claim_count': [],
        'low_claim_count': [],
        'missing_claim_count': [], 
        'masked_claim_count': []
    }
  
    # Identify codes only in complete list (left_only)
    only_complete = complete_list_merge[complete_list_merge['_merge'] == 'left_only']
    exclusion_counts['only_in_complete_list'] = len(only_complete)
    excluded_codes['only_in_complete_list'] = only_complete['CPT Code'].tolist()
    
    # Identify codes only in CPT rollup (right_only) 
    only_rollup = complete_list_merge[complete_list_merge['_merge'] == 'right_only']
    exclusion_counts['only_in_cpt_rollup'] = len(only_rollup)
    excluded_codes['only_in_cpt_rollup'] = only_rollup['HCPCS_CD'].tolist()
    
    logger.info(f"\nCodes present in only one file:")
    logger.info(f"  - Only in Complete List: {exclusion_counts['only_in_complete_list']} codes")
    logger.info(f"  - Only in CPT Rollup: {exclusion_counts['only_in_cpt_rollup']} codes")
    
    # Start with records that exist in both files (both)
    logger.info("\n=== FILTERING RECORDS ===")
    valid_records = complete_list_merge[complete_list_merge['_merge'] == 'both'].copy()
    logger.info(f"Records present in both files: {len(valid_records)}")
        
        
    # Check for zero claim counts
    zero_claims = valid_records[valid_records["n_claims"] == 0]
    exclusion_counts['zero_claim_count'] = len(zero_claims)
    excluded_codes['zero_claim_count'] = zero_claims['CPT Code'].unique().tolist()

    # Check for low claim counts
    # Create new dataframe consisting of only numeric 'n_claims' rows
    num_claims = valid_records[
        (valid_records["n_claims"].astype(str).str.upper() != "MASKED") &
        (valid_records["n_claims"].notna())
    ]
    # Convert numeric values that look like string ('1,234') to numeric, remove more potential NAs and
    # convert to int
    num_claims["n_claims"] = (
        num_claims["n_claims"]
        .astype(str)
        .str.replace(",", "")
        .replace("", np.nan)  # Replace empty strings with NaN
        .dropna()             # Drop any remaining NaNs
        .astype(int)
    )
    low_claims = num_claims[(num_claims["n_claims"] > 10) & (num_claims["n_claims"] < 50)]
    exclusion_counts['low_claim_count'] = len(low_claims)
    excluded_codes['low_claim_count'] = low_claims['CPT Code'].unique().tolist()

    # Check for missing claim counts (NaN, None, empty)
    missing_claims = valid_records[valid_records["n_claims"].isna()]
    exclusion_counts['missing_claim_count'] = len(missing_claims)
    excluded_codes['missing_claim_count'] = missing_claims['CPT Code'].unique().tolist()
        
    # Check for 'Masked' values (convert to string first to handle mixed types)
    masked_claims = valid_records[valid_records["n_claims"].astype(str).str.upper() == 'MASKED']
    exclusion_counts['masked_claim_count'] = len(masked_claims)
    excluded_codes['masked_claim_count'] = masked_claims['CPT Code'].unique().tolist()
        
    # Filter out most exclusion criteria
    final_records = valid_records[
            (valid_records["n_claims"] != 0) &
            (~valid_records["n_claims"].isna()) & 
            (valid_records["n_claims"].astype(str).str.upper() != 'MASKED')].copy()

    # Filter out 'low claims' exclusion criteria
    final_records["n_claims"] = (
        final_records["n_claims"].astype(str)
        .str.replace(",", "")
        .replace("", np.nan)  # Replace empty strings with NaN
        .dropna()             # Drop any remaining NaNs
        .astype(int)
    )
    final_records = final_records[final_records["n_claims"] >= 50]

    # Keep only original complete_list columns
    cols_keep = complete_list.columns.tolist()
    final_records = final_records[cols_keep].copy()
    
    # Log exclusion summary
    logger.info("\n=== EXCLUSION SUMMARY ===")
    total_excluded = sum(exclusion_counts.values())
    logger.info(f"Total records excluded: {total_excluded}")
    
    for reason, count in exclusion_counts.items():
        if count > 0:
            logger.info(f"  - {reason.replace('_', ' ').title()}: {count} records")
    
    logger.info(f"Final dataset: {len(final_records)} records")
    logger.info(f"Exclusion rate: {(total_excluded / len(complete_list_merge)) * 100:.1f}%")
    
    # Log detailed code lists for records present in only one file
    if excluded_codes['only_in_complete_list']:
        logger.info(f"\nCPT codes only in Complete List ({len(excluded_codes['only_in_complete_list'])} codes):")
        code_lst = excluded_codes['only_in_complete_list']
        logger.info(f"  {','.join(code_lst)}")
       
    if excluded_codes['only_in_cpt_rollup']:
        logger.info(f"\nCPT codes only in CPT Rollup ({len(excluded_codes['only_in_cpt_rollup'])} codes):")
        code_lst = excluded_codes['only_in_cpt_rollup']
        logger.info(f"  {','.join(code_lst)}")
   
          
    logger.info("\n=== DATA LOADING COMPLETE ===")
    return final_records


# =================================================================
# CATEGORY PROMPTS AND CONFIGURATION
# =================================================================

def get_category_prompt(category_num):
    """Get the system prompt for a specific category likelihood assessment"""
    
    base_prompt = """You are a medical coding assistant. Your task is to assess whether a medical procedure is likely to belong to a specific service line category. 

        Given a CPT code and its long description, determine if the procedure is likely to belong to the specified category below. Return your assessment using this JSON template:

        <json>
        {
            "is_likely": <boolean>
        }
        </json>

        <is_likely>
        Return True if the procedure is likely to belong to this category, False if it is not likely to belong to this category.
        </is_likely>

    """    
    return base_prompt + CATEGORY_DESCRIPTIONS[category_num]


# Updated system prompts for each category
category_prompts = {i: get_category_prompt(i) for i in range(1, 8)}

# Category names for column headers (simplified to just likelihood)
category_names = CATEGORY_NAMES

# Single mode system prompt for multi-category classification in one API call
def get_single_mode_prompt(use_all_categories=False):
    """Get the system prompt for single mode classification"""
    if use_all_categories:
        # Combine both old and new category names for comprehensive assessment
        combined_names = {**CATEGORY_NAMES, **CATEGORY_NAMES_OLD}
        category_fields = ",\n    ".join([f'"{name}": <boolean>' for name in combined_names.values()])
        
        return f"""You are a medical coding assistant. Your task is to assess whether a medical procedure belongs to multiple service line categories simultaneously, and return your assessment using the following JSON template:

<json>
{{
    {category_fields},
    "other_classification": <boolean>,
    "multiple_outpatient_classification": <boolean>
}}
</json>

IMPORTANT: A procedure can belong to MULTIPLE categories. Mark ALL applicable categories as true. If none of the specific categories apply, mark other_classification as true.

{get_single_mode_category_text(combine_old=True)}

Instructions:
- Mark likely_[category] as true if the procedure is likely to belong to that category
- Mark other_classification as true ONLY if none of the {len(combined_names)} specific categories apply
- Mark multiple_outpatient_classification as true if more than one category is marked as true (excluding other_classification)
- A procedure can belong to multiple categories - this is expected and should be marked accordingly
"""
    else:
        return f"""You are a medical coding assistant. Your task is to assess whether a medical procedure belongs to multiple service line categories simultaneously, and return your assessment using the following JSON template:

<json>
{{
    "likely_neurology": <boolean>,
    "likely_nephrology": <boolean>,
    "likely_urology": <boolean>, 
    "likely_pulmonology": <boolean>,
    "likely_general_surgery": <boolean>,
    "likely_medical_orthopedics": <boolean>,
    "likely_orthopedic_surgery": <boolean>,
    "other_classification": <boolean>,
    "multiple_outpatient_classification": <boolean>
}}
</json>

IMPORTANT: A procedure can belong to MULTIPLE categories. Mark ALL applicable categories as true. If none of the specific categories apply, mark other_classification as true.

{get_single_mode_category_text()}

Instructions:
- Mark likely_[category] as true if the procedure is likely to belong to that category
- Mark other_classification as true ONLY if none of the 8 specific categories apply
- Mark multiple_outpatient_classification as true if more than one category is marked as true (excluding other_classification)
- A procedure can belong to multiple categories - this is expected and should be marked accordingly
"""


# =================================================================
# CORE ASSESSMENT FUNCTIONS
# =================================================================

def run_claude_category_assessment(cpt_code, desc_long, category_num, max_retries=5):
    """
    Enhanced version of run_claude for category likelihood assessment
    
    Args:
        cpt_code (str): The CPT code to assess
        desc_long (str): The long description of the procedure
        category_num (int): The category number (1-8) to assess against
        max_retries (int): Maximum number of retry attempts
    
    Returns:
        bool or None: True if likely to belong to category, False if not, None if failed
    """
    
    logger.debug(f"Assessing CPT {cpt_code} for category {category_num}")
    
    instructions = f"""Here is the CPT code: <cpt_code>{cpt_code}</cpt_code>. 
    Here is the long procedure description: <long_description>{desc_long}</long_description>.
    
    Assess whether this procedure is likely to belong to the specified category.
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
                system=[{"text": category_prompts[category_num]}],
                messages=messages,
                inferenceConfig={
                    "maxTokens": 1000,
                    "temperature": 0
                },
            )

            response_text = response['output']['message']['content'][0]['text']
            json_output = json.loads("{" + response_text.split("}", 1)[0] + "}")

            result = json_output['is_likely']
            logger.debug(f"CPT {cpt_code} category {category_num}: {result}")
            return result
            
        except Exception as e:
            error_str = str(e)
            
            # Handle specific AWS errors with longer delays
            if "ServiceUnavailableException" in error_str or "Too many connections" in error_str:
                wait_time = (2 ** attempt) + 2  # Exponential backoff starting at 3 seconds
                logger.warning(f"Connection limit hit for CPT {cpt_code} category {category_num}, attempt {attempt + 1}/{max_retries}. Waiting {wait_time}s...")
                time.sleep(wait_time)
            elif "ThrottlingException" in error_str or "TooManyRequestsException" in error_str:
                wait_time = (2 ** attempt) + 1  # Exponential backoff for throttling
                logger.warning(f"Throttling detected for CPT {cpt_code} category {category_num}, attempt {attempt + 1}/{max_retries}. Waiting {wait_time}s...")
                time.sleep(wait_time)
            else:
                # For other errors, shorter delay
                wait_time = 1 * (attempt + 1)
                logger.warning(f"Attempt {attempt + 1}/{max_retries} failed for CPT {cpt_code} category {category_num}: {e}")
                if attempt < max_retries - 1:
                    time.sleep(wait_time)
            
            if attempt == max_retries - 1:
                logger.error(f"All {max_retries} retries failed for CPT {cpt_code} category {category_num}. Final error: {e}")
                return None


def assess_all_categories(cpt_code, desc_long):
    """Assess a single CPT code against all 8 categories"""
    results = {}
    
    for category_num in range(1, 9):
        try:
            is_likely = run_claude_category_assessment(cpt_code, desc_long, category_num)
            
            # Store results using category names
            category_name = category_names[category_num]
            results[category_name] = 1 if is_likely else 0
            
            # Small delay between category assessments for the same CPT code
            time.sleep(0.1)
            
        except Exception as e:
            logger.warning(f"Error assessing CPT {cpt_code} for category {category_num}: {e}")
            category_name = category_names[category_num] 
            results[category_name] = None
    
    # Calculate multiple_outpatient_classification: 1 if any category is True, 0 otherwise
    true_categories = [val for val in results.values() if val ==1]
    multiple_outpatient_classification = 1 if len(true_categories) > 1 else 0
    
    other_classification = 1 if len(true_categories) == 0 else 0
    
    # Add the other and multiple classification result
    results['other_classification'] = other_classification
    results['multiple_outpatient_classification'] = multiple_outpatient_classification
    
    return results


def run_claude_single_mode_assessment(cpt_code, desc_long, use_all_categories=False, max_retries=5):
    """Single API call to assess CPT code against all categories at once"""
    
    logger.debug(f"Single mode assessment for CPT {cpt_code} (all_categories: {use_all_categories})")
    
    instructions = f"""Here is the CPT code: <cpt_code>{cpt_code}</cpt_code>. 
    Here is the long procedure description: <long_description>{desc_long}</long_description>.
    
    Assess whether this procedure belongs to each of the service line categories. Mark ALL applicable categories as true. If none apply, mark other_classification as true.
    """

    messages = [
        {"role": "user", 
         "content": [{"text": instructions}]},
        {"role": "assistant", 
         "content": [{"text": "{"}] # initialize the JSON response to avoid preamble
        }]
    
    # Determine which categories to expect in the response
    if use_all_categories:
        expected_categories = {**CATEGORY_NAMES, **CATEGORY_NAMES_OLD}
    else:
        expected_categories = category_names
    
    for attempt in range(max_retries):
        try:
            response = bedrock_runtime.converse(
                modelId="us.anthropic.claude-3-5-sonnet-20241022-v2:0",
                system=[{"text": get_single_mode_prompt(use_all_categories)}],
                messages=messages,
                inferenceConfig={
                    "maxTokens": 1000,
                    "temperature": 0
                },
            )

            response_text = response['output']['message']['content'][0]['text']
            json_output = json.loads("{" + response_text.split("}", 1)[0] + "}")

            # Convert boolean values to integers and ensure all expected fields exist
            results = {}
            for category_name in expected_categories.values():
                results[category_name] = 1 if json_output.get(category_name, False) else 0
            
            results['other_classification'] = 1 if json_output.get('other_classification', False) else 0
            results['multiple_outpatient_classification'] = 1 if json_output.get('multiple_outpatient_classification', False) else 0
            
            logger.debug(f"CPT {cpt_code} single mode results: {results}")
            return results
            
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
                # Return null results for all expected categories
                null_results = {}
                for category_name in expected_categories.values():
                    null_results[category_name] = None
                null_results['other_classification'] = None
                null_results['multiple_outpatient_classification'] = None
                return null_results


def assess_single_mode(cpt_code, desc_long, use_all_categories=False):
    """Single mode assessment - one API call per CPT code"""
    return run_claude_single_mode_assessment(cpt_code, desc_long, use_all_categories)


# =================================================================
# ROW PROCESSING FUNCTIONS
# =================================================================

# def apply_run_claude(row, mode='multi'):
#     """Serial processing function for single rows"""
#     try:
#         if mode == 'single':
#             return assess_single_mode(row['CPT Code'], row['Long'])
#         else:
#             return assess_all_categories(row['CPT Code'], row['Long'])
#     except Exception as e:
#         logger.warning(f"Error: {e}")
#         # Return None for all expected columns (8 likelihood + 2 classification)
#         null_results = {}
#         for category_name in category_names.values():
#             null_results[category_name] = None
#         null_results['other_classification'] = None
#         null_results['multiple_outpatient_classification'] = None
        
#         return null_results


def process_single_row_fixed(row_data, mode='multi', use_all_categories=False):
    """Process a single row - thread-safe version with configurable assessment mode"""
    index, cpt_code, desc_long = row_data
    try:
        logger.debug(f"Processing CPT {cpt_code} at index {index} (mode: {mode}, all_categories: {use_all_categories})")
        if mode == 'single':
            result = assess_single_mode(cpt_code, desc_long, use_all_categories)
        else:
            result = assess_all_categories(cpt_code, desc_long)
        logger.debug(f"Successfully processed CPT {cpt_code}")
        return index, result
    except Exception as e:
        logger.warning(f"Error processing row {index} (CPT {cpt_code}): {e}")
        # Return None for all expected columns
        if use_all_categories and mode == 'single':
            expected_categories = {**CATEGORY_NAMES, **CATEGORY_NAMES_OLD}
        else:
            expected_categories = category_names
        
        null_results = {}
        for category_name in expected_categories.values():
            null_results[category_name] = None
        null_results['other_classification'] = None
        null_results['multiple_outpatient_classification'] = None
        return index, null_results


# =================================================================
# PARALLEL PROCESSING FUNCTIONS
# =================================================================

def apply_run_claude_parallel(df, max_workers=4, progress_interval=5, request_delay=0.1, save_progress=False, suffix="progress", mode='multi', use_all_categories=False):
    """
    Parallel version of the apply_run_claude function with rate limiting and configurable assessment mode
    
    Args:
        df: DataFrame 
        max_workers: Number of concurrent API calls (2-6 recommended for Bedrock)
        progress_interval: How often to show progress updates
        request_delay: Delay between submitting requests (seconds)
        save_progress: Whether to save intermediate results during processing
        suffix: Suffix for progress save files
        mode: Processing mode ('single' or 'multi')
        use_all_categories: Whether to use all categories (1-28) in single mode
    
    Returns:
        Dictionary with all assessment results for each row
    """
    api_calls_per_code = 1 if mode == 'single' else 8
    logger.info(f"Processing {len(df)} rows with {max_workers} parallel workers (mode: {mode})...")
    if mode == 'single':
        if use_all_categories:
            logger.info(f"Each CPT code will be assessed with 1 API call (all 28 categories at once)")
        else:
            logger.info(f"Each CPT code will be assessed with 1 API call (8 categories at once)")
    else:
        logger.info(f"Each CPT code will be assessed against 8 categories (8 API calls per code)")
    logger.info(f"Total expected API calls: {len(df) * api_calls_per_code}")
    logger.info(f"Rate limiting: {request_delay}s delay between request submissions")
    if save_progress:
        logger.info(f"Progress saving enabled - will save every {progress_interval*10} completed records")
    
    # Reset the DataFrame index to ensure sequential indices starting from 0
    df_reset = df.reset_index(drop=True)
    
    # Prepare data for parallel processing using reset indices
    row_data = [(idx, row['CPT Code'], row['Long']) for idx, row in df_reset.iterrows()]
    
    # Initialize result dictionary for all columns
    if use_all_categories and mode == 'single':
        combined_names = {**CATEGORY_NAMES, **CATEGORY_NAMES_OLD}
        all_column_names = list(combined_names.values()) + ['other_classification','multiple_outpatient_classification']
    else:
        all_column_names = list(category_names.values()) + ['other_classification','multiple_outpatient_classification']
    
    results = {col: [None] * len(df_reset) for col in all_column_names}
    
    start_time = time.time()
    completed = 0
    last_save_count = 0
    
    # Setup for progress saving
    s3 = None
    if save_progress:
        s3 = boto3.client('s3')
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit tasks with delay to avoid overwhelming the service
        future_to_index = {}
        for i, data in enumerate(row_data):
            if i > 0 and request_delay > 0:
                time.sleep(request_delay)  # Rate limiting
            
            future = executor.submit(process_single_row_fixed, data, mode, use_all_categories)
            future_to_index[future] = data[0]
            
            # Log submission progress for large batches
            if len(row_data) > 20 and (i + 1) % 10 == 0:
                logger.info(f"Submitted {i + 1}/{len(row_data)} requests...")
        
        logger.info(f"All {len(row_data)} requests submitted. Processing...")
        
        # Collect results as they complete
        for future in as_completed(future_to_index):
            try:
                index, row_results = future.result()
                
                # Store results in correct position
                if 0 <= index < len(df_reset):
                    for col_name in all_column_names:
                        results[col_name][index] = row_results.get(col_name, None)
                else:
                    logger.error(f"Index {index} out of range for results list of length {len(df_reset)}")
                
                completed += 1
                
                # Save progress periodically
                if save_progress and completed - last_save_count >= (progress_interval * 10):
                    try:
                        save_partial_results_multi(df_reset, results, suffix, completed, s3)
                        last_save_count = completed
                    except Exception as save_error:
                        logger.warning(f"Failed to save progress at {completed} records: {save_error}")
                
                # Show progress
                if completed % progress_interval == 0 or completed == len(df_reset):
                    elapsed = time.time() - start_time
                    rate = completed / elapsed if elapsed > 0 else 0
                    remaining_time = (len(df_reset) - completed) / rate if rate > 0 else 0
                    api_calls_completed = completed * api_calls_per_code
                    
                    logger.info(f"Progress: {completed}/{len(df_reset)} ({completed/len(df_reset)*100:.1f}%) "
                          f"- {api_calls_completed} API calls completed "
                          f"- Rate: {rate:.1f} records/sec - ETA: {remaining_time:.0f}s")
                    
            except Exception as result_error:
                logger.error(f"Error processing result: {result_error}")
                completed += 1  # Still count it as completed to avoid infinite loops
    
    total_time = time.time() - start_time
    total_api_calls = len(df_reset) * api_calls_per_code
    success_count = sum(1 for x in results['multiple_outpatient_classification'] if x is not None)
    
    logger.info(f"Completed! {success_count}/{len(df_reset)} successful records in {total_time:.1f}s")
    logger.info(f"Total API calls made: {total_api_calls} ({total_api_calls/total_time:.1f} calls/sec)")
    
    # Final progress save if enabled
    if save_progress and completed > last_save_count:
        try:
            save_partial_results_multi(df_reset, results, suffix, completed, s3, final=True)
        except Exception as save_error:
            logger.warning(f"Failed to save final progress: {save_error}")
    
    return results


# =================================================================
# PROGRESS SAVING FUNCTIONS
# =================================================================

def save_partial_results_multi(df, results_dict, suffix, completed_count, s3_client, final=False):
    """Save partial results with multi-category columns to Excel and S3"""
    try:
        # Create a copy of the dataframe with current results
        df_partial = df.copy()
        
        # Add all result columns
        for col_name, col_values in results_dict.items():
            df_partial[col_name] = col_values
        
        # Generate filename
        today = datetime.now().strftime("%Y-%m-%d")
        timestamp = datetime.now().strftime("%H%M%S")
        
        if final:
            filename = f"procedure_service_line_group_AI_review_{today}_{suffix}_final_{completed_count}records.xlsx"
        else:
            filename = f"procedure_service_line_group_AI_review_{today}_{suffix}_progress_{completed_count}records_{timestamp}.xlsx"
        
        # Save to Excel
        df_partial.to_excel(filename, index=False)
        
        # Upload to S3
        if s3_client:
            s3_client.upload_file(filename, "test-ssh-python", filename)
            logger.info(f"Saved progress: {filename} ({completed_count} records processed)")
        
    except Exception as e:
        logger.error(f"Error saving partial results: {e}")
        raise


def save_interrupted_results_multi(original_df, suffix, s3_client):
    """Save original data when processing is interrupted (multi-category version)"""
    today = datetime.now().strftime("%Y-%m-%d")
    timestamp = datetime.now().strftime("%H%M%S")
    filename = f"procedure_service_line_group_AI_review_{today}_{suffix}_interrupted_{timestamp}.xlsx"
    
    # Add empty columns to show what would have been processed
    df_save = original_df.copy()
    
    # Add the 8 category likelihood columns
    for category_name in category_names.values():
        df_save[category_name] = None
    
    # Add multiple classification column
    df_save['multiple_outpatient_classification'] = None
    df_save['processing_status'] = 'interrupted'
    
    df_save.to_excel(filename, index=False)
    s3_client.upload_file(filename, "test-ssh-python", filename)
    logger.info(f"Saved interrupted session data: {filename}")
    return filename


# =================================================================
# MAIN PROCESSING FUNCTIONS
# =================================================================

def add_group_parallel_simple(output, suffix, max_workers=4, request_delay=0.1, save_progress=True, mode='multi', use_all_categories=False):
    """
    Drop-in replacement for add_group function with parallel processing and configurable assessment mode
    Enhanced with robust error handling and partial result saving
    """
    # Initialize S3 client outside try block to avoid UnboundLocalError
    s3 = boto3.client('s3')
    original_output = output.copy()  # Keep original for error recovery
    
    try:
        if mode == 'single' and use_all_categories:
            api_calls_text = "1 API call per CPT code (all 28 categories)"
        elif mode == 'single':
            api_calls_text = "1 API call per CPT code (8 categories)"
        else:
            api_calls_text = "8 API calls per CPT code"
            
        logger.info(f"Starting parallel processing of {len(output)} medical codes...")
        logger.info(f"Using {mode} mode assessment ({api_calls_text})")
        logger.info(f"Progress saving: {'Enabled' if save_progress else 'Disabled'}")
        
        # Use parallel processing with progress saving enabled
        results_dict = apply_run_claude_parallel(
            output, 
            max_workers=max_workers, 
            request_delay=request_delay,
            save_progress=save_progress,
            suffix=suffix,
            mode=mode,
            use_all_categories=use_all_categories
        )
        
        # Add all result columns to DataFrame
        for col_name, col_values in results_dict.items():
            output[col_name] = col_values

        # Save final results
        today = datetime.now().strftime("%Y-%m-%d")
        filename = f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx"
        output.to_excel(filename, index=False)
        
        s3.upload_file(filename, "test-ssh-python", filename)
        
        logger.info(f"Successfully saved {filename} and uploaded to S3")
        
        # Log summary of results
        log_results_summary(output)
        
    except KeyboardInterrupt:
        logger.warning("Process interrupted by user (Ctrl+C). Attempting to save partial results...")
        try:
            save_interrupted_results_multi(original_output, suffix, s3)
        except Exception as save_error:
            logger.error(f"Failed to save interrupted results: {save_error}")
        raise
        
    except Exception as e:
        logger.error(f"Error during processing: {e}")
        
        # Try to save whatever results we have
        try:
            # Check if we have any partial results in the output DataFrame
            category_columns = list(category_names.values())
            has_partial_results = any(col in output.columns for col in category_columns)
            
            if has_partial_results:
                logger.info("Attempting to save partial results from processing...")
                today = datetime.now().strftime("%Y-%m-%d")
                timestamp = datetime.now().strftime("%H%M%S")
                filename = f"procedure_service_line_group_AI_review_{today}_{suffix}_error_recovery_{timestamp}.xlsx"
                output.to_excel(filename, index=False)
                s3.upload_file(filename, "test-ssh-python", filename)
                logger.info(f"Saved partial results to {filename}")
            else:
                # No partial results, save original data for manual retry
                logger.info("No partial results found. Saving original data for retry...")
                save_interrupted_results_multi(original_output, suffix, s3)
                
        except Exception as save_error:
            logger.error(f"Failed to save any results during error recovery: {save_error}")
            # Last resort - try to save locally only
            try:
                today = datetime.now().strftime("%Y-%m-%d")
                timestamp = datetime.now().strftime("%H%M%S")
                local_filename = f"emergency_save_{today}_{suffix}_{timestamp}.xlsx"
                original_output.to_excel(local_filename, index=False)
                logger.info(f"Emergency save completed locally: {local_filename}")
            except Exception as emergency_error:
                logger.error(f"Emergency local save failed: {emergency_error}")
        
        # Re-raise the original exception
        raise




# =================================================================
# MODE COMPARISON FUNCTIONS
# =================================================================

def compare_single_vs_multi_modes(input_df, n_records=100, max_workers=4, request_delay=0.1):
    """
    Compare single vs multi mode results on a randomly sampled subset of records
    
    Args:
        input_df: Input DataFrame
        n_records: Number of records to test (default: 100)
        max_workers: Number of parallel workers
        request_delay: Delay between API submissions
    
    Returns:
        Tuple of (single_results_df, multi_results_df, comparison_summary)
    """
    
    # Use random sample of data for more representative testing
    if len(input_df) > n_records:
        test_df = input_df.sample(n=n_records, random_state=42).copy()
        logger.info(f"=== MODE COMPARISON TEST ({n_records} randomly sampled records) ===")
        logger.info(f"Random sampling from {len(input_df)} total records for more representative results")
    else:
        test_df = input_df.copy()
        n_records = len(test_df)
        logger.info(f"=== MODE COMPARISON TEST (all {n_records} records) ===")
        logger.info(f"Using all available records since dataset is smaller than requested sample size")
    
    logger.info(f"Comparing Single Mode (1 API call per CPT) vs Multi Mode (8 API calls per CPT)")
    
    # Test Single Mode
    logger.info("\n1. Testing SINGLE MODE:")
    single_start = time.time()
    
    single_results = apply_run_claude_parallel(
        test_df, 
        max_workers=max_workers, 
        request_delay=request_delay,
        save_progress=False,  # No partial saves for comparison
        suffix="single_mode_comparison",
        mode='single'
    )
    
    single_time = time.time() - single_start
    single_df = test_df.copy()
    for col_name, col_values in single_results.items():
        single_df[col_name] = col_values
    
    logger.info(f"Single mode completed in: {single_time:.1f} seconds")
    logger.info(f"Single mode API calls: {n_records} (1 per CPT)")
    logger.info(f"Single mode rate: {n_records/single_time:.1f} CPT codes/sec")
    
    # Test Multi Mode
    logger.info("\n2. Testing MULTI MODE:")
    multi_start = time.time()
    
    multi_results = apply_run_claude_parallel(
        test_df, 
        max_workers=max_workers, 
        request_delay=request_delay,
        save_progress=False,  # No partial saves for comparison
        suffix="multi_mode_comparison",
        mode='multi'
    )
    
    multi_time = time.time() - multi_start
    multi_df = test_df.copy()
    for col_name, col_values in multi_results.items():
        multi_df[col_name] = col_values
    
    logger.info(f"Multi mode completed in: {multi_time:.1f} seconds")
    logger.info(f"Multi mode API calls: {n_records * 8} (8 per CPT)")
    logger.info(f"Multi mode rate: {n_records/multi_time:.1f} CPT codes/sec")
    
    # Performance comparison
    speedup = multi_time / single_time if single_time > 0 else 0
    api_efficiency = (n_records * 8) / n_records  # Should be 8
    
    logger.info(f"\n=== PERFORMANCE SUMMARY ===")
    logger.info(f"Single mode: {single_time:.1f}s ({n_records} API calls)")
    logger.info(f"Multi mode: {multi_time:.1f}s ({n_records * 8} API calls)")
    logger.info(f"Speed difference: Multi mode took {speedup:.1f}x longer than single mode")
    logger.info(f"API efficiency: Multi mode used {api_efficiency:.0f}x more API calls")
    
    # Results comparison
    logger.info(f"\n=== RESULTS COMPARISON ===")
    
    # Category-by-category comparison
    category_columns = list(category_names.values())
    comparison_stats = {}
    
    for category in category_columns:
        if category in single_df.columns and category in multi_df.columns:
            # Count agreements and disagreements
            single_vals = single_df[category].fillna(-1)  # Use -1 for None/NaN
            multi_vals = multi_df[category].fillna(-1)
            
            agreements = sum(1 for s, m in zip(single_vals, multi_vals) if s == m)
            disagreements = n_records - agreements
            agreement_rate = agreements / n_records * 100
            
            # Count positive predictions
            single_positives = sum(1 for x in single_vals if x == 1)
            multi_positives = sum(1 for x in multi_vals if x == 1)
            
            comparison_stats[category] = {
                'agreements': agreements,
                'disagreements': disagreements,
                'agreement_rate': agreement_rate,
                'single_positives': single_positives,
                'multi_positives': multi_positives
            }
            
            logger.info(f"{category:25} | Agreement: {agreement_rate:5.1f}% | Single+: {single_positives:3d} | Multi+: {multi_positives:3d}")
    
    # Multiple classification comparison
    if 'multiple_outpatient_classification' in single_df.columns and 'multiple_outpatient_classification' in multi_df.columns:
        single_multiple = single_df['multiple_outpatient_classification'].fillna(-1)
        multi_multiple = multi_df['multiple_outpatient_classification'].fillna(-1)
        
        multiple_agreements = sum(1 for s, m in zip(single_multiple, multi_multiple) if s == m)
        multiple_agreement_rate = multiple_agreements / n_records * 100
        
        single_multiple_count = sum(1 for x in single_multiple if x == 1)
        multi_multiple_count = sum(1 for x in multi_multiple if x == 1)
        
        logger.info(f"{'multiple_classification':25} | Agreement: {multiple_agreement_rate:5.1f}% | Single: {single_multiple_count:3d} | Multi: {multi_multiple_count:3d}")
    
    # Save comparison results
    today = datetime.now().strftime("%Y-%m-%d")
    timestamp = datetime.now().strftime("%H%M%S")
    
    single_filename = f"mode_comparison_single_{today}_{timestamp}.xlsx"
    multi_filename = f"mode_comparison_multi_{today}_{timestamp}.xlsx"
    
    single_df.to_excel(single_filename, index=False)
    multi_df.to_excel(multi_filename, index=False)
    
    # Upload to S3
    s3 = boto3.client('s3')
    s3.upload_file(single_filename, "test-ssh-python", single_filename)
    s3.upload_file(multi_filename, "test-ssh-python", multi_filename)
    
    logger.info(f"\n=== FILES SAVED ===")
    logger.info(f"Single mode results: {single_filename}")
    logger.info(f"Multi mode results: {multi_filename}")
    logger.info(f"Both files uploaded to S3")
    
    # Create summary
    summary = {
        'n_records': n_records,
        'single_time': single_time,
        'multi_time': multi_time,
        'speedup': speedup,
        'category_stats': comparison_stats,
        'files': {
            'single': single_filename,
            'multi': multi_filename
        }
    }
    
    return single_df, multi_df, summary


# =================================================================
# LOGGING AND SUMMARY FUNCTIONS
# =================================================================

def log_results_summary(df):
    """Log a summary of the multi-category assessment results"""
    logger.info("=== RESULTS SUMMARY ===")
    
    # Count how many CPT codes were successfully processed
    total_processed = len(df)
    successful = sum(1 for x in df['multiple_outpatient_classification'] if x is not None)
    logger.info(f"Successfully processed: {successful}/{total_processed} CPT codes")
    
    # Determine which categories to check based on what's actually in the dataframe
    # This handles both regular mode (8 categories) and all-categories mode (28 categories)
    all_possible_categories = {**CATEGORY_NAMES, **CATEGORY_NAMES_OLD}
    present_categories = [cat_name for cat_name in all_possible_categories.values() if cat_name in df.columns]
    
    # Count results for each category that's present in the dataframe
    logger.info(f"\nCategory likelihood counts ({len(present_categories)} categories found):")
    for category_name in sorted(present_categories):  # Sort for consistent output
        true_count = sum(1 for x in df[category_name] if x is True or x==1)
        false_count = sum(1 for x in df[category_name] if x is False or x ==0)
        null_count = sum(1 for x in df[category_name] if x is None)
        logger.info(f"  {category_name}: {true_count} likely, {false_count} unlikely, {null_count} failed")
    
    # Count multiple category assignments
    if 'multiple_outpatient_classification' in df.columns:
        multiple_count = sum(1 for x in df['multiple_outpatient_classification'] if x == 1)
        single_count = sum(1 for x in df['multiple_outpatient_classification'] if x == 0)
        logger.info(f"\nMultiple categories: {multiple_count} codes (has at least one True)")
        logger.info(f"No categories: {single_count} codes (all False or None)")
    
    # Show distribution of how many categories each CPT code matches
    if all(cat in df.columns for cat in category_names.values()):
        category_counts = []
        for _, row in df.iterrows():
            true_count = sum(1 for cat in category_names.values() if row[cat] is True)
            category_counts.append(true_count)
        




# =================================================================
# COMMAND LINE INTERFACE
# =================================================================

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
    
    parser.add_argument(
        '--save-progress',
        action='store_true',
        default=True,
        help='Save intermediate results during processing (recommended for long runs)'
    )
    
    parser.add_argument(
        '--no-save-progress',
        action='store_true',
        default=False,
        help='Disable intermediate progress saving (faster but riskier)'
    )
    
    parser.add_argument(
        '--mode',
        choices=['single', 'multi'],
        default='multi',
        help='Processing mode: "single" for one API call per CPT (assess all categories at once), "multi" for 8 API calls per CPT (assess each category separately, default)'
    )
    
    
    parser.add_argument(
        '--compare-modes',
        action='store_true',
        help='Compare single vs multi mode results on 100 records (no partial saves)'
    )
    
    parser.add_argument(
        '--all-categories',
        action='store_true',
        default=False,
        help='Use single mode with both new (1-8) and old (9-28) categories for comprehensive assessment'
    )
    
    return parser.parse_args()


# =================================================================
# MAIN EXECUTION
# =================================================================

if __name__ == "__main__":
    # Parse command line arguments
    args = parse_arguments()
    
    # Determine save_progress setting
    save_progress = not args.no_save_progress  # Default True unless explicitly disabled
    
    mode = getattr(args, 'mode', 'single')
    use_all_categories = getattr(args, 'all_categories', False)
    
    # Validate argument combination
    if use_all_categories and mode != 'single':
        logger.error("--all-categories can only be used with --mode single")
        logger.error("Use: python ai_review_aws.py --mode single --all-categories")
        exit(1)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    logger.info(f"Configuration: records={args.records}, max_workers={args.max_workers}, request_delay={args.request_delay}s")
    logger.info(f"Processing mode: {mode}")
    if use_all_categories:
        logger.info(f"All categories mode: Enabled (will use both new and old categories, 1-28)")
    logger.info(f"Progress saving: {'Enabled' if save_progress else 'Disabled'}")
    
    
    # Load input data first for comparison test
    input_df = get_input_data()
    logger.info(f"Total records available: {len(input_df)}")
    
    # Run mode comparison test if requested
    if args.compare_modes:
        logger.info("Running mode comparison test...")
        try:
            single_df, multi_df, summary = compare_single_vs_multi_modes(
                input_df, 
                n_records=100, 
                max_workers=args.max_workers,
                request_delay=args.request_delay
            )
            logger.info("Mode comparison test completed successfully!")
            logger.info("Check the generated Excel files for detailed results comparison.")
        except Exception as e:
            logger.error(f"Mode comparison test failed: {e}")
        exit()
    
    if mode == 'multi':
        logger.info("Using MULTI-CATEGORY assessment: 8 API calls per CPT code")
        logger.info("Output will include 8 likelihood columns (True/False) for each category:")
        for category_name in category_names.values():
            logger.info(f"  - {category_name}")
        logger.info("Plus: other_classification and multiple_outpatient_classification")
    else:
        if use_all_categories:
            combined_names = {**CATEGORY_NAMES, **CATEGORY_NAMES_OLD}
            logger.info("Using SINGLE API CALL assessment with ALL CATEGORIES: 1 API call per CPT code")
            logger.info("Each CPT code assessed against all 28 categories in one API call")
            logger.info(f"Output will include {len(combined_names)} likelihood columns + other_classification + multiple_outpatient_classification")
            logger.info("Categories include both new (1-8) and old (9-28) classifications")
        else:
            logger.info("Using SINGLE API CALL assessment: 1 API call per CPT code")
            logger.info("Each CPT code assessed against 8 categories in one API call")
            logger.info("Output will include 8 likelihood columns + other_classification + multiple_outpatient_classification")
        logger.info("Procedures can belong to multiple categories simultaneously")
    
    # Adjust max_workers recommendation based on method
    api_calls_per_record = 1 if mode == 'single' else 8
    
    # Process records based on mode
    suffix_mode = f"{mode}_all_categories" if use_all_categories else mode
    if args.full_processing:
        logger.info(f"Processing ALL records with {mode} mode assessment...")
        add_group_parallel_simple(
            input_df, 
            f"parallel_aws_full_{suffix_mode}", 
            max_workers=args.max_workers,
            request_delay=args.request_delay,
            save_progress=save_progress,
            mode=mode,
            use_all_categories=use_all_categories
        )
    else:
        logger.info(f"Processing {args.records} records with {mode} mode assessment...")
        add_group_parallel_simple(
            input_df.sample(n=args.records, random_state=42).copy(), #            input_df.head(args.records).copy(), 
            f"parallel_aws_test_{args.records}_{suffix_mode}", 
            max_workers=args.max_workers,
            request_delay=args.request_delay,
            save_progress=save_progress,
            mode=mode,
            use_all_categories=use_all_categories
        )
    
    # Upload log file
    s3_log_key = f"logs/medical_coding_processing_{timestamp}.log"
    logger.info(f"Uploading log file to S3: s3://test-ssh-python/{s3_log_key}")
    s3 = boto3.client('s3')
    s3.upload_file(logger.log_filename, "test-ssh-python", s3_log_key)