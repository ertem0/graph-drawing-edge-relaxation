# -*- coding: utf-8 -*-
import click
import logging
from pathlib import Path
from dotenv import find_dotenv, load_dotenv

import json
import pandas as pd
from src import compat as _compat  # ensures compatibility patches are applied
import networkx as nx
import numpy as np
import os
import itertools
from src.graph_dataset import GraphDataset
from src.graph_utils import prettyPos, num_crossings

from multiprocessing import Pool, current_process, Value

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

TASK_COUNTER = None
TOTAL_TASKS = 0


def _init_pool_worker(counter, total_tasks):
    global TASK_COUNTER, TOTAL_TASKS
    TASK_COUNTER = counter
    TOTAL_TASKS = total_tasks


def _edge_key(edge):
    u, v = edge
    return (u, v) if u <= v else (v, u)


def _debug(enabled: bool, *args, **kwargs):
    if enabled:
        print(*args, **kwargs)


def _log_position_stats(label: str, pos: dict, enabled: bool) -> None:
    if not enabled or not pos:
        return

    coords = np.asarray(list(pos.values()), dtype=float)
    if coords.ndim != 2 or coords.shape[0] == 0:
        _debug(enabled, f"[{label}] no coordinate data available")
        return

    nan_rows = np.isnan(coords).any(axis=1).sum()
    xmin = np.nanmin(coords[:, 0])
    xmax = np.nanmax(coords[:, 0])
    ymin = np.nanmin(coords[:, 1])
    ymax = np.nanmax(coords[:, 1])
    _debug(
        enabled,
        f"[{label}] nodes={coords.shape[0]} nan_nodes={nan_rows} "
        f"bbox=({xmin:.4f},{ymin:.4f})-({xmax:.4f},{ymax:.4f})",
    )


def _compute_edge_betweenness(g, method: str):
    method = (method or "edge").lower()

    if method == "edge":
        return nx.edge_betweenness_centrality(g)
    if method == "current_flow":
        if not nx.is_connected(g):
            raise ValueError(
                "Current-flow betweenness requires connected graphs. "
                "The provided graph has multiple components."
            )
        with np.errstate():
            return nx.edge_current_flow_betweenness_centrality(
                g,
                weight=None,
                solver="lu",
                dtype=float,
            )

    raise ValueError(
        f"Unknown betweenness method '{method}'. Expected 'edge' or 'current_flow'."
    )


def _compute_layout(g, layout_algorithm, base_pos=None, weight_attr=None):
    mode = (layout_algorithm or "spring").lower()
    if mode == "spring":
        kwargs = {}
        if base_pos is not None:
            kwargs["pos"] = base_pos
        if weight_attr is not None:
            kwargs["weight"] = weight_attr
        return nx.spring_layout(g, **kwargs)
    if mode in {"force_atlas2", "forceatlas2", "force_atlas2_layout"}:
        pos_list = None
        if base_pos is not None:
            pos_list = {
                node: np.asarray(coords, dtype=float)
                for node, coords in base_pos.items()
            }
        fa_kwargs = {}
        if pos_list is not None:
            fa_kwargs["pos"] = pos_list
        if weight_attr is not None:
            fa_kwargs["weight"] = weight_attr
        fa_pos = nx.forceatlas2_layout(g, **fa_kwargs)
        return {
            node: np.asarray(coords, dtype=float) for node, coords in fa_pos.items()
        }
    raise ValueError(
        f"Unknown layout algorithm '{layout_algorithm}'. Expected 'spring' or 'force_atlas2'."
    )


def getLayout(
    g, k_r, k_w, max_it, patience, betweenness, layout_algorithm, debug=False
):
    mode = (betweenness or "edge").lower()
    _debug(
        debug,
        f"[layout] start nodes={len(g.nodes)} edges={len(g.edges)} k_r={k_r} k_w={k_w}",
    )
    init_pos = prettyPos(g)
    _log_position_stats("init_pos", init_pos, debug)
    init_cross = num_crossings(g, init_pos)
    _debug(debug, f"[layout] initial crossings={init_cross}")

    if mode == "original":
        _debug(debug, "[layout] running original (no relaxation) layout")
        pos = _compute_layout(g, layout_algorithm, init_pos.copy())
        _log_position_stats("force_pos", pos, debug)
        final_cross = num_crossings(g, pos)
        _debug(debug, f"[layout] final crossings={final_cross}")
        return init_cross, final_cross, 0, {n: c.copy() for n, c in pos.items()}

    scale = {_edge_key(e): 1.0 for e in g.edges}
    weight = {_edge_key(e): 1.0 for e in g.edges}
    eb_raw = _compute_edge_betweenness(g, mode)
    eb = {_edge_key(edge): val for edge, val in eb_raw.items()}
    _debug(debug, f"[layout] betweenness method={mode}")

    best_cross = np.inf
    best_cross_it = -1
    last_pos = init_pos.copy()
    best_pos = {node: coords.copy() for node, coords in init_pos.items()}

    for it in range(max_it):
        values = {e: weight[_edge_key(e)] * eb[_edge_key(e)] for e in g.edges}
        amax = max(values.items(), key=lambda x: x[1])[0]
        edge_key = _edge_key(amax)
        scale[edge_key] *= k_r
        weight[edge_key] *= k_w
        g.edges[amax]["relax"] = scale[edge_key]
        _debug(
            debug,
            f"[layout] it={it} edge={amax} relax={scale[edge_key]:.4f} "
            f"weight={weight[edge_key]:.4f}",
        )

        pos = _compute_layout(
            g, layout_algorithm, last_pos.copy(), weight_attr="relax"
        )

        ncross = num_crossings(g, pos)
        if ncross < best_cross:
            best_cross = ncross
            best_cross_it = it
            best_pos = {node: coords.copy() for node, coords in pos.items()}
            _debug(debug, f"[layout] new best crossings={best_cross} at it={it}")
            _log_position_stats("best_pos_candidate", best_pos, debug)

        if best_cross_it + patience < it:
            _debug(debug, f"[layout] stopping early at it={it}")
            break

        last_pos = pos

    return init_cross, best_cross, best_cross_it, best_pos


def _format_float(value: float) -> str:
    return str(value).replace(".", "p").replace("-", "neg")


def save_graph_png(graph_id, graph, pos, output_dir, k_r, k_w):
    filename = (
        Path(output_dir)
        / f"graph_{graph_id}_kr_{_format_float(k_r)}_kw_{_format_float(k_w)}.png"
    )
    filename.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(8, 8))
    ax.set_axis_off()
    nx.draw_networkx(
        graph,
        pos=pos,
        with_labels=False,
        node_size=20,
        width=0.5,
        edge_color="#999999",
        node_color="#1f77b4",
        ax=ax,
    )
    ax.set_title(f"Graph {graph_id} | k_r={k_r} k_w={k_w}", fontsize=10)
    fig.tight_layout()
    fig.savefig(filename, dpi=200)
    plt.close(fig)


def evaluateResults(params):
    (
        task_idx_hint,
        total_tasks,
        k_r,
        k_w,
        pat,
        max_it,
        output_dir,
        betweenness,
        layout_algorithm,
        debug,
        (idx, g),
    ) = params

    global TASK_COUNTER, TOTAL_TASKS
    if TASK_COUNTER is not None:
        with TASK_COUNTER.get_lock():
            TASK_COUNTER.value += 1
            task_idx = TASK_COUNTER.value
        total = TOTAL_TASKS or total_tasks
    else:
        task_idx = task_idx_hint
        total = total_tasks

    remaining = max(total - task_idx, 0)
    print(
        f"[{current_process().name}] Starting graph {idx} "
        f"(task {task_idx}/{total_tasks}, remaining {remaining})"
    )

    _debug(
        debug,
        f"[worker {current_process().name}] graph={idx} "
        f"k_r={k_r} k_w={k_w} patience={pat} max_it={max_it}",
    )

    init_cross, best_cross, best_cross_it, best_pos = getLayout(
        g.copy(), k_r, k_w, max_it, pat, betweenness, layout_algorithm, debug
    )

    save_graph_png(idx, g, best_pos, output_dir, k_r, k_w)

    data = [idx, k_r, k_w, pat, max_it, init_cross, best_cross, best_cross_it]

    return data


@click.command()
@click.argument("experiment_num")
@click.argument("output_filepath", type=click.Path())
@click.option(
    "--graph-id",
    type=int,
    default=None,
    help="If provided, only run the specified graph id.",
)
def main(experiment_num, output_filepath, graph_id):
    """Runs experiment using params{experiment_number}.json
    and saves the results in /data/experiment_results.
    """
    logger = logging.getLogger(__name__)
    logger.info(f"Loading parameters from params{experiment_num}.json")

    params = {}
    params_filename = f"{project_dir}/src/Experiments/params{experiment_num}.json"
    if not os.path.isfile(params_filename):
        logger.error(f"File params{experiment_num}.json does not exist!")
        return

    f = open(params_filename, "r")
    params = json.loads(f.read())
    f.close()

    logger.info(f"Starting experiment with: {params}")

    print(params["dataset_src"])

    ds = GraphDataset.fromFile(params["dataset_src"])  # Dataset

    if graph_id is not None:
        if graph_id not in ds.df_graphs.index:
            logger.error(f"Graph id {graph_id} not found in dataset.")
            return
        idxs = np.array([graph_id])
    else:
        idxs = np.argsort(ds.df_graphs["edges"])[::-1]
    gs = [(idx, ds.getGraph(idx)) for idx in idxs]

    num_graphs = len(gs)
    if num_graphs == 0:
        logger.warning("Dataset contains no graphs. Nothing to process.")
        return

    print(f"Running experiment with {num_graphs} graphs")

    plot_dir = Path(output_filepath) / f"exp{experiment_num}_plots"
    logger.info(f"Saving relaxed graph renderings to {plot_dir}")
    betweenness_mode = params.get("betweenness", "edge")
    layout_algorithm = params.get("layout_algorithm", "spring")
    k_relax_values = params["k_relax"]
    k_weight_values = params["k_weight"]
    if betweenness_mode.lower() == "original":
        k_relax_values = k_relax_values[:1]
        k_weight_values = k_weight_values[:1]

    raw_grid = list(
        itertools.product(
            k_relax_values,
            k_weight_values,
            [params["patience"]],
            [params["max_it"]],
            [str(plot_dir)],
            [betweenness_mode],
            [layout_algorithm],
            [params.get("debug", False)],
            gs,
        )
    )
    total_tasks = len(raw_grid)
    if total_tasks == 0:
        logger.warning("No parameter combinations to evaluate.")
        return

    param_grid = [(i + 1, total_tasks, *combo) for i, combo in enumerate(raw_grid)]

    # make checks to see if betweenness can be computed

    if num_graphs == 1:
        res = [evaluateResults(entry) for entry in param_grid]
    else:
        pool_size = min(2, num_graphs)
        counter = Value("i", 0)
        with Pool(
            pool_size,
            initializer=_init_pool_worker,
            initargs=(counter, total_tasks),
        ) as p:
            res = p.map(evaluateResults, param_grid)

    col_names = [
        "graph_id",
        "k_relax",
        "k_weight",
        "patience",
        "max_it",
        "init_cross",
        "final_cross",
        "n_it",
    ]
    res_df = pd.DataFrame(res, columns=col_names)
    output_path = Path(output_filepath) / f"exp{experiment_num}_res.csv"
    res_df.to_csv(output_path, index=False)
    logger.info(f"Saved experiment results to {output_path}")


if __name__ == "__main__":
    log_fmt = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    logging.basicConfig(level=logging.INFO, format=log_fmt)

    # not used in this stub but often useful for finding various files
    project_dir = Path(__file__).resolve().parents[2]

    # find .env automagically by walking up directories until it's found, then
    # load up the .env entries as environment variables
    load_dotenv(find_dotenv())

    main()
