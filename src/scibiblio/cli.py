"""Command-line interface for SciBiblio."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .config import load_config
from .exceptions import SciBiblioError
from .io import configure_logging
from .pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""

    parser = argparse.ArgumentParser(
        prog="scibiblio",
        description="Reproducible bibliographic trend and concept analysis.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    run_parser = subcommands.add_parser("run", help="Run the complete analysis pipeline.")
    run_parser.add_argument(
        "--config",
        required=True,
        type=Path,
        help="Path to a YAML configuration file.",
    )
    run_parser.add_argument(
        "--project-root",
        type=Path,
        default=Path.cwd(),
        help="Base directory for relative paths (default: current directory).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process status code."""

    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config, args.project_root)
        logger = configure_logging(config.paths.log_file)
        logger.info("SciBiblio started with configuration: %s", args.config)
        run_pipeline(config, logger)
        return 0
    except (SciBiblioError, OSError, ValueError) as exc:
        print(f"scibiblio: error: {exc}", file=sys.stderr)
        return 1

