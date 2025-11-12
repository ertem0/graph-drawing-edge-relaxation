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
from src.graph_utils import prettyPos, num_crossings

from multiprocessing import Pool, current_process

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



def evaluateResults(params):
    k_r, k_w, pat, max_it, output_dir, (idx, g) = params

    print(f"I'm {current_process()} and I'm checking graph {idx}")

    init_cross, best_cross, best_cross_it, best_pos = getLayout(g, k_r, k_w, max_it, pat)
    save_graph_png(idx, g, best_pos, output_dir, k_r, k_w)
        
    data = [idx, k_r, k_w, pat, max_it, init_cross, best_cross, best_cross_it]

    return data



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
    gs = [(idx, ds.getGraph(idx)) for idx in idxs]

    print(f"Running experiment with {len(gs)} graphs")

    plot_dir = Path(output_filepath) / f"exp{experiment_num}_plots"
    logger.info(f'Saving relaxed graph renderings to {plot_dir}')
    param_grid = itertools.product(
        params['k_relax'],
        params['k_weight'],
        [params['patience']],
        [params['max_it']],
        [str(plot_dir)],
        gs,
    )

    with Pool(2) as p:
        res = p.map(evaluateResults, param_grid)

    col_names = ["graph_id", "k_relax", "k_weight", "patience", "max_it", "init_cross", "final_cross", "n_it"]
    res_df = pd.DataFrame(res, columns=col_names)
    output_path = Path(output_filepath) / f'exp{experiment_num}_res.csv'
    res_df.to_csv(output_path, index=False)
    logger.info(f'Saved experiment results to {output_path}')




if __name__ == '__main__':
    log_fmt = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    logging.basicConfig(level=logging.INFO, format=log_fmt)

    # not used in this stub but often useful for finding various files
    project_dir = Path(__file__).resolve().parents[2]

    # find .env automagically by walking up directories until it's found, then
    # load up the .env entries as environment variables
    load_dotenv(find_dotenv())

    main()
