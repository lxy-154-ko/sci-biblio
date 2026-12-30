"""Tests for input validation and configuration boundaries."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from scibiblio.config import load_config
from scibiblio.exceptions import ConfigError, DataValidationError
from scibiblio.io import load_records


def test_load_records_reports_missing_columns(tmp_path: Path) -> None:
    path = tmp_path / "records.csv"
    path.write_text("id,title\nW1,Paper\n", encoding="utf-8")

    with pytest.raises(DataValidationError, match="missing required columns"):
        load_records(path, ["id", "doi", "title"])


def test_config_rejects_inverted_year_range(tmp_path: Path) -> None:
    config = {
        "input": {"path": "data.csv", "required_columns": ["id"]},
        "processing": {
            "min_year": 2025,
            "max_year": 2020,
            "keyword_stopwords": [],
        },
        "analysis": {"top_n_keywords": 5, "min_pair_count": 1},
        "visualization": {"dpi": 180, "random_seed": 42},
        "output": {
            "root": "results",
            "figures_dir": "figures",
            "tables_dir": "tables",
            "log_file": "run.log",
        },
    }
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")

    with pytest.raises(ConfigError, match="cannot exceed"):
        load_config(path, project_root=tmp_path)


def test_config_accepts_seed_boundary_and_resolves_paths(tmp_path: Path) -> None:
    config = {
        "input": {"path": "data.csv", "required_columns": ["id"]},
        "processing": {
            "min_year": 2020,
            "max_year": 2025,
            "keyword_stopwords": ["business"],
        },
        "analysis": {"top_n_keywords": 1, "min_pair_count": 1},
        "visualization": {"dpi": 50, "random_seed": 0},
        "output": {
            "root": "results",
            "figures_dir": "figures",
            "tables_dir": "tables",
            "log_file": "run.log",
        },
    }
    path = tmp_path / "good.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")

    loaded = load_config(path, project_root=tmp_path)

    assert loaded.random_seed == 0
    assert loaded.project_root == tmp_path.resolve()
    assert loaded.input_path == (tmp_path / "data.csv").resolve()
    assert loaded.paths.figures == (tmp_path / "results" / "figures").resolve()
