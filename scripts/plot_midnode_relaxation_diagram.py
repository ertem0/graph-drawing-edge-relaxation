#!/usr/bin/env python3
"""Draw a before/after comparison for relaxation with and without mid-nodes."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

if "MPLCONFIGDIR" not in os.environ:
    mpl_config_dir = Path(tempfile.gettempdir()) / "matplotlib-codex"
    mpl_config_dir.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(mpl_config_dir)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


OUTPUT = Path("reports/figures/midnode_relaxation_diagram.png")
RELAX_COLOR = "#c62828"
BASE_COLOR = "#222222"
MID_COLOR = "#3b3b3b"
BG_EDGE = "#cfcfcf"


def _draw_node(ax, pos, label, *, color=BASE_COLOR, size=430, text_color="white"):
    ax.scatter(
        [pos[0]],
        [pos[1]],
        s=size,
        color=color,
        edgecolors="white",
        linewidths=1.5,
        zorder=3,
    )
    ax.text(
        pos[0],
        pos[1],
        label,
        ha="center",
        va="center",
        fontsize=11,
        fontweight="bold",
        color=text_color,
        zorder=4,
    )


def _draw_edge(ax, p0, p1, *, color, lw=4.0, ls="-", z=2):
    ax.plot(
        [p0[0], p1[0]],
        [p0[1], p1[1]],
        color=color,
        linewidth=lw,
        linestyle=ls,
        solid_capstyle="round",
        zorder=z,
    )


def _setup_axis(ax):
    ax.set_xlim(0.04, 0.96)
    ax.set_ylim(0.08, 0.92)
    ax.set_axis_off()


def draw_whole_edge_before(ax):
    u = (0.25, 0.50)
    v = (0.75, 0.50)
    _draw_edge(ax, u, v, color=BASE_COLOR)
    _draw_node(ax, u, "u")
    _draw_node(ax, v, "v")
    ax.set_title("Before relaxation", fontsize=11)


def draw_whole_edge_after(ax):
    u = (0.18, 0.50)
    v = (0.82, 0.50)
    _draw_edge(ax, u, v, color=RELAX_COLOR)
    _draw_node(ax, u, "u")
    _draw_node(ax, v, "v")
    ax.annotate(
        "relax",
        xy=(0.50, 0.72),
        xytext=(0.50, 0.86),
        ha="center",
        fontsize=11,
        color=RELAX_COLOR,
        arrowprops=dict(arrowstyle="->", lw=1.5, color=RELAX_COLOR),
    )
    ax.text(0.50, 0.18, "Both endpoints drift apart", ha="center", fontsize=10)
    ax.set_title("After relaxation", fontsize=11)


def draw_half_edge_before(ax):
    u = (0.18, 0.50)
    m = (0.50, 0.50)
    v = (0.82, 0.50)
    _draw_edge(ax, u, m, color=BASE_COLOR)
    _draw_edge(ax, m, v, color=BASE_COLOR)
    _draw_node(ax, u, "u")
    _draw_node(ax, m, "m", color=MID_COLOR, size=300)
    _draw_node(ax, v, "v")
    ax.set_title("Before relaxation", fontsize=11)


def draw_half_edge_after(ax):
    u = (0.10, 0.50)
    m = (0.58, 0.50)
    v = (0.82, 0.50)
    _draw_edge(ax, u, m, color=RELAX_COLOR)
    _draw_edge(ax, m, v, color=BASE_COLOR)
    _draw_node(ax, u, "u")
    _draw_node(ax, m, "m", color=MID_COLOR, size=300)
    _draw_node(ax, v, "v")
    ax.annotate(
        "relax",
        xy=(0.28, 0.72),
        xytext=(0.28, 0.86),
        ha="center",
        fontsize=11,
        color=RELAX_COLOR,
        arrowprops=dict(arrowstyle="->", lw=1.5, color=RELAX_COLOR),
    )
    ax.text(0.50, 0.18, "u moves while v stays put", ha="center", fontsize=10)
    ax.set_title("After relaxation", fontsize=11)


def main() -> None:
    fig, axes = plt.subplots(2, 2, figsize=(9.6, 5.8))

    for ax in axes.flat:
        _setup_axis(ax)

    draw_whole_edge_before(axes[0, 0])
    draw_whole_edge_after(axes[1, 0])
    draw_half_edge_before(axes[0, 1])
    draw_half_edge_after(axes[1, 1])

    fig.text(0.28, 0.97, "Relax whole edge", ha="center", va="top", fontsize=18)
    fig.text(0.72, 0.97, "Relax one half-edge", ha="center", va="top", fontsize=18)

    fig.tight_layout(rect=(0, 0, 1, 0.94), w_pad=1.8, h_pad=1.8)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT, dpi=220, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
