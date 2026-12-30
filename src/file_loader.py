"""Raw data ingestion module for Campus Pulse.

Loads ``sales.csv``, ``feedback.csv``, and ``menu.json`` strictly read-only from
``data/raw/`` (or caller-supplied paths for testing). Raw CSV fields are loaded
as strings with ``keep_default_na=False`` so malformed dates, blanks, and invalid
numbers remain intact for non-destructive profiling and later validation.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from src import config
from src.utils import validate_file_exists

logger = logging.getLogger("campus_pulse.file_loader")


def _validate_required_columns(
    df: pd.DataFrame,
    expected_columns: tuple[str, ...],
    dataset_name: str,
    file_path: Path,
) -> None:
    """Raise ``ValueError`` if any expected column is missing from ``df``."""
    missing = [col for col in expected_columns if col not in df.columns]
    if missing:
        raise ValueError(
            f"Dataset '{dataset_name}' ({file_path}) is missing required columns: {missing}. "
            f"Found columns: {list(df.columns)}"
        )


def _load_raw_csv(
    file_path: Path | str,
    dataset_name: str,
    expected_columns: tuple[str, ...],
) -> pd.DataFrame:
    """Read a CSV file preserving original raw cell strings."""
    path = validate_file_exists(file_path, description=f"{dataset_name} CSV file")
    if path.suffix.lower() != ".csv":
        raise ValueError(f"Expected a .csv file for '{dataset_name}', got: {path.name}")

    try:
        df = pd.read_csv(
            path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )
    except pd.errors.EmptyDataError as exc:
        raise ValueError(f"Dataset '{dataset_name}' ({path}) is empty or has no header.") from exc
    except pd.errors.ParserError as exc:
        raise ValueError(f"Dataset '{dataset_name}' ({path}) contains malformed CSV syntax: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise ValueError(f"Dataset '{dataset_name}' ({path}) is not valid UTF-8: {exc}") from exc

    _validate_required_columns(df, expected_columns, dataset_name, path)
    logger.info("Loaded %s: %d rows, %d columns from %s", dataset_name, len(df), len(df.columns), path.name)
    return df


def load_sales(file_path: Path | str | None = None) -> pd.DataFrame:
    """Load raw ``sales.csv`` as a string-preserving Pandas DataFrame."""
    path = Path(file_path) if file_path is not None else config.SALES_RAW_PATH
    return _load_raw_csv(path, dataset_name="sales", expected_columns=config.EXPECTED_SALES_COLUMNS)


def load_feedback(file_path: Path | str | None = None) -> pd.DataFrame:
    """Load raw ``feedback.csv`` as a string-preserving Pandas DataFrame."""
    path = Path(file_path) if file_path is not None else config.FEEDBACK_RAW_PATH
    return _load_raw_csv(
        path, dataset_name="feedback", expected_columns=config.EXPECTED_FEEDBACK_COLUMNS
    )


def load_menu(file_path: Path | str | None = None) -> pd.DataFrame:
    """Load raw ``menu.json`` as a structured Pandas DataFrame."""
    path = validate_file_exists(
        Path(file_path) if file_path is not None else config.MENU_RAW_PATH,
        description="menu JSON file",
    )
    if path.suffix.lower() != ".json":
        raise ValueError(f"Expected a .json file for 'menu', got: {path.name}")

    try:
        with path.open("r", encoding="utf-8-sig") as fh:
            raw_payload: Any = json.load(fh)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Dataset 'menu' ({path}) contains invalid JSON: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise ValueError(f"Dataset 'menu' ({path}) is not valid UTF-8: {exc}") from exc

    if not isinstance(raw_payload, list) or not raw_payload:
        raise ValueError(f"Dataset 'menu' ({path}) must be a non-empty JSON array of objects.")
    if not all(isinstance(record, dict) for record in raw_payload):
        raise ValueError(f"Dataset 'menu' ({path}) must contain only JSON object records.")

    df = pd.DataFrame(raw_payload)
    _validate_required_columns(df, config.EXPECTED_MENU_COLUMNS, "menu", path)
    logger.info("Loaded menu: %d rows, %d columns from %s", len(df), len(df.columns), path.name)
    return df


def load_all_raw_datasets() -> dict[str, pd.DataFrame]:
    """Load all three raw Campus Pulse datasets without modifying source files."""
    return {
        "sales": load_sales(),
        "feedback": load_feedback(),
        "menu": load_menu(),
    }
