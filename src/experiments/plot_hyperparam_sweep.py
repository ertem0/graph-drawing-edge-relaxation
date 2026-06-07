"""Plot mean % crossing reduction vs k_s for each k_r value (replicates paper Fig. 8).

Supports overlaying multiple sweep experiments (distinguished by line style) and
one or more single-point baseline experiments (drawn as horizontal reference lines).

Usage examples
--------------
# Single sweep:
python -m src.experiments.plot_hyperparam_sweep data/experiment_results/exp25_res.csv

# Two sweeps + a baseline:
python -m src.experiments.plot_hyperparam_sweep \\
    --sweep exp25_res.csv:"edge betweenness" \\
    --sweep exp26_res.csv:"current flow betweenness" \\
    --baseline exp27_res.csv:"random selection"
"""
from pathlib import Path

import click
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
import numpy as np
import pandas as pd


def _weighted_pct_reduction(g: pd.DataFrame) -> float:
    """(Σ init - Σ final) / Σ init — large graphs dominate, 3→0 outliers don't skew."""
    total_init = g["init_cross"].sum()
    if total_init == 0:
        return np.nan
    return (total_init - g["final_cross"].sum()) / total_init * 100


def _mean_pct_reduction(g: pd.DataFrame) -> float:
    """Simple mean of per-graph (init - final) / init."""
    ratios = (g["init_cross"] - g["final_cross"]) / g["init_cross"]
    return ratios.mean() * 100


def _parse_labeled(value: str) -> tuple[Path, str]:
    """Accept 'path/to/file.csv:Label' or just 'path/to/file.csv'."""
    if ":" in value:
        raw_path, _, label = value.partition(":")
    else:
        raw_path = value
        label = Path(value).stem
    path = Path(raw_path)
    if not path.exists():
        raise click.BadParameter(f"File not found: {path}")
    return path, label


def _load_and_filter(path: Path, min_crossings: int) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = [c for c in ("k_relax", "k_weight", "init_cross", "final_cross") if c not in df.columns]
    if missing:
        raise click.ClickException(f"{path}: missing columns {missing}")
    return df[df["init_cross"] >= min_crossings]


def _aggregate(df: pd.DataFrame, agg_fn) -> pd.DataFrame:
    return (
        df.groupby(["k_relax", "k_weight"])
        .apply(agg_fn, include_groups=False)
        .reset_index(name="pct_reduction")
    )


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.option(
    "--sweep",
    "sweeps",
    multiple=True,
    metavar="FILE[:LABEL]",
    help=(
        "CSV with a full (k_r × k_s) sweep. Repeat for multiple experiments. "
        "Optionally append :Label after the path."
    ),
)
@click.option(
    "--baseline",
    "baselines",
    multiple=True,
    metavar="FILE[:LABEL]",
    help=(
        "CSV for a single-point experiment drawn as a horizontal reference line. "
        "Optionally append :Label after the path."
    ),
)
@click.argument(
    "positional_files",
    nargs=-1,
    type=click.Path(exists=True, path_type=Path),
)
@click.option(
    "--output",
    type=click.Path(path_type=Path),
    default=Path("data/experiment_results/hyperparam_sweep.png"),
    show_default=True,
)
@click.option(
    "--min-crossings",
    type=int,
    default=1,
    show_default=True,
    help="Exclude graphs whose init_cross is below this threshold.",
)
@click.option(
    "--weighted/--unweighted",
    default=True,
    show_default=True,
    help=(
        "Weighted: (Σinit−Σfinal)/Σinit per group (recommended). "
        "Unweighted: simple mean of per-graph percentages."
    ),
)
def main(
    sweeps: tuple[str, ...],
    baselines: tuple[str, ...],
    positional_files: tuple[Path, ...],
    output: Path,
    min_crossings: int,
    weighted: bool,
) -> None:
    # Positional args are treated as sweep files with auto-labels for backwards compat
    parsed_sweeps = [_parse_labeled(s) for s in sweeps]
    parsed_sweeps += [(p, p.stem) for p in positional_files]
    parsed_baselines = [_parse_labeled(b) for b in baselines]

    if not parsed_sweeps and not parsed_baselines:
        raise click.UsageError(
            "Provide at least one --sweep FILE or a positional CSV argument."
        )

    agg_fn = _weighted_pct_reduction if weighted else _mean_pct_reduction
    linestyles = ["-", "--", "-.", ":"]

    cmap = plt.get_cmap("tab10")

    # Collect all k_r values across all sweep files to assign consistent colors
    all_kr: list[float] = []
    sweep_data: list[tuple[pd.DataFrame, str]] = []
    for path, label in parsed_sweeps:
        df = _load_and_filter(path, min_crossings)
        grouped = _aggregate(df, agg_fn)
        sweep_data.append((grouped, label))
        for kr in grouped["k_relax"].unique():
            if kr not in all_kr:
                all_kr.append(kr)
    all_kr = sorted(all_kr)
    color_map = {kr: cmap(i % cmap.N) for i, kr in enumerate(all_kr)}

    fig, ax = plt.subplots(figsize=(8, 5))

    # --- Sweep lines ---
    for sweep_idx, (grouped, label) in enumerate(sweep_data):
        ls = linestyles[sweep_idx % len(linestyles)]
        for kr in all_kr:
            subset = grouped[grouped["k_relax"] == kr].sort_values("k_weight")
            if subset.empty:
                continue
            ax.plot(
                subset["k_weight"],
                subset["pct_reduction"],
                marker="o",
                color=color_map[kr],
                linestyle=ls,
                linewidth=1.5,
            )

    # --- Baseline horizontal lines ---
    baseline_styles = ["--", "-.", ":"]
    baseline_colors = ["black", "dimgray", "gray"]
    for b_idx, (path, label) in enumerate(parsed_baselines):
        df = _load_and_filter(path, min_crossings)
        pct = agg_fn(df)
        bls = baseline_styles[b_idx % len(baseline_styles)]
        blc = baseline_colors[b_idx % len(baseline_colors)]
        ax.axhline(pct, color=blc, linestyle=bls, linewidth=1.2, label=f"{label} ({pct:.1f}%)")
        ax.annotate(
            f"{pct:.1f}%",
            xy=(1, pct),
            xycoords=("axes fraction", "data"),
            xytext=(4, 2),
            textcoords="offset points",
            fontsize=8,
            color=blc,
        )

    # --- Legend ---
    # Part 1: k_r colors
    kr_handles = [
        mlines.Line2D([], [], color=color_map[kr], marker="o", linewidth=1.5, label=f"{kr}")
        for kr in all_kr
    ]
    # Part 2: experiment line styles
    style_handles = [
        mlines.Line2D([], [], color="black", linestyle=linestyles[i % len(linestyles)],
                      linewidth=1.5, label=label)
        for i, (_, label) in enumerate(sweep_data)
    ]
    # Part 3: baseline lines (already have axhline labels)
    baseline_handles = [
        mlines.Line2D([], [], color=baseline_colors[i % len(baseline_colors)],
                      linestyle=baseline_styles[i % len(baseline_styles)],
                      linewidth=1.2, label=f"{label} ({agg_fn(_load_and_filter(path, min_crossings)):.1f}%)")
        for i, (path, label) in enumerate(parsed_baselines)
    ]

    legend1 = ax.legend(
        handles=kr_handles,
        title=r"$k_r$",
        loc="lower left",
        fontsize=8,
        title_fontsize=8,
    )
    ax.add_artist(legend1)
    if style_handles or baseline_handles:
        ax.legend(
            handles=style_handles + baseline_handles,
            loc="upper left",
            bbox_to_anchor=(1.01, 1.0),
            borderaxespad=0.0,
            fontsize=8,
        )

    ax.set_xlabel(r"$k_s$")
    ax.set_ylabel("% of reduced crossings")
    ax.grid(alpha=0.3)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda y, _: f"{y:.1f}%"))

    ax.set_title("Crossing reduction by hyperparameters")

    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=150)
    click.echo(f"Saved to {output}")


if __name__ == "__main__":
    main()
