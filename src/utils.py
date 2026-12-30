"""Shared utility helpers for Campus Pulse.

Provides reusable path management, strict date/time validation, numeric parsing
helpers, JSON/text persistence, and structured logging configuration.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Any

from src import config

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ISO_TIME_RE = re.compile(r"^\d{2}:\d{2}:\d{2}$")
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_whitespace(value: Any) -> str:
    """Trim leading/trailing whitespace and collapse internal runs to a single space."""
    if is_blank_value(value):
        return ""
    return _WHITESPACE_RE.sub(" ", str(value)).strip()


def assert_reconciliation(raw_count: int, accepted_count: int, rejected_count: int, dataset: str) -> None:
    """Raise ``ValueError`` if ``raw_count != accepted_count + rejected_count``."""
    if raw_count != accepted_count + rejected_count:
        raise ValueError(
            f"Reconciliation failed for '{dataset}': "
            f"raw={raw_count} != accepted({accepted_count}) + rejected({rejected_count})"
        )


def ensure_dir(path: Path | str) -> Path:
    """Ensure a directory exists and return it as a ``Path``."""
    target = Path(path)
    target.mkdir(parents=True, exist_ok=True)
    return target


def ensure_parent_dir(file_path: Path | str) -> Path:
    """Ensure the parent directory of ``file_path`` exists and return ``file_path``."""
    target = Path(file_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def resolve_project_path(relative_path: Path | str) -> Path:
    """Resolve a path relative to ``config.PROJECT_ROOT`` if not already absolute."""
    target = Path(relative_path)
    if target.is_absolute():
        return target
    return (config.PROJECT_ROOT / target).resolve()


def validate_file_exists(file_path: Path | str, description: str = "file") -> Path:
    """Verify ``file_path`` exists and is a regular file."""
    target = Path(file_path)
    if not target.exists():
        raise FileNotFoundError(f"Required {description} not found: {target}")
    if not target.is_file():
        raise ValueError(f"Expected a file for {description}, got directory/other: {target}")
    return target


def is_blank_value(value: Any) -> bool:
    """Return True if ``value`` is ``None``, ``NaN``, or whitespace-only text."""
    if value is None:
        return True
    if isinstance(value, float) and value != value:  # NaN check without importing pandas
        return True
    if isinstance(value, str):
        return value.strip() == ""
    return False


def parse_strict_iso_date(value: Any) -> date | None:
    """Parse a strict ``YYYY-MM-DD`` calendar date; return ``None`` if invalid."""
    if is_blank_value(value):
        return None
    text = str(value).strip()
    if not _ISO_DATE_RE.match(text):
        return None
    try:
        return datetime.strptime(text, config.ISO_DATE_FORMAT).date()
    except ValueError:
        return None


def is_valid_iso_date(value: Any) -> bool:
    """Return True if ``value`` is a valid strict ``YYYY-MM-DD`` calendar date."""
    return parse_strict_iso_date(value) is not None


def parse_strict_time_hms(value: Any) -> time | None:
    """Parse a strict 24-hour ``HH:MM:SS`` time string; return ``None`` if invalid."""
    if is_blank_value(value):
        return None
    text = str(value).strip()
    if not _ISO_TIME_RE.match(text):
        return None
    try:
        return datetime.strptime(text, config.ISO_TIME_FORMAT).time()
    except ValueError:
        return None


def is_valid_time_hms(value: Any) -> bool:
    """Return True if ``value`` is a valid 24-hour ``HH:MM:SS`` time string."""
    return parse_strict_time_hms(value) is not None


def parse_float_safe(value: Any) -> float | None:
    """Parse a numeric value into ``float``; return ``None`` if blank or invalid."""
    if is_blank_value(value) or isinstance(value, bool):
        return None
    try:
        parsed = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    if parsed != parsed:  # NaN guard
        return None
    return parsed


def parse_int_strict(value: Any) -> int | None:
    """Parse an exact integer value (accepts ``'4'`` or ``4.0``); reject decimals."""
    parsed = parse_float_safe(value)
    if parsed is None or not parsed.is_integer():
        return None
    return int(parsed)


def get_utc_timestamp_iso() -> str:
    """Return the current UTC timestamp formatted as ISO-8601 seconds string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def save_json(data: Any, output_path: Path | str, indent: int = 2) -> Path:
    """Serialize ``data`` to UTF-8 JSON file, creating parent folders if needed."""
    target = ensure_parent_dir(output_path)
    with target.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=indent, ensure_ascii=False, default=str)
    return target


def write_text(content: str, output_path: Path | str) -> Path:
    """Write UTF-8 text content to ``output_path``, creating parent folders if needed."""
    target = ensure_parent_dir(output_path)
    target.write_text(content, encoding="utf-8")
    return target


def setup_logger(
    name: str = "campus_pulse",
    log_file: Path | str | None = None,
    level: int = logging.INFO,
) -> logging.Logger:
    """Configure and return a structured logger writing to console and optional file."""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if log_file is not None:
        target = ensure_parent_dir(log_file)
        file_handler = logging.FileHandler(target, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger
