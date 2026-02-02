# -*- coding: utf-8 -*-
import click
import logging
from dataclasses import dataclass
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
from src.graph_utils import prettyPos, num_crossings, mean_edge_length

from multiprocessing import Pool, current_process, Value

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import cm, colors
from lloyd import Field

TASK_COUNTER = None
TOTAL_TASKS = 0
PROJECT_DIR = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class LayoutParams:
    k_relax: float
    k_weight: float
    patience: int
    max_it: int
    betweenness: str
    layout_sequence: list
    layout_relaxation_sequence: list
    apply_lloyd: bool
    lloyd_iters: int
    use_relaxation: bool = True
    debug: bool = False


@dataclass(frozen=True)
class TaskSpec:
    task_idx_hint: int
    total_tasks: int
    layout: LayoutParams
    output_dir: str
    graph_id: int
    graph: nx.Graph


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
    def _edge_betweenness():
        return nx.edge_betweenness_centrality(g)

    def _current_flow_betweenness():
        if not nx.is_connected(g):
            raise ValueError(
                "Current-flow betweenness requires connected graphs. "
                "The provided graph has multiple components."
            )
        with np.errstate():
            return nx.edge_current_flow_betweenness_centrality(
                g, weight=None, solver="lu", dtype=float
            )

    betweenness_methods = {
        "edge": _edge_betweenness,
        "current_flow": _current_flow_betweenness,
    }
    mode = (method or "edge").lower()
    if mode not in betweenness_methods:
        raise ValueError(
            f"Unknown betweenness method '{method}'. "
            f"Expected one of {sorted(betweenness_methods)}."
        )
    return betweenness_methods[mode]()


def _jitter_positions(pos: dict, scale: float = 1e-4) -> dict:
    """Slightly jitter positions to avoid exact duplicates before layout."""
    if not pos:
        return pos
    keys = list(pos.keys())
    arr = np.asarray(list(pos.values()), dtype=float)
    noise = np.random.normal(scale=scale, size=arr.shape)
    arr = arr + noise
    return {k: arr[i] for i, k in enumerate(keys)}


def lloyd_relax_layout(G, pos, n_iters=1):

    nodes = list(G.nodes())
    points = np.array([pos[n] for n in nodes], dtype=float)

    field = Field(points)

    for _ in range(n_iters):
        field.relax()

    new_points = field.get_points()
    new_pos = {n: tuple(new_points[i]) for i, n in enumerate(nodes)}

    return new_pos


def _compute_layout_sequence(g, layout_sequence, base_pos=None, weight_attr=None):
    def _spring(pos):
        kwargs = {}
        if pos is not None:
            kwargs["pos"] = pos
        if weight_attr is not None:
            kwargs["weight"] = weight_attr
        return nx.spring_layout(g, **kwargs)

    def _spectral(_pos):
        kwargs = {}
        if weight_attr is not None:
            kwargs["weight"] = weight_attr
        return nx.spectral_layout(g, **kwargs)

    def _force_atlas2(pos):
        fa_kwargs = {}
        if pos is not None:
            fa_kwargs["pos"] = _jitter_positions(pos)
        if weight_attr is not None:
            fa_kwargs["weight"] = weight_attr
        fa_pos = nx.forceatlas2_layout(g, **fa_kwargs)
        return {
            node: np.asarray(coords, dtype=float) for node, coords in fa_pos.items()
        }

    def _lloyd(pos):
        # Ignore weights for Lloyd relaxation; seed with spring if no prior pos.
        if pos is None:
            pos = nx.spring_layout(g)
        return lloyd_relax_layout(g, pos)

    layout_methods = {
        "spring": _spring,
        "spectral": _spectral,
        "force_atlas2": _force_atlas2,
        "forceatlas2": _force_atlas2,
        "force_atlas2_layout": _force_atlas2,
        "lloyd": _lloyd,
    }

    if not layout_sequence:
        layout_sequence = ["spring"]

    pos = base_pos
    for mode_raw in layout_sequence:
        mode = (mode_raw or "spring").lower()
        if mode not in layout_methods:
            raise ValueError(
                f"Unknown layout algorithm '{mode_raw}'. "
                f"Expected one of {sorted(set(layout_methods))}."
            )
        pos = layout_methods[mode](pos)
    return pos


def _normalize_positions(pos: dict) -> dict:
    """Normalize positions into [0,1] square based on bounding box."""
    if not pos:
        return pos
    keys = list(pos.keys())
    arr = np.asarray([pos[k] for k in keys], dtype=float)
    mins = np.nanmin(arr, axis=0)
    arr = arr - mins
    spans = np.nanmax(arr, axis=0)
    scale = np.nanmax(spans)
    if scale <= 0 or np.isnan(scale):
        scale = 1.0
    arr = arr / scale
    return {k: arr[i] for i, k in enumerate(keys)}


def _add_mid_nodes(g: nx.Graph) -> nx.Graph:
    """Insert a midpoint node per edge and tag new nodes for coloring."""
    g2 = g.copy()
    if g2.number_of_nodes() == 0:
        return g2

    nx.set_node_attributes(g2, False, "is_mid")
    try:
        next_id = max(g2.nodes) + 1
    except TypeError:
        next_id = 0

    for u, v, attrs in list(g2.edges(data=True)):
        g2.remove_edge(u, v)
        mid_id = next_id
        next_id += 1
        g2.add_node(mid_id, is_mid=True, mid_of=(u, v))
        edge_attrs = dict(attrs) if attrs else {}
        g2.add_edge(u, mid_id, **edge_attrs)
        g2.add_edge(mid_id, v, **edge_attrs)

    return g2


def getLayout(g, params: LayoutParams):
    mode = (params.betweenness or "edge").lower()
    debug = params.debug
    _debug(
        debug,
        f"[layout] start nodes={len(g.nodes)} edges={len(g.edges)} "
        f"k_r={params.k_relax} k_w={params.k_weight} relax={params.use_relaxation}",
    )
    init_pos = _compute_layout_sequence(g, params.layout_sequence)
    init_pos_norm = _normalize_positions(init_pos)
    init_cross = num_crossings(g, init_pos_norm)
    init_edge_len = mean_edge_length(g, init_pos_norm)
    _log_position_stats("init_pos", init_pos_norm, debug)
    _debug(debug, f"[layout] initial crossings={init_cross}")

    if not params.use_relaxation or mode == "original":
        _debug(debug, "[layout] running original (no relaxation) layout")
        relax_pos = init_pos_norm
        relax_cross = init_cross
        relax_edge_len = init_edge_len
        final_pos = init_pos_norm
        final_cross = init_cross
        final_edge_len = init_edge_len
        if params.apply_lloyd:
            final_pos_raw = lloyd_relax_layout(
                g, init_pos_norm, n_iters=params.lloyd_iters
            )
            final_pos = _normalize_positions(final_pos_raw)
            final_cross = num_crossings(g, final_pos)
            final_edge_len = mean_edge_length(g, final_pos)
        _log_position_stats("force_pos", final_pos, debug)
        _debug(debug, f"[layout] final crossings={final_cross}")
        return (
            init_cross,
            init_edge_len,
            relax_cross,
            relax_edge_len,
            final_cross,
            final_edge_len,
            0,
            {n: np.asarray(c, dtype=float).copy() for n, c in final_pos.items()},
            g,
            init_pos_norm,
            relax_pos,
            final_pos,
        )

    scale = {_edge_key(e): 1.0 for e in g.edges}
    weight = {_edge_key(e): 1.0 for e in g.edges}
    best_scale = scale.copy()
    eb_raw = _compute_edge_betweenness(g, mode)
    eb = {_edge_key(edge): val for edge, val in eb_raw.items()}
    _debug(debug, f"[layout] betweenness method={mode}")

    # Seed best with the initial layout so we keep it if relaxation never improves crossings
    best_cross = init_cross
    best_cross_it = -1
    last_pos = init_pos.copy()
    best_pos = {node: coords.copy() for node, coords in init_pos.items()}
    best_scale = scale.copy()

    for it in range(params.max_it):
        values = {e: weight[_edge_key(e)] * eb[_edge_key(e)] for e in g.edges}
        amax = max(values.items(), key=lambda x: x[1])[0]
        edge_key = _edge_key(amax)
        prev_scale = scale[edge_key]
        scale[edge_key] *= params.k_relax
        weight[edge_key] *= params.k_weight
        g.edges[amax]["relax"] = scale[edge_key]
        _debug(
            debug,
            f"[layout] it={it} edge={amax} relax={scale[edge_key]:.4f} "
            f"weight={weight[edge_key]:.4f}",
        )

        pos = _compute_layout_sequence(
            g, params.layout_relaxation_sequence, last_pos.copy(), weight_attr="relax"
        )

        pos_norm = _normalize_positions(pos)
        ncross = num_crossings(g, pos_norm)
        if ncross < best_cross:
            best_cross = ncross
            best_cross_it = it
            best_pos = {node: coords.copy() for node, coords in pos.items()}
            best_scale = scale.copy()
            _debug(debug, f"[layout] new best crossings={best_cross} at it={it}")
            _log_position_stats("best_pos_candidate", pos_norm, debug)
            last_pos = pos
        else:
            # Undo this relaxation if it didn't improve the best crossings.
            scale[edge_key] = prev_scale
            g.edges[amax]["relax"] = prev_scale

        if best_cross_it + params.patience < it:
            _debug(debug, f"[layout] stopping early at it={it}")
            break

    # Apply Lloyd once after relaxation loop to smooth positions
    relax_pos = _normalize_positions(best_pos)
    relax_cross = num_crossings(g, relax_pos)
    relax_edge_len = mean_edge_length(g, relax_pos)

    final_pos = relax_pos
    final_cross = relax_cross
    final_edge_len = relax_edge_len
    if params.apply_lloyd:
        final_pos_raw = lloyd_relax_layout(g, best_pos, n_iters=params.lloyd_iters)
        final_pos = _normalize_positions(final_pos_raw)
        final_cross = num_crossings(g, final_pos)
        final_edge_len = mean_edge_length(g, final_pos)
        _log_position_stats("final_pos_lloyd", final_pos, debug)
        _debug(
            debug,
            f"[layout] final (post-lloyd) crossings={final_cross} "
            f"(iters={params.lloyd_iters})",
        )

    # Keep edge relax attributes consistent with the layout used for best_pos
    for edge in g.edges:
        edge_key = _edge_key(edge)
        g.edges[edge]["relax"] = best_scale.get(edge_key, 1.0)

    return (
        init_cross,
        init_edge_len,
        relax_cross,
        relax_edge_len,
        final_cross,
        final_edge_len,
        best_cross_it,
        {n: np.asarray(c, dtype=float).copy() for n, c in final_pos.items()},
        g,
        init_pos_norm,
        relax_pos,
        final_pos,
    )


def _format_float(value: float) -> str:
    return str(value).replace(".", "p").replace("-", "neg")


def save_graph_pngs(
    graph_id,
    graph,
    states,
    output_dir,
    k_r,
    k_w,
    use_relaxation=True,
    layout_algorithm="spring",
    relaxation_sequence=None,
    betweenness="edge",
    apply_lloyd=False,
    lloyd_iters=0,
):
    def _build_title(crossing, label, edge_len, colored):
        lines = [label]
        details = []
        if betweenness:
            details.append(f"betweenness: {betweenness}")
        if "initial" in label.lower():
            if isinstance(layout_algorithm, (list, tuple)):
                details.append(f"init seq: {'->'.join(layout_algorithm)}")
            else:
                details.append(f"init seq: {layout_algorithm}")
        if "relax" in label.lower() and relaxation_sequence is not None:
            if isinstance(relaxation_sequence, (list, tuple)):
                details.append(f"relax seq: {'->'.join(relaxation_sequence)}")
            else:
                details.append(f"relax seq: {relaxation_sequence}")
        if apply_lloyd and "Lloyd" in label:
            details.append(f"lloyd iters={lloyd_iters}")
        if crossing is not None:
            details.append(f"crossings: {crossing}")
        if edge_len is not None:
            details.append(f"mean edge len: {edge_len:.4f}")
        if details:
            lines.append("\n".join(details))
        return "\n".join(lines)

    edges = list(graph.edges())
    relax_vals = [graph.edges[e].get("relax", 1.0) for e in edges]
    if relax_vals:
        colored_edges = ["#ff0000" if val != 1.0 else "#999999" for val in relax_vals]
    else:
        colored_edges = "#999999"

    if use_relaxation:
        base_name = f"graph_{graph_id}_kr_{_format_float(k_r)}_kw_{_format_float(k_w)}"
    else:
        base_name = f"graph_{graph_id}"

    def render_composite(edge_colors, colored_flag, suffix):
        filename = Path(output_dir) / f"{base_name}_stages{suffix}.png"
        filename.parent.mkdir(parents=True, exist_ok=True)
        n_states = len(states)
        fig, axes = plt.subplots(1, n_states, figsize=(6 * n_states, 3 * n_states))
        if n_states == 1:
            axes = np.asarray([axes])
        nodes = list(graph.nodes())
        node_colors = [
            "#d62728" if graph.nodes[n].get("is_mid") else "#1f77b4" for n in nodes
        ]
        for idx, (stage_suffix, pos, crossing, label, edge_len) in enumerate(states):
            ax = axes[idx]
            ax.set_axis_off()
            ax.set_aspect("equal", adjustable="box")
            margin = 0.05
            nx.draw_networkx(
                graph,
                pos=pos,
                nodelist=nodes,
                with_labels=False,
                node_size=20,
                node_color=node_colors,
                width=0.5,
                edge_color=edge_colors,
                ax=ax,
            )
            ax.set_xlim(-margin, 1 + margin)
            ax.set_ylim(-margin, 1 + margin)
            ax.set_title(
                _build_title(crossing, label, edge_len, colored_flag), fontsize=9
            )
        fig.suptitle(
            f"Graph {graph_id}\n" f"k_r={k_r} k_w={k_w}",
            fontsize=12,
        )
        fig.tight_layout()
        fig.savefig(filename, dpi=200)
        plt.close(fig)

    render_composite(colored_edges, True, "_colored")
    # render_composite("#999999", False, "")


def evaluateResults(task: TaskSpec):
    global TASK_COUNTER, TOTAL_TASKS
    if TASK_COUNTER is not None:
        with TASK_COUNTER.get_lock():
            TASK_COUNTER.value += 1
            task_idx = TASK_COUNTER.value
        total = TOTAL_TASKS or task.total_tasks
    else:
        task_idx = task.task_idx_hint
        total = task.total_tasks

    remaining = max(total - task_idx, 0)
    print(
        f"[{current_process().name}] Starting graph {task.graph_id} "
        f"(task {task_idx}/{task.total_tasks}, remaining {remaining})"
    )

    layout = task.layout
    _debug(
        layout.debug,
        f"[worker {current_process().name}] graph={task.graph_id} "
        f"k_r={layout.k_relax} k_w={layout.k_weight} "
        f"patience={layout.patience} max_it={layout.max_it} "
        f"relax={layout.use_relaxation}",
    )

    (
        init_cross,
        init_edge_len,
        relax_cross,
        relax_edge_len,
        final_cross,
        final_edge_len,
        best_cross_it,
        final_pos,
        layout_graph,
        init_pos,
        relax_pos,
        end_pos,
    ) = getLayout(task.graph.copy(), layout)

    states = [
        ("init", init_pos, init_cross, "Initial", init_edge_len),
    ]
    if layout.use_relaxation:
        states.append(
            ("relax", relax_pos, relax_cross, "After relaxation", relax_edge_len)
        )
    if layout.apply_lloyd:
        states.append(("final", end_pos, final_cross, "After Lloyd", final_edge_len))
    elif layout.use_relaxation:
        # ensure a final state even without lloyd when relaxation ran
        states.append(("final", relax_pos, relax_cross, "Final", relax_edge_len))

    save_graph_pngs(
        task.graph_id,
        layout_graph,
        states,
        task.output_dir,
        layout.k_relax,
        layout.k_weight,
        layout.use_relaxation,
        layout.layout_sequence,
        layout.layout_relaxation_sequence,
        layout.betweenness,
        layout.apply_lloyd,
        layout.lloyd_iters,
    )

    res_k_relax = layout.k_relax if layout.use_relaxation else None
    res_k_weight = layout.k_weight if layout.use_relaxation else None

    data = [
        task.graph_id,
        res_k_relax,
        res_k_weight,
        layout.patience,
        layout.max_it,
        init_cross,
        final_cross,
        best_cross_it,
    ]

    return data


def _load_params(experiment_num, logger):
    params_filename = f"{PROJECT_DIR}/src/Experiments/params{experiment_num}.json"
    if not os.path.isfile(params_filename):
        logger.error(f"File params{experiment_num}.json does not exist!")
        return None

    with open(params_filename, "r") as f:
        params = json.loads(f.read())
    logger.info(f"Starting experiment with: {params}")
    return params


def _select_graph_indices(ds: GraphDataset, graph_ids):
    if graph_ids:
        missing = [gid for gid in graph_ids if gid not in ds.df_graphs.index]
        if missing:
            raise ValueError(f"Graph id(s) not found in dataset: {missing}")
        return np.array(sorted(set(graph_ids)))
    return np.argsort(ds.df_graphs["edges"])[::-1]


def _build_param_grid(
    graphs,
    params,
    betweenness_mode,
    layout_sequence,
    plot_dir,
    use_relaxation,
    layout_relax_seq=None,
):
    k_relax_values = params["k_relax"] if use_relaxation else params["k_relax"][:1]
    k_weight_values = params["k_weight"] if use_relaxation else params["k_weight"][:1]
    debug = params.get("debug", False)
    layout_seq = params.get("layout_sequence") or layout_sequence
    relax_seq = (
        params.get("layout_relaxation_sequence") or layout_relax_seq or layout_sequence
    )
    apply_lloyd = params.get("apply_lloyd", True)
    lloyd_iters = params.get("lloyd_iters", 1)
    if isinstance(layout_seq, str):
        layout_seq = [layout_seq]
    if isinstance(relax_seq, str):
        relax_seq = [relax_seq]

    combos = list(
        itertools.product(
            k_relax_values,
            k_weight_values,
            graphs,
        )
    )
    total_tasks = len(combos)
    tasks = []
    for i, (k_r, k_w, (idx, g)) in enumerate(combos):
        layout_params = LayoutParams(
            k_relax=k_r,
            k_weight=k_w,
            patience=params["patience"],
            max_it=params["max_it"],
            betweenness=betweenness_mode,
            layout_sequence=layout_seq,
            layout_relaxation_sequence=relax_seq,
            apply_lloyd=apply_lloyd,
            lloyd_iters=lloyd_iters,
            use_relaxation=use_relaxation and betweenness_mode.lower() != "original",
            debug=debug,
        )
        tasks.append(
            TaskSpec(
                task_idx_hint=i + 1,
                total_tasks=total_tasks,
                layout=layout_params,
                output_dir=str(plot_dir),
                graph_id=idx,
                graph=g,
            )
        )
    return tasks


@click.command()
@click.argument("experiment_num")
@click.argument("output_filepath", type=click.Path())
@click.option(
    "--graph-id",
    type=int,
    multiple=True,
    help="If provided, only run the specified graph id(s). Can be passed multiple times.",
)
@click.option(
    "--use-relaxation/--no-relaxation",
    default=None,
    help="Force running with or without relaxation regardless of params file.",
)
def main(experiment_num, output_filepath, graph_id, use_relaxation):
    """Runs experiment using params{experiment_number}.json
    and saves the results in /data/experiment_results.
    """
    logger = logging.getLogger(__name__)
    logger.info(f"Loading parameters from params{experiment_num}.json")

    params = _load_params(experiment_num, logger)
    if params is None:
        return

    print(params["dataset_src"])
    ds = GraphDataset.fromFile(params["dataset_src"])

    graph_ids_from_cli = list(graph_id)
    graph_ids_from_params = params.get("graph_ids") or []
    selected_graph_ids = graph_ids_from_cli or graph_ids_from_params

    try:
        idxs = _select_graph_indices(ds, selected_graph_ids)
    except ValueError as e:
        logger.error(e)
        return

    gs = [(idx, _add_mid_nodes(ds.getGraph(idx))) for idx in idxs]
    num_graphs = len(gs)
    if num_graphs == 0:
        logger.warning("Dataset contains no graphs. Nothing to process.")
        return

    print(f"Running experiment with {num_graphs} graphs")

    plot_dir = Path(output_filepath) / f"exp{experiment_num}_plots"
    logger.info(f"Saving relaxed graph renderings to {plot_dir}")
    betweenness_mode = params.get("betweenness", "edge")
    layout_sequence = params.get("layout_sequence") or params.get(
        "layout_algorithm", "spring"
    )
    layout_relax_seq = params.get("layout_relaxation_sequence") or layout_sequence
    relaxation_flag = (
        params.get("use_relaxation", True) if use_relaxation is None else use_relaxation
    )
    if betweenness_mode.lower() == "original":
        relaxation_flag = False

    tasks = _build_param_grid(
        gs,
        params,
        betweenness_mode,
        layout_sequence,
        plot_dir,
        relaxation_flag,
        layout_relax_seq,
    )
    total_tasks = len(tasks)
    if total_tasks == 0:
        logger.warning("No parameter combinations to evaluate.")
        return

    if num_graphs == 1:
        res = [evaluateResults(entry) for entry in tasks]
    else:
        pool_size = min(2, num_graphs)
        counter = Value("i", 0)
        with Pool(
            pool_size,
            initializer=_init_pool_worker,
            initargs=(counter, total_tasks),
        ) as p:
            res = p.map(evaluateResults, tasks)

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

    # find .env automagically by walking up directories until it's found, then
    # load up the .env entries as environment variables
    load_dotenv(find_dotenv())

    main()
