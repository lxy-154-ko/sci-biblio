"""Publication-quality figures for the bibliometric analysis."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable, Sequence

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd


COLORS = {
    "navy": "#1F4E79",
    "orange": "#D97706",
    "teal": "#2A9D8F",
    "red": "#B44A4A",
    "gray": "#667085",
    "grid": "#D5DAE1",
}
LINE_COLORS = ("#1F4E79", "#D97706", "#2A9D8F", "#B44A4A", "#6A4C93")


def _save(fig: plt.Figure, path: Path, dpi: int) -> None:
    fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def plot_yearly_trends(trends: pd.DataFrame, path: Path, dpi: int) -> None:
    """Plot annual publication volume and mean citations."""

    fig, ax1 = plt.subplots(figsize=(7.4, 4.3))
    ax1.bar(
        trends["publication_year"],
        trends["publications"],
        color=COLORS["navy"],
        width=0.68,
        label="Publications",
    )
    ax1.set_xlabel("Publication year")
    ax1.set_ylabel("Publications in sample", color=COLORS["navy"])
    ax1.tick_params(axis="y", labelcolor=COLORS["navy"])
    ax1.set_xticks(trends["publication_year"])
    ax1.grid(axis="y", color=COLORS["grid"], linewidth=0.7, alpha=0.8)
    ax1.set_axisbelow(True)

    ax2 = ax1.twinx()
    ax2.plot(
        trends["publication_year"],
        trends["mean_citations"],
        color=COLORS["orange"],
        marker="o",
        linewidth=2,
        label="Mean citations",
    )
    ax2.set_ylabel("Mean citations", color=COLORS["orange"])
    ax2.tick_params(axis="y", labelcolor=COLORS["orange"])

    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(handles1 + handles2, labels1 + labels2, frameon=False, loc="upper left")
    ax1.set_title("Annual profile of the bibliographic sample", pad=12, weight="bold")
    for spine in ("top", "right"):
        ax1.spines[spine].set_visible(False)
    _save(fig, path, dpi)


def plot_top_keywords(keywords: pd.DataFrame, path: Path, top_n: int, dpi: int) -> None:
    """Plot the most frequent concepts as a horizontal bar chart."""

    data = keywords.head(top_n).sort_values("document_count", ascending=True)
    fig, ax = plt.subplots(figsize=(8.2, max(4.2, 0.34 * len(data) + 1.2)))
    bars = ax.barh(data["keyword"], data["document_count"], color=COLORS["teal"])
    ax.set_xlabel("Documents containing keyword")
    ax.set_ylabel("")
    ax.grid(axis="x", color=COLORS["grid"], linewidth=0.7, alpha=0.8)
    ax.set_axisbelow(True)
    ax.set_title("Top research concepts in the sample", pad=12, weight="bold")
    max_value = max(1, int(data["document_count"].max())) if not data.empty else 1
    ax.set_xlim(0, max_value * 1.18)
    for bar in bars:
        value = int(bar.get_width())
        ax.text(
            value + max_value * 0.015,
            bar.get_y() + bar.get_height() / 2,
            str(value),
            va="center",
            fontsize=9,
        )
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    _save(fig, path, dpi)


def plot_keyword_trends(
    keyword_year_counts: pd.DataFrame,
    top_keywords: Sequence[str],
    path: Path,
    dpi: int,
) -> None:
    """Plot year-by-year document counts for the leading concepts."""

    fig, ax = plt.subplots(figsize=(8.0, 4.5))
    focus = list(top_keywords[:5])
    for index, keyword in enumerate(focus):
        subset = keyword_year_counts.loc[
            keyword_year_counts["keyword"].eq(keyword.casefold())
        ].sort_values("publication_year")
        ax.plot(
            subset["publication_year"],
            subset["document_count"],
            marker="o",
            linewidth=1.9,
            color=LINE_COLORS[index % len(LINE_COLORS)],
            label=keyword,
        )
    ax.set_xlabel("Publication year")
    ax.set_ylabel("Documents containing keyword")
    ax.grid(axis="y", color=COLORS["grid"], linewidth=0.7, alpha=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, ncol=2, fontsize=8)
    ax.set_title("Annual trends of leading research concepts", pad=12, weight="bold")
    if not keyword_year_counts.empty:
        years = sorted(keyword_year_counts["publication_year"].unique())
        ax.set_xticks(years)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    _save(fig, path, dpi)


def plot_cooccurrence_network(
    edges: pd.DataFrame,
    keyword_frequency: pd.DataFrame,
    path: Path,
    *,
    top_n: int,
    seed: int,
    dpi: int,
) -> None:
    """Plot a weighted concept co-occurrence network."""

    graph = nx.Graph()
    counts = dict(
        zip(
            keyword_frequency.head(top_n)["keyword"],
            keyword_frequency.head(top_n)["document_count"],
            strict=True,
        )
    )
    for row in edges.itertuples(index=False):
        graph.add_edge(row.keyword_a, row.keyword_b, weight=float(row.weight))
    for keyword, count in counts.items():
        graph.add_node(keyword, count=int(count))

    fig, ax = plt.subplots(figsize=(9.2, 6.8))
    if graph.number_of_nodes() == 0:
        ax.text(0.5, 0.5, "No co-occurring concepts met the threshold", ha="center", va="center")
        ax.set_axis_off()
    else:
        positions = nx.spring_layout(
            graph,
            seed=seed,
            k=1.15,
            iterations=500,
            weight=None,
        )
        max_count = max((data["count"] for _, data in graph.nodes(data=True)), default=1)
        node_sizes = [
            320 + 1250 * data["count"] / max_count
            for _, data in graph.nodes(data=True)
        ]
        edge_weights = [data["weight"] for _, _, data in graph.edges(data=True)]
        max_weight = max(edge_weights, default=1)
        widths = [0.8 + 3.8 * weight / max_weight for weight in edge_weights]

        nx.draw_networkx_edges(
            graph,
            positions,
            ax=ax,
            width=widths,
            alpha=0.35,
            edge_color=COLORS["gray"],
        )
        nx.draw_networkx_nodes(
            graph,
            positions,
            ax=ax,
            node_size=node_sizes,
            node_color=COLORS["teal"],
            edgecolors="white",
            linewidths=1.5,
            alpha=0.95,
        )
        center_x = sum(position[0] for position in positions.values()) / len(positions)
        center_y = sum(position[1] for position in positions.values()) / len(positions)
        label_positions: dict[str, tuple[float, float]] = {}
        for index, (keyword, (x, y)) in enumerate(positions.items()):
            dx, dy = x - center_x, y - center_y
            distance = max((dx * dx + dy * dy) ** 0.5, 0.01)
            if distance < 0.02:
                angle = 2 * math.pi * index / len(positions)
                dx, dy = 0.35 * math.cos(angle), 0.35 * math.sin(angle)
                distance = 0.35
            offset = 0.075
            label_positions[keyword] = (x + dx / distance * offset, y + dy / distance * offset)
        nx.draw_networkx_labels(
            graph,
            label_positions,
            ax=ax,
            font_size=8,
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.72, "pad": 0.35},
        )
        ax.set_axis_off()
        ax.margins(0.15)
    ax.set_title("Concept co-occurrence network", pad=10, weight="bold")
    _save(fig, path, dpi)


def create_all_figures(
    *,
    yearly_trends: pd.DataFrame,
    keyword_frequency: pd.DataFrame,
    keyword_year_counts: pd.DataFrame,
    top_keywords: Iterable[str],
    cooccurrence_edges: pd.DataFrame,
    output_dir: Path,
    top_n: int,
    seed: int,
    dpi: int,
) -> list[Path]:
    """Create every configured figure and return the written paths."""

    output_dir.mkdir(parents=True, exist_ok=True)
    paths = [
        output_dir / "publications_by_year.png",
        output_dir / "top_keywords.png",
        output_dir / "keyword_trends.png",
        output_dir / "keyword_cooccurrence_network.png",
    ]
    keywords = list(top_keywords)
    plot_yearly_trends(yearly_trends, paths[0], dpi)
    plot_top_keywords(keyword_frequency, paths[1], top_n, dpi)
    plot_keyword_trends(keyword_year_counts, keywords, paths[2], dpi)
    plot_cooccurrence_network(
        cooccurrence_edges,
        keyword_frequency,
        paths[3],
        top_n=top_n,
        seed=seed,
        dpi=dpi,
    )
    return paths

