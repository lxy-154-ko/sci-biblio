"""End-to-end SciBiblio pipeline orchestration."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .analysis import AnalysisResult, analyze
from .config import AppConfig
from .exceptions import DataValidationError
from .io import load_records
from .processing import BibliographicDataset
from .visualization import create_all_figures


@dataclass(frozen=True)
class RunResult:
    """Files and summary produced by a complete run."""

    analysis: AnalysisResult
    output_files: tuple[Path, ...]


def build_overview_table(summary: dict[str, object]) -> pd.DataFrame:
    """Convert the nested JSON summary into a flat, reviewable table."""

    cleaning = summary.get("cleaning")
    citations = summary.get("citation_statistics")
    keywords = summary.get("keyword_statistics")
    if not isinstance(cleaning, dict):
        raise DataValidationError("Summary cleaning statistics must be a mapping.")
    if not isinstance(citations, dict):
        raise DataValidationError("Summary citation statistics must be a mapping.")
    if not isinstance(keywords, dict):
        raise DataValidationError("Summary keyword statistics must be a mapping.")

    top_keywords = keywords.get("top_keywords", [])
    if not isinstance(top_keywords, list):
        raise DataValidationError("Summary top keywords must be a list.")
    leading = top_keywords[0] if top_keywords else {}
    if not isinstance(leading, dict):
        raise DataValidationError("Each summary top keyword must be a mapping.")

    year_range = summary.get("year_range", [])
    metrics: list[tuple[str, object]] = [
        ("tool", summary.get("tool", "")),
        ("version", summary.get("version", "")),
        ("year_range", "-".join(str(year) for year in year_range)),
        ("rows_loaded", cleaning.get("rows_loaded", 0)),
        ("rows_clean", cleaning.get("rows_clean", 0)),
        ("invalid_title", cleaning.get("invalid_title", 0)),
        ("invalid_year", cleaning.get("invalid_year", 0)),
        ("outside_year_range", cleaning.get("outside_year_range", 0)),
        ("duplicates_removed", cleaning.get("duplicates_removed", 0)),
        ("total_citations", citations.get("total", 0)),
        ("mean_citations", citations.get("mean", 0)),
        ("median_citations", citations.get("median", 0)),
        ("maximum_citations", citations.get("maximum", 0)),
        ("unique_keywords", keywords.get("unique_keywords", 0)),
        ("cooccurrence_edges", keywords.get("cooccurrence_edges", 0)),
        ("top_keyword", leading.get("keyword", "")),
        (
            "top_keyword_document_count",
            leading.get("document_count", 0),
        ),
    ]
    return pd.DataFrame(metrics, columns=["metric", "value"])


def _write_tables(
    dataset: BibliographicDataset,
    analysis: AnalysisResult,
    output_dir: Path,
) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    records = dataset.records.drop(columns=["title_key", "dedup_key"])
    records["keywords"] = records["keywords"].map(lambda terms: "; ".join(terms))
    table_paths = {
        "cleaned_records.csv": records,
        "analysis_overview.csv": build_overview_table(analysis.summary),
        "yearly_trends.csv": analysis.yearly_trends,
        "keyword_frequency.csv": analysis.keyword_frequency,
        "keyword_year_counts.csv": analysis.keyword_year_counts,
        "keyword_cooccurrence_edges.csv": analysis.cooccurrence_edges,
    }
    written: list[Path] = []
    for filename, frame in table_paths.items():
        path = output_dir / filename
        frame.to_csv(path, index=False, encoding="utf-8")
        written.append(path)

    summary_path = output_dir / "summary.json"
    summary_path.write_text(
        json.dumps(analysis.summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    written.append(summary_path)
    return written


def _display_path(path: Path, project_root: Path) -> str:
    """Return a portable path for logs without exposing external directories."""

    try:
        return path.relative_to(project_root).as_posix()
    except ValueError:
        return f"<external>/{path.name}"


def run_pipeline(config: AppConfig, logger: logging.Logger) -> RunResult:
    """Execute data loading, cleaning, analysis, export, and visualization."""

    config.paths.create()
    logger.info(
        "Loading input data: %s",
        _display_path(config.input_path, config.project_root),
    )
    raw = load_records(config.input_path, config.required_columns)

    dataset = BibliographicDataset(raw).clean(
        min_year=config.min_year,
        max_year=config.max_year,
        keyword_stopwords=config.keyword_stopwords,
    )
    report = dataset.report
    if dataset.row_count == 0:
        raise DataValidationError("No records remain after cleaning.")
    logger.info(
        "Cleaning complete: loaded=%d, clean=%d, duplicate=%d, outside_year=%d",
        report.rows_loaded,
        report.rows_clean,
        report.duplicates_removed,
        report.outside_year_range,
    )

    logger.info(
        "Running analysis: top_n=%d, min_pair_count=%d",
        config.top_n_keywords,
        config.min_pair_count,
    )
    result = analyze(
        dataset,
        min_year=config.min_year,
        max_year=config.max_year,
        top_n_keywords=config.top_n_keywords,
        min_pair_count=config.min_pair_count,
        keyword_stopwords=config.keyword_stopwords,
    )
    table_files = _write_tables(dataset, result, config.paths.tables)
    logger.info("Wrote %d table/result files.", len(table_files))

    top_keywords = [
        item["keyword"]  # type: ignore[index]
        for item in result.summary["keyword_statistics"]["top_keywords"]  # type: ignore[index]
    ]
    figure_files = create_all_figures(
        yearly_trends=result.yearly_trends,
        keyword_frequency=result.keyword_frequency,
        keyword_year_counts=result.keyword_year_counts,
        top_keywords=top_keywords,
        cooccurrence_edges=result.cooccurrence_edges,
        output_dir=config.paths.figures,
        top_n=config.top_n_keywords,
        seed=config.random_seed,
        dpi=config.figure_dpi,
    )
    logger.info("Wrote %d figures.", len(figure_files))
    logger.info(
        "Analysis complete: %d records, top concept=%s",
        dataset.row_count,
        (
            result.keyword_frequency.iloc[0]["keyword"]
            if not result.keyword_frequency.empty
            else "n/a"
        ),
    )
    return RunResult(analysis=result, output_files=tuple(table_files + figure_files))

