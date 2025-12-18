# Graph Drawing using Edge Relaxation

![ny-graph](reports/figures/ny-graph-before-after.png)

The source code for replicating the experiments in _Graph Drawing using Edge Relaxation_.

# Instructions

1. Install the requirements

```{bash}
make requirements
```

The dataset will be saved in `data/processed`.

2. Download, parse and save dataset

```{bash}
make data
```

3. Define hyperparameters for experiment
   File `params1.json` in `src/experiments`:

```{json}
{
    "dataset_src": "data/processed/graph_ds-skewed",
    "k_relax": [0.025, 0.05, 0.1, 0.2, 0.3],
    "k_weight": [0.0, 0.05, 0.1, 0.5, 0.9],
    "patience": 20,
    "max_it": 100,
    "save_each": 20
}
```

4. Run experiment

```{bash}
make experiment expnum=1
```

> If `expnum=1`, then the file `params1.json` will be used.

The results can be found in `data/experiment_results` after the script finishes.

## Make Commands

The project ships with a self-documenting `Makefile`. Common targets:

- `make requirements` – install Python dependencies into the active virtualenv.
- `make data` – build the dataset from `data/raw` into `data/processed`.
- `make experiment expnum=<N> [graph=<id>]` – run experiment `paramsN.json`; optionally restrict to a single `graph_id`.
- `make compare expnums="N M" args="--metric final_cross"` – compare result CSVs using `src.experiments.compare_results` with extra CLI args.
- `make clean` – remove Python bytecode caches.
- `make lint` – run `flake8` on `src/`.
- `make sync_data_to_s3` / `make sync_data_from_s3` – mirror the `data/` directory with the configured S3 bucket.
- `make create_environment` – bootstrap a conda or virtualenv environment matching `PYTHON_INTERPRETER`.
- `make test_environment` – sanity-check the Python toolchain before running experiments.
- `make help` – list every documented target with descriptions.

---

<p><small>Project based on the <a target="_blank" href="https://drivendata.github.io/cookiecutter-data-science/">cookiecutter data science project template</a>. #cookiecutterdatascience</small></p>

cost = w_abs _ (|Δ| / Δ_max) + w_pct _ (|margin_pct| / 100)
