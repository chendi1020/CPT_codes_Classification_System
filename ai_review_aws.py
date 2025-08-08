import os
import pandas as pd
import boto3 
import json
import io
from datetime import datetime
from secret_config import Secret_access_key, Access_key_ID


# read xlsx from S3
def read_xlsx_s3(object_key,bucket_name= "test-ssh-python"):
    s3 = boto3.client('s3')
    obj = s3.get_object(Bucket=bucket_name, Key=object_key)
    excel_data = obj['Body'].read()
    return io.BytesIO(excel_data)

# Initiate a bedrock session
# Call Bedrock service via Boto3
# NOTE: Need to update the credential info in the ~/.aws/credentials every day
# sess = boto3.session.Session(
#     profile_name = "bedrock-poc",
#     region_name = "us-east-1"
# )
bedrock_runtime = boto3.client("bedrock-runtime",
                               region_name = "us-east-1",
                               aws_access_key_id = Access_key_ID,
                               aws_secret_access_key = Secret_access_key)


complete_list = pd.read_excel(read_xlsx_s3(object_key="input/Consolidated Code list.xlsx"), sheet_name="Consolidated Code List",
                  skiprows=27, header=0 )
complete_list["CPT Code"] = complete_list["CPT Code"].astype(str).str.strip()
review_list = pd.read_excel(read_xlsx_s3(object_key= "input/2025_R3_Hospital Outpatient Service Lines.xlsx"), sheet_name="R3")
review_list["proc_code"] = review_list["proc_code"].astype(str).str.strip()

complete_list_merge = complete_list.merge(review_list,left_on='CPT Code', right_on='proc_code', how='outer', indicator=True)

complete_list_merge['_merge'].unique()

t = complete_list_merge[(complete_list_merge['_merge']== 'right_only') & (complete_list_merge['Proc_desc'] != '# CODE NOT VALID IN 2025')].copy()
print(f"there are {len(t)} codes in the review list that are not in the complete list")

input = complete_list_merge[(complete_list_merge['_merge']== 'left_only')]
cols_keep = complete_list.columns.tolist() 
input = input[cols_keep].copy()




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


# function for calling Claude API
def run_claude(cpt_code,desc_long):
    instructions = f"""Here is the CPT code: <cpt_code>{cpt_code}</cpt_code>. 
    Here is the long procedure description: <long_description>{desc_long}</long_description>.
    """

    messages = [
        {"role": "user", 
         "content": [{"text": instructions}]},
        {"role": "assistant", 
         "content": [{"text": "{"}] # initialize the JSON response to avoid preamble
        }]
    
    response = bedrock_runtime.converse(
        #modelId="us.anthropic.claude-3-5-haiku-20241022-v1:0",
        modelId = "us.anthropic.claude-3-5-sonnet-20241022-v2:0",
        #modelId = "us.anthropic.claude-3-5-sonnet-20240620-v1:0",
        system = [{"text": system_prompt}],
        messages = messages,
        inferenceConfig={
            "maxTokens": 1000,
            "temperature": 0
        },
    )

    response_text = response['output']['message']['content'][0]['text']
    print(response_text)

    # convert response text to JSON object
    json_output = json.loads("{" + response_text.split("}", 1)[0] + "}")

    return json_output['outpatient_classification'],json_output['multiple_outpatient_classification']


# function to run run_claude on each row of input file
def apply_run_claude(row):
    try:
        return run_claude(row['CPT Code'],row['Long'])
    except Exception as e:
        print(f"Error: {e}")
        return (None, None)


def test_run(n_rcd = 10):
    starttime = datetime.now()
    output = input.head(n_rcd).copy() #input[input["CPT Code"].isin(['29883','47563'])].copy()
    output[['outpatient_classification',
            'multiple_outpatient_classification']] = output.apply(apply_run_claude, axis=1, result_type='expand')
    endtime = datetime.now()
    seconds = endtime - starttime
    print(f"Time taken for test run: {seconds.total_seconds()} seconds")


def add_group(output,suffix):
    try:
        output[['outpatient_classification',
            'multiple_outpatient_classification']] = output.apply(apply_run_claude, axis=1, result_type='expand')

        today = datetime.now().strftime("%Y-%m-%d")
        output.to_excel( f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx", index=False)
        s3 = boto3.client('s3')
        s3.upload_file(f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx", "test-ssh-python", f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx")
    except Exception as e:
        print(f"Error during processing: {e}")
        today = datetime.now().strftime("%Y-%m-%d")
        s3.upload_file(f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx", "test-ssh-python", f"procedure_service_line_group_AI_review_{today}_{suffix}.xlsx")


if __name__ =="__main__":
    add_group(input.head(2).copy(), "aws")



