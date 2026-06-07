"""Plot final crossings per graph per experiment (k_relax=0.2, k_weight=0.2)."""
import re
from pathlib import Path

import click
import matplotlib.pyplot as plt
import pandas as pd


def _exp_sort_key(name: str) -> int:
    m = re.search(r"\d+", name)
    return int(m.group()) if m else 9999


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.option(
    "--results-dir",
    type=click.Path(exists=True, path_type=Path),
    default=Path("data/experiment_results"),
    show_default=True,
)
@click.option(
    "--output",
    type=click.Path(path_type=Path),
    default=Path("data/experiment_results/crossings_per_graph.png"),
    show_default=True,
)
@click.option("--log-scale/--linear-scale", default=True, show_default=True)
@click.option(
    "--show-init/--hide-init",
    default=True,
    show_default=True,
    help="Show initial crossings as a reference line.",
)
@click.option(
    "--experiment",
    "selected_experiments",
    multiple=True,
    help="Experiment(s) to include, e.g. --experiment exp14 --experiment exp26.",
)
def main(
    results_dir: Path,
    output: Path,
    log_scale: bool,
    show_init: bool,
    selected_experiments: tuple[str, ...],
) -> None:
    requested_experiments = list(dict.fromkeys(selected_experiments))
    requested_set = set(requested_experiments)

    frames = []
    result_paths = sorted(results_dir.glob("exp*_res.csv"))
    available_experiments = [path.stem.replace("_res", "") for path in result_paths]

    if requested_experiments:
        missing_experiments = [
            exp for exp in requested_experiments if exp not in available_experiments
        ]
        if missing_experiments:
            raise click.ClickException(
                "Requested experiments not found: "
                + ", ".join(missing_experiments)
            )

    for path in result_paths:
        exp_name = path.stem.replace("_res", "")
        if requested_set and exp_name not in requested_set:
            continue
        df = pd.read_csv(path)
        df = df[(df["k_relax"] == 0.2) & (df["k_weight"] == 0.2)]
        if df.empty:
            continue
        df["experiment"] = exp_name
        frames.append(df)

    if not frames:
        if requested_experiments:
            raise click.ClickException(
                "No requested experiments contain rows with k_relax=0.2, k_weight=0.2."
            )
        raise click.ClickException("No CSV files with k_relax=0.2, k_weight=0.2 found.")

    combined = pd.concat(frames, ignore_index=True)

    # Use init_cross from the first experiment as a shared reference (same graph, same init layout)
    init_ref = (
        combined.groupby("graph_id")["init_cross"].first().rename("init_cross")
    )

    pivot = combined.pivot_table(
        index="graph_id", columns="experiment", values="final_cross", aggfunc="first"
    )

    # Sort graphs by init_cross so x-axis goes simple → complex
    pivot = pivot.join(init_ref).sort_values("init_cross").drop(columns="init_cross")
    init_sorted = init_ref.loc[pivot.index]

    if requested_experiments:
        experiments = [exp for exp in requested_experiments if exp in pivot.columns]
    else:
        experiments = sorted(pivot.columns, key=_exp_sort_key)
    pivot = pivot[experiments]

    n_exp = len(experiments)
    cmap = plt.get_cmap("tab10" if n_exp <= 10 else "tab20")
    colors = [cmap(i % cmap.N) for i in range(n_exp)]

    fig, ax = plt.subplots(figsize=(14, 6))

    x = range(len(pivot))
    x_labels = [str(gid) for gid in pivot.index]

    if show_init:
        ax.plot(
            x,
            init_sorted.values,
            color="black",
            linewidth=1.2,
            linestyle="--",
            label="init_cross",
            zorder=1,
        )

    for i, exp in enumerate(experiments):
        ax.plot(
            x,
            pivot[exp].values,
            color=colors[i],
            linewidth=1.0,
            marker=".",
            markersize=3,
            label=exp,
            zorder=2,
        )

    if log_scale:
        ax.set_yscale("log")

    ax.set_xlabel("Graph (sorted by init crossings, simple → complex)")
    ax.set_ylabel("Crossings" + (" (log scale)" if log_scale else ""))
    ax.set_title("Final crossings per graph per experiment (k_relax=0.2, k_weight=0.2)")
    ax.set_xticks(list(x))
    ax.set_xticklabels(x_labels, rotation=90, fontsize=6)
    ax.legend(loc="upper left", fontsize=8, ncol=2)
    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=150)
    click.echo(f"Saved to {output}")


if __name__ == "__main__":
    main()
