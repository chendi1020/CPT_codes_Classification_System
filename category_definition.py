"""
Category descriptions for medical procedure classification.

This module contains the detailed descriptions for each service line category

used in both single mode and multi mode assessments.

"""


CATEGORY_DESCRIPTIONS = {

1: """CATEGORY: Neurology

Outpatient neurology focuses on diagnosing and treating disorders of the nervous system, including the brain, spinal cord, and peripheral nerves, outside of a hospital setting

- Medical Management of neurological conditions ranging from headaches and sleep disorders to more serious conditions like stroke, Parkinson's disease, multiple sclerosis and cerebellar ataxia, epilepsy, meningitis, 
traumatic brain injuries and other cranial or nervous system disorders
- Outpatient diagnostic tests range from nerve conduction studies (NCS/EMG), electroencephalograms (EEG), Autonomic reflex testing, sensory testing for pain, temperature, or vibration, and Botulinum Toxin Injections 
used for chronic migraine, dystonia, spasticity, and hemifacial spasm. Performs autonomic testing, which assesses the function of the autonomic nervous system. 
Do not include any surgical procedures. Do not include procedures that require general anesthesia or intra operative and post procedure monitoring. Surgical procedures include those that a neurosurgeon would provide 
[for example, Craniotomy, Endoscopic Brain Surgery, Aneurysm Clipping, Hydrocephalus Shunt Placement, Lesionectomy, Deep Brain Stimulation (DBS), Carotid Endarterectomy, Laminectomy, Discectomy, Spinal Fusion, Spinal 
Tumor Resection, or nerve repair ].""",

2: """CATEGORY: Nephrology 

Outpatient Nephrology focuses on the care of patients with kidney-related conditions like acute and chronic renal failure, electrolyte and fluid imbalances, nephrotic and nephritic syndromes, and glomerular disorders
 like glomerulonephritis and polycystic kidney disease. Nephrologists, or kidney specialists, diagnose and manage these conditions, aiming to preserve kidney function

- perform various procedures, including renal biopsies, dialysis access procedures like inserting and managing dialysis catheters that may include angiography and angioplasty to evaluate arteriovenous fistulas and grafts
 used for dialysis access as well as managing dialysis treatments for patients with kidney failure, managing acute and chronic kidney disease interpreting various blood and urine tests to evaluate kidney function and treating and managing hypertension for patients
 with kidney disease. 
- Nephrologists evaluate patients for kidney transplantation, manage pre- and post-transplant care, and work with transplant surgeons""",


3: """CATEGORY: Urology

Outpatient urology focuses on providing medical and surgical care for conditions of the urinary tract and male reproductive system in a non-hospital setting. This often includes diagnostic services, minor procedures,
 and follow-up care

- Examples of common outpatient urology procedures include cystoscopies, ureteroscopies, lithotripsy, vasectomies, and certain prostate procedures like prostate biopsies, or for prostate enlargement Transurethral Resection
 of the Prostate (TUIP) or Urolift, and urinary track imagining such as Retrograde pyelography.
- Urologists also manage conditions like urinary incontinence and may perform procedures such as sacral neuromodulation, bladder stretching, insertion of urinary catheters or urethral injection for urinary leakage or vesicoureteral
 reflux. They also manage bladder stones and bladder conditions""",


4: """CATEGORY: Pulmonology

Outpatient pulmonology focuses on diagnosing, treating, and managing lung and respiratory conditions in a non-hospitalized setting.

- Covers a wide range of conditions, including asthma, COPD, pulmonary fibrosis, and sleep apnea. They utilize various diagnostic tools like pulmonary function tests, bronchoscopies to diagnose conditions like lung cancer,
 pneumonia, and lung collapse (pneumothorax) or pleural effusion and pulmonary embolism, also assess lung health and function also involving ventilator management for patients requiring ventilator support
- Procedures may include Bronchoscopy, Endobronchial Ultrasound, Thoracoscopy, Pulmonary Function Tests including spirometry, Airway Recanalization or stenting, Balloon Bronchoplasty, Pleurodesis and Thoracentesis
- Pulmonologists manage lung conditions through medication management, oxygen therapy, and pulmonary rehabilitation, and often provide smoking cessation support""",

5: """CATEGORY: General surgery

Outpatient general surgery involves surgical procedures that allow patients to return home the same day, avoiding overnight hospital stays often referred to as same-day or ambulatory surgery

- Covers a wide range of procedures related to the abdomen, breast, head and neck, blood vessels, and digestive tract, as well as treatment for injuries, deformities, and other conditions needing surgical intervention.
- Some common Outpatient General Surgery Procedures include gallbladder removal, hemorrhoid removal, hernia repair, removal of breast, axial or back lesions, colonoscopy, endoscopy, tonsillectomy
- These services are performed in an outpatient surgical clinic, a same day clinic, or an ambulatory surgery clinic""",


6: """CATEGORY: Medical Orthopedics

Medical Orthopedics focuses on non-surgical management of musculoskeletal conditions

- Address issues with bones, joints, ligaments, tendons, and muscles. Covers care for arthritis, joint inflammation, tendonitis, bursitis, back pain, fractures, sprains, strains, dislocations, bone or joint infections
- Commonly performs booting, bracing or casting, injections like cortisone shots to reduce pain and inflammation in joints, including the hands, hip, knee, shoulder, spine, and wrist, Gel injections (viscosupplementation), 
Facet joint injections, Epidural injections including cervical and lumbar epidural injections, nerve blocks, and fluid drainage or joint aspiration.
- These services would NOT be performed in an outpatient surgical clinic, a same day clinic, or an ambulatory surgery clinic, but would rather take place during an outpatient office visit.

Do not include surgical procedures. Surgical procedures that are commonly performed by an orthopedic surgeon should be excluded [for example, major joint and limb surgeries amputation, disarticulation, reimplantation, 
arthroplasty, or bone grafting and reconstruction]""",

7: """CATEGORY: Orthopedic Surgery

Outpatient orthopedic surgery address musculoskeletal conditions affecting bones, joints, ligaments, or tendons through minimally invasive surgical intervention 

- Common procedures include Rotator Cuff Repair, Ligament Repair, Hand, Wrist, Foot, and Ankle Surgeries including arthroscopy.
- Orthopedic surgeons perform minimally invasive arthroscopic surgeries to fracture repairs and joint replacements. Some common procedures include knee, hip, and 
shoulder arthroscopy, fracture repair with screws, pins, or plates, tendon or ligament repair for example ACL reconstruction or rotator cuff repair, foot and ankle 
surgery like bunionectomies, toe deformity correction, and hand and wrist surgery like carpal tunnel release, trigger finger release, minor amputations, such as a toe 
amputation as well as wound debridement for conditions such as osteomyelitis.
- These services are performed in an outpatient surgical clinic, a same day clinic, or an ambulatory surgery clinic
"""

}

# old categories
CATEGORY_DESCRIPTIONS_OLD = {
    9: "CATEGORY: Behavioral Health Non-Crisis Services - Focuses on the connection between behaviors, mental health, and overall well-being. Includes the prevention and treatment of mental health disorders, substance use issues, and emotional challenges. Does not include crisis intervention-related services.",
    10: "CATEGORY: Behavioral Health Crisis Services - Focuses on the connection between behaviors, mental health, and overall well-being. Includes outpatient psychotherapy crisis and crisis intervention mental health services.",
    11: "CATEGORY: Cardiac Rehabilitation - Encompasses supervised exercise programs, cardiac risk assessments, nutritional counseling, education and support groups, and behavioral health support. Additional services include individualized care plans, follow-up monitoring, medication management, family education, and stress management techniques.",
    12: "CATEGORY: Cardiovascular Care Non-Invasive - Specializes in preventing, diagnosing, treating, and providing supportive care for heart and vascular diseases. Involves procedures that do not require incisions or direct entry into the body, such as electrocardiograms (ECG), echocardiography, and other imaging techniques.",
    13: "CATEGORY: Cardiovascular Care Invasive - Specializes in preventing, diagnosing, treating, and providing supportive care for heart and vascular diseases. Includes procedures that require incisions or direct access to the body, such as cardiac catheterization, angioplasty, and stent placement.",
    14: "CATEGORY: Dental Services - Provides basic and preventive oral healthcare within primary care settings. Includes emergency oral health services, preventive care, restorative treatments, surgical procedures, and rehabilitative services such as dental cleanings, x-rays, tooth extractions, and dentures.",
    15: "CATEGORY: Diagnostic Imaging Computed Tomography (CT) Scan - Offers imaging services used for diagnosing medical conditions. Uses X-rays and computer technology to create detailed cross-sectional images of the body.",
    16: "CATEGORY: Diagnostic Imaging X-ray - Offers imaging services used for diagnosing medical conditions. Uses radiation to produce images of the body's internal structures.",
    17: "CATEGORY: Diagnostic Imaging Magnetic Resonance Imaging (MRI) - Offers imaging services used for diagnosing medical conditions. Uses magnets and radio waves to generate detailed images, particularly of soft tissues.",
    18: "CATEGORY: Diagnostic Imaging Ultrasound - Offers imaging services used for diagnosing medical conditions. Uses high-frequency sound waves for real-time imaging, commonly used in pregnancy monitoring and abdominal diagnostics.",
    19: "CATEGORY: Diagnostic Imaging Other Services - Offers imaging services used for diagnosing medical conditions. Includes mammography, nuclear medicine imaging, fluoroscopy, interventional radiology, and bone densitometry (DEXA scans).",
    20: "CATEGORY: Emergency Care - Provides care in an emergency room setting for various medical conditions, from minor injuries to life-threatening emergencies. Does not include services that can be managed in urgent care settings.",
    21: "CATEGORY: Eye Care Routine Services - Includes routine and advanced eye care services.Covers routine eye exams, glaucoma and diabetic retinopathy screenings, cataract management, and the prescription of glasses or contact lenses. Also includes care for minor eye infections or injuries and referrals to ophthalmologists for advanced treatments.",
    22: "CATEGORY: Eye Care Advanced Services - Includes routine and advanced eye care services. Focuses on diagnosing and treating ocular conditions and diseases, managed by ophthalmologists. Services include the removal of foreign objects, treatment of conjunctival lacerations, corneal transplants, and advanced treatments for glaucoma, cataracts, and intraocular pressure.",
    23: "CATEGORY: Health Screenings & Preventive Care - Focuses on early detection, prevention, and management of diseases to improve health outcomes in underserved communities. Includes screenings for cancer, cardiovascular disease, diabetes, vision and hearing, osteoporosis, mental health, substance use, tobacco use, and infectious diseases.",
    24: "CATEGORY: Infusion Center Biologic & Specialty Drug Infusions - Provides intravenous therapy in an outpatient setting under the supervision of healthcare professionals. Administration of biologically derived or highly specialized drugs, including monoclonal antibodies, immunotherapies, and biosimilars, for conditions such as cancer and autoimmune diseases.",
    25: "CATEGORY: Infusion Center Chemotherapy - Provides intravenous therapy in an outpatient setting under the supervision of healthcare professionals. Intravenous administration of cytotoxic drugs designed to destroy or inhibit cancer cell growth.",
    26: "CATEGORY: Oncology Services - Encompasses oncology consultations, diagnostic imaging, palliative care services, nutritional counseling, treatment planning, radiopharmaceuticals, and psychosocial support.",
    27: "CATEGORY: Podiatry - Specializes in foot care, including diabetic foot assessments, wound care, nail treatments, orthotic fittings, and education on foot health.",
    28: "CATEGORY: Therapies and Rehabilitation Services - Supports patients recovering from injuries, surgeries, or chronic conditions through physical, occupational, and speech therapies."
}


# Mapping of category numbers to field names used in single mode

CATEGORY_NAMES = {
1: "likely_neurology",
2: "likely_nephrology", 
3: "likely_urology",
4: "likely_pulmonology",
5: "likely_general_surgery",
6: "likely_medical_orthopedics",
7: "likely_orthopedic_surgery",
}

CATEGORY_NAMES_OLD =  {
    9: "likely_behavioral_health_non_crisis",
    10: "likely_behavioral_health_crisis",
    11: "likely_cardiac_rehabilitation",
    12: "likely_cardiovascular_non_invasive",
    13: "likely_cardiovascular_invasive",
    14: "likely_dental_services",
    15: "likely_diagnostic_ct_scan",
    16: "likely_diagnostic_xray",
    17: "likely_diagnostic_mri",
    18: "likely_diagnostic_ultrasound",
    19: "likely_diagnostic_other_imaging",
    20: "likely_emergency_care",
    21: "likely_eye_care_routine",
    22: "likely_eye_care_advanced",
    23: "likely_health_screenings_preventive",
    24: "likely_infusion_biologic_specialty",
    25: "likely_infusion_chemotherapy",
    26: "likely_oncology_services",
    27: "likely_podiatry",
    28: "likely_therapies_rehabilitation"
}


def get_single_mode_category_text(combine_old=False):
    """Generate the category definitions text for single mode prompt"""
    category_text = "Category Definitions:\n\n"
    
    if combine_old:
        combined_descriptions = {**CATEGORY_DESCRIPTIONS, **CATEGORY_DESCRIPTIONS_OLD}
        categories_to_use = combined_descriptions
    else:
        categories_to_use = CATEGORY_DESCRIPTIONS

    for i in sorted(categories_to_use.keys()):
        # Extract just the category name and description, formatting for single mode
        full_desc = categories_to_use[i]

        if full_desc.startswith("CATEGORY: "):
            # Remove "CATEGORY: " prefix and reformat
            category_name = full_desc.split('\n')[0].replace("CATEGORY: ", "").strip().upper()
            description = '\n'.join(full_desc.split('\n')[1:]).strip()
            category_text += f"{i}. {category_name}: {description}\n\n"
        else:
            category_text += f"{i}. {full_desc}\n\n"

    return category_text.strip()
