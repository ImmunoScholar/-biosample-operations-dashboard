"""Data loading utilities for the Biosample Operations Dashboard."""
from __future__ import annotations

from pathlib import Path
from typing import Tuple

import pandas as pd
import streamlit as st

DATA_DIR = Path(__file__).resolve().parents[1] / "data"

DATE_COLUMNS = {
    "biosamples.csv": ["collection_datetime", "processing_datetime", "storage_datetime", "last_updated"],
    "shipments.csv": ["shipped_datetime", "received_datetime"],
    "biomarker_results.csv": ["assay_datetime"],
    "audit_log.csv": ["event_datetime"],
}


@st.cache_data(show_spinner=False)
def load_csv(filename: str) -> pd.DataFrame:
    """Load a CSV file from the data directory with parsed date columns."""
    path = DATA_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Missing required data file: {path}")
    return pd.read_csv(path, parse_dates=DATE_COLUMNS.get(filename, []))


@st.cache_data(show_spinner=False)
def load_all_data() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load all operational tables used by the dashboard."""
    samples = load_csv("biosamples.csv")
    shipments = load_csv("shipments.csv")
    biomarkers = load_csv("biomarker_results.csv")
    audit = load_csv("audit_log.csv")
    return samples, shipments, biomarkers, audit
