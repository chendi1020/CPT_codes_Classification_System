import logging
import os 
from datetime import datetime
# =================================================================
# LOGGING CONFIGURATION
# =================================================================

def setup_logging(log_level=logging.INFO, logname ='medical_coding'):
    """
    Setup comprehensive logging with file output and console output
    """
    # Create logs directory if it doesn't exist
    os.makedirs('logs', exist_ok=True)
    
    # Generate timestamped log filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = f"logs/medical_coding_processing_{timestamp}.log"
    
    # Create logger
    logger = logging.getLogger(logname)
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