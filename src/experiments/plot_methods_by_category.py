"""Create a single category-level comparison plot for experiments 25-31."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import click

if "MPLCONFIGDIR" not in os.environ:
    mpl_config_dir = Path(tempfile.gettempdir()) / "matplotlib-codex"
    mpl_config_dir.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(mpl_config_dir)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


DEFAULT_EXPERIMENTS = tuple(f"exp{i}" for i in range(25, 32))
DEFAULT_EXCLUDED_TAGS = (
    "Weighted",
    "Unweighted",
    "Metadata",
    "Multilayer",
    "Projection",
    "Signed",
)
DEFAULT_EXCLUDED_CATEGORIES = ("Informational",)
FIXED_PARAMS = {
    "exp25": (0.1, 0.05),
    "exp26": (0.05, 0.9),
    "exp27": (0.2, 0.2),
    "exp28": (0.05, 0.9),
    "exp29": (0.05, 0.9),
    "exp30": (0.05, 0.9),
    "exp31": (0.05, 0.9),
    "exp32": (0.05, 0.9),
    "exp33": (0.05, 0.9),
}


def _exp_sort_key(name: str) -> int:
    match = re.search(r"\d+", name)
    return int(match.group()) if match else 9999


def _parse_experiment_labeled(value: str) -> tuple[str, str]:
    """Accept 'exp25:Label' or just 'exp25'."""
    if ":" in value:
        exp_name, _, label = value.partition(":")
    else:
        exp_name = value
        label = value
    exp_name = exp_name.strip()
    label = label.strip() or exp_name
    if not exp_name:
        raise click.BadParameter("Experiment name cannot be empty.")
    return exp_name, label


def _weighted_pct_reduction(df: pd.DataFrame) -> float:
    init_col = "reference_init_cross" if "reference_init_cross" in df.columns else "init_cross"
    valid = df[df[init_col] > 0]
    total_init = valid[init_col].sum()
    if total_init == 0:
        return np.nan
    return (total_init - valid["final_cross"].sum()) / total_init * 100.0


def _parse_tags(raw: str, excluded_tags: set[str]) -> list[str]:
    tags = [part.strip() for part in str(raw).split(",") if part.strip()]
    filtered = [tag for tag in tags if tag not in excluded_tags]
    return filtered or tags or ["Uncategorized"]


def _primary_category(raw: str, excluded_tags: set[str]) -> str:
    return _parse_tags(raw, excluded_tags)[0]


def _load_graph_categories(
    graphs_csv: Path,
    excluded_tags: set[str],
    category_mode: str,
) -> pd.DataFrame:
    graphs = pd.read_csv(graphs_csv)
    required = {"id", "type", "name"}
    missing = required - set(graphs.columns)
    if missing:
        raise click.ClickException(f"{graphs_csv}: missing columns {sorted(missing)}")

    graphs = graphs[["id", "name", "type"]].copy()
    if category_mode == "primary":
        graphs["category"] = graphs["type"].map(
            lambda raw: _primary_category(raw, excluded_tags)
        )
        return graphs.rename(columns={"id": "graph_id"})
    if category_mode == "all":
        graphs["categories"] = graphs["type"].map(
            lambda raw: _parse_tags(raw, excluded_tags)
        )
        return (
            graphs.rename(columns={"id": "graph_id"})
            .explode("categories")
            .rename(columns={"categories": "category"})
        )
    raise click.ClickException(
        f"Unsupported category mode '{category_mode}'. Expected 'primary' or 'all'."
    )


def _load_results(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    required = {"graph_id", "k_relax", "k_weight", "init_cross", "final_cross"}
    missing = required - set(df.columns)
    if missing:
        raise click.ClickException(f"{path}: missing columns {sorted(missing)}")
    return df


def _prepare_experiment(
    exp_name: str,
    label: str,
    path: Path,
    graph_meta: pd.DataFrame,
    init_cross_ref: pd.DataFrame,
    min_crossings: int,
) -> tuple[pd.DataFrame, dict]:
    df = _load_results(path)
    if exp_name not in FIXED_PARAMS:
        raise click.ClickException(f"No fixed parameter setting configured for {exp_name}.")
    best_k_relax, best_k_weight = FIXED_PARAMS[exp_name]
    chosen = df[
        (df["k_relax"] == best_k_relax) & (df["k_weight"] == best_k_weight)
    ].copy()
    if chosen.empty:
        raise click.ClickException(
            f"{path}: no rows found for fixed parameters "
            f"(k_r={best_k_relax}, k_s={best_k_weight})."
        )
    chosen = chosen.merge(init_cross_ref, on="graph_id", how="left", validate="many_to_one")
    if chosen["reference_init_cross"].isna().any():
        missing_ids = sorted(
            chosen.loc[chosen["reference_init_cross"].isna(), "graph_id"].unique()
        )
        raise click.ClickException(
            f"{path}: missing exp25 init_cross reference for graph ids {missing_ids[:10]}"
        )
    chosen = chosen[chosen["reference_init_cross"] >= min_crossings].copy()
    if chosen.empty:
        raise click.ClickException(
            f"{path}: no rows remain after applying --min-crossings {min_crossings}."
        )
    chosen["pct_reduction"] = np.where(
        chosen["reference_init_cross"] > 0,
        (chosen["reference_init_cross"] - chosen["final_cross"])
        / chosen["reference_init_cross"]
        * 100.0,
        np.nan,
    )
    chosen["final_over_init"] = np.where(
        chosen["reference_init_cross"] > 0,
        chosen["final_cross"] / chosen["reference_init_cross"],
        np.nan,
    )
    chosen["experiment"] = exp_name
    chosen["experiment_label"] = label
    merged = chosen.merge(graph_meta, on="graph_id", how="left", validate="many_to_many")
    if merged["category"].isna().any():
        missing_ids = sorted(merged.loc[merged["category"].isna(), "graph_id"].unique())
        raise click.ClickException(
            f"{path}: missing category metadata for graph ids {missing_ids[:10]}"
        )
    meta = {
        "experiment": exp_name,
        "experiment_label": label,
        "k_relax": best_k_relax,
        "k_weight": best_k_weight,
        "best_weighted_pct_reduction": _weighted_pct_reduction(chosen),
        "graphs": int(chosen["graph_id"].nunique()),
    }
    return merged, meta


def _aggregate_by_category(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.groupby(["experiment", "category"], dropna=False)
        .agg(
            mean_pct_reduction=("pct_reduction", "mean"),
            std_pct_reduction=("pct_reduction", "std"),
            weighted_pct_reduction=("pct_reduction", lambda s: np.nan),
            mean_final_over_init=("final_over_init", "mean"),
            n_graphs=("graph_id", "nunique"),
        )
        .reset_index()
    )


def _add_weighted_category_reduction(summary: pd.DataFrame, raw: pd.DataFrame) -> pd.DataFrame:
    weighted = (
        raw.groupby(["experiment", "category"], dropna=False)
        .apply(_weighted_pct_reduction, include_groups=False)
        .reset_index(name="weighted_pct_reduction")
    )
    return summary.drop(columns=["weighted_pct_reduction"]).merge(
        weighted,
        on=["experiment", "category"],
        how="left",
    )


def _add_all_category(summary: pd.DataFrame, raw: pd.DataFrame) -> pd.DataFrame:
    overall = (
        raw.groupby("experiment", dropna=False)
        .agg(
            mean_pct_reduction=("pct_reduction", "mean"),
            std_pct_reduction=("pct_reduction", "std"),
            mean_final_over_init=("final_over_init", "mean"),
            n_graphs=("graph_id", "nunique"),
        )
        .reset_index()
    )
    overall["category"] = "ALL"
    overall["weighted_pct_reduction"] = overall["experiment"].map(
        raw.groupby("experiment", dropna=False)
        .apply(_weighted_pct_reduction, include_groups=False)
        .to_dict()
    )
    return pd.concat([overall, summary], ignore_index=True, sort=False)


def _plot(
    summary: pd.DataFrame,
    method_meta: pd.DataFrame,
    output: Path,
) -> None:
    categories = (
        summary.groupby("category")["n_graphs"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )
    if "ALL" in categories:
        categories = ["ALL"] + [cat for cat in categories if cat != "ALL"]
    experiments = method_meta["experiment"].tolist()

    pivot = (
        summary.pivot(index="category", columns="experiment", values="weighted_pct_reduction")
        .reindex(index=categories, columns=experiments)
    )
    counts = (
        summary.pivot(index="category", columns="experiment", values="n_graphs")
        .reindex(index=categories, columns=experiments)
    )

    fig, ax = plt.subplots(figsize=(max(10, 2.2 * len(categories)), 6))
    x = np.arange(len(categories))
    n_methods = len(experiments)
    baseline_experiment = "exp27" if "exp27" in experiments else None
    bar_experiments = [exp for exp in experiments if exp != baseline_experiment]
    n_bar_methods = len(bar_experiments)
    width = 0.82 / max(n_bar_methods, 1)
    cmap = plt.get_cmap("tab10" if n_methods <= 10 else "tab20")

    for idx, exp_name in enumerate(bar_experiments):
        values = pivot[exp_name].values
        offset = (idx - (n_bar_methods - 1) / 2.0) * width
        label_meta = method_meta.loc[method_meta["experiment"] == exp_name].iloc[0]
        label = str(label_meta["experiment_label"])
        ax.bar(
            x + offset,
            values,
            width=width,
            color=cmap(idx % cmap.N),
            label=label,
            alpha=0.9,
        )

    if baseline_experiment is not None:
        baseline_values = pivot[baseline_experiment].values
        baseline_label = str(
            method_meta.loc[
                method_meta["experiment"] == baseline_experiment, "experiment_label"
            ].iloc[0]
        )
        group_half_width = 0.41
        for idx, value in enumerate(baseline_values):
            if np.isnan(value):
                continue
            ax.hlines(
                value,
                x[idx] - group_half_width,
                x[idx] + group_half_width,
                colors="black",
                linestyles="--",
                linewidth=1.4,
                label=baseline_label if idx == 0 else None,
                zorder=3,
            )

    ax.axhline(0.0, color="black", linewidth=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(categories, rotation=25, ha="right")
    ax.set_ylabel("Weighted crossing reduction (%)")
    ax.set_xlabel("Graph category")
    ax.set_title("Method comparison across graph categories")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=8)

    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=150, bbox_inches="tight")
    plt.close(fig)


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.option(
    "--results-dir",
    type=click.Path(exists=True, path_type=Path),
    default=Path("data/experiment_results"),
    show_default=True,
)
@click.option(
    "--graphs-csv",
    type=click.Path(exists=True, path_type=Path),
    default=Path("data/processed/graph_ds-skewed/graphs.csv"),
    show_default=True,
)
@click.option(
    "--output",
    type=click.Path(path_type=Path),
    default=Path("reports/figures/methods_25_31_by_category.png"),
    show_default=True,
)
@click.option(
    "--summary-output",
    type=click.Path(path_type=Path),
    default=Path("data/experiment_results/methods_25_31_by_category_summary.csv"),
    show_default=True,
)
@click.option(
    "--experiment",
    "selected_experiments",
    multiple=True,
    default=DEFAULT_EXPERIMENTS,
    show_default=True,
    help=(
        "Experiments to include, e.g. --experiment exp25 or "
        "--experiment 'exp25:edge betweenness'."
    ),
)
@click.option(
    "--exclude-tag",
    "excluded_tags",
    multiple=True,
    default=DEFAULT_EXCLUDED_TAGS,
    show_default=True,
    help="Tags from graphs.csv/type to ignore when assigning the main category.",
)
@click.option(
    "--exclude-category",
    "excluded_categories",
    multiple=True,
    default=DEFAULT_EXCLUDED_CATEGORIES,
    show_default=True,
    help="Drop these final categories from the comparison plot and summary.",
)
@click.option(
    "--category-mode",
    type=click.Choice(["primary", "all"], case_sensitive=False),
    default="primary",
    show_default=True,
    help=(
        "Use the first non-excluded type tag as the main category, or explode all "
        "non-excluded type tags for multi-label aggregation."
    ),
)
@click.option(
    "--min-crossings",
    type=int,
    default=0,
    show_default=True,
    help="Exclude graphs whose exp25 initial crossings are below this threshold.",
)
def main(
    results_dir: Path,
    graphs_csv: Path,
    output: Path,
    summary_output: Path,
    selected_experiments: tuple[str, ...],
    excluded_tags: tuple[str, ...],
    excluded_categories: tuple[str, ...],
    category_mode: str,
    min_crossings: int,
) -> None:
    parsed_experiments = [_parse_experiment_labeled(value) for value in selected_experiments]
    graph_meta = _load_graph_categories(
        graphs_csv,
        set(excluded_tags),
        category_mode.lower(),
    )
    exp25_path = results_dir / "exp25_res.csv"
    if not exp25_path.exists():
        raise click.ClickException(f"Missing exp25 reference file: {exp25_path}")
    exp25_df = _load_results(exp25_path)
    exp25_kr, exp25_kw = FIXED_PARAMS["exp25"]
    init_cross_ref = (
        exp25_df[
            (exp25_df["k_relax"] == exp25_kr) & (exp25_df["k_weight"] == exp25_kw)
        ][["graph_id", "init_cross"]]
        .drop_duplicates(subset=["graph_id"])
        .rename(columns={"init_cross": "reference_init_cross"})
    )
    if init_cross_ref.empty:
        raise click.ClickException(
            "exp25 reference rows not found for fixed parameters "
            f"(k_r={exp25_kr}, k_s={exp25_kw})."
        )

    frames = []
    method_meta = []
    total_graphs = graph_meta["graph_id"].nunique()

    seen = {}
    for exp_name, label in parsed_experiments:
        seen[exp_name] = label
    for exp_name in sorted(seen, key=_exp_sort_key):
        label = seen[exp_name]
        path = results_dir / f"{exp_name}_res.csv"
        if not path.exists():
            raise click.ClickException(f"Missing results file: {path}")
        merged, meta = _prepare_experiment(
            exp_name,
            label,
            path,
            graph_meta,
            init_cross_ref,
            min_crossings,
        )
        frames.append(merged)
        method_meta.append(meta)

    combined = pd.concat(frames, ignore_index=True)
    method_meta_df = pd.DataFrame(method_meta).sort_values(
        "experiment", key=lambda s: s.map(_exp_sort_key)
    )

    summary = _aggregate_by_category(combined)
    summary = _add_weighted_category_reduction(summary, combined)
    summary = _add_all_category(summary, combined)
    if excluded_categories:
        summary = summary[
            ~summary["category"].isin(set(excluded_categories) - {"ALL"})
        ].copy()
    summary = summary.merge(method_meta_df, on="experiment", how="left")
    summary = summary.sort_values(["category", "experiment"], key=lambda s: s.map(_exp_sort_key) if s.name == "experiment" else s)

    coverage = method_meta_df[["experiment", "graphs"]].copy()
    for _, row in coverage.iterrows():
        if row["graphs"] < total_graphs:
            click.echo(
                f"[warn] {row['experiment']} covers {row['graphs']}/{total_graphs} graphs; "
                "category bars for this method are based on partial data."
            )

    summary_output.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(summary_output, index=False)
    _plot(summary, method_meta_df, output)

    click.echo(f"Saved plot to {output}")
    click.echo(f"Saved summary to {summary_output}")
    click.echo("\nSelected parameters per experiment:")
    for _, row in method_meta_df.iterrows():
        click.echo(
            f"  {row['experiment']}: k_r={row['k_relax']:.3g}, "
            f"k_s={row['k_weight']:.3g}, weighted reduction={row['best_weighted_pct_reduction']:.2f}%, "
            f"graphs={int(row['graphs'])}"
        )


if __name__ == "__main__":
    main()
