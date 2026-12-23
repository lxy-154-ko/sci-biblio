"""Bibliometric trend, keyword, and co-occurrence analysis."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from typing import Iterable, Sequence

import pandas as pd

from . import __version__
from .exceptions import AnalysisError
from .processing import BibliographicDataset


@dataclass(frozen=True)
class AnalysisResult:
    """All tabular and summary results from one analysis run."""

    yearly_trends: pd.DataFrame
    keyword_frequency: pd.DataFrame
    keyword_year_counts: pd.DataFrame
    cooccurrence_edges: pd.DataFrame
    summary: dict[str, object]


def compute_yearly_trends(records: pd.DataFrame, min_year: int, max_year: int) -> pd.DataFrame:
    """Compute annual publication counts and citation statistics."""

    if min_year > max_year:
        raise AnalysisError("The configured year range is invalid.")
    grouped = (
        records.groupby("publication_year", as_index=False)
        .agg(
            publications=("id", "size"),
            total_citations=("cited_by_count", "sum"),
            mean_citations=("cited_by_count", "mean"),
        )
        .set_index("publication_year")
        .reindex(range(min_year, max_year + 1), fill_value=0)
        .rename_axis("publication_year")
        .reset_index()
    )
    grouped["mean_citations"] = grouped["mean_citations"].round(2)
    return grouped


def compute_keyword_frequency(
    keyword_sets: Sequence[set[str]],
) -> pd.DataFrame:
    """Count documents containing each normalized keyword."""

    counter: Counter[str] = Counter()
    for terms in keyword_sets:
        counter.update(set(terms))
    rows = [
        {"keyword": keyword, "document_count": count}
        for keyword, count in counter.items()
    ]
    frame = pd.DataFrame(rows, columns=["keyword", "document_count"])
    if frame.empty:
        return frame
    return frame.sort_values(
        ["document_count", "keyword"], ascending=[False, True], kind="stable"
    ).reset_index(drop=True)


def compute_cooccurrence(
    keyword_sets: Sequence[set[str]],
    selected_keywords: Iterable[str],
    min_pair_count: int,
) -> pd.DataFrame:
    """Compute document-level co-occurrence for selected keywords."""

    if min_pair_count < 1:
        raise AnalysisError("min_pair_count must be at least 1.")
    selected = {term.casefold() for term in selected_keywords}
    pair_counts: Counter[tuple[str, str]] = Counter()
    for terms in keyword_sets:
        present = sorted(set(terms) & selected)
        pair_counts.update(combinations(present, 2))

    rows = [
        {"keyword_a": pair[0], "keyword_b": pair[1], "weight": count}
        for pair, count in pair_counts.items()
        if count >= min_pair_count
    ]
    frame = pd.DataFrame(rows, columns=["keyword_a", "keyword_b", "weight"])
    if frame.empty:
        return frame
    return frame.sort_values(
        ["weight", "keyword_a", "keyword_b"],
        ascending=[False, True, True],
        kind="stable",
    ).reset_index(drop=True)


def compute_keyword_year_counts(
    records: pd.DataFrame,
    top_keywords: Sequence[str],
) -> pd.DataFrame:
    """Count top-keyword appearances by publication year."""

    selected = list(dict.fromkeys(term.casefold() for term in top_keywords))
    if not selected:
        return pd.DataFrame(columns=["publication_year", "keyword", "document_count"])

    rows: list[dict[str, object]] = []
    for year, group in records.groupby("publication_year", sort=True):
        counter: Counter[str] = Counter()
        for terms in group["keywords"]:
            counter.update({term.casefold() for term in terms} & set(selected))
        for keyword in selected:
            rows.append(
                {
                    "publication_year": int(year),
                    "keyword": keyword,
                    "document_count": counter[keyword],
                }
            )
    return pd.DataFrame(rows)


def analyze(
    dataset: BibliographicDataset,
    *,
    min_year: int,
    max_year: int,
    top_n_keywords: int,
    min_pair_count: int,
    keyword_stopwords: Iterable[str],
) -> AnalysisResult:
    """Run all configured bibliometric analyses on a cleaned dataset."""

    if dataset.row_count == 0:
        raise AnalysisError("No records remain after cleaning; analysis stopped.")
    if top_n_keywords < 1:
        raise AnalysisError("top_n_keywords must be at least 1.")

    records = dataset.records
    keyword_sets = dataset.keyword_sets(keyword_stopwords)
    frequencies = compute_keyword_frequency(keyword_sets)
    top_keywords = frequencies.head(top_n_keywords)["keyword"].tolist()
    trends = compute_yearly_trends(records, min_year, max_year)
    cooccurrence = compute_cooccurrence(keyword_sets, top_keywords, min_pair_count)
    keyword_year_counts = compute_keyword_year_counts(records, top_keywords)

    citation_values = records["cited_by_count"]
    summary: dict[str, object] = {
        "tool": "SciBiblio",
        "version": __version__,
        "cleaning": dataset.report.to_dict(),
        "year_range": [min_year, max_year],
        "citation_statistics": {
            "total": int(citation_values.sum()),
            "mean": round(float(citation_values.mean()), 2),
            "median": round(float(citation_values.median()), 2),
            "maximum": int(citation_values.max()),
        },
        "keyword_statistics": {
            "unique_keywords": int(len(frequencies)),
            "top_keywords": [
                {
                    "keyword": row.keyword,
                    "document_count": int(row.document_count),
                }
                for row in frequencies.head(top_n_keywords).itertuples(index=False)
            ],
            "cooccurrence_edges": int(len(cooccurrence)),
        },
        "notes": [
            "This is a curated high-citation sample, not a complete bibliographic census.",
            "Keyword co-occurrence is based on OpenAlex concepts and is descriptive only.",
        ],
    }
    return AnalysisResult(
        yearly_trends=trends,
        keyword_frequency=frequencies,
        keyword_year_counts=keyword_year_counts,
        cooccurrence_edges=cooccurrence,
        summary=summary,
    )

