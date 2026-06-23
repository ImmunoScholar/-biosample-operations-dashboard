"""Metric and reconciliation logic for the Biosample Operations Dashboard."""
from __future__ import annotations

import pandas as pd

EXPECTED_BIOMARKERS = {
    "TRM-HS-01": ["SDF-1", "VEGF-A", "EGF", "GM-CSF", "G-CSF", "IL-6"],
    "ONCO-IMM-02": ["VEGF-A", "GRO-alpha", "GM-CSF", "IL-6", "TNF-alpha"],
    "BIOBANK-INF-03": ["IL-6", "TNF-alpha", "G-CSF", "GRO-alpha"],
    "CARDIO-PLT-04": ["VEGF-A", "EGF", "G-CSF", "SDF-1"],
}


def calculate_kpis(samples: pd.DataFrame, shipments: pd.DataFrame, biomarkers: pd.DataFrame) -> dict[str, float | int]:
    """Return operational headline KPIs."""
    total_samples = int(samples["sample_id"].nunique())
    active_samples = int(samples.loc[samples["consent_status"].eq("Active"), "sample_id"].nunique())
    qc_fail_or_review = int(samples.loc[samples["qc_status"].isin(["Fail", "Review"]), "sample_id"].nunique())
    delayed_processing = int(samples.loc[samples["processing_delay_hours"].gt(4), "sample_id"].nunique())
    cold_chain_excursions = int(shipments.loc[shipments["cold_chain_flag"].eq("Excursion"), "sample_id"].nunique()) if not shipments.empty else 0
    reconciliation_issues = int(
        biomarkers.loc[~biomarkers["reconciliation_status"].eq("Matched"), "result_id"].nunique()
    ) if not biomarkers.empty else 0
    avg_processing_delay = round(float(samples["processing_delay_hours"].mean()), 2) if not samples.empty else 0.0
    return {
        "total_samples": total_samples,
        "active_samples": active_samples,
        "qc_fail_or_review": qc_fail_or_review,
        "delayed_processing": delayed_processing,
        "cold_chain_excursions": cold_chain_excursions,
        "reconciliation_issues": reconciliation_issues,
        "avg_processing_delay": avg_processing_delay,
    }


def build_expected_results(samples: pd.DataFrame) -> pd.DataFrame:
    """Expand each sample into its expected biomarker checklist."""
    rows: list[dict[str, str]] = []
    for _, sample in samples.iterrows():
        for biomarker in EXPECTED_BIOMARKERS.get(sample["study_id"], []):
            rows.append(
                {
                    "sample_id": sample["sample_id"],
                    "study_id": sample["study_id"],
                    "sample_type": sample["sample_type"],
                    "biomarker": biomarker,
                }
            )
    return pd.DataFrame(rows)


def build_reconciliation(samples: pd.DataFrame, biomarkers: pd.DataFrame) -> pd.DataFrame:
    """Compare expected biomarker checklist against imported biomarker rows."""
    expected = build_expected_results(samples)
    if expected.empty:
        return pd.DataFrame()

    observed = biomarkers.copy()
    if observed.empty:
        expected["reconciliation_status"] = "Missing result"
        return expected

    observed_counts = (
        observed.groupby(["sample_id", "biomarker"], as_index=False)
        .agg(
            result_count=("result_id", "nunique"),
            failed_qc_count=("assay_qc_status", lambda s: int((s == "Fail").sum())),
            review_qc_count=("assay_qc_status", lambda s: int((s == "Review").sum())),
            latest_assay_datetime=("assay_datetime", "max"),
            source_files=("source_file", lambda s: ", ".join(sorted(set(map(str, s)))))
        )
    )

    merged = expected.merge(observed_counts, on=["sample_id", "biomarker"], how="left")
    merged["result_count"] = merged["result_count"].fillna(0).astype(int)
    merged["failed_qc_count"] = merged["failed_qc_count"].fillna(0).astype(int)
    merged["review_qc_count"] = merged["review_qc_count"].fillna(0).astype(int)

    def classify(row: pd.Series) -> str:
        if row["result_count"] == 0:
            return "Missing result"
        if row["result_count"] > 1:
            return "Duplicate result"
        if row["failed_qc_count"] > 0:
            return "Failed QC"
        if row["review_qc_count"] > 0:
            return "QC review"
        return "Matched"

    merged["reconciliation_status"] = merged.apply(classify, axis=1)
    unexpected = observed.loc[observed["expected_result"].eq("No")].copy()
    if not unexpected.empty:
        unexpected_view = unexpected[["sample_id", "biomarker", "reconciliation_status", "source_file", "assay_datetime"]].rename(
            columns={"source_file": "source_files", "assay_datetime": "latest_assay_datetime"}
        )
        unexpected_view["study_id"] = unexpected_view["sample_id"].map(samples.set_index("sample_id")["study_id"])
        unexpected_view["sample_type"] = unexpected_view["sample_id"].map(samples.set_index("sample_id")["sample_type"])
        unexpected_view["result_count"] = 1
        unexpected_view["failed_qc_count"] = 0
        unexpected_view["review_qc_count"] = 1
        unexpected_view["reconciliation_status"] = "Unexpected result"
        merged = pd.concat([merged, unexpected_view[merged.columns]], ignore_index=True)
    return merged.sort_values(["reconciliation_status", "sample_id", "biomarker"])


def build_action_queue(samples: pd.DataFrame, shipments: pd.DataFrame, reconciliation: pd.DataFrame) -> pd.DataFrame:
    """Create a prioritized operational exception queue."""
    actions: list[dict[str, object]] = []

    delayed = samples[samples["processing_delay_hours"].gt(4)]
    for _, row in delayed.iterrows():
        actions.append(
            {
                "priority": "High" if row["processing_delay_hours"] > 8 else "Medium",
                "domain": "Sample lifecycle",
                "sample_id": row["sample_id"],
                "issue": f"Processing delay {row['processing_delay_hours']} h",
                "recommended_action": "Review collection-to-processing handoff and document deviation.",
                "owner": row["chain_of_custody_owner"],
                "status": "Open",
            }
        )

    qc = samples[samples["qc_status"].isin(["Fail", "Review"])]
    for _, row in qc.iterrows():
        actions.append(
            {
                "priority": "High" if row["qc_status"] == "Fail" else "Medium",
                "domain": "Sample QC",
                "sample_id": row["sample_id"],
                "issue": f"Sample QC status: {row['qc_status']}",
                "recommended_action": "Confirm viability/volume criteria and decide retain, reprocess, or exclude.",
                "owner": row["chain_of_custody_owner"],
                "status": "Open",
            }
        )

    excursions = shipments[shipments["cold_chain_flag"].eq("Excursion")]
    for _, row in excursions.iterrows():
        actions.append(
            {
                "priority": "High",
                "domain": "Shipment",
                "sample_id": row["sample_id"],
                "issue": f"Cold-chain excursion; max temp {row['temperature_max_c']} C",
                "recommended_action": "Quarantine result stream until temperature deviation is reviewed.",
                "owner": "Logistics Coordinator",
                "status": "Open",
            }
        )

    rec_issues = reconciliation[~reconciliation["reconciliation_status"].eq("Matched")]
    for _, row in rec_issues.iterrows():
        actions.append(
            {
                "priority": "High" if row["reconciliation_status"] in ["Missing result", "Unexpected result", "Failed QC"] else "Medium",
                "domain": "Biomarker reconciliation",
                "sample_id": row["sample_id"],
                "issue": f"{row['biomarker']}: {row['reconciliation_status']}",
                "recommended_action": "Check assay manifest, batch file, and expected biomarker map.",
                "owner": "Data Coordinator",
                "status": "Open",
            }
        )

    if not actions:
        return pd.DataFrame(columns=["priority", "domain", "sample_id", "issue", "recommended_action", "owner", "status"])
    priority_order = {"High": 0, "Medium": 1, "Low": 2}
    queue = pd.DataFrame(actions).drop_duplicates(subset=["domain", "sample_id", "issue"])
    queue["priority_rank"] = queue["priority"].map(priority_order)
    return queue.sort_values(["priority_rank", "domain", "sample_id"]).drop(columns="priority_rank")


def inventory_capacity(samples: pd.DataFrame) -> pd.DataFrame:
    """Summarize occupied slots by freezer/rack/box."""
    if samples.empty:
        return pd.DataFrame(columns=["freezer", "rack", "box", "occupied_slots", "estimated_capacity", "capacity_used_pct"])
    capacity = (
        samples.groupby(["freezer", "rack", "box"], as_index=False)
        .agg(occupied_slots=("position", "nunique"), low_volume_samples=("volume_ul", lambda s: int((s < 200).sum())))
    )
    capacity["estimated_capacity"] = 96
    capacity["capacity_used_pct"] = round(capacity["occupied_slots"] / capacity["estimated_capacity"] * 100, 1)
    return capacity.sort_values("capacity_used_pct", ascending=False)
