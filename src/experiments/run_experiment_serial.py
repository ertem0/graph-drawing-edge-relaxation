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


def getLayout(g, k_r, k_w, max_it, patience):
    init_pos = prettyPos(g)
    init_cross = num_crossings(g, init_pos)

    scale = {e: 1 for e in g.edges}
    weight = {e: 1 for e in g.edges}
    eb = nx.edge_betweenness_centrality(g)

    best_cross = np.inf
    best_cross_it = -1
    last_pos = init_pos.copy()
    best_pos = {node: coords.copy() for node, coords in init_pos.items()}

    for it in range(max_it):
        values = {e: weight[e] * eb[e] for e in g.edges}
        amax = max(values.items(), key=lambda x: x[1])[0]
        scale[amax] *= k_r
        weight[amax] *= k_w
        nx.set_edge_attributes(g, scale, name='relax')

        pos = nx.spring_layout(g, pos=last_pos.copy(), weight='relax')
        
        ncross = num_crossings(g, pos)
        if ncross < best_cross:
            best_cross = ncross
            best_cross_it = it
            best_pos = {node: coords.copy() for node, coords in pos.items()}

        if best_cross_it + patience < it:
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
def main(experiment_num, output_filepath):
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
    idxs = np.argsort(ds.df_graphs['edges'])[::-1]

    col_names = ["graph_id", "k_relax", "k_weight", "patience", "max_it", "init_cross", "final_cross", "n_it"]
    res = pd.DataFrame(columns=col_names)

    plot_dir = Path(output_filepath) / f"exp{experiment_num}_plots"
    logger.info(f'Saving relaxed graph renderings to {plot_dir}')
    autosave_path = Path(output_filepath) / 'autosave.csv'

    hyperparams = itertools.product(params['k_relax'], params['k_weight'])

    for k_r, k_w in list(hyperparams):
        logger.info(f'Testing: {(k_r, k_w)}')
        for idx in idxs:
            g = ds.getGraph(idx).copy()

            init_cross, best_cross, best_cross_it, best_pos = getLayout(
                g, k_r, k_w, params['max_it'], params['patience']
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
