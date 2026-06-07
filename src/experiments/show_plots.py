"""Display experiment plots side by side per graph (interactive).

Usage:
    python -m src.experiments.show_plots 20 21 22
    python -m src.experiments.show_plots 20 21 --graph-id 5 --graph-id 12
"""
import re
from pathlib import Path

import click
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
import pandas as pd


def _fmt(value: float) -> str:
    return str(value).replace(".", "p").replace("-", "neg")


def _find_image(plot_dir: Path, graph_id: int, k_r: float, k_w: float) -> Path | None:
    p = plot_dir / f"graph_{graph_id}_kr_{_fmt(k_r)}_kw_{_fmt(k_w)}_stages_colored.png"
    return p if p.exists() else None


def _graph_ids_from_csv(results_dir: Path, exp: str, k_r: float, k_w: float):
    csv = results_dir / f"exp{exp}_res.csv"
    if not csv.exists():
        return []
    df = pd.read_csv(csv)
    df = df[(df["k_relax"] == k_r) & (df["k_weight"] == k_w)]
    return sorted(df["graph_id"].tolist())


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.argument("experiments", nargs=-1, required=True)
@click.option(
    "--results-dir",
    type=click.Path(exists=True, path_type=Path),
    default=Path("data/experiment_results"),
    show_default=True,
)
@click.option(
    "--graph-id",
    "graph_ids",
    type=int,
    multiple=True,
    help="Show only these graph IDs (repeatable). Default: all common graphs.",
)
@click.option("--k-relax", type=float, default=0.2, show_default=True)
@click.option("--k-weight", type=float, default=0.2, show_default=True)
def main(
    experiments: tuple,
    results_dir: Path,
    graph_ids: tuple,
    k_relax: float,
    k_weight: float,
) -> None:
    exps = list(experiments)

    # Collect graph IDs present in all experiments
    id_sets = [
        set(_graph_ids_from_csv(results_dir, exp, k_relax, k_weight)) for exp in exps
    ]
    if any(not s for s in id_sets):
        missing = [exp for exp, s in zip(exps, id_sets) if not s]
        raise click.ClickException(
            f"No data found for experiments: {missing} "
            f"(k_relax={k_relax}, k_weight={k_weight})"
        )

    common = sorted(id_sets[0].intersection(*id_sets[1:]))
    if not common:
        raise click.ClickException("No graphs common to all experiments.")

    selected = [g for g in common if g in set(graph_ids)] if graph_ids else common
    if not selected:
        raise click.ClickException(f"None of the requested graph IDs found: {list(graph_ids)}")

    n_exps = len(exps)

    for graph_id in selected:
        images = []
        labels = []
        for exp in exps:
            plot_dir = results_dir / f"exp{exp}_plots"
            img_path = _find_image(plot_dir, graph_id, k_relax, k_weight)
            if img_path is None:
                click.echo(f"[warn] missing image: exp{exp}, graph {graph_id}")
                images.append(None)
            else:
                images.append(mpimg.imread(img_path))
            labels.append(f"exp{exp}")

        fig, axes = plt.subplots(n_exps, 1, figsize=(18, 4 * n_exps))
        if n_exps == 1:
            axes = [axes]

        for ax, img, label in zip(axes, images, labels):
            ax.set_axis_off()
            if img is not None:
                ax.imshow(img)
            else:
                ax.text(0.5, 0.5, "image not found", ha="center", va="center",
                        transform=ax.transAxes, fontsize=12)
            ax.set_title(label, fontsize=11, loc="left")

        fig.suptitle(f"Graph {graph_id}", fontsize=13, fontweight="bold")
        fig.tight_layout()
        plt.show()


if __name__ == "__main__":
    main()
