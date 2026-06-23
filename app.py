from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.data_loader import load_all_data
from src.metrics import (
    build_action_queue,
    build_reconciliation,
    calculate_kpis,
    inventory_capacity,
)

st.set_page_config(
    page_title="Biosample Operations Dashboard",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
    .small-muted {font-size: 0.85rem; color: #6b7280;}
    .metric-box {border: 1px solid #e5e7eb; border-radius: 0.75rem; padding: 0.85rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


def apply_sample_filters(samples: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.header("Operational filters")
    study_ids = st.sidebar.multiselect("Study", sorted(samples["study_id"].unique()), default=sorted(samples["study_id"].unique()))
    sites = st.sidebar.multiselect("Site", sorted(samples["site"].unique()), default=sorted(samples["site"].unique()))
    sample_types = st.sidebar.multiselect(
        "Sample type", sorted(samples["sample_type"].unique()), default=sorted(samples["sample_type"].unique())
    )
    lifecycle_status = st.sidebar.multiselect(
        "Lifecycle status",
        sorted(samples["lifecycle_status"].unique()),
        default=sorted(samples["lifecycle_status"].unique()),
    )
    min_date = samples["collection_datetime"].dt.date.min()
    max_date = samples["collection_datetime"].dt.date.max()
    date_range = st.sidebar.date_input("Collection date range", value=(min_date, max_date), min_value=min_date, max_value=max_date)
    if len(date_range) != 2:
        start_date, end_date = min_date, max_date
    else:
        start_date, end_date = date_range

    filtered = samples[
        samples["study_id"].isin(study_ids)
        & samples["site"].isin(sites)
        & samples["sample_type"].isin(sample_types)
        & samples["lifecycle_status"].isin(lifecycle_status)
        & (samples["collection_datetime"].dt.date >= start_date)
        & (samples["collection_datetime"].dt.date <= end_date)
    ].copy()
    return filtered


def filter_linked_tables(samples: pd.DataFrame, shipments: pd.DataFrame, biomarkers: pd.DataFrame, audit: pd.DataFrame):
    ids = set(samples["sample_id"])
    return (
        shipments[shipments["sample_id"].isin(ids)].copy(),
        biomarkers[biomarkers["sample_id"].isin(ids)].copy(),
        audit[audit["sample_id"].isin(ids)].copy(),
    )


def metric_row(kpis: dict[str, float | int]) -> None:
    cols = st.columns(7)
    cols[0].metric("Total samples", f"{kpis['total_samples']:,}")
    cols[1].metric("Active consent", f"{kpis['active_samples']:,}")
    cols[2].metric("QC review/fail", f"{kpis['qc_fail_or_review']:,}")
    cols[3].metric("Processing >4h", f"{kpis['delayed_processing']:,}")
    cols[4].metric("Cold-chain excursions", f"{kpis['cold_chain_excursions']:,}")
    cols[5].metric("Reconciliation issues", f"{kpis['reconciliation_issues']:,}")
    cols[6].metric("Avg processing delay", f"{kpis['avg_processing_delay']} h")


def dataframe_download(df: pd.DataFrame, filename: str, label: str) -> None:
    st.download_button(
        label=label,
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
    )


def main() -> None:
    samples, shipments, biomarkers, audit = load_all_data()

    st.title("Biosample Operations Dashboard")
    st.caption(
        "Synthetic portfolio project: sample lifecycle tracking, biobank inventory, shipment monitoring, biomarker reconciliation, and traceability reporting."
    )

    filtered_samples = apply_sample_filters(samples)
    filtered_shipments, filtered_biomarkers, filtered_audit = filter_linked_tables(
        filtered_samples, shipments, biomarkers, audit
    )
    reconciliation = build_reconciliation(filtered_samples, filtered_biomarkers)
    action_queue = build_action_queue(filtered_samples, filtered_shipments, reconciliation)
    kpis = calculate_kpis(filtered_samples, filtered_shipments, filtered_biomarkers)

    metric_row(kpis)

    tab_overview, tab_lifecycle, tab_inventory, tab_shipments, tab_recon, tab_trace = st.tabs(
        [
            "Executive overview",
            "Sample lifecycle",
            "Biobank inventory",
            "Shipment tracker",
            "Biomarker reconciliation",
            "Traceability drilldown",
        ]
    )

    with tab_overview:
        left, right = st.columns([1.2, 1])
        with left:
            status_counts = filtered_samples["lifecycle_status"].value_counts().reset_index()
            status_counts.columns = ["lifecycle_status", "sample_count"]
            fig = px.bar(status_counts, x="lifecycle_status", y="sample_count", title="Samples by lifecycle status")
            st.plotly_chart(fig, width="stretch")
        with right:
            if action_queue.empty:
                st.success("No operational exceptions in the current filter selection.")
            else:
                queue_summary = action_queue.groupby(["priority", "domain"], as_index=False).size()
                fig = px.bar(queue_summary, x="domain", y="size", color="priority", title="Open action queue by domain")
                st.plotly_chart(fig, width="stretch")

        st.subheader("Prioritized operations action queue")
        st.caption("Editable in-session table for triage simulation; edits do not overwrite source CSV files.")
        st.data_editor(
            action_queue.head(150),
            hide_index=True,
            width="stretch",
            column_config={
                "priority": st.column_config.SelectboxColumn("Priority", options=["High", "Medium", "Low"]),
                "status": st.column_config.SelectboxColumn("Status", options=["Open", "In review", "Closed"]),
            },
        )
        dataframe_download(action_queue, "operations_action_queue.csv", "Download action queue")

    with tab_lifecycle:
        left, right = st.columns(2)
        with left:
            fig = px.box(
                filtered_samples,
                x="sample_type",
                y="processing_delay_hours",
                points="outliers",
                title="Collection-to-processing delay by sample type",
            )
            st.plotly_chart(fig, width="stretch")
        with right:
            delay_flags = filtered_samples.assign(
                processing_delay_flag=filtered_samples["processing_delay_hours"].apply(lambda x: ">4 h" if x > 4 else "<=4 h")
            )
            delay_summary = delay_flags.groupby(["site", "processing_delay_flag"], as_index=False).size()
            fig = px.bar(delay_summary, x="site", y="size", color="processing_delay_flag", title="Processing delay compliance by site")
            st.plotly_chart(fig, width="stretch")

        st.subheader("Lifecycle register")
        lifecycle_cols = [
            "sample_id",
            "participant_id",
            "study_id",
            "site",
            "sample_type",
            "collection_datetime",
            "processing_datetime",
            "processing_delay_hours",
            "lifecycle_status",
            "qc_status",
            "consent_status",
            "chain_of_custody_owner",
        ]
        st.dataframe(filtered_samples[lifecycle_cols], hide_index=True, width="stretch")
        dataframe_download(filtered_samples[lifecycle_cols], "sample_lifecycle_register.csv", "Download lifecycle register")

    with tab_inventory:
        capacity = inventory_capacity(filtered_samples)
        left, right = st.columns([1, 1])
        with left:
            freezer_summary = filtered_samples.groupby("freezer", as_index=False).agg(
                samples=("sample_id", "nunique"),
                low_volume=("volume_ul", lambda s: int((s < 200).sum())),
                qc_review=("qc_status", lambda s: int(s.isin(["Review", "Fail"]).sum())),
            )
            fig = px.bar(freezer_summary, x="freezer", y="samples", title="Stored samples by freezer")
            st.plotly_chart(fig, width="stretch")
        with right:
            temp_summary = filtered_samples.groupby("storage_temperature_c", as_index=False).agg(samples=("sample_id", "nunique"))
            fig = px.pie(temp_summary, names="storage_temperature_c", values="samples", title="Storage temperature distribution")
            st.plotly_chart(fig, width="stretch")

        st.subheader("Inventory map")
        inventory_cols = [
            "sample_id",
            "study_id",
            "sample_type",
            "volume_ul",
            "freezer",
            "rack",
            "box",
            "position",
            "storage_temperature_c",
            "qc_status",
            "consent_status",
        ]
        st.dataframe(filtered_samples[inventory_cols], hide_index=True, width="stretch")
        st.subheader("Box capacity estimate")
        st.dataframe(capacity, hide_index=True, width="stretch")

    with tab_shipments:
        if filtered_shipments.empty:
            st.info("No shipments match the current filter selection.")
        else:
            left, right = st.columns(2)
            with left:
                ship_status = filtered_shipments.groupby("shipment_status", as_index=False).agg(samples=("sample_id", "nunique"))
                fig = px.bar(ship_status, x="shipment_status", y="samples", title="Shipment status")
                st.plotly_chart(fig, width="stretch")
            with right:
                fig = px.scatter(
                    filtered_shipments,
                    x="shipped_datetime",
                    y="temperature_max_c",
                    color="cold_chain_flag",
                    hover_data=["sample_id", "destination_lab", "courier", "airway_bill"],
                    title="Shipment temperature surveillance",
                )
                fig.add_hline(y=-50, line_dash="dash", annotation_text="Review threshold: -50 C")
                st.plotly_chart(fig, width="stretch")
            st.subheader("Shipment register")
            st.dataframe(filtered_shipments, hide_index=True, width="stretch")
            dataframe_download(filtered_shipments, "shipment_register.csv", "Download shipment register")

    with tab_recon:
        if reconciliation.empty:
            st.info("No expected biomarker results in the current filter selection.")
        else:
            left, right = st.columns([1, 1])
            with left:
                recon_summary = reconciliation.groupby("reconciliation_status", as_index=False).size()
                fig = px.bar(recon_summary, x="reconciliation_status", y="size", title="Reconciliation status")
                st.plotly_chart(fig, width="stretch")
            with right:
                biomarker_summary = reconciliation.groupby(["biomarker", "reconciliation_status"], as_index=False).size()
                fig = px.bar(
                    biomarker_summary,
                    x="biomarker",
                    y="size",
                    color="reconciliation_status",
                    title="Biomarker-level reconciliation",
                )
                st.plotly_chart(fig, width="stretch")

            st.subheader("Expected-vs-observed biomarker checklist")
            st.dataframe(reconciliation, hide_index=True, width="stretch")
            dataframe_download(reconciliation, "biomarker_reconciliation.csv", "Download reconciliation table")

    with tab_trace:
        if filtered_samples.empty:
            st.info("No samples available in current filters.")
        else:
            selected_sample = st.selectbox("Select sample ID", sorted(filtered_samples["sample_id"].unique()))
            sample_view = filtered_samples[filtered_samples["sample_id"].eq(selected_sample)]
            shipment_view = filtered_shipments[filtered_shipments["sample_id"].eq(selected_sample)]
            biomarker_view = filtered_biomarkers[filtered_biomarkers["sample_id"].eq(selected_sample)]
            audit_view = filtered_audit[filtered_audit["sample_id"].eq(selected_sample)].sort_values("event_datetime")

            st.subheader("Sample master record")
            sample_record = sample_view.T.reset_index()
            sample_record.columns = ["field", "value"]
            sample_record["value"] = sample_record["value"].astype(str)
            st.dataframe(sample_record, hide_index=True, width="stretch")

            left, right = st.columns(2)
            with left:
                st.subheader("Shipment records")
                st.dataframe(shipment_view, hide_index=True, width="stretch")
            with right:
                st.subheader("Biomarker results")
                st.dataframe(biomarker_view, hide_index=True, width="stretch")

            st.subheader("Audit trail")
            st.dataframe(audit_view, hide_index=True, width="stretch")
            trace_export = pd.concat(
                [
                    audit_view.assign(record_type="audit"),
                ],
                ignore_index=True,
            )
            dataframe_download(trace_export, f"traceability_{selected_sample}.csv", "Download audit trail for selected sample")

    st.sidebar.markdown("---")
    st.sidebar.caption("Dataset is synthetic and for portfolio demonstration only. No patient identifiers are real.")


if __name__ == "__main__":
    main()
