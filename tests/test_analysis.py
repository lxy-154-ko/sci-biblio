"""Tests for deterministic bibliometric calculations."""

from __future__ import annotations

import pandas as pd

from scibiblio.analysis import (
    compute_cooccurrence,
    compute_keyword_frequency,
    compute_yearly_trends,
)


def test_keyword_frequency_uses_document_presence() -> None:
    result = compute_keyword_frequency(
        [{"supply chain", "battery"}, {"supply chain"}, {"battery", "recycling"}]
    )

    counts = dict(zip(result["keyword"], result["document_count"], strict=True))
    assert counts == {"battery": 2, "recycling": 1, "supply chain": 2}


def test_cooccurrence_has_known_weights_and_threshold() -> None:
    result = compute_cooccurrence(
        [
            {"a", "b", "c"},
            {"a", "b"},
            {"a", "c"},
            {"b", "c"},
        ],
        selected_keywords={"a", "b", "c"},
        min_pair_count=2,
    )

    edges = {
        (row.keyword_a, row.keyword_b): row.weight
        for row in result.itertuples(index=False)
    }
    assert edges == {("a", "b"): 2, ("a", "c"): 2, ("b", "c"): 2}


def test_yearly_trends_include_zero_year_intervals() -> None:
    records = pd.DataFrame(
        [
            {"publication_year": 2020, "id": "1", "cited_by_count": 3},
            {"publication_year": 2022, "id": "2", "cited_by_count": 7},
        ]
    )

    result = compute_yearly_trends(records, min_year=2020, max_year=2023)

    assert result["publication_year"].tolist() == [2020, 2021, 2022, 2023]
    assert result["publications"].tolist() == [1, 0, 1, 0]
    assert result["total_citations"].tolist() == [3, 0, 7, 0]
