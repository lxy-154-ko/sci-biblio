"""Tests for pipeline-level output shaping."""

from __future__ import annotations

import pytest

from scibiblio.exceptions import DataValidationError
from scibiblio.pipeline import build_overview_table


def test_build_overview_table_flattens_summary() -> None:
    summary = {
        "tool": "SciBiblio",
        "version": "1.0.0",
        "year_range": [2020, 2025],
        "cleaning": {
            "rows_loaded": 12,
            "rows_clean": 10,
            "invalid_title": 1,
            "invalid_year": 1,
            "outside_year_range": 0,
            "duplicates_removed": 0,
        },
        "citation_statistics": {
            "total": 100,
            "mean": 10.0,
            "median": 8.0,
            "maximum": 30,
        },
        "keyword_statistics": {
            "unique_keywords": 5,
            "cooccurrence_edges": 4,
            "top_keywords": [
                {"keyword": "electric vehicle", "document_count": 9}
            ],
        },
    }

    overview = build_overview_table(summary)
    values = dict(zip(overview["metric"], overview["value"], strict=True))

    assert values["year_range"] == "2020-2025"
    assert values["rows_clean"] == 10
    assert values["total_citations"] == 100
    assert values["top_keyword"] == "electric vehicle"
    assert values["top_keyword_document_count"] == 9


def test_build_overview_table_rejects_invalid_summary_shape() -> None:
    with pytest.raises(DataValidationError, match="cleaning statistics"):
        build_overview_table({"cleaning": []})
