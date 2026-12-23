"""Bibliographic data cleaning and normalization."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Iterable

import pandas as pd


_DOI_PREFIX = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)
_TITLE_NON_WORD = re.compile(r"[^a-z0-9]+")
_TERM_SEPARATOR = re.compile(r"\s*[;|]\s*")


@dataclass(frozen=True)
class CleaningReport:
    """Counts explaining how raw records became the analysis dataset."""

    rows_loaded: int
    invalid_title: int
    invalid_year: int
    outside_year_range: int
    duplicates_removed: int
    rows_clean: int

    def to_dict(self) -> dict[str, int]:
        """Return a JSON-serializable representation."""

        return asdict(self)


def normalize_doi(value: object) -> str:
    """Normalize a DOI by removing URL prefixes and applying lower case."""

    if value is None or pd.isna(value):
        return ""
    text = str(value).strip().casefold()
    if text in {"", "nan", "none", "null"}:
        return ""
    text = _DOI_PREFIX.sub("", text)
    return text.strip().rstrip(".")


def normalize_title(value: object) -> str:
    """Create a stable title key for fallback de-duplication."""

    if value is None or pd.isna(value):
        return ""
    return _TITLE_NON_WORD.sub("", str(value).casefold())


def parse_terms(value: object) -> tuple[str, ...]:
    """Split semicolon- or pipe-separated concepts into unique clean terms."""

    if value is None or pd.isna(value):
        return ()
    seen: set[str] = set()
    terms: list[str] = []
    for raw in _TERM_SEPARATOR.split(str(value)):
        term = " ".join(raw.split()).strip()
        key = term.casefold()
        if term and key not in seen:
            seen.add(key)
            terms.append(term)
    return tuple(terms)


class BibliographicDataset:
    """Cleaned bibliographic records and their analysis-ready keyword sets."""

    text_columns = ("id", "doi", "title", "authors", "concepts", "source", "type", "openalex_url")

    def __init__(self, records: pd.DataFrame) -> None:
        self._records = records.copy()
        self.report = CleaningReport(len(records), 0, 0, 0, 0, 0)

    @property
    def records(self) -> pd.DataFrame:
        """Return a defensive copy of the cleaned records."""

        return self._records.copy()

    @property
    def row_count(self) -> int:
        """Number of records after cleaning."""

        return len(self._records)

    def keyword_sets(self, stopwords: Iterable[str] = ()) -> list[set[str]]:
        """Return normalized keyword sets for each cleaned record."""

        blocked = {item.strip().casefold() for item in stopwords if item.strip()}
        result: list[set[str]] = []
        for terms in self._records["keywords"]:
            result.append(
                {
                    term.casefold()
                    for term in terms
                    if term and term.casefold() not in blocked
                }
            )
        return result

    def clean(
        self,
        *,
        min_year: int,
        max_year: int,
        keyword_stopwords: Iterable[str] = (),
    ) -> "BibliographicDataset":
        """Clean, filter, normalize, and de-duplicate the loaded records.

        Duplicate DOI values are resolved by retaining the record with the most
        citations. Records without a DOI use a normalized title-and-year key.
        """

        if min_year > max_year:
            raise ValueError("min_year cannot exceed max_year.")

        frame = self._records.copy()
        rows_loaded = len(frame)
        for column in self.text_columns:
            if column not in frame.columns:
                frame[column] = ""
            frame[column] = frame[column].fillna("").astype("string").str.strip()

        invalid_title_mask = frame["title"].eq("")
        invalid_title = int(invalid_title_mask.sum())
        frame = frame.loc[~invalid_title_mask].copy()

        years = pd.to_numeric(frame["publication_year"], errors="coerce")
        invalid_year_mask = years.isna()
        invalid_year = int(invalid_year_mask.sum())
        frame = frame.loc[~invalid_year_mask].copy()
        frame["publication_year"] = years.loc[~invalid_year_mask].astype(int)

        outside_mask = ~frame["publication_year"].between(min_year, max_year)
        outside_year_range = int(outside_mask.sum())
        frame = frame.loc[~outside_mask].copy()

        citations = pd.to_numeric(frame["cited_by_count"], errors="coerce").fillna(0)
        frame["cited_by_count"] = citations.clip(lower=0).astype(int)
        frame["doi"] = frame["doi"].map(normalize_doi).astype("string")
        frame["title_key"] = frame["title"].map(normalize_title).astype("string")
        frame["dedup_key"] = [
            f"doi:{doi}" if doi else f"title:{title}|{year}"
            for doi, title, year in zip(
                frame["doi"], frame["title_key"], frame["publication_year"], strict=True
            )
        ]

        before_dedup = len(frame)
        frame = (
            frame.sort_values(
                ["dedup_key", "cited_by_count", "id"],
                ascending=[True, False, True],
                kind="stable",
            )
            .drop_duplicates(subset="dedup_key", keep="first")
            .sort_values(["publication_year", "cited_by_count", "id"], ascending=[True, False, True])
            .reset_index(drop=True)
        )
        duplicates_removed = before_dedup - len(frame)

        blocked = {item.strip().casefold() for item in keyword_stopwords if item.strip()}
        frame["keywords"] = [
            tuple(
                term
                for term in parse_terms(raw)
                if term.casefold() not in blocked
            )
            for raw in frame["concepts"]
        ]

        for column in ("id", "doi", "title", "authors", "concepts", "source", "type", "openalex_url"):
            frame[column] = frame[column].fillna("").astype(str)

        self._records = frame
        self.report = CleaningReport(
            rows_loaded=rows_loaded,
            invalid_title=invalid_title,
            invalid_year=invalid_year,
            outside_year_range=outside_year_range,
            duplicates_removed=duplicates_removed,
            rows_clean=len(frame),
        )
        return self

