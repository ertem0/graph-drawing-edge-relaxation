# -*- coding: utf-8 -*-
import click
import logging
from pathlib import Path
from dotenv import find_dotenv, load_dotenv

import json
import pandas as pd
import networkx as nx
import numpy as np
import os
import itertools
from src.graph_dataset import GraphDataset
from src.graph_parser import parseGtFile
from src.graph_utils import prettyPos, num_crossings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _edge_key(edge):
    u, v = edge
    return (u, v) if u <= v else (v, u)


def _debug(enabled: bool, *args, **kwargs):
    if enabled:
        print(*args, **kwargs)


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
        return nx.edge_current_flow_betweenness_centrality(
            g,
            weight=None,
            solver="cg",
            dtype=float,
        )

    raise ValueError(
        f"Unknown betweenness method '{method}'. Expected 'edge' or 'current_flow'."
    )


def getLayout(g, k_r, k_w, max_it, patience, betweenness, debug=False):
    mode = (betweenness or "edge").lower()
    _debug(
        debug,
        f"[layout] start nodes={len(g.nodes)} edges={len(g.edges)} "
        f"k_r={k_r} k_w={k_w}",
    )
    init_pos = prettyPos(g)
    init_cross = num_crossings(g, init_pos)
    _debug(debug, f"[layout] initial crossings={init_cross}")

    if mode == "original":
        _debug(debug, "[layout] running original (no relaxation) layout")
        pos = nx.spring_layout(g, pos=init_pos.copy())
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
        g.edges[amax]['relax'] = scale[edge_key]
        _debug(
            debug,
            f"[layout] it={it} edge={amax} relax={scale[edge_key]:.4f} "
            f"weight={weight[edge_key]:.4f}",
        )

        pos = nx.spring_layout(g, pos=last_pos.copy(), weight='relax')
        
        ncross = num_crossings(g, pos)
        if ncross < best_cross:
            best_cross = ncross
            best_cross_it = it
            best_pos = {node: coords.copy() for node, coords in pos.items()}
            _debug(debug, f"[layout] new best crossings={best_cross} at it={it}")

        if best_cross_it + patience < it:
            _debug(debug, f"[layout] stopping early at it={it}")
            break

        last_pos = pos
    
    return init_cross, best_cross, best_cross_it, best_pos


def _format_float(value: float) -> str:
    return str(value).replace('.', 'p').replace('-', 'neg')


def save_graph_png(graph_id, graph, pos, output_dir, k_r, k_w):
    filename = Path(output_dir) / f"graph_{graph_id}_kr_{_format_float(k_r)}_kw_{_format_float(k_w)}.png"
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




@click.command()
@click.argument('experiment_num')
@click.argument('output_filepath', type=click.Path())
@click.option(
    '--graph-id',
    type=int,
    default=None,
    help='If provided, only run the specified graph id.',
)
def main(experiment_num, output_filepath, graph_id):
    """ Runs experiment using params{experiment_number}.json
        and saves the results in /data/experiment_results.
    """
    logger = logging.getLogger(__name__)
    logger.info(f'Loading parameters from params{experiment_num}.json')

    params = {}
    params_filename = f'{project_dir}/src/Experiments/params{experiment_num}.json'
    if not os.path.isfile(params_filename):
        logger.error(f"File params{experiment_num}.json does not exist!")
        return

    f = open(params_filename, 'r')
    params = json.loads(f.read())
    f.close()

    logger.info(f'Starting experiment with: {params}')

    ds = GraphDataset.fromFile(params['dataset_src']) # Dataset  
    if graph_id is not None:
        if graph_id not in ds.df_graphs.index:
            logger.error(f"Graph id {graph_id} not found in dataset.")
            return
        idxs = np.array([graph_id])
    else:
        idxs = np.argsort(ds.df_graphs['edges'])[::-1]

    col_names = ["graph_id", "k_relax", "k_weight", "patience", "max_it", "init_cross", "final_cross", "n_it"]
    res = pd.DataFrame(columns=col_names)

    plot_dir = Path(output_filepath) / f"exp{experiment_num}_plots"
    logger.info(f'Saving relaxed graph renderings to {plot_dir}')
    autosave_path = Path(output_filepath) / 'autosave.csv'

    betweenness_method = params.get('betweenness', 'edge')
    k_relax_values = params['k_relax']
    k_weight_values = params['k_weight']
    if betweenness_method.lower() == 'original':
        k_relax_values = k_relax_values[:1]
        k_weight_values = k_weight_values[:1]

    hyperparams = list(itertools.product(k_relax_values, k_weight_values))
    debug_enabled = params.get('debug', False)
    total_tasks = len(hyperparams) * len(idxs)
    if total_tasks == 0:
        logger.warning("No parameter combinations to evaluate.")
        return
    task_idx = 0

    for k_r, k_w in hyperparams:
        logger.info(f'Testing: {(k_r, k_w)}')
        for idx in idxs:
            task_idx += 1
            remaining = total_tasks - task_idx
            print(
                f"[MainProcess] Starting graph {idx} "
                f"(task {task_idx}/{total_tasks}, remaining {remaining})"
            )
            g = ds.getGraph(idx).copy()

            init_cross, best_cross, best_cross_it, best_pos = getLayout(
                g,
                k_r,
                k_w,
                params['max_it'],
                params['patience'],
                betweenness_method,
                debug_enabled,
            )
            save_graph_png(idx, g, best_pos, plot_dir, k_r, k_w)

            res.loc[len(res)] = {
                "graph_id": idx,
                "k_relax": k_r,
                "k_weight": k_w,
                "patience": params['patience'],
                "max_it": params['max_it'],
                "init_cross": init_cross,
                "final_cross": best_cross,
                "n_it": best_cross_it,
            }

            if params['save_each'] and len(res) % params['save_each'] == 0:
                logger.info("Autosave")
                res.to_csv(autosave_path, index=False)

    if autosave_path.exists():
        autosave_path.unlink()
    res.to_csv(Path(output_filepath) / f'exp{experiment_num}_res.csv', index=False)




if __name__ == '__main__':
    log_fmt = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    logging.basicConfig(level=logging.INFO, format=log_fmt)

    # not used in this stub but often useful for finding various files
    project_dir = Path(__file__).resolve().parents[2]

    # find .env automagically by walking up directories until it's found, then
    # load up the .env entries as environment variables
    load_dotenv(find_dotenv())

    main()
