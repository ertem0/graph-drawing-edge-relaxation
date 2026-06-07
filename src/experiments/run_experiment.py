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
from matplotlib import animation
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
    use_mid_nodes: bool = True
    clamp_outliers: bool = True
    use_multilevel: bool = False
    multilevel_local_iters: int = 100
    inter_cluster_weight: float = 1.0
    color_relaxed_edges: bool = True
    color_nodes: bool = True
    linlog: bool = False
    seed: int = 42
    debug: bool = False
    animate: bool = False
    animation_fps: int = 10
    animation_every: int = 1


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


def _normalize_betweenness_mode(method):
    if method is None:
        return None
    return (method or "edge").lower()


def _uses_betweenness_weighting(method) -> bool:
    mode = _normalize_betweenness_mode(method)
    return mode not in (None, "none", "original")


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


def _compute_layout_sequence(g, layout_sequence, base_pos=None, weight_attr=None, linlog=False, seed=None):
    def _spring(pos):
        kwargs = {}
        if pos is not None:
            kwargs["pos"] = pos
        if weight_attr is not None:
            kwargs["weight"] = weight_attr
        return nx.spring_layout(g, seed=seed, **kwargs)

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
        fa_pos = nx.forceatlas2_layout(g, **fa_kwargs, linlog=linlog, seed=seed)
        return {
            node: np.asarray(coords, dtype=float) for node, coords in fa_pos.items()
        }

    def _lloyd(pos):
        # Ignore weights for Lloyd relaxation; seed with spring if no prior pos.
        if pos is None:
            pos = nx.spring_layout(g, seed=seed)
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


def _detect_communities(g):
    if g.number_of_nodes() == 0:
        return []
    try:
        from networkx.algorithms.community import greedy_modularity_communities
        return [frozenset(c) for c in greedy_modularity_communities(g)]
    except Exception:
        return [frozenset(c) for c in nx.connected_components(g)]


def _coarsen_graph(g, communities):
    node_to_comm = {node: i for i, comm in enumerate(communities) for node in comm}
    cg = nx.Graph()
    for i, comm in enumerate(communities):
        cg.add_node(i, size=len(comm))
    for u, v in g.edges():
        cu, cv = node_to_comm[u], node_to_comm[v]
        if cu != cv:
            if cg.has_edge(cu, cv):
                cg[cu][cv]["weight"] += 1
            else:
                cg.add_edge(cu, cv, weight=1)
    return cg, node_to_comm


def _edge_crosses_clusters(g, u, v):
    """Return True if edge (u, v) connects nodes from different communities."""
    def _community(n):
        data = g.nodes[n]
        if data.get("is_mid"):
            orig_u, orig_v = data.get("mid_of", (None, None))
            if orig_u is None:
                return -1
            cu = g.nodes[orig_u].get("community", -1)
            cv = g.nodes[orig_v].get("community", -1)
            return cu if cu == cv else -2  # -2 signals "straddles clusters"
        return data.get("community", -1)

    cu, cv = _community(u), _community(v)
    if cu == -2 or cv == -2:
        return True
    return cu != cv


def _multilevel_layout(g, layout_sequence, local_iters=100, linlog=False, seed=None):
    communities = _detect_communities(g)
    if len(communities) <= 1:
        return _compute_layout_sequence(g, layout_sequence, linlog=linlog, seed=seed)

    cg, _ = _coarsen_graph(g, communities)
    node_mass = {i: cg.nodes[i]["size"] for i in cg.nodes()}
    coarse_pos_raw = nx.forceatlas2_layout(cg, node_mass=node_mass, linlog=linlog, seed=seed)
    coarse_pos = {n: np.asarray(c, dtype=float) for n, c in coarse_pos_raw.items()} if coarse_pos_raw else None
    if not coarse_pos:
        return _compute_layout_sequence(g, layout_sequence, linlog=linlog, seed=seed)

    # Normalise coarse positions to [0, 1]
    coarse_arr = np.array([coarse_pos[i] for i in range(len(communities))], dtype=float)
    c_min = coarse_arr.min(axis=0)
    c_scale = (coarse_arr.max(axis=0) - c_min).max()
    if c_scale > 0:
        coarse_arr = (coarse_arr - c_min) / c_scale
    coarse_pos_norm = {i: coarse_arr[i] for i in range(len(communities))}

    cluster_radius = 0.4 / max(1, len(communities) ** 0.5)

    pos = {}
    for i, community in enumerate(communities):
        centroid = coarse_pos_norm[i]
        comm_list = list(community)

        for node in comm_list:
            g.nodes[node]["community"] = i

        if len(comm_list) == 1:
            pos[comm_list[0]] = centroid.copy()
            continue

        subgraph = g.subgraph(community).copy()
        init_pos = _jitter_positions(
            {n: np.asarray(centroid, dtype=float) for n in comm_list}, scale=1e-3
        )
        fa_raw = nx.forceatlas2_layout(subgraph, pos=init_pos, max_iter=local_iters, gravity=5.0, linlog=linlog, seed=seed)

        local_nodes = list(fa_raw.keys())
        local_coords = np.array([np.asarray(fa_raw[n], dtype=float) for n in local_nodes])
        local_coords -= local_coords.mean(axis=0)
        local_max = np.abs(local_coords).max()
        if local_max > 0:
            local_coords = local_coords / local_max * cluster_radius

        for j, node in enumerate(local_nodes):
            pos[node] = centroid + local_coords[j]

    return pos


def _clamp_outlier_positions(pos: dict, percentile: float = 95) -> dict:
    if not pos or len(pos) < 2:
        return pos
    keys = list(pos.keys())
    arr = np.asarray([pos[k] for k in keys], dtype=float)
    centroid = arr.mean(axis=0)
    dists = np.linalg.norm(arr - centroid, axis=1)
    threshold = np.percentile(dists, percentile)

    before = (arr[:, 0].min(), arr[:, 0].max(), arr[:, 1].min(), arr[:, 1].max(), dists.max())

    outlier_mask = dists > threshold
    if outlier_mask.any():
        scale = threshold / dists[outlier_mask]
        arr[outlier_mask] = centroid + (arr[outlier_mask] - centroid) * scale[:, np.newaxis]

    after_dists = np.linalg.norm(arr - centroid, axis=1)
    after = (arr[:, 0].min(), arr[:, 0].max(), arr[:, 1].min(), arr[:, 1].max(), after_dists.max())
    n_clamped = int(outlier_mask.sum())
    print(
        f"[clamp p{int(percentile)}] "
        f"before x=[{before[0]:.4f},{before[1]:.4f}] y=[{before[2]:.4f},{before[3]:.4f}] max_dist={before[4]:.4f} | "
        f"after  x=[{after[0]:.4f},{after[1]:.4f}] y=[{after[2]:.4f},{after[3]:.4f}] max_dist={after[4]:.4f} "
        f"clamped={n_clamped}/{len(keys)}"
    )
    return {k: arr[i] for i, k in enumerate(keys)}


def _normalize_positions(pos: "dict | None", clamp: bool = False) -> dict:
    """Normalize positions into [0,1] square based on bounding box."""
    if not pos:
        return {}
    if clamp:
        pos = _clamp_outlier_positions(pos)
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


def _append_animation_frame(
    frames,
    *,
    label: str,
    it: int,
    pos: dict,
    crossings: int,
    chosen_edge,
    graph: nx.Graph,
    edge_list,
) -> None:
    if frames is None:
        return
    relax_vals = [graph.edges[e].get("relax", 1.0) for e in edge_list]
    frames.append(
        {
            "label": label,
            "it": it,
            "pos": {n: np.asarray(c, dtype=float).copy() for n, c in pos.items()},
            "crossings": crossings,
            "chosen_edge": chosen_edge,
            "relax_vals": relax_vals,
            "edge_list": list(edge_list),
        }
    )


def _add_mid_nodes(g: nx.Graph, pos=None):
    """Insert a midpoint node per edge and tag new nodes for coloring."""
    g2 = g.copy()
    if g2.number_of_nodes() == 0:
        return g2, pos

    pos2 = None
    if pos is not None:
        pos2 = {n: np.asarray(c, dtype=float).copy() for n, c in pos.items()}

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
        if pos2 is not None:
            if u in pos2 and v in pos2:
                pos2[mid_id] = (pos2[u] + pos2[v]) / 2.0
            elif u in pos2:
                pos2[mid_id] = pos2[u].copy()
            elif v in pos2:
                pos2[mid_id] = pos2[v].copy()
            else:
                pos2[mid_id] = np.zeros(2, dtype=float)

    return g2, pos2


def _collapse_mid_nodes(g: nx.Graph) -> nx.Graph:
    """Remove midpoint nodes and reconnect their original endpoints."""
    g2 = g.copy()
    mid_nodes = [n for n, data in g2.nodes(data=True) if data.get("is_mid")]
    for mid in mid_nodes:
        neighbors = list(g2.neighbors(mid))
        if len(neighbors) == 2:
            u, v = neighbors
            relax_vals = []
            if g2.has_edge(mid, u):
                relax_val = g2.edges[mid, u].get("relax")
                if relax_val is not None:
                    relax_vals.append(relax_val)
            if g2.has_edge(mid, v):
                relax_val = g2.edges[mid, v].get("relax")
                if relax_val is not None:
                    relax_vals.append(relax_val)
            edge_attrs = {}
            if relax_vals:
                edge_attrs["relax"] = max(relax_vals)

            if g2.has_edge(u, v):
                if "relax" in edge_attrs:
                    prev = g2.edges[u, v].get("relax")
                    if prev is None or edge_attrs["relax"] > prev:
                        g2.edges[u, v]["relax"] = edge_attrs["relax"]
            else:
                g2.add_edge(u, v, **edge_attrs)
        g2.remove_node(mid)

    return g2


def getLayout(g, params: LayoutParams, frames=None):
    mode = _normalize_betweenness_mode(params.betweenness)
    if mode is None:
        mode = "original"
    use_betweenness_weighting = _uses_betweenness_weighting(params.betweenness)
    debug = params.debug
    _debug(
        debug,
        f"[layout] start nodes={len(g.nodes)} edges={len(g.edges)} "
        f"k_r={params.k_relax} k_w={params.k_weight} relax={params.use_relaxation}",
    )
    np.random.seed(params.seed)
    g_original = g
    if params.use_multilevel:
        init_pos = _multilevel_layout(
            g_original, params.layout_sequence, params.multilevel_local_iters, linlog=params.linlog, seed=params.seed
        )
    else:
        init_pos = _compute_layout_sequence(g_original, params.layout_sequence, linlog=params.linlog, seed=params.seed)
    init_pos_raw_norm = _normalize_positions(init_pos, clamp=params.clamp_outliers)
    _append_animation_frame(
        frames,
        label="init_raw",
        it=0,
        pos=init_pos_raw_norm,
        crossings=num_crossings(g_original, init_pos_raw_norm),
        chosen_edge=None,
        graph=g_original,
        edge_list=list(g_original.edges()),
    )
    if params.use_mid_nodes:
        g, init_pos_full = _add_mid_nodes(g_original, init_pos)
    else:
        g, init_pos_full = g_original, init_pos
    edge_list = list(g.edges())
    if init_pos_full is None:
        init_pos_full = init_pos
    init_pos_norm = _normalize_positions(init_pos_full, clamp=params.clamp_outliers)
    init_cross = num_crossings(g, init_pos_norm)
    init_edge_len = mean_edge_length(g, init_pos_norm)
    _log_position_stats("init_pos", init_pos_norm, debug)
    _debug(debug, f"[layout] initial crossings={init_cross}")
    _append_animation_frame(
        frames,
        label="init",
        it=0,
        pos=init_pos_norm,
        crossings=init_cross,
        chosen_edge=None,
        graph=g,
        edge_list=edge_list,
    )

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
            final_pos = _normalize_positions(final_pos_raw, clamp=params.clamp_outliers)
            final_cross = num_crossings(g, final_pos)
            final_edge_len = mean_edge_length(g, final_pos)
            _append_animation_frame(
                frames,
                label="lloyd",
                it=1,
                pos=final_pos,
                crossings=final_cross,
                chosen_edge=None,
                graph=g,
                edge_list=edge_list,
            )
        _append_animation_frame(
            frames,
            label="final",
            it=1 if params.apply_lloyd else 0,
            pos=final_pos,
            crossings=final_cross,
            chosen_edge=None,
            graph=g,
            edge_list=edge_list,
        )
        collapsed_graph = _collapse_mid_nodes(g)
        collapsed_pos = {
            n: final_pos[n] for n in collapsed_graph.nodes() if n in final_pos
        }
        if collapsed_pos:
            final_cross = num_crossings(collapsed_graph, collapsed_pos)
            final_edge_len = mean_edge_length(collapsed_graph, collapsed_pos)
            if frames:
                for idx in range(len(frames) - 1, -1, -1):
                    if frames[idx].get("label") == "final":
                        frames[idx]["crossings"] = final_cross
                        break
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
    if params.use_multilevel and params.inter_cluster_weight < 1.0:
        for e in g.edges():
            if _edge_crosses_clusters(g, e[0], e[1]):
                k = _edge_key(e)
                scale[k] = params.inter_cluster_weight
                weight[k] = params.inter_cluster_weight
                g.edges[e]["relax"] = params.inter_cluster_weight
    best_scale = scale.copy()
    if use_betweenness_weighting:
        eb_raw = _compute_edge_betweenness(g, mode)
        eb = {_edge_key(edge): val for edge, val in eb_raw.items()}
        _debug(debug, f"[layout] betweenness method={mode}")
    else:
        eb = None
        _debug(debug, "[layout] betweenness method=none (static relaxation loop)")

    relax_weight_attr = (
        "relax"
        if use_betweenness_weighting
        or (params.use_multilevel and params.inter_cluster_weight < 1.0)
        else None
    )

    # Seed best with the initial layout so we keep it if relaxation never improves crossings
    best_cross = init_cross
    best_cross_it = -1
    last_pos = init_pos_full.copy()
    best_pos = {node: coords.copy() for node, coords in init_pos_full.items()}
    best_scale = scale.copy()

    for it in range(params.max_it):
        chosen_edge = None
        if use_betweenness_weighting:
            values = {e: weight[_edge_key(e)] * eb[_edge_key(e)] for e in g.edges}
            chosen_edge = max(values.items(), key=lambda x: x[1])[0]
            edge_key = _edge_key(chosen_edge)
            prev_scale = scale[edge_key]
            scale[edge_key] *= params.k_relax
            weight[edge_key] *= params.k_weight
            g.edges[chosen_edge]["relax"] = scale[edge_key]
            _debug(
                debug,
                f"[layout] it={it} edge={chosen_edge} relax={scale[edge_key]:.4f} "
                f"weight={weight[edge_key]:.4f}",
            )
        else:
            _debug(debug, f"[layout] it={it} rerunning relax seq without edge weighting")

        pos = _compute_layout_sequence(
            g,
            params.layout_relaxation_sequence,
            last_pos.copy(),
            weight_attr=relax_weight_attr,
            linlog=params.linlog,
            seed=params.seed,
        )

        pos_norm = _normalize_positions(pos, clamp=params.clamp_outliers)
        ncross = num_crossings(g, pos_norm)
        if frames is not None and (it % params.animation_every == 0):
            _append_animation_frame(
                frames,
                label="iter",
                it=it,
                pos=pos_norm,
                crossings=ncross,
                chosen_edge=chosen_edge,
                graph=g,
                edge_list=edge_list,
            )
        improved = ncross < best_cross
        if improved:
            best_cross = ncross
            best_cross_it = it
            best_pos = {node: coords.copy() for node, coords in pos.items()}
            best_scale = scale.copy()
            _debug(debug, f"[layout] new best crossings={best_cross} at it={it}")
            _log_position_stats("best_pos_candidate", pos_norm, debug)
        if use_betweenness_weighting:
            if improved:
                last_pos = pos
            else:
                # Undo this relaxation if it didn't improve the best crossings.
                scale[edge_key] = prev_scale
                g.edges[chosen_edge]["relax"] = prev_scale
        else:
            last_pos = pos

        if best_cross_it + params.patience < it:
            _debug(debug, f"[layout] stopping early at it={it}")
            break

    # Apply Lloyd once after relaxation loop to smooth positions
    relax_pos = _normalize_positions(best_pos, clamp=params.clamp_outliers)
    relax_cross = num_crossings(g, relax_pos)
    relax_edge_len = mean_edge_length(g, relax_pos)

    final_pos = relax_pos
    final_cross = relax_cross
    final_edge_len = relax_edge_len
    if params.apply_lloyd:
        final_pos_raw = lloyd_relax_layout(g, best_pos, n_iters=params.lloyd_iters)
        final_pos = _normalize_positions(final_pos_raw, clamp=params.clamp_outliers)
        final_cross = num_crossings(g, final_pos)
        final_edge_len = mean_edge_length(g, final_pos)
        _log_position_stats("final_pos_lloyd", final_pos, debug)
        _debug(
            debug,
            f"[layout] final (post-lloyd) crossings={final_cross} "
            f"(iters={params.lloyd_iters})",
        )
        _append_animation_frame(
            frames,
            label="lloyd",
            it=best_cross_it + 1,
            pos=final_pos,
            crossings=final_cross,
            chosen_edge=None,
            graph=g,
            edge_list=edge_list,
        )

    _append_animation_frame(
        frames,
        label="final",
        it=(best_cross_it + 1) if params.apply_lloyd else best_cross_it,
        pos=final_pos,
        crossings=final_cross,
        chosen_edge=None,
        graph=g,
        edge_list=edge_list,
    )

    # Keep edge relax attributes consistent with the layout used for best_pos
    for edge in g.edges:
        edge_key = _edge_key(edge)
        g.edges[edge]["relax"] = best_scale.get(edge_key, 1.0)

    collapsed_graph = _collapse_mid_nodes(g)
    collapsed_pos = {n: final_pos[n] for n in collapsed_graph.nodes() if n in final_pos}
    if collapsed_pos:
        final_cross = num_crossings(collapsed_graph, collapsed_pos)
        final_edge_len = mean_edge_length(collapsed_graph, collapsed_pos)
        if frames:
            for idx in range(len(frames) - 1, -1, -1):
                if frames[idx].get("label") == "final":
                    frames[idx]["crossings"] = final_cross
                    break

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
    color_relaxed_edges=True,
    color_nodes=True,
    use_multilevel=False,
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

    if use_relaxation:
        base_name = f"graph_{graph_id}_kr_{_format_float(k_r)}_kw_{_format_float(k_w)}"
    else:
        base_name = f"graph_{graph_id}"

    def _edge_colors_for_graph(draw_graph):
        edges = list(draw_graph.edges())
        relax_vals = [draw_graph.edges[e].get("relax", 1.0) for e in edges]
        if relax_vals:
            edge_colors = [
                "#ff0000" if (color_relaxed_edges and val != 1.0) else "#999999"
                for val in relax_vals
            ]
        else:
            edge_colors = "#999999"
        return edges, edge_colors

    def _draw_stage(ax, stage_suffix, pos, crossing, label, edge_len, colored_flag):
        ax.set_axis_off()
        ax.set_aspect("equal", adjustable="box")
        margin = 0.05
        if stage_suffix in ("init", "final"):
            draw_graph = _collapse_mid_nodes(graph)
            draw_pos = {n: pos[n] for n in draw_graph.nodes() if n in pos}
        else:
            draw_graph = graph
            draw_pos = pos
        nodes = list(draw_graph.nodes())
        n_comms = max(
            (draw_graph.nodes[n].get("community", -1) for n in nodes), default=-1
        ) + 1
        if color_nodes and n_comms > 1:
            cmap = cm.get_cmap("tab10" if n_comms <= 10 else "tab20")
            node_colors = [
                "#aaaaaa" if draw_graph.nodes[n].get("is_mid")
                else cmap(draw_graph.nodes[n].get("community", 0) % cmap.N)
                for n in nodes
            ]
        else:
            node_colors = [
                "#d62728" if draw_graph.nodes[n].get("is_mid") else "#1f77b4"
                for n in nodes
            ]
        edges, edge_colors = _edge_colors_for_graph(draw_graph)
        nx.draw_networkx(
            draw_graph,
            pos=draw_pos,
            nodelist=nodes,
            edgelist=edges,
            with_labels=False,
            node_size=20,
            node_color=node_colors,
            width=0.5,
            edge_color=edge_colors,
            ax=ax,
        )
        ax.set_xlim(-margin, 1 + margin)
        ax.set_ylim(-margin, 1 + margin)
        ax.set_title(_build_title(crossing, label, edge_len, colored_flag), fontsize=9)

    def render_composite(colored_flag, suffix):
        filename = Path(output_dir) / f"{base_name}_stages{suffix}.png"
        filename.parent.mkdir(parents=True, exist_ok=True)
        n_states = len(states)
        fig, axes = plt.subplots(1, n_states, figsize=(6 * n_states, 3 * n_states))
        if n_states == 1:
            axes = np.asarray([axes])
        for idx, (stage_suffix, pos, crossing, label, edge_len) in enumerate(states):
            _draw_stage(axes[idx], stage_suffix, pos, crossing, label, edge_len, colored_flag)
        fig.suptitle(
            f"Graph {graph_id}\n" f"k_r={k_r} k_w={k_w}",
            fontsize=12,
        )
        fig.tight_layout()
        fig.savefig(filename, dpi=200)
        plt.close(fig)

    def render_single_stage(stage, name, colored_flag, suffix):
        if stage is None:
            return
        stage_suffix, pos, crossing, label, edge_len = stage
        filename = Path(output_dir) / f"{base_name}_{name}{suffix}.png"
        filename.parent.mkdir(parents=True, exist_ok=True)
        fig, ax = plt.subplots(1, 1, figsize=(6, 6))
        _draw_stage(ax, stage_suffix, pos, crossing, "", None, colored_flag)
        ax.set_title(f"crossings: {crossing}" if crossing is not None else "", fontsize=10)
        fig.tight_layout()
        fig.savefig(filename, dpi=200)
        plt.close(fig)

    def render_grouped_clusters(stage, suffix):
        if stage is None or not use_multilevel:
            return

        stage_suffix, pos, _, _, _ = stage
        if stage_suffix not in ("init", "final"):
            return

        draw_graph = _collapse_mid_nodes(graph)
        draw_pos = {n: pos[n] for n in draw_graph.nodes() if n in pos}
        if not draw_pos:
            return

        communities = {}
        for node in draw_graph.nodes():
            community = draw_graph.nodes[node].get("community", -1)
            if community < 0:
                continue
            communities.setdefault(community, []).append(node)

        if len(communities) <= 1:
            return

        grouped_graph = nx.Graph()
        for community, nodes in communities.items():
            centroid = np.asarray([draw_pos[n] for n in nodes], dtype=float).mean(axis=0)
            grouped_graph.add_node(
                community,
                size=len(nodes),
                pos=centroid,
            )

        for u, v in draw_graph.edges():
            cu = draw_graph.nodes[u].get("community", -1)
            cv = draw_graph.nodes[v].get("community", -1)
            if cu < 0 or cv < 0 or cu == cv:
                continue
            if grouped_graph.has_edge(cu, cv):
                grouped_graph[cu][cv]["weight"] += 1
            else:
                grouped_graph.add_edge(cu, cv, weight=1)

        grouped_pos = {
            node: grouped_graph.nodes[node]["pos"] for node in grouped_graph.nodes()
        }
        cmap = cm.get_cmap(
            "tab10" if grouped_graph.number_of_nodes() <= 10 else "tab20"
        )
        node_colors = [cmap(node % cmap.N) for node in grouped_graph.nodes()]
        node_sizes = [
            220 + 35 * grouped_graph.nodes[node]["size"] for node in grouped_graph.nodes()
        ]
        edge_widths = [
            0.75 + 0.3 * grouped_graph.edges[edge].get("weight", 1)
            for edge in grouped_graph.edges()
        ]

        filename = Path(output_dir) / f"{base_name}_grouped_clusters{suffix}.png"
        filename.parent.mkdir(parents=True, exist_ok=True)
        fig, ax = plt.subplots(1, 1, figsize=(6, 6))
        ax.set_axis_off()
        ax.set_aspect("equal", adjustable="box")
        nx.draw_networkx(
            grouped_graph,
            pos=grouped_pos,
            with_labels=False,
            node_size=node_sizes,
            node_color=node_colors,
            edge_color="#999999",
            width=edge_widths,
            ax=ax,
        )
        ax.set_title("Grouped clusters", fontsize=10)
        fig.tight_layout()
        fig.savefig(filename, dpi=200)
        plt.close(fig)

    initial_stage = next((stage for stage in states if stage[0] == "init"), None)
    final_stage = next((stage for stage in reversed(states) if stage[0] == "final"), None)

    render_composite(True, "_colored")
    render_single_stage(initial_stage, "initial", True, "_colored")
    render_single_stage(final_stage, "final", True, "_colored")
    render_grouped_clusters(initial_stage, "_colored")
    # render_composite("#999999", False, "")


def save_graph_animation(
    graph_id,
    graph,
    frames,
    output_dir,
    k_r,
    k_w,
    fps=10,
    color_relaxed_edges=True,
):
    if not frames:
        return
    if not animation.writers.is_available("ffmpeg"):
        print("ffmpeg not available; skipping animation output.")
        return

    if graph.number_of_edges() == 0:
        return

    if k_r is None or k_w is None:
        base_name = f"graph_{graph_id}"
    else:
        base_name = f"graph_{graph_id}_kr_{_format_float(k_r)}_kw_{_format_float(k_w)}"

    filename = Path(output_dir) / f"{base_name}_anim.mp4"
    filename.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(1, 1, figsize=(6, 6))
    margin = 0.05

    def _edge_colors(relax_vals):
        if not relax_vals:
            return "#999999"
        if not color_relaxed_edges:
            return ["#999999"] * len(relax_vals)
        relaxed_vals = [val for val in relax_vals if not np.isclose(val, 1.0)]
        if not relaxed_vals:
            return ["#999999"] * len(relax_vals)
        vmin = min(relaxed_vals)
        vmax = max(relaxed_vals)
        norm = None if np.isclose(vmin, vmax) else colors.Normalize(vmin=vmin, vmax=vmax)
        edge_colors = []
        for val in relax_vals:
            if np.isclose(val, 1.0):
                edge_colors.append("#999999")
            else:
                edge_colors.append(cm.Reds(0.7) if norm is None else cm.Reds(norm(val)))
        return edge_colors

    def _render_frame(frame):
        ax.clear()
        ax.set_axis_off()
        ax.set_aspect("equal", adjustable="box")

        label = frame.get("label", "iter")
        if label in ("final", "init_raw"):
            draw_graph = _collapse_mid_nodes(graph)
            pos = {n: frame["pos"][n] for n in draw_graph.nodes() if n in frame["pos"]}
            edges = list(draw_graph.edges())
            relax_vals = [draw_graph.edges[e].get("relax", 1.0) for e in edges]
        else:
            draw_graph = graph
            pos = frame["pos"]
            edges = frame.get("edge_list") or list(graph.edges())
            relax_vals = frame.get("relax_vals", [])
        nodes = list(draw_graph.nodes())
        node_colors = [
            "#d62728" if draw_graph.nodes[n].get("is_mid") else "#1f77b4"
            for n in nodes
        ]
        edge_colors = _edge_colors(relax_vals)
        nx.draw_networkx(
            draw_graph,
            pos=pos,
            nodelist=nodes,
            edgelist=edges,
            with_labels=False,
            node_size=20,
            node_color=node_colors,
            width=0.6,
            edge_color=edge_colors,
            ax=ax,
        )

        chosen_edge = frame.get("chosen_edge")
        if chosen_edge is not None and label != "final":
            if chosen_edge not in graph.edges:
                chosen_edge = (chosen_edge[1], chosen_edge[0])
            if chosen_edge in graph.edges:
                nx.draw_networkx_edges(
                    draw_graph,
                    pos=pos,
                    edgelist=[chosen_edge],
                    width=2.0,
                    edge_color="#ffcc00",
                    ax=ax,
                )

        it = frame.get("it", 0)
        crossings = frame.get("crossings", None)
        if crossings is None:
            title = f"{label} | it={it}"
        else:
            title = f"{label} | it={it} | crossings={crossings}"
        ax.set_title(title, fontsize=10)
        ax.set_xlim(-margin, 1 + margin)
        ax.set_ylim(-margin, 1 + margin)

    anim = animation.FuncAnimation(
        fig,
        _render_frame,
        frames=frames,
        interval=1000 / max(1, fps),
        blit=False,
    )
    writer = animation.FFMpegWriter(fps=fps)
    anim.save(filename, writer=writer, dpi=200)
    plt.close(fig)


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

    frames = [] if layout.animate else None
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
    ) = getLayout(task.graph.copy(), layout, frames=frames)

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
        states.append(("final", relax_pos, final_cross, "Final", final_edge_len))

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
        color_relaxed_edges=layout.color_relaxed_edges,
        color_nodes=layout.color_nodes,
        use_multilevel=layout.use_multilevel,
    )
    if layout.animate:
        save_graph_animation(
            task.graph_id,
            layout_graph,
            frames,
            task.output_dir,
            layout.k_relax if layout.use_relaxation else None,
            layout.k_weight if layout.use_relaxation else None,
            fps=layout.animation_fps,
            color_relaxed_edges=layout.color_relaxed_edges,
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
    animate=False,
    animation_fps=10,
    animation_every=1,
):
    betweenness_mode_lower = _normalize_betweenness_mode(betweenness_mode) or ""
    use_weighted_relaxation = (
        use_relaxation and _uses_betweenness_weighting(betweenness_mode)
    )
    k_relax_values = (
        params["k_relax"] if use_weighted_relaxation else params["k_relax"][:1]
    )
    k_weight_values = (
        params["k_weight"] if use_weighted_relaxation else params["k_weight"][:1]
    )
    debug = params.get("debug", False)
    layout_seq = params.get("layout_sequence") or layout_sequence
    relax_seq = (
        params.get("layout_relaxation_sequence") or layout_relax_seq or layout_sequence
    )
    apply_lloyd = params.get("apply_lloyd", True)
    lloyd_iters = params.get("lloyd_iters", 1)
    betweenness_disabled = betweenness_mode is None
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
            use_relaxation=use_relaxation
            and not betweenness_disabled
            and betweenness_mode_lower != "original",
            use_mid_nodes=params.get("use_mid_nodes", True),
            clamp_outliers=params.get("clamp_outliers", True),
            use_multilevel=params.get("use_multilevel", False),
            multilevel_local_iters=params.get("multilevel_local_iters", 100),
            inter_cluster_weight=params.get("inter_cluster_weight", 1.0),
            color_relaxed_edges=params.get("color_relaxed_edges", True),
            color_nodes=params.get("color_nodes", True),
            linlog=params.get("linlog", False),
            seed=params.get("seed", 42),
            debug=debug,
            animate=animate,
            animation_fps=animation_fps,
            animation_every=animation_every,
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
@click.option(
    "--animation/--no-animation",
    default=False,
    help="Save an MP4 animation of each iteration (ffmpeg required).",
)
@click.option(
    "--animation-fps",
    type=int,
    default=10,
    show_default=True,
    help="FPS for the MP4 animation when --animation is enabled.",
)
@click.option(
    "--animation-every",
    type=int,
    default=1,
    show_default=True,
    help="Record every N iterations in the animation.",
)
@click.pass_context
def main(
    ctx,
    experiment_num,
    output_filepath,
    graph_id,
    use_relaxation,
    animation,
    animation_fps,
    animation_every,
):
    """Runs experiment using params{experiment_number}.json
    and saves the results in /data/experiment_results.
    """
    logger = logging.getLogger(__name__)
    logger.info(f"Loading parameters from params{experiment_num}.json")

    params = _load_params(experiment_num, logger)
    if params is None:
        return

    animation_source = ctx.get_parameter_source("animation")
    animation_fps_source = ctx.get_parameter_source("animation_fps")
    animation_every_source = ctx.get_parameter_source("animation_every")
    if "animation" in params and animation_source != click.core.ParameterSource.COMMANDLINE:
        animation = bool(params["animation"])
    if (
        "animation_fps" in params
        and animation_fps_source != click.core.ParameterSource.COMMANDLINE
    ):
        animation_fps = int(params["animation_fps"])
    if (
        "animation_every" in params
        and animation_every_source != click.core.ParameterSource.COMMANDLINE
    ):
        animation_every = int(params["animation_every"])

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

    gs = [(idx, ds.getGraph(idx)) for idx in idxs]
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
    if betweenness_mode is None:
        relaxation_flag = False
    elif isinstance(betweenness_mode, str) and betweenness_mode.lower() == "original":
        relaxation_flag = False

    tasks = _build_param_grid(
        gs,
        params,
        betweenness_mode,
        layout_sequence,
        plot_dir,
        relaxation_flag,
        layout_relax_seq,
        animate=animation,
        animation_fps=animation_fps,
        animation_every=animation_every,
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
