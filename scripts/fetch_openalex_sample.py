"""Download a reproducible OpenAlex snapshot for the course project.

The query deliberately uses OpenAlex concept intersections instead of the
full-text ``search`` parameter. This avoids the common failure mode in which a
phrase found only in a bibliography or a reference list makes an unrelated
paper look relevant. The script downloads a year-stratified candidate pool,
applies transparent title/concept screening, and keeps a balanced
high-citation sample.

Network access is only needed when refreshing the committed sample.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
from datetime import date
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


API_URL = "https://api.openalex.org/works"
SELECT_FIELDS = (
    "id,doi,title,publication_year,authorships,concepts,"
    "cited_by_count,primary_location,type"
)
START_YEAR = 2020
END_YEAR = 2025
VEHICLE_CONCEPT_ID = "C2776422217"
VEHICLE_CONCEPT_NAME = "Electric vehicle"
SUPPLY_CONCEPT_IDS = (
    "C108713360",  # Supply chain
    "C2777448596",  # Circular economy
    "C548081761",  # Waste management
    "C526921623",  # Automotive industry
)
SUPPLY_CONCEPT_NAMES = (
    "Supply chain",
    "Circular economy",
    "Waste management",
    "Automotive industry",
)
EV_TERMS = re.compile(
    r"\b(?:new energy (?:vehicle|vehicles|automobile|automobiles)|"
    r"electric (?:vehicle|vehicles|car|cars|bus|buses|truck|trucks)|"
    r"battery electric|plug-in hybrid|nev|ev)\b",
    re.IGNORECASE,
)
SUPPLY_TERMS = re.compile(
    r"\b(?:supply chain|supply chains|supply network|supplier|suppliers|"
    r"procurement|sourcing|logistics|reverse logistics|closed-loop|"
    r"recycling|circular economy|raw materials?|critical minerals?|"
    r"battery materials?)\b",
    re.IGNORECASE,
)
EXCLUDED_TITLE_TERMS = re.compile(
    r"\b(?:hydrogen|ammonia|supercapacitor|solar|wind power|nuclear)\b",
    re.IGNORECASE,
)


def _request_url(year: int, per_query: int) -> str:
    """Build a year-specific OpenAlex request URL."""

    supply_ids = "|".join(SUPPLY_CONCEPT_IDS)
    filter_value = (
        f"concepts.id:{VEHICLE_CONCEPT_ID},"
        f"concepts.id:{supply_ids},"
        f"from_publication_date:{year}-01-01,"
        f"to_publication_date:{year}-12-31,type:article"
    )
    params = {
        "filter": filter_value,
        "per-page": str(per_query),
        "sort": "cited_by_count:desc",
        "select": SELECT_FIELDS,
    }
    return f"{API_URL}?{urlencode(params)}"


def _retry_delay(exc: HTTPError, attempt: int) -> int:
    """Read a useful Retry-After value and enforce a polite minimum delay."""

    raw_retry_after = exc.headers.get("Retry-After", "")
    try:
        retry_after = int(raw_retry_after)
    except (TypeError, ValueError):
        retry_after = 15
    return max(10, min(retry_after, 90)) if attempt < 5 else max(10, retry_after)


def fetch_query(year: int, per_query: int, retries: int = 6) -> dict[str, Any]:
    """Fetch one year of OpenAlex candidates with rate-limit retry handling."""

    request_url = _request_url(year, per_query)
    headers = {"User-Agent": "SciBiblio-Coursework/1.0 (educational project)"}

    for attempt in range(1, retries + 1):
        try:
            with urlopen(Request(request_url, headers=headers), timeout=45) as response:
                payload = json.load(response)
            payload["_request_url"] = request_url
            return payload
        except HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == retries:
                raise
            delay = _retry_delay(exc, attempt)
            print(
                f"OpenAlex HTTP {exc.code} for {year}; retrying in {delay}s "
                f"(attempt {attempt}/{retries}).",
                flush=True,
            )
            time.sleep(delay)
        except URLError:
            if attempt == retries:
                raise
            delay = min(30, 5 * attempt)
            print(
                f"OpenAlex network error for {year}; retrying in {delay}s "
                f"(attempt {attempt}/{retries}).",
                flush=True,
            )
            time.sleep(delay)
    raise RuntimeError("OpenAlex request retries were exhausted.")


def _names(authorships: list[dict[str, Any]], limit: int = 12) -> str:
    names = [
        (item.get("author") or {}).get("display_name", "").strip()
        for item in authorships
        if (item.get("author") or {}).get("display_name")
    ]
    return "; ".join(names[:limit])


def _concepts(concepts: list[dict[str, Any]], limit: int = 10) -> str:
    names = [
        item.get("display_name", "").strip()
        for item in concepts
        if item.get("display_name")
    ]
    return "; ".join(names[:limit])


def flatten_work(work: dict[str, Any], retrieved_on: str) -> dict[str, Any]:
    """Convert an OpenAlex work into the project's flat CSV schema."""

    source = (work.get("primary_location") or {}).get("source") or {}
    return {
        "id": work.get("id", "").rsplit("/", 1)[-1],
        "doi": work.get("doi") or "",
        "title": work.get("title") or "",
        "publication_year": work.get("publication_year") or "",
        "authors": _names(work.get("authorships") or []),
        "concepts": _concepts(work.get("concepts") or []),
        "cited_by_count": work.get("cited_by_count") or 0,
        "source": source.get("display_name") or "",
        "type": work.get("type") or "",
        "openalex_url": work.get("id") or "",
        "retrieved_on": retrieved_on,
    }


def _work_text(work: dict[str, Any]) -> str:
    """Return title and OpenAlex concept text for transparent screening."""

    concepts = " ".join(
        item.get("display_name", "")
        for item in (work.get("concepts") or [])
        if isinstance(item, dict)
    )
    return f"{work.get('title') or ''} {concepts}"


def passes_topic_screen(work: dict[str, Any]) -> bool:
    """Check that a candidate has both vehicle and supply-chain signals."""

    text = _work_text(work)
    return (
        bool(EV_TERMS.search(text))
        and bool(SUPPLY_TERMS.search(text))
        and not bool(EXCLUDED_TITLE_TERMS.search(work.get("title") or ""))
    )


def _deduplicate(works: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the most cited record for duplicate OpenAlex IDs or titles."""

    by_key: dict[str, dict[str, Any]] = {}
    for work in works:
        work_id = str(work.get("id") or "").strip()
        title_key = re.sub(r"[^a-z0-9]+", "", str(work.get("title") or "").casefold())
        key = work_id or f"title:{title_key}"
        current = by_key.get(key)
        if current is None or int(work.get("cited_by_count") or 0) > int(
            current.get("cited_by_count") or 0
        ):
            by_key[key] = work
    return list(by_key.values())


def main() -> int:
    """Refresh the committed OpenAlex sample and its query metadata."""

    parser = argparse.ArgumentParser()
    parser.add_argument("--per-year", type=int, default=200)
    parser.add_argument("--sample-size", type=int, default=150)
    args = parser.parse_args()
    if args.per_year < 1 or args.sample_size < 1:
        parser.error("--per-year and --sample-size must be positive")

    project_root = Path(__file__).resolve().parents[1]
    output_csv = project_root / "data" / "sample" / "openalex_nev_supply_chain_sample.csv"
    output_json = project_root / "data" / "sample" / "openalex_query_metadata.json"
    retrieved_on = date.today().isoformat()

    works_by_id: dict[str, dict[str, Any]] = {}
    query_metadata: list[dict[str, Any]] = []
    for year in range(START_YEAR, END_YEAR + 1):
        payload = fetch_query(year, args.per_year)
        candidates = payload.get("results", [])
        query_metadata.append(
            {
                "year": year,
                "matched_works": payload.get("meta", {}).get("count"),
                "downloaded": len(candidates),
                "after_topic_screen": sum(passes_topic_screen(work) for work in candidates),
                "request_url": payload["_request_url"],
            }
        )
        for work in candidates:
            work_id = work.get("id", "")
            if work_id:
                works_by_id[work_id] = work
        time.sleep(2.5)

    screened = [
        work for work in _deduplicate(list(works_by_id.values())) if passes_topic_screen(work)
    ]
    selected = sorted(
        screened,
        key=lambda work: (
            int(work.get("cited_by_count") or 0),
            int(work.get("publication_year") or 0),
        ),
        reverse=True,
    )

    # Keep a year-stratified sample so a high-citation older cohort does not
    # hide recent research. Fill remaining slots with the overall ranked pool.
    per_year_quota = max(1, args.sample_size // (END_YEAR - START_YEAR + 1))
    selected_by_year: list[dict[str, Any]] = []
    for year in range(START_YEAR, END_YEAR + 1):
        year_works = [work for work in selected if int(work.get("publication_year") or 0) == year]
        selected_by_year.extend(year_works[:per_year_quota])
    selected_ids = {str(work.get("id")) for work in selected_by_year}
    for work in selected:
        if len(selected_by_year) >= args.sample_size:
            break
        if str(work.get("id")) not in selected_ids:
            selected_by_year.append(work)
            selected_ids.add(str(work.get("id")))

    selected = selected_by_year[: args.sample_size]
    rows = [flatten_work(work, retrieved_on) for work in selected]
    if not rows:
        raise RuntimeError("OpenAlex returned no records passing the topic screen.")

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    metadata = {
        "source": "OpenAlex API",
        "retrieved_on": retrieved_on,
        "publication_years": [START_YEAR, END_YEAR],
        "document_type": "article",
        "concept_filter": {
            "vehicle_required": {
                "id": VEHICLE_CONCEPT_ID,
                "name": VEHICLE_CONCEPT_NAME,
            },
            "supply_related_one_of": [
                {"id": concept_id, "name": name}
                for concept_id, name in zip(
                    SUPPLY_CONCEPT_IDS, SUPPLY_CONCEPT_NAMES, strict=True
                )
            ],
        },
        "sort_within_each_year": "cited_by_count:desc",
        "year_stratified_quota": per_year_quota,
        "topic_screen": (
            "The API filter requires an Electric vehicle concept and at least "
            "one supply-related concept. A local screen then keeps records "
            "with explicit vehicle and supply-chain signals in the title or "
            "concepts; hydrogen, ammonia, supercapacitor, solar, wind, and "
            "nuclear title matches are excluded."
        ),
        "queries": query_metadata,
        "records_after_merge": len(_deduplicate(list(works_by_id.values()))),
        "records_after_topic_screen": len(screened),
        "records_saved": len(rows),
        "selection_note": (
            "The query used concept IDs rather than full text. After "
            "de-duplication and transparent title/concept screening, the most "
            "cited records were retained with a year-stratified quota. This is "
            "a curated sample, not a complete census of the field."
        ),
    }
    output_json.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote {len(rows)} records to {output_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

