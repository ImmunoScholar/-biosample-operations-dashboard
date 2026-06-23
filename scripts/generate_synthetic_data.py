"""Generate synthetic biosample operations data for the Streamlit dashboard.

The data are fictional and designed for portfolio/demo use only. They model common
biospecimen operations concepts: collection, processing, storage, shipping,
assay completion, reconciliation, and audit traceability.
"""
from __future__ import annotations

from pathlib import Path
import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RNG = np.random.default_rng(42)
random.seed(42)

STUDIES = {
    "TRM-HS-01": ["PBMC", "Plasma", "Serum"],
    "ONCO-IMM-02": ["PBMC", "Plasma", "Tissue lysate"],
    "BIOBANK-INF-03": ["Whole blood", "Plasma", "Serum"],
    "CARDIO-PLT-04": ["Plasma", "Serum", "Platelet-rich plasma"],
}
SITES = ["AIIMS Trauma Centre", "Regional Site A", "Regional Site B", "Partner Clinic C"]
COHORTS = ["Control", "Trauma", "Haemorrhagic shock", "Oncology", "Inflammatory disease"]
BIOMARKERS = ["SDF-1", "VEGF-A", "EGF", "GRO-alpha", "GM-CSF", "G-CSF", "IL-6", "TNF-alpha"]
UNITS = {
    "SDF-1": "pg/mL",
    "VEGF-A": "pg/mL",
    "EGF": "pg/mL",
    "GRO-alpha": "pg/mL",
    "GM-CSF": "pg/mL",
    "G-CSF": "pg/mL",
    "IL-6": "pg/mL",
    "TNF-alpha": "pg/mL",
}
STATUS_ORDER = ["Collected", "Processed", "Stored", "Shipped", "Received Lab", "Assayed", "Archived", "Exception"]
OWNERS = ["Priya S.", "Lab Tech 01", "Lab Tech 02", "Data Coordinator", "Biobank Lead"]


def rand_dt(start: datetime, end: datetime) -> datetime:
    delta = int((end - start).total_seconds())
    return start + timedelta(seconds=int(RNG.integers(0, delta)))


def make_samples(n: int = 260) -> pd.DataFrame:
    rows = []
    start = datetime(2025, 1, 5, 8, 0)
    end = datetime(2025, 12, 15, 18, 0)

    for i in range(1, n + 1):
        study_id = random.choice(list(STUDIES.keys()))
        sample_type = random.choice(STUDIES[study_id])
        collection_dt = rand_dt(start, end)
        processing_delay_hours = max(0.4, RNG.normal(3.2, 1.6))
        if RNG.random() < 0.11:
            processing_delay_hours += RNG.uniform(3.5, 12)
        processing_dt = collection_dt + timedelta(hours=float(processing_delay_hours))
        storage_dt = processing_dt + timedelta(hours=float(max(0.2, RNG.normal(1.4, 0.7))))
        status = RNG.choice(STATUS_ORDER, p=[0.05, 0.07, 0.20, 0.12, 0.12, 0.32, 0.08, 0.04])
        qc_status = RNG.choice(["Pass", "Review", "Fail"], p=[0.82, 0.13, 0.05])
        consent_status = RNG.choice(["Active", "Restricted", "Withdrawn"], p=[0.90, 0.07, 0.03])
        volume = max(35, int(RNG.normal(640, 190)))
        freezer = f"FZ-{int(RNG.integers(1, 7)):02d}"
        rack = f"R{int(RNG.integers(1, 13)):02d}"
        box = f"B{int(RNG.integers(1, 26)):02d}"
        position = f"{chr(65 + int(RNG.integers(0, 8)))}{int(RNG.integers(1, 13)):02d}"
        rows.append(
            {
                "sample_id": f"S-2025-{i:04d}",
                "participant_id": f"P-{int(RNG.integers(1000, 9999))}",
                "study_id": study_id,
                "site": random.choice(SITES),
                "cohort": random.choice(COHORTS),
                "sample_type": sample_type,
                "collection_datetime": collection_dt,
                "processing_datetime": processing_dt,
                "storage_datetime": storage_dt,
                "lifecycle_status": status,
                "qc_status": qc_status,
                "consent_status": consent_status,
                "volume_ul": volume,
                "processing_delay_hours": round(processing_delay_hours, 2),
                "freezer": freezer,
                "rack": rack,
                "box": box,
                "position": position,
                "storage_temperature_c": RNG.choice([-80, -20, 4], p=[0.68, 0.22, 0.10]),
                "chain_of_custody_owner": random.choice(OWNERS),
                "last_updated": storage_dt + timedelta(days=int(RNG.integers(0, 90))),
            }
        )
    return pd.DataFrame(rows)


def make_shipments(samples: pd.DataFrame) -> pd.DataFrame:
    eligible = samples[samples["lifecycle_status"].isin(["Shipped", "Received Lab", "Assayed", "Archived"])]
    rows = []
    labs = ["Central Immunology Lab", "External Biomarker CRO", "Genomics Partner Lab"]
    couriers = ["WorldCourier", "DHL Medical Express", "BlueDart Cold Chain"]
    for idx, row in eligible.iterrows():
        if RNG.random() < 0.84:
            shipped_dt = pd.to_datetime(row["storage_datetime"]) + timedelta(days=int(RNG.integers(2, 35)))
            transit_days = int(RNG.integers(1, 6))
            received_dt = shipped_dt + timedelta(days=transit_days) if RNG.random() > 0.08 else pd.NaT
            temp_min = round(float(RNG.normal(-78, 4)), 1)
            temp_max = round(float(RNG.normal(-66, 7)), 1)
            if RNG.random() < 0.10:
                temp_max = round(float(RNG.uniform(-35, 8)), 1)
            cold_chain_flag = "Excursion" if temp_max > -50 else "Within range"
            if pd.isna(received_dt):
                shipment_status = "In transit"
            elif cold_chain_flag == "Excursion":
                shipment_status = "Received - temperature review"
            else:
                shipment_status = "Delivered"
            rows.append(
                {
                    "shipment_id": f"SHIP-{idx+1:05d}",
                    "sample_id": row["sample_id"],
                    "destination_lab": random.choice(labs),
                    "courier": random.choice(couriers),
                    "airway_bill": f"AWB{int(RNG.integers(10000000, 99999999))}",
                    "shipped_datetime": shipped_dt,
                    "received_datetime": received_dt,
                    "transit_days": transit_days if not pd.isna(received_dt) else np.nan,
                    "temperature_min_c": temp_min,
                    "temperature_max_c": temp_max,
                    "cold_chain_flag": cold_chain_flag,
                    "shipment_status": shipment_status,
                }
            )
    return pd.DataFrame(rows)


def expected_biomarkers_for(row: pd.Series) -> list[str]:
    if row["study_id"] == "TRM-HS-01":
        return ["SDF-1", "VEGF-A", "EGF", "GM-CSF", "G-CSF", "IL-6"]
    if row["study_id"] == "ONCO-IMM-02":
        return ["VEGF-A", "GRO-alpha", "GM-CSF", "IL-6", "TNF-alpha"]
    if row["study_id"] == "BIOBANK-INF-03":
        return ["IL-6", "TNF-alpha", "G-CSF", "GRO-alpha"]
    return ["VEGF-A", "EGF", "G-CSF", "SDF-1"]


def make_biomarkers(samples: pd.DataFrame, shipments: pd.DataFrame) -> pd.DataFrame:
    received_ids = set(shipments.loc[shipments["shipment_status"].str.contains("Delivered|Received", regex=True), "sample_id"])
    assayed_ids = set(samples.loc[samples["lifecycle_status"].isin(["Assayed", "Archived"]), "sample_id"])
    result_rows = []
    result_counter = 1
    for _, row in samples.iterrows():
        expected = expected_biomarkers_for(row)
        should_have_results = row["sample_id"] in received_ids or row["sample_id"] in assayed_ids
        for biomarker in expected:
            if not should_have_results and RNG.random() > 0.05:
                continue
            if RNG.random() < 0.10:
                # Missing result; it will be inferred in reconciliation, not emitted as a result row.
                continue
            assay_date = pd.to_datetime(row["storage_datetime"]) + timedelta(days=int(RNG.integers(4, 55)))
            qc = RNG.choice(["Pass", "Review", "Fail"], p=[0.86, 0.09, 0.05])
            value = round(float(np.exp(RNG.normal(4.4, 0.7))), 2)
            reconcile = "Matched"
            if qc == "Fail":
                reconcile = "Failed QC"
            result_rows.append(
                {
                    "result_id": f"RES-{result_counter:06d}",
                    "sample_id": row["sample_id"],
                    "biomarker": biomarker,
                    "expected_result": "Yes",
                    "result_value": value,
                    "unit": UNITS[biomarker],
                    "assay_datetime": assay_date,
                    "assay_qc_status": qc,
                    "reconciliation_status": reconcile,
                    "source_file": f"assay_batch_{int(RNG.integers(1, 16)):02d}.csv",
                }
            )
            result_counter += 1
            if RNG.random() < 0.035:
                result_rows.append(
                    {
                        "result_id": f"RES-{result_counter:06d}",
                        "sample_id": row["sample_id"],
                        "biomarker": biomarker,
                        "expected_result": "Yes",
                        "result_value": round(value * float(RNG.normal(1.0, 0.12)), 2),
                        "unit": UNITS[biomarker],
                        "assay_datetime": assay_date + timedelta(hours=2),
                        "assay_qc_status": "Review",
                        "reconciliation_status": "Duplicate result",
                        "source_file": f"assay_batch_{int(RNG.integers(1, 16)):02d}.csv",
                    }
                )
                result_counter += 1
        # A few unexpected biomarkers to show operational reconciliation failures.
        if should_have_results and RNG.random() < 0.04:
            unexpected = random.choice([b for b in BIOMARKERS if b not in expected])
            result_rows.append(
                {
                    "result_id": f"RES-{result_counter:06d}",
                    "sample_id": row["sample_id"],
                    "biomarker": unexpected,
                    "expected_result": "No",
                    "result_value": round(float(np.exp(RNG.normal(4.1, 0.8))), 2),
                    "unit": UNITS[unexpected],
                    "assay_datetime": pd.to_datetime(row["storage_datetime"]) + timedelta(days=int(RNG.integers(4, 55))),
                    "assay_qc_status": "Review",
                    "reconciliation_status": "Unexpected result",
                    "source_file": f"assay_batch_{int(RNG.integers(1, 16)):02d}.csv",
                }
            )
            result_counter += 1
    return pd.DataFrame(result_rows)


def make_audit_log(samples: pd.DataFrame, shipments: pd.DataFrame, biomarkers: pd.DataFrame) -> pd.DataFrame:
    rows = []
    event_counter = 1
    for _, row in samples.iterrows():
        base_events = [
            (row["collection_datetime"], "Sample collected", "Created", "Collected"),
            (row["processing_datetime"], "Sample processed", "Collected", "Processed"),
            (row["storage_datetime"], "Sample stored", "Processed", "Stored"),
        ]
        for event_dt, event_type, prev_status, new_status in base_events:
            rows.append(
                {
                    "audit_id": f"AUD-{event_counter:06d}",
                    "sample_id": row["sample_id"],
                    "event_datetime": event_dt,
                    "event_type": event_type,
                    "actor": random.choice(OWNERS),
                    "previous_status": prev_status,
                    "new_status": new_status,
                    "note": "Auto-generated synthetic traceability event.",
                }
            )
            event_counter += 1
    for _, row in shipments.iterrows():
        rows.append(
            {
                "audit_id": f"AUD-{event_counter:06d}",
                "sample_id": row["sample_id"],
                "event_datetime": row["shipped_datetime"],
                "event_type": "Shipment dispatched",
                "actor": "Logistics Coordinator",
                "previous_status": "Stored",
                "new_status": "Shipped",
                "note": f"Courier={row['courier']}; AWB={row['airway_bill']}",
            }
        )
        event_counter += 1
        if not pd.isna(row["received_datetime"]):
            rows.append(
                {
                    "audit_id": f"AUD-{event_counter:06d}",
                    "sample_id": row["sample_id"],
                    "event_datetime": row["received_datetime"],
                    "event_type": "Shipment received",
                    "actor": "Receiving Lab",
                    "previous_status": "Shipped",
                    "new_status": row["shipment_status"],
                    "note": f"Cold chain={row['cold_chain_flag']}; max temp={row['temperature_max_c']} C",
                }
            )
            event_counter += 1
    for _, row in biomarkers.iterrows():
        if RNG.random() < 0.35:
            rows.append(
                {
                    "audit_id": f"AUD-{event_counter:06d}",
                    "sample_id": row["sample_id"],
                    "event_datetime": row["assay_datetime"],
                    "event_type": "Biomarker result imported",
                    "actor": "Data Coordinator",
                    "previous_status": "Received Lab",
                    "new_status": "Result imported",
                    "note": f"{row['biomarker']} from {row['source_file']}; reconcile={row['reconciliation_status']}",
                }
            )
            event_counter += 1
    return pd.DataFrame(rows).sort_values(["sample_id", "event_datetime"])


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    samples = make_samples()
    shipments = make_shipments(samples)
    biomarkers = make_biomarkers(samples, shipments)
    audit_log = make_audit_log(samples, shipments, biomarkers)

    samples.to_csv(DATA_DIR / "biosamples.csv", index=False)
    shipments.to_csv(DATA_DIR / "shipments.csv", index=False)
    biomarkers.to_csv(DATA_DIR / "biomarker_results.csv", index=False)
    audit_log.to_csv(DATA_DIR / "audit_log.csv", index=False)
    print(f"Generated {len(samples)} samples, {len(shipments)} shipments, {len(biomarkers)} biomarker rows, {len(audit_log)} audit events.")


if __name__ == "__main__":
    main()
