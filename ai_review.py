# %%
import os
import pandas as pd
import boto3
from boto3 import session
print(boto3.__version__) # needs to be 1.34.131 or later
import json
from datetime import datetime

# %%
# Initiate a bedrock session
# Call Bedrock service via Boto3
# NOTE: Need to update the credential info in the ~/.aws/credentials every day
sess = session.Session(
    profile_name = "bedrock-poc",
    region_name = "us-east-1"
)
bedrock_runtime = sess.client("bedrock-runtime")

# %%
input = pd.read_csv(os.path.join(os.getcwd(), "input", "procedure_descriptions.csv"),
                    encoding = 'cp1252')
# rename columns
input.rename(columns={
    'Current Description': 'description_A',
    'Codebook Description': 'description_B'
}, inplace=True)
# some service lines have trailing spaces - remove
input['service_line'] = input['service_line'].str.strip()
# get list of unique service lines
service_lines = input['service_line'].unique().tolist()
print(service_lines)

# %%
# system_prompt = """You are a medical coding assistant. Your task is to review a pair of procedure descriptions and return four pieces of information using the following JSON template: 
# <json>
# {
#     "description_similarity_score": <integer>,
#     "service_line_match_score": <integer>,
#     "most_likely_service_line_A": <string>,
#     "most_likely_service_line_B": <string>
# }
# </json>

# <description_similarity_score>
# Assign an integer score from 1 to 5 indicating how similar the two procedure descriptions are, using the following scale:
# 1 = completely unrelated;
# 2 = somewhat similar, possibly the same medical specialty;
# 3 = highly similar, same medical specialty;
# 4 = same procedure, description worded differently;
# 5 = identical descriptions
# </description_similarity_score>

# <service_line_match_score>
# Assign an integer score from 1 to 3 indicating the likelihood that the two procedures belong to the same service line, using the following scale:
# 1 = different service lines;
# 2 = possibly the same service line;
# 3 = same service line
# </service_line_match_score>

# <most_likely_service_line_A>
# Select the service line that the first procedure description most likely belongs to, out of the list of service lines provided in <service_lines> XML tags below.
# </most_likely_service_line_A>

# <most_likely_service_line_B>
# Select the service line that the second procedure description most likely belongs to, out of the list of service lines provided in <service_lines> XML tags below.
# </most_likely_service_line_B>""" + f"""

# <service_lines>{service_lines}</service_lines>"""


# %%
system_prompt = """You are a medical coding assistant. Your task is to review a pair of procedure descriptions, classifying medical procedures based on their most appropriate service line, and return six pieces of information using the following JSON template: 
<json>
{
    "description_similarity_score": <integer>,
    "service_line_match_score": <integer>,
    "most_likely_service_line_A": <string>,
    "most_likely_service_line_B": <string>
    "outpatient_classification": <string>,
    "multiple_outpatient_classification": <integer>
}
</json>

<description_similarity_score>
Assign an integer score from 1 to 5 indicating how similar the two procedure descriptions are, using the following scale:
1 = completely unrelated;
2 = somewhat similar, possibly the same medical specialty;
3 = highly similar, same medical specialty;
4 = same procedure, description worded differently;
5 = identical descriptions
</description_similarity_score>

<service_line_match_score>
Assign an integer score from 1 to 3 indicating the likelihood that the two procedures belong to the same service line, using the following scale:
1 = different service lines;
2 = possibly the same service line;
3 = same service line
</service_line_match_score>

<most_likely_service_line_A>
Select the service line that the first procedure description most likely belongs to, out of the list of service lines provided in <service_lines> XML tags below.
</most_likely_service_line_A>

<most_likely_service_line_B>
Select the service line that the second procedure description most likely belongs to, out of the list of service lines provided in <service_lines> XML tags below.
</most_likely_service_line_B>""" + f"""

<service_lines>{service_lines}</service_lines>""" + """

<outpatient_classification>
Given a CPT code and both descriptions, assign the procedure to one of the following service lines. Assign procedures related to anesthesia or conscious sedation to "Other". If the procedure clearly belongs to more than one specialty, choose the most specific or most directly involved specialty.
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

# %%
# function for calling Claude API
def run_claude(desc_A, desc_B, cpt_code):
    instructions = f"""Here is the first procedure description: <description_A>{desc_A}</description_A>.
    Here is the second procedure description: <description_B>{desc_B}</description_B>. "Here is the CPT code: <cpt_code>{cpt_code}</cpt_code>"""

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

    return json_output['description_similarity_score'], json_output['service_line_match_score'], \
              json_output['most_likely_service_line_A'], json_output['most_likely_service_line_B'], \
            json_output['outpatient_classification'],json_output['multiple_outpatient_classification']

# %%
# function to run run_claude on each row of input file
def apply_run_claude(row):
    try:
        return run_claude(row['description_A'], row['description_B'], row['proc_code'])
    except Exception as e:
        print(f"Error: {e}")
        return (None, None, None, None, None, None)

# %%
input['proc_code'].unique().tolist()
# %%
#input_test = input.head(10).copy()
output = input.iloc[[651, 800,1000]].copy() #input.copy()

#output = input[input["proc_code"].isin(["29882"])].copy()
output[['description_similarity_score', 
       'service_line_match_score',
       'most_likely_service_line_A',
       'most_likely_service_line_B',
       'outpatient_classification',
       'multiple_outpatient_classification']] = output.apply(apply_run_claude, axis=1, result_type='expand')
#%%
output
# %%
# create a flag for if the service lines match and if it matches the input service line
output['service_lines_match_correct'] = output.apply(
    lambda row: 1 if row['most_likely_service_line_A'] == row['most_likely_service_line_B'] and 
    row['service_line'] == row['most_likely_service_line_A']
    else 0, axis=1)

# %%
# add datestamp to output file name
today = datetime.now().strftime("%Y-%m-%d")
output.to_csv(os.path.join(os.getcwd(), "output", f"procedure_descriptions_AI_review_{today}.csv"), index=False,
              encoding = 'cp1252')





# %%
# re-run the above process using the long AMA codebook description as description_B
# this new input contains the AI output from the above run, plus the long AMA codebook description
input_new = pd.read_csv(os.path.join(os.getcwd(), "input", "AI_Ouput_Round1_longdescrip.csv"),
                    encoding = 'cp1252')

# check that proc_code is unique in each row
assert input_new['proc_code'].nunique() == len(input_new)

# keep only the columns needed for the claude_run
output_new = input_new[['proc_code', 
                        'original description', 
                        'LONG AMA CODEBOOK']].copy()

# %%
# rename columns
output_new.rename(columns={
    'original description': 'description_A',
    'LONG AMA CODEBOOK': 'description_B'
}, inplace=True)


# %%
output_new[['description_similarity_score_long', 
       'service_line_match_score_long',
       'most_likely_service_line_A',
       'most likely service line long AMA codebook description']] = output_new.apply(apply_run_claude, axis=1, result_type='expand')

# %%
# combine outputs together
output_combined = input_new.merge(output_new[['proc_code',
                                              'description_similarity_score_long',
                                              'service_line_match_score_long',
                                              'most likely service line long AMA codebook description']], 
                                              on ='proc_code', how='left', validate='one_to_one')

output_combined['service_lines_match_correct_long'] = output_combined.apply(
    lambda row: 1 if row['most likely service line original'] == row['most likely service line long AMA codebook description'] and 
    row['original service line'] == row['most likely service line original']
    else 0, axis=1)

# %%
# add datestamp to output file name
today = datetime.now().strftime("%Y-%m-%d")
output_combined.to_csv(os.path.join(os.getcwd(), "output", f"procedure_descriptions_AI_review_{today}.csv"), index=False,
              encoding = 'cp1252')
