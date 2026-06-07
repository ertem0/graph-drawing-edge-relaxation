#!/usr/bin/env python3
"""Create a paper-ready comparison plot for current-flow centrality."""

from __future__ import annotations

import argparse
import os
import tempfile
import warnings
from pathlib import Path

if "MPLCONFIGDIR" not in os.environ:
    mpl_config_dir = Path(tempfile.gettempdir()) / "matplotlib-codex"
    mpl_config_dir.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(mpl_config_dir)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize


DEFAULT_OUTPUT = Path("reports/figures/current-flow-centrality-example.png")


def build_grid_graph(size: int, add_diagonal: bool) -> tuple[nx.Graph, dict]:
    graph = nx.grid_2d_graph(size, size)
    if add_diagonal:
        if size < 3:
            raise ValueError("A shifted diagonal requires --grid-size of at least 3.")
        graph.add_edge((1, size - 1), (size - 2, 0))
    pos = {(row, col): (col, row) for row, col in graph.nodes()}
    return graph, pos


def compute_current_flow_centrality(
    graph: nx.Graph, solver: str
) -> tuple[dict, dict]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        node_values = nx.current_flow_betweenness_centrality(
            graph,
            normalized=True,
            weight=None,
            solver=solver,
        )
        edge_values = nx.edge_current_flow_betweenness_centrality(
            graph,
            normalized=True,
            weight=None,
            solver=solver,
        )
    return node_values, edge_values


def _edge_value(edge_values: dict, edge: tuple) -> float:
    if edge in edge_values:
        return edge_values[edge]
    return edge_values[(edge[1], edge[0])]


def _shared_norm(value_sets: list[list[float]]) -> Normalize:
    values = np.concatenate([np.asarray(v, dtype=float) for v in value_sets])
    vmin = float(values.min())
    vmax = float(values.max())
    if np.isclose(vmin, vmax):
        vmax = vmin + 1e-9
    return Normalize(vmin=vmin, vmax=vmax)


def draw_graph(
    ax,
    graph: nx.Graph,
    pos: dict,
    node_values: dict,
    edge_values: dict,
    node_norm: Normalize,
    edge_norm: Normalize,
    title: str,
    cmap,
) -> None:
    edges = list(graph.edges())
    nx.draw_networkx_edges(
        graph,
        pos,
        ax=ax,
        edge_color=[_edge_value(edge_values, edge) for edge in edges],
        edge_cmap=cmap,
        edge_vmin=edge_norm.vmin,
        edge_vmax=edge_norm.vmax,
        width=1.8,
        alpha=0.9,
    )
    nx.draw_networkx_nodes(
        graph,
        pos,
        ax=ax,
        node_color=[node_values[node] for node in graph.nodes()],
        cmap=cmap,
        vmin=node_norm.vmin,
        vmax=node_norm.vmax,
        node_size=72,
        linewidths=0.5,
        edgecolors="#fff7f3",
    )
    ax.set_title(title, fontsize=11)
    ax.set_aspect("equal")
    ax.set_axis_off()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate a side-by-side current-flow centrality figure for a grid "
            "and the same grid with one added diagonal edge."
        )
    )
    parser.add_argument(
        "--grid-size",
        type=int,
        default=7,
        help="Number of rows/columns in the square grid.",
    )
    parser.add_argument(
        "--solver",
        choices=["full", "lu", "cg"],
        default="lu",
        help="Linear solver passed to NetworkX current-flow centrality.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Where to save the figure. Extension controls the format.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=300,
        help="DPI for raster outputs.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.grid_size < 2:
        raise SystemExit("--grid-size must be at least 2.")

    plain_graph, plain_pos = build_grid_graph(args.grid_size, add_diagonal=False)
    diag_graph, diag_pos = build_grid_graph(args.grid_size, add_diagonal=True)

    plain_node_cf, plain_edge_cf = compute_current_flow_centrality(
        plain_graph, args.solver
    )
    diag_node_cf, diag_edge_cf = compute_current_flow_centrality(
        diag_graph, args.solver
    )

    node_norm = _shared_norm(
        [list(plain_node_cf.values()), list(diag_node_cf.values())]
    )
    edge_norm = _shared_norm(
        [list(plain_edge_cf.values()), list(diag_edge_cf.values())]
    )
    cmap = matplotlib.colormaps["Reds"]

    fig = plt.figure(figsize=(8.8, 4.2), constrained_layout=True)
    grid = fig.add_gridspec(1, 3, width_ratios=[1, 1, 0.06])
    ax_left = fig.add_subplot(grid[0, 0])
    ax_right = fig.add_subplot(grid[0, 1])
    cax_edges = fig.add_subplot(grid[0, 2])

    draw_graph(
        ax_left,
        plain_graph,
        plain_pos,
        plain_node_cf,
        plain_edge_cf,
        node_norm,
        edge_norm,
        "Grid",
        cmap,
    )
    draw_graph(
        ax_right,
        diag_graph,
        diag_pos,
        diag_node_cf,
        diag_edge_cf,
        node_norm,
        edge_norm,
        "Grid + diagonal edge",
        cmap,
    )

    edge_sm = ScalarMappable(norm=edge_norm, cmap=cmap)
    edge_sm.set_array([])

    edge_cbar = fig.colorbar(edge_sm, cax=cax_edges)
    edge_cbar.set_label("Edge CFBC", fontsize=9)
    edge_cbar.ax.tick_params(labelsize=8)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=args.dpi, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
