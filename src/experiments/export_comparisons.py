import click
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from src.experiments.compare_results import _parse_group_by, _load_results, _format_float


def _token_to_float(token: str) -> float:
    token = token.replace("neg", "-").replace("p", ".")
    try:
        return float(token)
    except ValueError:
        return float("nan")


def _build_image_lookup(
    plot_dir: Path, allow_simple: bool = False
) -> Dict[Tuple[int, float, float], Path]:
    mapping: Dict[Tuple[int, float, float], Path] = {}
    pattern = "graph_*_kr_*_kw_*.png"
    for path in plot_dir.glob(pattern):
        parts = path.stem.split("_")
        if len(parts) < 6:
            continue
        try:
            graph_id = int(parts[1])
            kr_token = parts[3]
            kw_token = parts[5]
            kr_value = round(_token_to_float(kr_token), 6)
            kw_value = round(_token_to_float(kw_token), 6)
        except ValueError:
            continue
        mapping[(graph_id, kr_value, kw_value)] = path
    if allow_simple:
        for path in plot_dir.glob("graph_*.png"):
            parts = path.stem.split("_")
            if len(parts) < 2:
                continue
            try:
                graph_id = int(parts[1])
            except ValueError:
                continue
            mapping[(graph_id, None, None)] = path
    return mapping


def _rank_experiments(
    values: pd.Series, higher_is_better: bool
) -> Tuple[str, float, str, float, str]:
    items = [(name, val) for name, val in values.items() if pd.notna(val)]
    if not items:
        return "", np.nan, "", np.nan, ""

    items.sort(key=lambda kv: kv[1], reverse=higher_is_better)
    best_name, best_value = items[0]
    runner_name, runner_value = (items[1] if len(items) > 1 else ("", np.nan))

    display_best = best_name
    if runner_name and not pd.isna(runner_value) and best_value == runner_value:
        display_best = "tie"

    return display_best, best_value, best_name, runner_name, runner_value


def _render_comparison(
    row: pd.Series,
    experiment_names: List[str],
    plot_images: Dict[str, Dict[Tuple[int, float, float], Path]],
    original_dir: Path,
    output_path: Path,
    higher_is_better: bool,
) -> None:
    best_label, best_value, best_actual, runner_actual, runner_value = _rank_experiments(
        row[experiment_names], higher_is_better
    )

    graph_id = row.get("graph_id")
    k_relax = row.get("k_relax")
    k_weight = row.get("k_weight")

    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    panels = [
        ("Original", "original"),
        (best_label or best_actual, best_actual),
        (runner_actual or "Runner", runner_actual),
    ]

    kr_key = round(float(row.get("k_relax", 0)), 6)
    kw_key = round(float(row.get("k_weight", 0)), 6)

    graph_id_int = int(graph_id) if not pd.isna(graph_id) else graph_id

    for ax, (title, exp_name) in zip(axes, panels):
        if exp_name == "original":
            lookup = plot_images.get("original", {})
            filename = lookup.get((graph_id, kr_key, kw_key))
            if filename is None:
                filename = lookup.get((graph_id, None, None))
            if filename is None or not filename.exists():
                fallback = original_dir / f"graph_{graph_id_int}.png"
                filename = fallback if fallback.exists() else None
            if filename is None:
                ax.set_axis_off()
                ax.set_title("Original (missing image)")
                continue
            img = plt.imread(filename)
            ax.imshow(img)
            ax.set_axis_off()
            init_cross = row.get("init_cross")
            if pd.isna(init_cross):
                label = "Original"
            else:
                label = f"Original ({int(init_cross)})"
            ax.set_title(label)
            continue

        if not exp_name or exp_name not in plot_images:
            ax.set_axis_off()
            ax.set_title(f"{title or 'Experiment'} (missing)")
            continue

        lookup = plot_images[exp_name]
        filename = lookup.get((graph_id, kr_key, kw_key))
        if filename is None or not filename.exists():
            ax.set_axis_off()
            ax.set_title(f"{title or exp_name} (missing image)")
            continue

        img = plt.imread(filename)
        ax.imshow(img)
        ax.set_axis_off()
        value = row.get(exp_name)
        if pd.isna(value):
            label = title or exp_name
        else:
            label = f"{title or exp_name} ({int(value)})"
        ax.set_title(label)

    if not pd.isna(best_value) and not pd.isna(runner_value):
        margin_pct = 0.0 if best_value == 0 else (runner_value - best_value) / best_value * 100
    else:
        margin_pct = float("nan")

    sup_left = ", ".join(
        f"{col}={row[col]}" for col in ["graph_id", "k_relax", "k_weight"] if col in row
    )
    fig.suptitle(
        f"{sup_left} | Margin {margin_pct:.2f}%",
        fontsize=10,
    )
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=200)
    plt.close(fig)


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.argument("result_files", nargs=-1, type=click.Path(exists=True, path_type=Path))
@click.option(
    "--metric",
    default="final_cross",
    show_default=True,
    help="Column to compare across experiments.",
)
@click.option(
    "--group-by",
    "group_by_cols",
    default="graph_id,k_relax,k_weight",
    show_default=True,
    help="Comma-separated list of columns that uniquely identify a trial.",
)
@click.option(
    "--higher-is-better/--lower-is-better",
    default=False,
    show_default=True,
    help="Whether higher metric values are better.",
)
@click.option(
    "--output-dir",
    type=click.Path(path_type=Path),
    default=Path("data/experiment_results/comparisons"),
    show_default=True,
    help="Directory where comparison images will be stored.",
)
@click.option(
    "--include-original/--exclude-original",
    default=True,
    show_default=True,
    help="Include exp_original_res.csv (if present) as an experiment in the comparison.",
)
def main(
    result_files: Iterable[Path],
    metric: str,
    group_by_cols: str,
    higher_is_better: bool,
    output_dir: Path,
    include_original: bool,
) -> None:
    files = list(result_files)
    if len(files) < 2:
        raise click.UsageError("Provide at least two result CSV files to compare.")

    group_cols = _parse_group_by(group_by_cols)
    frames: List[pd.DataFrame] = []
    original_frames: List[pd.DataFrame] = []
    experiment_plot_dirs: Dict[str, Path] = {}
    experiment_images: Dict[str, Dict[Tuple[int, float, float], Path]] = {}

    def _ingest_file(file_path: Path) -> None:
        df = _load_results(file_path)
        missing_cols = [col for col in group_cols + [metric] if col not in df.columns]
        if missing_cols:
            raise click.ClickException(
                f"{file_path} is missing required columns: {', '.join(missing_cols)}"
            )
        exp_name = df["experiment"].iloc[0]
        if exp_name == "exp_original_res":
            exp_name = "original"
            df["experiment"] = exp_name
            plot_dir = Path("data/experiment_results/original")
        else:
            plot_dir = file_path.parent / file_path.stem.replace("_res", "_plots")
        experiment_plot_dirs[exp_name] = plot_dir
        allow_simple = exp_name == "original"
        experiment_images[exp_name] = _build_image_lookup(plot_dir, allow_simple=allow_simple)
        cols = group_cols + [metric, "experiment", "source_path"]
        if "init_cross" in df.columns:
            cols.append("init_cross")
        target_list = original_frames if exp_name == "original" else frames
        target_list.append(df[cols])

    for file_path in files:
        _ingest_file(file_path)

    original_csv = Path("data/experiment_results/exp_original_res.csv")
    if include_original and original_csv.exists():
        has_original = any(
            frame["experiment"].iloc[0] == "original" for frame in original_frames
        )
        if not has_original:
            _ingest_file(original_csv)

    if not frames:
        raise click.ClickException("No experiment data provided.")

    combined_non_original = pd.concat(frames, ignore_index=True)
    template = combined_non_original[["graph_id", "k_relax", "k_weight"]].drop_duplicates()

    if original_frames:
        orig_base = pd.concat(original_frames, ignore_index=True)
        orig_base = orig_base.drop_duplicates(subset=["graph_id"])
        drop_cols = [c for c in ["k_relax", "k_weight"] if c in orig_base.columns]
        orig_base = orig_base.drop(columns=drop_cols)
        expanded = template.merge(orig_base, on="graph_id", how="left")
        expanded["experiment"] = "original"
        frames.append(expanded)

    combined = pd.concat(frames, ignore_index=True)
    pivot = combined.pivot_table(
        index=group_cols, columns="experiment", values=metric, aggfunc="first"
    )

    if pivot.empty:
        raise click.ClickException("No overlapping trials found to compare.")

    experiment_names = list(pivot.columns)
    pivot = pivot.dropna(how="any")
    if pivot.empty:
        raise click.ClickException(
            "No trials have results for all experiments; nothing to compare."
        )

    comparison = pivot.copy()
    if "init_cross" in combined.columns:
        init_cross = (
            combined[group_cols + ["init_cross"]]
            .drop_duplicates()
            .set_index(group_cols)["init_cross"]
        )
        comparison = comparison.join(init_cross, how="left")

    comparison = comparison.reset_index()

    original_dir = Path("data/experiment_results/original")
    run_folder = output_dir / "_vs_".join(experiment_names)
    total = len(comparison)
    click.echo(f"Saving {total} comparisons to {run_folder}")

    for _, row in comparison.iterrows():
        graph_folder = run_folder / f"graph_{int(row['graph_id'])}"
        kr_folder = graph_folder / f"kr_{_format_float(row['k_relax'])}"
        save_path = (
            kr_folder
            / f"graph_{int(row['graph_id'])}_kw_{_format_float(row['k_weight'])}.png"
        )
        _render_comparison(
            row,
            experiment_names,
            experiment_images,
            original_dir,
            save_path,
            higher_is_better,
        )

    click.echo("Comparison gallery saved.")


if __name__ == "__main__":
    main()
