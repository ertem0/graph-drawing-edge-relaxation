import sys
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import click
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def _parse_group_by(value: str) -> List[str]:
    cols = [col.strip() for col in value.split(",") if col.strip()]
    if not cols:
        raise click.BadParameter("Provide at least one column in --group-by.")
    return cols


def _load_results(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["experiment"] = path.stem
    df["source_path"] = str(path)
    return df


def _format_float(value: float) -> str:
    text = str(value)
    return text.replace(".", "p").replace("-", "neg")


def _best_stats(
    row: pd.Series, higher_is_better: bool
) -> Tuple[str, float, str, float, float, float]:
    items = [(col, row[col]) for col in row.index if pd.notna(row[col])]
    if not items:
        return "", np.nan, "", np.nan, np.nan, np.nan

    items.sort(key=lambda kv: kv[1], reverse=higher_is_better)
    best_name, best_value = items[0]

    if len(items) > 1:
        runner_name, runner_value = items[1]
    else:
        runner_name, runner_value = "", np.nan

    if not np.isnan(runner_value) and best_value == runner_value:
        best_name_display = "tie"
    else:
        best_name_display = best_name

    if np.isnan(runner_value):
        margin = np.nan
        margin_pct = np.nan
    else:
        margin = runner_value - best_value
        if best_value == 0 or np.isnan(best_value):
            margin_pct = 0.0
        else:
            margin_pct = (margin / best_value) * 100

    return best_name_display, best_value, runner_name, runner_value, margin, margin_pct


def _format_summary(table: pd.Series) -> str:
    lines = ["Comparison summary:"]
    for experiment, count in table.value_counts().items():
        lines.append(f"  - {experiment}: best in {count} parameter sets")
    return "\n".join(lines)


def _print_top_differences(
    df: pd.DataFrame,
    group_cols: List[str],
    higher_is_better: bool,
    top_improve: int = 5,
    top_worse: int = 3,
) -> None:
    candidates = df[df["best_margin_pct"].notna()].copy()
    if candidates.empty:
        click.echo("No comparable rows with valid margins.")
        return

    if higher_is_better:
        better = candidates[candidates["best_margin_pct"] < 0]
        worse = candidates[candidates["best_margin_pct"] > 0]
        better_sorted = better.nsmallest(top_improve, "best_margin_pct")
        worse_sorted = worse.nlargest(top_worse, "best_margin_pct")
    else:
        better = candidates[candidates["best_margin_pct"] > 0]
        worse = candidates[candidates["best_margin_pct"] < 0]
        better_sorted = better.nlargest(top_improve, "best_margin_pct")
        worse_sorted = worse.nsmallest(top_worse, "best_margin_pct")

    def _fmt_row(row: pd.Series) -> str:
        grp = ", ".join(f"{col}={row[col]}" for col in group_cols if col in row)
        best = row["best_experiment"]
        runner = row["runner_experiment"]
        best_val = row["best_value"]
        runner_val = row["runner_value"]
        margin_pct = row["best_margin_pct"]
        return (
            f"  - {grp}: {best} ({best_val:.2f}) vs {runner} ({runner_val:.2f}) "
            f"=> margin {margin_pct:.2f}%"
        )

    click.echo("Top improvements (by percentage):")
    if better_sorted.empty:
        click.echo("  (none)")
    else:
        for _, row in better_sorted.iterrows():
            click.echo(_fmt_row(row))

    click.echo("\nWorst regressions (by percentage):")
    if worse_sorted.empty:
        click.echo("  (none)")
    else:
        for _, row in worse_sorted.iterrows():
            click.echo(_fmt_row(row))


def _show_graphs(
    df: pd.DataFrame,
    group_cols: List[str],
    experiment_plot_dirs: Dict[str, Path],
    original_dir: Path,
    higher_is_better: bool,
) -> None:
    if df.empty:
        click.echo("No graph comparisons available for visualization.")
        return

    for _, row in df.iterrows():
        graph_id = row.get("graph_id")
        k_relax = row.get("k_relax")
        k_weight = row.get("k_weight")
        best_exp = row["best_experiment"]
        runner_exp = row.get("runner_experiment")

        fig, axes = plt.subplots(1, 3, figsize=(15, 5))
        titles = ["Original", best_exp, runner_exp]
        experiments = ["original", best_exp, runner_exp]
        for ax, exp_name, title in zip(axes, experiments, titles):
            if exp_name == "original":
                filename = original_dir / f"graph_{graph_id}.png"
                if not filename.exists():
                    ax.set_axis_off()
                    ax.set_title("Original (missing image)")
                    continue
                img = plt.imread(filename)
                ax.imshow(img)
                ax.set_axis_off()
                orig_cross = row.get("init_cross")
                if pd.isna(orig_cross):
                    label = "Original"
                else:
                    label = f"Original ({int(orig_cross)})"
                ax.set_title(label)
                continue

            if not exp_name or exp_name not in experiment_plot_dirs:
                ax.set_axis_off()
                ax.set_title(f"{title} (image missing)")
                continue

            plot_dir = experiment_plot_dirs[exp_name]
            filename = (
                plot_dir
                / f"graph_{graph_id}_kr_{_format_float(k_relax)}_kw_{_format_float(k_weight)}.png"
            )
            if not filename.exists():
                ax.set_axis_off()
                ax.set_title(f"{title} (missing image)")
                continue

            img = plt.imread(filename)
            ax.imshow(img)
            ax.set_axis_off()
            value = row.get(exp_name)
            if pd.isna(value):
                label = f"{title} (n/a)"
            else:
                label = f"{title} ({int(value)})"
            ax.set_title(label)

        sup_title = ", ".join(f"{col}={row[col]}" for col in group_cols if col in row)
        fig.suptitle(
            f"Graph {graph_id} | {sup_title} | Margin {row['best_margin_pct']:.2f}%",
            fontsize=10,
        )
        fig.tight_layout()
        plt.show()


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
    "--top",
    type=int,
    default=0,
    show_default=True,
    help="Number of rows to show (0 means show all).",
)
@click.option(
    "--output",
    type=click.Path(path_type=Path),
    help="Optional path to write the detailed comparison CSV.",
)
@click.option(
    "--interesting-top",
    type=int,
    default=5,
    show_default=True,
    help="Number of graph comparisons to visualize based on the cost score.",
)
@click.option(
    "--interesting-bottom",
    type=int,
    default=3,
    show_default=True,
    help="Number of worst graph comparisons (negative cost) to visualize.",
)
@click.option(
    "--cost-weight-abs",
    type=float,
    default=0.7,
    show_default=True,
    help="Weight for the normalized absolute margin in the cost score.",
)
@click.option(
    "--cost-weight-pct",
    type=float,
    default=0.3,
    show_default=True,
    help="Weight for the absolute percentage margin in the cost score.",
)
def main(
    result_files: Iterable[Path],
    metric: str,
    group_by_cols: str,
    higher_is_better: bool,
    top: int,
    output: Path,
    interesting_top: int,
    interesting_bottom: int,
    cost_weight_abs: float,
    cost_weight_pct: float,
) -> None:
    files = list(result_files)
    if len(files) < 2:
        raise click.UsageError("Provide at least two result CSV files to compare.")

    group_cols = _parse_group_by(group_by_cols)
    frames: List[pd.DataFrame] = []
    experiment_plot_dirs: Dict[str, Path] = {}
    extra_cols_present = set()
    for file_path in files:
        df = _load_results(file_path)
        missing_cols = [col for col in group_cols + [metric] if col not in df.columns]
        if missing_cols:
            raise click.ClickException(
                f"{file_path} is missing required columns: {', '.join(missing_cols)}"
            )
        exp_name = df["experiment"].iloc[0]
        plot_dir = file_path.parent / file_path.stem.replace("_res", "_plots")
        experiment_plot_dirs[exp_name] = plot_dir
        cols = group_cols + [metric, "experiment", "source_path"]
        if "init_cross" in df.columns:
            cols.append("init_cross")
            extra_cols_present.add("init_cross")
        frames.append(df[cols])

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
    summary_values = pivot.apply(
        lambda row: _best_stats(row, higher_is_better),
        axis=1,
        result_type="expand",
    )
    summary_values.columns = [
        "best_experiment",
        "best_value",
        "runner_experiment",
        "runner_value",
        "best_margin",
        "best_margin_pct",
    ]
    comparison = comparison.join(summary_values)
    comparison = comparison.sort_values("best_margin", ascending=higher_is_better)

    report_df_full = comparison.reset_index()
    if len(experiment_names) >= 2:
        exp_first, exp_second = experiment_names[:2]

        def _pair_diff(row: pd.Series):
            first = row.get(exp_first)
            second = row.get(exp_second)
            if pd.isna(first) or pd.isna(second):
                return np.nan, np.nan
            diff = second - first
            if pd.isna(first):
                pct = np.nan
            elif first == 0:
                pct = 0.0
            else:
                pct = (diff / first) * 100
            return diff, pct

        pair_values = report_df_full.apply(
            lambda r: _pair_diff(r), axis=1, result_type="expand"
        )
        report_df_full["margin"] = pair_values[0]
        report_df_full["margin_pct"] = pair_values[1]
    else:
        report_df_full["margin"] = np.nan
        report_df_full["margin_pct"] = np.nan

    max_abs_margin = report_df_full["margin"].abs().max()
    if not np.isfinite(max_abs_margin) or max_abs_margin == 0:
        norm_abs = pd.Series(0, index=report_df_full.index)
    else:
        norm_abs = report_df_full["margin"].abs() / max_abs_margin
    norm_pct = report_df_full["margin_pct"].abs() / 100.0
    direction = report_df_full["margin"].apply(
        lambda x: 0 if pd.isna(x) or x == 0 else (-1 if x > 0 else 1)
    )
    report_df_full["cost_score"] = direction * (
        cost_weight_abs * norm_abs + cost_weight_pct * norm_pct
    )

    ordered_cols = (
        group_cols
        + experiment_names
        + [
            "best_experiment",
            "best_value",
            "runner_experiment",
            "runner_value",
            "best_margin",
            "best_margin_pct",
            "margin",
            "margin_pct",
            "init_cross",
            "cost_score",
        ]
    )
    ordered_cols = [col for col in ordered_cols if col in report_df_full.columns]
    report_df_full = report_df_full[ordered_cols]

    display_df = report_df_full.drop(
        columns=["runner_experiment", "runner_value", "best_margin", "best_margin_pct"],
        errors="ignore",
    )

    if top > 0:
        display_df = display_df.nsmallest(top, "margin_pct")

    click.echo(display_df.to_string(index=False))
    click.echo()
    click.echo(_format_summary(comparison["best_experiment"].dropna()))

    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        display_df.to_csv(output, index=False)
        click.echo(f"\nSaved detailed comparison to {output}")

    click.echo()
    _print_top_differences(report_df_full, group_cols, higher_is_better)
    original_dir = Path("data/experiment_results/original")
    interesting_df = report_df_full.copy()
    interesting_sorted = interesting_df.sort_values("cost_score", ascending=False)
    _show_graphs(
        interesting_sorted.head(interesting_top),
        group_cols,
        experiment_plot_dirs,
        original_dir,
        higher_is_better,
    )
    if interesting_bottom > 0:
        worst_sorted = interesting_df.sort_values("cost_score", ascending=True)
        _show_graphs(
            worst_sorted.head(interesting_bottom),
            group_cols,
            experiment_plot_dirs,
            original_dir,
            higher_is_better,
        )


if __name__ == "__main__":
    main()
