import boto3
import subprocess
from pathlib import Path



def get_git_branch():
    try:
        return subprocess.check_output(['git', 'branch', '--show-current'], 
                                     text=True).strip()
    except:
        return 'main'

def upload_to_s3_with_branch(local_file,  base_path, logger, bucket_name="test-ssh-python"):
    branch = get_git_branch()
    
    # Clean branch name for S3 (remove invalid characters)
    clean_branch = "".join(c for c in branch if c.isalnum() or c in ('-', '_', '.', '/'))
    
    # Create S3 path with branch
    s3_key = f"{base_path}/{clean_branch}/{Path(local_file).name}"
    
    # Upload to S3 
    s3_client = boto3.client('s3')
    s3_client.upload_file(local_file, bucket_name, s3_key)
    
    logger.info(f"Uploaded to s3://{bucket_name}/{s3_key}")
    return s3_key

