"""File and logging helpers."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable

import pandas as pd

from .exceptions import DataValidationError


def load_records(path: Path, required_columns: Iterable[str]) -> pd.DataFrame:
    """Read a bibliographic CSV and validate its required columns."""

    if not path.is_file():
        raise DataValidationError(f"Input data file not found: {path}")
    try:
        frame = pd.read_csv(path, dtype="string")
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise DataValidationError(f"Could not read input CSV: {exc}") from exc

    required = tuple(required_columns)
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise DataValidationError(
            f"Input data is missing required columns: {', '.join(missing)}."
        )
    if frame.empty:
        raise DataValidationError("Input data contains no records.")
    return frame


def configure_logging(log_file: Path, level: int = logging.INFO) -> logging.Logger:
    """Configure a UTF-8 console and file logger for one run."""

    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("scibiblio")
    logger.setLevel(level)
    logger.propagate = False
    logger.handlers.clear()

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = logging.FileHandler(log_file, mode="w", encoding="utf-8")
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger

