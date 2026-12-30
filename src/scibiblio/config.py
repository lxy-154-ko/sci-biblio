"""Configuration loading and validation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import yaml

from .exceptions import ConfigError


@dataclass(frozen=True)
class RunPaths:
    """Resolved output locations for one pipeline run."""

    figures: Path
    tables: Path
    log_file: Path

    def create(self) -> None:
        """Create all output directories."""

        self.figures.mkdir(parents=True, exist_ok=True)
        self.tables.mkdir(parents=True, exist_ok=True)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class AppConfig:
    """Validated application configuration."""

    project_root: Path
    input_path: Path
    required_columns: tuple[str, ...]
    min_year: int
    max_year: int
    top_n_keywords: int
    min_pair_count: int
    keyword_stopwords: frozenset[str]
    figure_dpi: int
    random_seed: int
    paths: RunPaths


def _require_mapping(value: Any, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ConfigError(f"Configuration section '{name}' must be a mapping.")
    return value


def _require_keys(section: Mapping[str, Any], keys: tuple[str, ...], name: str) -> None:
    missing = [key for key in keys if key not in section]
    if missing:
        raise ConfigError(
            f"Configuration section '{name}' is missing: {', '.join(missing)}."
        )


def _positive_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ConfigError(f"'{name}' must be a positive integer.")
    return value


def _resolve_path(value: Any, root: Path, name: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"'{name}' must be a non-empty path string.")
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = root / path
    return path.resolve()


def load_config(config_path: Path | str, project_root: Path | str | None = None) -> AppConfig:
    """Load and validate a YAML configuration file.

    Relative data and output paths are resolved from ``project_root``. This keeps
    the repository relocatable and avoids machine-specific absolute paths in the
    committed configuration.
    """

    path = Path(config_path).expanduser().resolve()
    root = Path(project_root or Path.cwd()).expanduser().resolve()
    if not path.is_file():
        raise ConfigError(f"Configuration file not found: {path}")

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"Could not read configuration: {exc}") from exc

    document = _require_mapping(raw, "root")
    _require_keys(document, ("input", "processing", "analysis", "visualization", "output"), "root")
    input_cfg = _require_mapping(document["input"], "input")
    processing = _require_mapping(document["processing"], "processing")
    analysis = _require_mapping(document["analysis"], "analysis")
    visualization = _require_mapping(document["visualization"], "visualization")
    output = _require_mapping(document["output"], "output")

    _require_keys(input_cfg, ("path", "required_columns"), "input")
    _require_keys(processing, ("min_year", "max_year", "keyword_stopwords"), "processing")
    _require_keys(analysis, ("top_n_keywords", "min_pair_count"), "analysis")
    _require_keys(visualization, ("dpi",), "visualization")
    _require_keys(output, ("root", "figures_dir", "tables_dir", "log_file"), "output")

    min_year = processing["min_year"]
    max_year = processing["max_year"]
    if isinstance(min_year, bool) or not isinstance(min_year, int):
        raise ConfigError("'processing.min_year' must be an integer.")
    if isinstance(max_year, bool) or not isinstance(max_year, int):
        raise ConfigError("'processing.max_year' must be an integer.")
    if min_year > max_year:
        raise ConfigError("'processing.min_year' cannot exceed max_year.")

    required_columns = input_cfg["required_columns"]
    if (
        not isinstance(required_columns, list)
        or not required_columns
        or any(not isinstance(item, str) or not item.strip() for item in required_columns)
    ):
        raise ConfigError("'input.required_columns' must be a non-empty list of names.")

    stopwords = processing["keyword_stopwords"]
    if (
        not isinstance(stopwords, list)
        or any(not isinstance(item, str) or not item.strip() for item in stopwords)
    ):
        raise ConfigError("'processing.keyword_stopwords' must be a list of strings.")

    dpi = visualization["dpi"]
    if isinstance(dpi, bool) or not isinstance(dpi, int) or not 50 <= dpi <= 600:
        raise ConfigError("'visualization.dpi' must be an integer between 50 and 600.")

    random_seed = visualization.get("random_seed", 42)
    if isinstance(random_seed, bool) or not isinstance(random_seed, int):
        raise ConfigError("'visualization.random_seed' must be an integer.")

    output_root = _resolve_path(output["root"], root, "output.root")
    figures = _resolve_path(output["figures_dir"], output_root, "output.figures_dir")
    tables = _resolve_path(output["tables_dir"], output_root, "output.tables_dir")
    log_file = _resolve_path(output["log_file"], output_root, "output.log_file")

    return AppConfig(
        project_root=root,
        input_path=_resolve_path(input_cfg["path"], root, "input.path"),
        required_columns=tuple(item.strip() for item in required_columns),
        min_year=min_year,
        max_year=max_year,
        top_n_keywords=_positive_int(analysis["top_n_keywords"], "analysis.top_n_keywords"),
        min_pair_count=_positive_int(analysis["min_pair_count"], "analysis.min_pair_count"),
        keyword_stopwords=frozenset(item.strip().casefold() for item in stopwords),
        figure_dpi=dpi,
        random_seed=random_seed,
        paths=RunPaths(figures=figures, tables=tables, log_file=log_file),
    )

