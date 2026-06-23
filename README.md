# Biosample Operations Dashboard



A Python/Streamlit portfolio project for operational reporting in biospecimen-heavy clinical or translational research workflows. The dashboard tracks sample lifecycle status, biobank inventory, shipment conditions, biomarker result reconciliation, and audit traceability using synthetic data.



> **Note:** All records are synthetic. No patient, participant, or institutional records are real.



## Dashboard Preview

![Biosample Operations Dashboard](screenshots/dashboard-overview.png)

## Why this project exists



Many life-science operations teams manage fragmented information across accession logs, freezer maps, shipment manifests, assay output files, and manual reconciliation trackers. This project demonstrates how those operational data streams can be converted into a single decision-ready reporting layer.



The project is designed to signal:



- end-to-end analytical workstream ownership;

- sample lifecycle and chain-of-custody awareness;

- operational KPI design;

- Excel-style reconciliation logic implemented in Python;

- dashboarding for non-technical scientific and business stakeholders.



## Core functionality



### 1. Executive overview

- Total samples, active-consent samples, QC review/fail count, processing delays, cold-chain excursions, reconciliation issues, and average processing delay.

- Open operations action queue prioritized by issue domain and severity.

- Editable in-session triage table for simulated operational review.



### 2. Sample lifecycle

- Tracks collection, processing, storage, lifecycle status, QC status, consent status, and chain-of-custody owner.

- Flags samples with collection-to-processing delay greater than 4 hours.

- Compares processing delay compliance across sites and sample types.



### 3. Biobank inventory

- Maps freezer, rack, box, and position-level storage.

- Estimates box occupancy and capacity utilization.

- Flags low-volume samples and QC-concerning samples.



### 4. Shipment tracker

- Tracks shipment ID, destination lab, courier, airway bill, shipped/received dates, transit days, and temperature range.

- Flags cold-chain excursions based on maximum recorded shipment temperature.

- Separates delivered, in-transit, and temperature-review shipments.



### 5. Biomarker reconciliation

- Builds an expected biomarker checklist based on study ID.

- Compares expected biomarkers against imported assay rows.

- Detects missing results, duplicate results, failed QC, QC review, matched results, and unexpected results.



### 6. Traceability drilldown

- Select a sample ID and view its master record, shipment record, biomarker results, and audit trail.

- Export selected traceability logs as CSV.



## Repository structure



```text

biosample_operations_dashboard/

├── app.py

├── data/

│   ├── audit_log.csv

│   ├── biomarker_results.csv

│   ├── biosamples.csv

│   └── shipments.csv

├── scripts/

│   └── generate_synthetic_data.py

├── src/

│   ├── __init__.py

│   ├── data_loader.py

│   └── metrics.py

├── tests/

│   └── test_metrics.py

├── requirements.txt

├── .gitignore

└── README.md

```



## Data model



| Table | Purpose | Key fields |

|---|---|---|

| `biosamples.csv` | Sample master and lifecycle register | `sample_id`, `study_id`, `sample_type`, `collection_datetime`, `processing_datetime`, `storage_datetime`, `lifecycle_status`, `qc_status`, `consent_status`, `freezer`, `rack`, `box`, `position` |

| `shipments.csv` | Shipment and cold-chain tracking | `shipment_id`, `sample_id`, `destination_lab`, `courier`, `airway_bill`, `shipped_datetime`, `received_datetime`, `temperature_max_c`, `cold_chain_flag`, `shipment_status` |

| `biomarker_results.csv` | Imported assay-output rows | `result_id`, `sample_id`, `biomarker`, `expected_result`, `result_value`, `assay_qc_status`, `reconciliation_status`, `source_file` |

| `audit_log.csv` | Chain-of-custody and operational traceability | `audit_id`, `sample_id`, `event_datetime`, `event_type`, `actor`, `previous_status`, `new_status`, `note` |



## Reconciliation logic



Expected biomarkers are mapped by `study_id`:



| Study ID | Expected biomarkers |

|---|---|

| `TRM-HS-01` | SDF-1, VEGF-A, EGF, GM-CSF, G-CSF, IL-6 |

| `ONCO-IMM-02` | VEGF-A, GRO-alpha, GM-CSF, IL-6, TNF-alpha |

| `BIOBANK-INF-03` | IL-6, TNF-alpha, G-CSF, GRO-alpha |

| `CARDIO-PLT-04` | VEGF-A, EGF, G-CSF, SDF-1 |



The app classifies each expected sample-biomarker pair as:



- `Matched`

- `Missing result`

- `Duplicate result`

- `Failed QC`

- `QC review`

- `Unexpected result`



## Run locally



```bash

# 1. Clone the repository

 git clone https://github.com/<your-username>/biosample-operations-dashboard.git

 cd biosample-operations-dashboard



# 2. Create a virtual environment

 python -m venv .venv



# Windows PowerShell

 .venv\Scripts\Activate.ps1



# macOS/Linux

 source .venv/bin/activate



# 3. Install dependencies

 pip install -r requirements.txt



# 4. Optional: regenerate synthetic data

 python scripts/generate_synthetic_data.py



# 5. Launch the dashboard

 streamlit run app.py

```



## Run tests



```bash

pytest -q

```



## Portfolio positioning



Suggested CV/GitHub bullet:



> Built a Python/Streamlit biosample operations dashboard integrating synthetic lifecycle, inventory, shipment, biomarker, and audit-log datasets; implemented KPI reporting, cold-chain exception flags, expected-vs-observed biomarker reconciliation, and sample-level traceability exports for clinical research operations use cases.



## Suggested future improvements



- Add SQLite/PostgreSQL persistence for action-queue status changes.

- Add role-based views for biobank manager, data coordinator, and logistics owner.

- Add automated email-ready weekly operations summary.

- Add batch upload of new assay-output files.

- Add Great Expectations or Pandera validation checks for incoming manifests.

- Deploy on Streamlit Community Cloud or an internal research operations server.