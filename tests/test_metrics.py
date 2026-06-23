import pandas as pd

from src.metrics import build_reconciliation, calculate_kpis, inventory_capacity


def test_calculate_kpis_counts_operational_exceptions():
    samples = pd.DataFrame(
        {
            "sample_id": ["S1", "S2", "S3"],
            "consent_status": ["Active", "Restricted", "Active"],
            "qc_status": ["Pass", "Review", "Fail"],
            "processing_delay_hours": [2.0, 5.5, 9.0],
        }
    )
    shipments = pd.DataFrame(
        {
            "sample_id": ["S1", "S3"],
            "cold_chain_flag": ["Within range", "Excursion"],
        }
    )
    biomarkers = pd.DataFrame(
        {
            "result_id": ["R1", "R2", "R3"],
            "reconciliation_status": ["Matched", "Failed QC", "Duplicate result"],
        }
    )
    kpis = calculate_kpis(samples, shipments, biomarkers)
    assert kpis["total_samples"] == 3
    assert kpis["active_samples"] == 2
    assert kpis["qc_fail_or_review"] == 2
    assert kpis["delayed_processing"] == 2
    assert kpis["cold_chain_excursions"] == 1
    assert kpis["reconciliation_issues"] == 2


def test_build_reconciliation_detects_missing_and_duplicate_results():
    samples = pd.DataFrame(
        {
            "sample_id": ["S1"],
            "study_id": ["CARDIO-PLT-04"],
            "sample_type": ["Plasma"],
        }
    )
    biomarkers = pd.DataFrame(
        {
            "result_id": ["R1", "R2"],
            "sample_id": ["S1", "S1"],
            "biomarker": ["VEGF-A", "VEGF-A"],
            "expected_result": ["Yes", "Yes"],
            "assay_qc_status": ["Pass", "Review"],
            "assay_datetime": pd.to_datetime(["2025-01-05", "2025-01-06"]),
            "source_file": ["batch_01.csv", "batch_02.csv"],
        }
    )
    recon = build_reconciliation(samples, biomarkers)
    statuses = dict(zip(recon["biomarker"], recon["reconciliation_status"]))
    assert statuses["VEGF-A"] == "Duplicate result"
    assert statuses["EGF"] == "Missing result"
    assert statuses["G-CSF"] == "Missing result"
    assert statuses["SDF-1"] == "Missing result"


def test_inventory_capacity_uses_box_level_slots():
    samples = pd.DataFrame(
        {
            "freezer": ["FZ-01", "FZ-01", "FZ-01"],
            "rack": ["R01", "R01", "R01"],
            "box": ["B01", "B01", "B01"],
            "position": ["A01", "A02", "A02"],
            "volume_ul": [500, 150, 250],
        }
    )
    capacity = inventory_capacity(samples)
    assert int(capacity.loc[0, "occupied_slots"]) == 2
    assert int(capacity.loc[0, "low_volume_samples"]) == 1
