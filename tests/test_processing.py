"""Tests for bibliographic cleaning and normalization."""

from __future__ import annotations

import pandas as pd
import pytest

from scibiblio.processing import BibliographicDataset, normalize_doi, normalize_title


COLUMNS = [
    "id",
    "doi",
    "title",
    "publication_year",
    "authors",
    "concepts",
    "cited_by_count",
    "source",
    "type",
    "openalex_url",
    "retrieved_on",
]


def make_records() -> pd.DataFrame:
    """Build a small frame with known cleaning edge cases."""

    return pd.DataFrame(
        [
            {
                "id": "W1",
                "doi": "https://doi.org/10.1234/ABC.",
                "title": "Electric vehicle supply chain",
                "publication_year": "2022",
                "authors": "A. Author",
                "concepts": "Electric vehicle; Supply chain; Business",
                "cited_by_count": "4",
                "source": "Journal",
                "type": "article",
                "openalex_url": "https://openalex.org/W1",
                "retrieved_on": "2026-12-23",
            },
            {
                "id": "W2",
                "doi": "doi:10.1234/abc",
                "title": "Duplicate DOI record",
                "publication_year": "2022",
                "authors": "B. Author",
                "concepts": "Battery",
                "cited_by_count": "10",
                "source": "Journal",
                "type": "article",
                "openalex_url": "https://openalex.org/W2",
                "retrieved_on": "2026-12-23",
            },
            {
                "id": "W3",
                "doi": "",
                "title": "A title used for fallback de-duplication",
                "publication_year": "2021",
                "authors": "C. Author",
                "concepts": "Recycling",
                "cited_by_count": "2",
                "source": "Journal",
                "type": "article",
                "openalex_url": "https://openalex.org/W3",
                "retrieved_on": "2026-12-23",
            },
            {
                "id": "W4",
                "doi": "",
                "title": "A title used for fallback de-duplication!",
                "publication_year": "2021",
                "authors": "D. Author",
                "concepts": "Recycling; Battery",
                "cited_by_count": "8",
                "source": "Journal",
                "type": "article",
                "openalex_url": "https://openalex.org/W4",
                "retrieved_on": "2026-12-23",
            },
            {
                "id": "W5",
                "doi": "",
                "title": "Outside the configured range",
                "publication_year": "2018",
                "authors": "E. Author",
                "concepts": "Supply chain",
                "cited_by_count": "30",
                "source": "Journal",
                "type": "article",
                "openalex_url": "https://openalex.org/W5",
                "retrieved_on": "2026-12-23",
            },
            {
                "id": "W6",
                "doi": "",
                "title": "",
                "publication_year": "2022",
                "authors": "F. Author",
                "concepts": "Supply chain",
                "cited_by_count": "3",
                "source": "Journal",
                "type": "article",
                "openalex_url": "https://openalex.org/W6",
                "retrieved_on": "2026-12-23",
            },
            {
                "id": "W7",
                "doi": "",
                "title": "Invalid year",
                "publication_year": "not-a-year",
                "authors": "G. Author",
                "concepts": "Battery",
                "cited_by_count": "2",
                "source": "Journal",
                "type": "article",
                "openalex_url": "https://openalex.org/W7",
                "retrieved_on": "2026-12-23",
            },
        ],
        columns=COLUMNS,
    )


def test_normalize_doi_removes_prefix_and_case() -> None:
    assert normalize_doi("https://doi.org/10.1234/ABC.") == "10.1234/abc"
    assert normalize_doi("DOI: 10.5555/XYZ") == "10.5555/xyz"
    assert normalize_doi(None) == ""


def test_normalize_title_is_punctuation_insensitive() -> None:
    assert normalize_title("Electric vehicle: supply chain!") == "electricvehiclesupplychain"


def test_clean_filters_years_and_deduplicates_known_records() -> None:
    cleaned = BibliographicDataset(make_records()).clean(
        min_year=2020,
        max_year=2023,
        keyword_stopwords={"business"},
    )

    assert cleaned.row_count == 2
    assert cleaned.report.rows_loaded == 7
    assert cleaned.report.invalid_title == 1
    assert cleaned.report.invalid_year == 1
    assert cleaned.report.outside_year_range == 1
    assert cleaned.report.duplicates_removed == 2

    records = cleaned.records
    doi_record = records.loc[records["id"].eq("W2")].iloc[0]
    assert doi_record["doi"] == "10.1234/abc"
    assert doi_record["cited_by_count"] == 10
    fallback_record = records.loc[records["id"].eq("W4")].iloc[0]
    assert fallback_record["cited_by_count"] == 8
    assert "business" not in cleaned.keyword_sets()[0]


def test_clean_rejects_inverted_year_range() -> None:
    with pytest.raises(ValueError, match="min_year"):
        BibliographicDataset(make_records()).clean(min_year=2025, max_year=2020)
