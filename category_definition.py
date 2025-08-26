"""
Category descriptions for medical procedure classification.

This module contains the detailed descriptions for each service line category

used in both single mode and multi mode assessments.

"""


CATEGORY_DESCRIPTIONS = {

1: """CATEGORY: Neurology

Outpatient neurology focuses on diagnosing and treating disorders of the nervous system, including the brain, spinal cord, and peripheral nerves, outside of a hospital setting

Management of neurological conditions ranging from headaches and sleep disorders to more serious conditions like stroke, Parkinson's disease, multiple sclerosis and cerebellar ataxia, epilepsy, meningitis, traumatic
 brain injuries and other cranial or nervous system disorders

Outpatient procedures range from nerve conduction studies (NCS/EMG), electroencephalograms (EEG), lumbar punctures, and various injections. Performs autonomic testing, which assesses the function of the autonomic nervous
 system. Some neurologists with specialized training can perform endovascular procedures like angiograms and skin and muscle biopsies""",


2: """CATEGORY: Nephrology 

Outpatient Nephrology focuses on the care of patients with kidney-related conditions like acute and chronic renal failure, electrolyte and fluid imbalances, nephrotic and nephritic syndromes, and glomerular disorders
 like glomerulonephritis and polycystic kidney disease. Nephrologists, or kidney specialists, diagnose and manage these conditions, aiming to preserve kidney function

perform various procedures, including renal biopsies, dialysis access procedures like inserting and managing dialysis catheters that may include angiography and angioplasty to evaluate arteriovenous fistulas and grafts
 used for dialysis access as well as managing dialysis treatments for patients with kidney failure, managing acute and chronic kidney disease interpreting various blood and urine tests to evaluate kidney function and treating and managing hypertension for patients
 with kidney disease. 

Nephrologists evaluate patients for kidney transplantation, manage pre- and post-transplant care, and work with transplant surgeons""",


3: """CATEGORY: Urology

Outpatient urology focuses on providing medical and surgical care for conditions of the urinary tract and male reproductive system in a non-hospital setting. This often includes diagnostic services, minor procedures,
 and follow-up care

Examples of common outpatient urology procedures include cystoscopies, ureteroscopies, lithotripsy, vasectomies, and certain prostate procedures like prostate biopsies, or for prostate enlargement Transurethral Resection
 of the Prostate (TUIP) or Urolift, and urinary track imagining such as Retrograde pyelography.

Urologist also manage conditions like urinary incontinence and may perform procedures such as sacral neuromodulation, bladder stretching, insertion of urinary catheters or urethral injection for urinary leakage or vesicoureteral
 reflux. They also manage bladder stones and bladder conditions""",


4: """CATEGORY: Pulmonology

Outpatient pulmonology focuses on diagnosing, treating, and managing lung and respiratory conditions in a non-hospitalized setting.

Covers a wide range of conditions, including asthma, COPD, pulmonary fibrosis, and sleep apnea. They utilize various diagnostic tools like pulmonary function tests, bronchoscopies to diagnose conditions like lung cancer,
 pneumonia, and lung collapse (pneumothorax) or pleural effusion and pulmonary embolism, also assess lung health and function also involving ventilator management for patients requiring ventilator support

Procedures may include Bronchoscopy, Endobronchial Ultrasound, Thoracoscopy, Pulmonary Function Tests including spirometry, Airway Recanalization or stenting, Balloon Bronchoplasty, Pleurodesis and Thoracentesis

Pulmonologists manage lung conditions through medication management, oxygen therapy, and pulmonary rehabilitation, and often provide smoking cessation support""",


5: """CATEGORY: General surgery

Outpatient general surgery involves surgical procedures that allow patients to return home the same day, avoiding overnight hospital stays often referred to as same-day or ambulatory surgery

Covers a wide range of procedures related to the abdomen, breast, head and neck, blood vessels, and digestive tract, as well as treatment for injuries, deformities, and other conditions needing surgical intervention.

Some common Outpatient General Surgery Procedures include gallbladder removal, hemorrhoid removal, hernia repair, removal of breast, axial or back lesions, colonoscopy, endoscopy, tonsillectomy""",


6: """CATEGORY: Dialysis

Included under nephrology""",


7: """CATEGORY: Medical Orthopedics

Medical Orthopedics focuses on non-surgical management of musculoskeletal conditions address issues with bones, joints, ligaments, tendons, and muscles.

Covers care for arthritis, joint inflammation, tendonitis, bursitis, back pain, fractures, sprains, strains, dislocations, bone or joint infections

Commonly performs booting, bracing or casting, injections like cortisone shots to reduce pain and inflammation in joints, including the hands, hip, knee, shoulder, spine, and wrist, Gel injections (viscosupplementation),
 Facet joint injections, Epidural injections including cervical and lumbar epidural injections, nerve blocks, and fluid drainage or joint aspiration""",


8: """CATEGORY: Orthopedic Surgery

Outpatient orthopedic surgery address musculoskeletal conditions affecting bones, joints, ligaments, or tendons through surgical intervention while minimizing the patient's time spent in a hospital setting.

Common procedures include Spinal Surgeries, Rotator Cuff Repair, Ligament Repair, Hand, Wrist, Foot, and Ankle Surgeries including arthroscopy.

Orthopedic surgeons perform minimally invasive arthroscopic surgeries to fracture repairs and joint replacements. Some common procedures include knee, hip, and shoulder arthroscopy, fracture repair with screws, pins,
 or plates, tendon or ligament repair for example ACL reconstruction or rotator cuff repair, foot and ankle surgery like bunionectomies, toe deformity correction, and ankle arthroscopy, hand and wrist surgery like carpal tunnel release, trigger finger release,
 and wrist arthroscopy, and spinal procedures for example minimally invasive spinal fusions, discectomies, and laminectomies and amputations as well as wound debridement for conditions such as osteomyelitis"""

}



# Mapping of category numbers to field names used in single mode

CATEGORY_NAMES = {
1: "likely_neurology",
2: "likely_nephrology", 
3: "likely_urology",
4: "likely_pulmonology",
5: "likely_general_surgery",
6: "likely_dialysis",
7: "likely_medical_orthopedics",
8: "likely_orthopedic_surgery",
}



def get_single_mode_category_text():

    """Generate the category definitions text for single mode prompt
    """

    category_text = "Category Definitions:\n\n"


    for i in range(1, len(CATEGORY_NAMES)+1):

        # Extract just the category name and description, formatting for single mode

        full_desc = CATEGORY_DESCRIPTIONS[i]

        if full_desc.startswith("CATEGORY: "):

        # Remove "CATEGORY: " prefix and reformat
            category_name = full_desc.split('\n')[0].replace("CATEGORY:", "").upper()

            description = '\n'.join(full_desc.split('\n')[1:])

            category_text += f"{i}.{category_name}:{description}\n\n"

        else:
            category_text += f"{i}.{full_desc}\n\n"

    return category_text.strip()
