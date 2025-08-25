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
        Return 1 if the procedure is likely to belong to this category, 0 if it is not likely to belong to this category.
        </is_likely>

    """

    category_descriptions = {
        1: """CATEGORY: Neurology
Outpatient neurology focuses on diagnosing and treating disorders of the nervous system, including the brain, spinal cord, and peripheral nerves, outside of a hospital setting
Management of neurological conditions ranging from headaches and sleep disorders to more serious conditions like stroke, Parkinson's disease, multiple sclerosis and cerebellar ataxia, epilepsy, meningitis, traumatic brain injuries and other cranial or nervous system disorders
Outpatient procedures range from nerve conduction studies (NCS/EMG), electroencephalograms (EEG), lumbar punctures, and various injections. Performs autonomic testing, which assesses the function of the autonomic nervous system. Some neurologists with specialized training can perform endovascular procedures like angiograms and skin and muscle biopsies""",
        
        2: """CATEGORY: Nephrology 
Outpatient Nephrology focuses on the care of patients with kidney-related conditions like acute and chronic renal failure, electrolyte and fluid imbalances, nephrotic and nephritic syndromes, and glomerular disorders like glomerulonephritis and polycystic kidney disease. Nephrologists, or kidney specialists, diagnose and manage these conditions, aiming to preserve kidney function
perform various procedures, including renal biopsies, dialysis access procedures like inserting and managing dialysis catheters that may include angiography and angioplasty to evaluate arteriovenous fistulas and grafts used for dialysis access as well as managing dialysis treatments for patients with kidney failure, managing acute and chronic kidney disease interpreting various blood and urine tests to evaluate kidney function and treating and managing hypertension for patients with kidney disease.  
Nephrologists evaluate patients for kidney transplantation, manage pre- and post-transplant care, and work with transplant surgeons""",
        
        3: """CATEGORY: Urology
Outpatient urology focuses on providing medical and surgical care for conditions of the urinary tract and male reproductive system in a non-hospital setting. This often includes diagnostic services, minor procedures, and follow-up care
Examples of common outpatient urology procedures include cystoscopies, ureteroscopies, lithotripsy, vasectomies, and certain prostate procedures like prostate biopsies, or for prostate enlargement Transurethral Resection of the Prostate (TUIP) or  Urolift, and urinary track imagining such as Retrograde pyelography.
Urologist also manage conditions like urinary incontinence and may perform procedures such as sacral neuromodulation, bladder stretching, insertion of urinary catheters or urethral injection for urinary leakage or vesicoureteral reflux. They also manage bladder stones and bladder c""",
        
        4: """CATEGORY: Pulmonology
Outpatient pulmonology focuses on diagnosing, treating, and managing lung and respiratory conditions in a non-hospitalized setting.
Covers a wide range of conditions, including asthma, COPD, pulmonary fibrosis, and sleep apnea. They utilize various diagnostic tools like pulmonary function tests, bronchoscopies to diagnose conditions like lung cancer, pneumonia, and lung collapse (pneomothroax) or pleural effusion and pulmonary embolism, also assess lung health and function also involving ventilator management for patients requiring ventilator support
Procedures may include Bronchoscopy, Endobronchial Ultrasound, Thoracoscopy, Pulmonary Function Tests including spirometry, Airway Recanalization or stenting, Balloon Bronchoplasty, Pleurodesis and Thoracentesis
Pulmonologists manage lung conditions through medication management, oxygen therapy, and pulmonary rehabilitation, and often provide smoking cessation support
""",
        
        5: """CATEGORY: General surgery
Outpatient general surgery involves surgical procedures that allow patients to return home the same day, avoiding overnight hospital stays often referred to as same-day or ambulatory surgery
Covers a wide range of procedures related to the abdomen, breast, head and neck, blood vessels, and digestive tract, as well as treatment for injuries, deformities, and other conditions needing surgical intervention.
Some common Outpatient General Surgery Procedures include gallbladder removal, hemorrhoid removal, hernia repair, removal of breast, annual or back lesions, coloscopy, endoscopy, tonsillectom
""",
        
        6: """CATEGORY: Dialysis
    Included under nephrology 
""",
        
        7: """CATEGORY: Medical Orthopedics
Medical Orthopedics focuses on non-surgical management of musculoskeletal  conditions address issues with bones, joints, ligaments, tendons, and muscles. 
Covers care for arthritis, joint inflammation, tendonitis, bursitis, back pain, fractures, sprains, strains, dislocations, bone or joint infections
Commonly performs booting, bracing or casting, injections like cortisone shots to reduce pain and inflammation in joints, including the hands, hip, knee, shoulder, spine, and wrist, Gel injections (viscosupplementation), Facet joint injections, Epidural injections including cervical and lumbar epidural injections, nerve blocks, and fluid drainage or joint aspiration.
""",
        8: """CATEGORY: Orthopedic Surgery
Outpatient orthopedic surgery address musculoskeletal conditions affecting bones, joints, ligaments, or tendons through surgical intervention while minimizing the patient's time spent in a hospital setting.
Common procedures include  Spinal Surgeries, Rotator Cuff Repair, Ligament Repair, Hand, Wrist, Foot, and Ankle Surgeries including arthroscopy.
Orthopedic surgeons perform minimally invasive arthroscopic surgeries to fracture repairs and joint replacements. Some common procedures include knee, hip, and shoulder arthroscopy, fracture repair with screws, pins, or plates, tendon or ligament repair for example ACL reconstruction or rotator cuff repair, foot and ancle surgery like bunionectomies, toe deformity correction, and ankle arthroscopy, hand and wrist surgery like carpal tunnel release, trigger finger release, and wrist arthroscopy, and spinal procedures for example minimally invasive spinal fusions, discectomies, and laminectomies and amputations as well as wound debridement for conditions such as osteomyelitis
        """
        
    }
    
    return base_prompt + category_descriptions[category_num]


# Updated system prompts for each category
category_prompts = {i: get_category_prompt(i) for i in range(1, 8)}

# Category names for column headers (simplified to just likelihood)
category_names = {
    1: "likely_neurology",
    2: "likely_nephrology", 
    3: "likely_urology",
    4: "likely_pulmonology",
    5: "likely_general_surgery",
    6: "likely_dialysis",
    7: "likely_medical_orthopedics",
    8: "likely_orthopedic_surgery",
}


# =================================================================
# CORE ASSESSMENT FUNCTIONS
# =================================================================

def run_claude_category_assessment(cpt_code, desc_long, category_num, max_retries=5):
    """
    Enhanced version of run_claude for category likelihood assessment
    
    Args:
        cpt_code (str): The CPT code to assess
        desc_long (str): The long description of the procedure
        category_num (int): The category number (1-7) to assess against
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


# =================================================================
# ROW PROCESSING FUNCTIONS
# =================================================================

def apply_run_claude(row):
    """Serial processing function for single rows"""
    try:
        return assess_all_categories(row['CPT Code'], row['Long'])
    except Exception as e:
        logger.warning(f"Error: {e}")
        # Return None for all expected columns (7 likelihood + 1 classification)
        null_results = {}
        for category_name in category_names.values():
            null_results[category_name] = None
        null_results['other_classification'] = None
        null_results['multiple_outpatient_classification'] = None
        
        return null_results


def process_single_row_fixed(row_data):
    """Process a single row - thread-safe version with multi-category assessment - FIXED VERSION"""
    index, cpt_code, desc_long = row_data
    try:
        logger.debug(f"Processing CPT {cpt_code} at index {index}")
        result = assess_all_categories(cpt_code, desc_long)
        logger.debug(f"Successfully processed CPT {cpt_code}")
        return index, result
    except Exception as e:
        logger.warning(f"Error processing row {index} (CPT {cpt_code}): {e}")
        # Return None for all expected columns (7 likelihood + 1 classification)
        null_results = {}
        for category_name in category_names.values():
            null_results[category_name] = None
        null_results['other_classification'] = None
        null_results['multiple_outpatient_classification'] = None
        return index, null_results


# =================================================================
# PARALLEL PROCESSING FUNCTIONS
# =================================================================

def apply_run_claude_parallel(df, max_workers=4, progress_interval=5, request_delay=0.1, save_progress=False, suffix="progress"):
    """
    Parallel version of the apply_run_claude function with rate limiting and multi-category assessment
    
    Args:
        df: DataFrame 
        max_workers: Number of concurrent API calls (2-6 recommended for Bedrock)
        progress_interval: How often to show progress updates
        request_delay: Delay between submitting requests (seconds)
        save_progress: Whether to save intermediate results during processing
        suffix: Suffix for progress save files
    
    Returns:
        Dictionary with all assessment results for each row
    """
    logger.info(f"Processing {len(df)} rows with {max_workers} parallel workers...")
    logger.info(f"Each CPT code will be assessed against 7 categories (7 API calls per code)")
    logger.info(f"Total expected API calls: {len(df) * 7}")
    logger.info(f"Rate limiting: {request_delay}s delay between request submissions")
    if save_progress:
        logger.info(f"Progress saving enabled - will save every {progress_interval*10} completed records")
    
    # Reset the DataFrame index to ensure sequential indices starting from 0
    df_reset = df.reset_index(drop=True)
    
    # Prepare data for parallel processing using reset indices
    row_data = [(idx, row['CPT Code'], row['Long']) for idx, row in df_reset.iterrows()]
    
    # Initialize result dictionary for all columns (7 likelihood + 1 classification)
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
            
            future = executor.submit(process_single_row_fixed, data)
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
                    api_calls_completed = completed * 7
                    
                    logger.info(f"Progress: {completed}/{len(df_reset)} ({completed/len(df_reset)*100:.1f}%) "
                          f"- {api_calls_completed} API calls completed "
                          f"- Rate: {rate:.1f} records/sec - ETA: {remaining_time:.0f}s")
                    
            except Exception as result_error:
                logger.error(f"Error processing result: {result_error}")
                completed += 1  # Still count it as completed to avoid infinite loops
    
    total_time = time.time() - start_time
    total_api_calls = len(df_reset) * 7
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
    
    # Add the 7 category likelihood columns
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

def add_group_parallel_simple(output, suffix, max_workers=4, request_delay=0.1, save_progress=True):
    """
    Drop-in replacement for add_group function with parallel processing and multi-category assessment
    Enhanced with robust error handling and partial result saving
    """
    # Initialize S3 client outside try block to avoid UnboundLocalError
    s3 = boto3.client('s3')
    original_output = output.copy()  # Keep original for error recovery
    
    try:
        logger.info(f"Starting parallel processing of {len(output)} medical codes...")
        logger.info(f"Using multi-category assessment (7 API calls per CPT code)")
        logger.info(f"Progress saving: {'Enabled' if save_progress else 'Disabled'}")
        
        # Use parallel processing with progress saving enabled
        results_dict = apply_run_claude_parallel(
            output, 
            max_workers=max_workers, 
            request_delay=request_delay,
            save_progress=save_progress,
            suffix=suffix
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


def add_group(output, suffix):
    """Original add_group function updated for multi-category assessment"""
    try:
        logger.info("Using serial processing with multi-category assessment...")
        
        # Apply the new multi-category assessment to each row
        results_list = []
        for idx, row in output.iterrows():
            logger.info(f"Processing CPT {row['CPT Code']} ({idx + 1}/{len(output)})")
            result = apply_run_claude(row)
            results_list.append(result)
        
        # Add all result columns to DataFrame
        for col_name in results_list[0].keys():
            output[col_name] = [result[col_name] for result in results_list]

        today = datetime.now().strftime("%Y-%m-%d")
        filename = f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx"
        output.to_excel(filename, index=False)
        
        s3 = boto3.client('s3')
        s3.upload_file(filename, "test-ssh-python", filename)
        
        logger.info(f"Successfully saved {filename} and uploaded to S3")
        log_results_summary(output)
        
    except Exception as e:
        logger.warning(f"Error during processing: {e}")
        today = datetime.now().strftime("%Y-%m-%d")
        filename = f"procedure_service_line_group_AI_review_{today}_{suffix}_partial.xlsx"
        output.to_excel(filename, index=False)
        s3 = boto3.client('s3')
        s3.upload_file(filename, "test-ssh-python", filename)


def test_run_parallel_simple(n_rcd=10, max_workers=4):
    """Parallel version of the test_run function updated for multi-category assessment"""
    starttime = datetime.now()
    
    # Use existing input DataFrame
    output = input.head(n_rcd).copy() 
    
    # Replace the serial apply with parallel version
    results_dict = apply_run_claude_parallel(output, max_workers=max_workers, save_progress=False)
    
    # Add all result columns to DataFrame
    for col_name, col_values in results_dict.items():
        output[col_name] = col_values
    
    endtime = datetime.now()
    seconds = endtime - starttime
    logger.info(f"Parallel test run completed in: {seconds.total_seconds():.1f} seconds")
    
    return output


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
    
    # Count results for each category
    logger.info("\nCategory likelihood counts:")
    for category_name in category_names.values():
        if category_name in df.columns:
            true_count = sum(1 for x in df[category_name] if x is True)
            false_count = sum(1 for x in df[category_name] if x is False)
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
        
        logger.info("\nNumber of categories per CPT code:")
        for i in range(8):  # 0 to 7 categories
            count = sum(1 for x in category_counts if x == i)
            if count > 0:
                logger.info(f"  {i} categories: {count} codes")


# =================================================================
# TESTING AND DEBUGGING FUNCTIONS
# =================================================================

def test_single_cpt_assessment(cpt_code="12345", desc_long="Test procedure"):
    """Test function to debug the assessment process for a single CPT code"""
    logger.info(f"=== Testing single CPT assessment ===")
    logger.info(f"CPT Code: {cpt_code}")
    logger.info(f"Description: {desc_long}")
    
    try:
        # Test the full assessment process
        logger.info("Testing assess_all_categories function...")
        result = assess_all_categories(cpt_code, desc_long)
        logger.info(f"Assessment result: {result}")
        
        # Test individual category assessment
        logger.info("Testing individual category assessment...")
        test_result = run_claude_category_assessment(cpt_code, desc_long, 1)
        logger.info(f"Category 1 result: {test_result}")
        
        return result
        
    except Exception as e:
        logger.error(f"Error in test assessment: {e}")
        import traceback
        logger.error(f"Full traceback: {traceback.format_exc()}")
        raise


def quick_comparison_test(input, n_records=5, max_workers=4):
    """Quick test to compare serial vs parallel performance with error handling and multi-category assessment"""
    
    test_df = input.head(n_records).copy()
    
    logger.info(f"=== Performance Comparison ({n_records} records) ===")
    logger.info(f"Note: Each record requires 7 API calls (one per category)")
    logger.info(f"Output: 7 likelihood columns + 1 multiple_classification column")
    logger.info(f"Total API calls per method: {n_records * 7}")
    
    try:
        # Serial version (original)
        logger.info("\n1. Serial processing:")
        start = time.time()
        
        serial_results = []
        for idx, row in test_df.iterrows():
            result = apply_run_claude(row)
            serial_results.append(result)
        
        serial_time = time.time() - start
        logger.info(f"Serial time: {serial_time:.2f} seconds")
        logger.info(f"Serial rate: {(n_records * 7)/serial_time:.1f} API calls/sec")
        
    except Exception as e:
        logger.error(f"Serial processing failed: {e}")
        serial_time = float('inf')  # Use infinity so parallel will show as improvement
    
    try:
        # Parallel version  
        logger.info(f"\n2. Parallel processing ({max_workers} workers):")
        start = time.time()
        parallel_results = apply_run_claude_parallel(test_df, max_workers=max_workers, save_progress=False)
        parallel_time = time.time() - start
        logger.info(f"Parallel time: {parallel_time:.2f} seconds")
        logger.info(f"Parallel rate: {(n_records * 7)/parallel_time:.1f} API calls/sec")
        
    except Exception as e:
        logger.error(f"Parallel processing failed: {e}")
        parallel_time = float('inf')
        
    # Calculate speedup
    if parallel_time > 0 and serial_time < float('inf'):
        speedup = serial_time / parallel_time
        logger.info(f"\nSpeedup: {speedup:.2f}x faster with parallel processing")
        efficiency = speedup / max_workers * 100
        logger.info(f"Parallel efficiency: {efficiency:.1f}% (ideal would be {max_workers}x speedup)")
    elif serial_time == float('inf') and parallel_time < float('inf'):
        logger.info(f"\nSerial failed, parallel succeeded in {parallel_time:.2f}s")
    elif parallel_time == float('inf') and serial_time < float('inf'):
        logger.info(f"\nParallel failed, serial succeeded in {serial_time:.2f}s")
    else:
        logger.info("\nBoth serial and parallel processing failed")
        speedup = 0
        
    return speedup if 'speedup' in locals() else 0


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
        '--classification-method',
        choices=['single', 'multi'],
        default='multi',
        help='Classification method: "single" for one API call per CPT (old method), "multi" for 7 API calls per CPT (new method, default)'
    )
    
    parser.add_argument(
        '--test-single',
        action='store_true',
        help='Run a test on a single CPT code to debug issues'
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
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    logger.info(f"Configuration: records={args.records}, max_workers={args.max_workers}, request_delay={args.request_delay}s")
    logger.info(f"Classification method: {args.classification_method}")
    logger.info(f"Progress saving: {'Enabled' if save_progress else 'Disabled'}")
    
    # Test single CPT assessment if requested
    if args.test_single:
        logger.info("Running single CPT test...")
        try:
            test_single_cpt_assessment("12345", "Test medical procedure")
            logger.info("Single CPT test completed successfully!")
        except Exception as e:
            logger.error(f"Single CPT test failed: {e}")
        exit()
    
    if args.classification_method == 'multi':
        logger.info("Using MULTI-CATEGORY assessment: 7 API calls per CPT code")
        logger.info("Output will include 7 likelihood columns (True/False) for each category:")
        for category_name in category_names.values():
            logger.info(f"  - {category_name}")
        logger.info("Plus: multiple_outpatient_classification (1 if any category is True, 0 if all False)")
    else:
        logger.info("Using SINGLE classification: 1 API call per CPT code (legacy method)")
        logger.info("Output will include only outpatient_classification and multiple_outpatient_classification")
    
    # Load input data
    input_df = get_input_data()
    logger.info(f"Total records available: {len(input_df)}")
    
    # Adjust max_workers recommendation based on method
    if args.classification_method == 'multi' and args.max_workers > 3:
        logger.warning(f"Consider reducing max_workers to 2-3 for multi-category method to avoid API limits")
        logger.warning(f"Multi-category uses 7x more API calls ({args.records * 7} total calls)")
    
    # Run comparison test if requested
    if args.comparison_test:
        quick_comparison_test(input_df, args.records, args.max_workers)
    
    # Process records based on classification method
    if args.classification_method == 'multi':
        # Use new multi-category assessment
        if args.full_processing:
            logger.info("Processing ALL records with multi-category assessment...")
            add_group_parallel_simple(
                input_df, 
                "parallel_aws_full_multi", 
                max_workers=args.max_workers,
                request_delay=args.request_delay,
                save_progress=save_progress
            )
        else:
            logger.info(f"Processing {args.records} records with multi-category assessment...")
            add_group_parallel_simple(
                input_df.head(args.records).copy(), 
                f"parallel_aws_test_{args.records}_multi", 
                max_workers=args.max_workers,
                request_delay=args.request_delay,
                save_progress=save_progress
            )
    else:
        # Use legacy single classification (would need to implement legacy functions)
        logger.warning("Legacy single classification method not fully implemented in this version")
        logger.warning("Please use --classification-method multi (default) for full functionality")
        raise NotImplementedError("Legacy single classification method needs to be restored from original code")
    
    # Upload log file
    s3_log_key = f"logs/medical_coding_processing_{timestamp}.log"
    logger.info(f"Uploading log file to S3: s3://test-ssh-python/{s3_log_key}")
    s3 = boto3.client('s3')
    s3.upload_file(logger.log_filename, "test-ssh-python", s3_log_key)