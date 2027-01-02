import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean, stdev
from tempfile import TemporaryDirectory

import matplotlib
import yaml

from .case_analysis import write_cases
from .data_loader import DATASET_PATHS, FILES, resolve_dataset
from .experiments import DEFAULT_CONFIG, load_protocol

matplotlib.use("Agg")
from matplotlib import pyplot as plt


PROCESSED_ROOT = Path("data/processed")
METRICS = ("MAP", "P@5", "P@10", "Recall@10", "nDCG@10", "no_result_rate")
MODELS = {"M1": "VSM word", "M2": "BM25 word", "M3": "VSM char", "M4": "BM25 char"}
COLORS = ("#0072B2", "#D55E00", "#009E73", "#8A5897")
OPERATIONS = ("deletion", "insertion", "substitution", "transposition")


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def aggregate_runs(rows: list[dict], *, config: Path = DEFAULT_CONFIG) -> list[dict]:
    """Check completeness against the runner's protocol, independently of dataset size."""
    schedule = {run.run_id: run for run in load_protocol(config).test_runs}
    found = {row["run_id"] for row in rows}
    if len(found) != len(rows) or found != schedule.keys():
        raise ValueError(f"Expected {len(schedule)} unique E1–E4 runs. "
                         f"Missing {len(schedule.keys() - found)}, unexpected {len(found - schedule.keys())}.")
    cohorts = {}
    for row in rows:
        run = schedule[row["run_id"]]
        noise = run.noise
        expected = (run.experiment_id, run.model_id, noise.noise_type if noise else "clean",
                    str(noise.seed) if noise else "", str(noise.target_rate) if noise and noise.target_rate is not None
                    else ("" if noise else "0"), str(noise.target_k) if noise and noise.target_k else "")
        if tuple(row[k] for k in ("experiment_id", "model_id", "noise_type", "seed", "rate", "fixed_k")) != expected:
            raise ValueError(f"Inconsistent condition for {run.run_id}")
        n = int(row["n_queries"])
        if n < 1 or cohorts.setdefault(run.query_set, n) != n:
            raise ValueError(f"Invalid query count for {run.run_id}")
        if not 0 <= float(row["baseline_MAP"]) <= 1:
            raise ValueError(f"Invalid baseline for {run.run_id}")
    groups = defaultdict(list)
    for row in rows:
        key = tuple(row[field] for field in ("experiment_id", "model_id", "noise_type", "rate", "fixed_k"))
        groups[key].append(row)

    aggregates = []
    for (experiment, model, noise, rate, fixed_k), runs in sorted(groups.items()):
        baseline = float(runs[0]["baseline_MAP"])
        n_queries = int(runs[0]["n_queries"])
        if any(float(row["baseline_MAP"]) != baseline or int(row["n_queries"]) != n_queries for row in runs):
            raise ValueError(f"mixed query cohorts in {experiment}/{model}")
        summary = {
            "experiment_id": experiment, "model_id": model, "model": MODELS[model],
            "noise_type": noise, "rate": rate, "fixed_k": fixed_k, "n_queries": n_queries,
            "n_runs": len(runs), "baseline_MAP": baseline,
        }
        for metric in METRICS:
            values = [float(row[metric]) for row in runs]
            if any(not 0 <= value <= 1 for value in values):
                raise ValueError(f"invalid {metric} in {experiment}/{model}")
            summary[f"{metric}_mean"] = fmean(values)
            summary[f"{metric}_std"] = stdev(values) if len(values) > 1 else None
        drop = baseline - summary["MAP_mean"]
        if not math.isclose(drop, fmean(float(row["drop"]) for row in runs), abs_tol=1e-12):
            raise ValueError(f"inconsistent MAP drop in {experiment}/{model}")
        summary["MAP_drop"] = drop
        summary["MAP_drop_relative_pct"] = 100 * drop / baseline if baseline else None
        aggregates.append(summary)
    return aggregates


def index_tables(tune_dir: Path, selected: dict) -> list[dict]:
    configs = {
        (cfg["analyzer"]["kind"], cfg["analyzer"]["min_df"], cfg["analyzer"]["max_df_ratio"])
        for cfg in selected.values()
    }
    rows = []
    for path in sorted((tune_dir / "indexes").glob("*/index_stats.csv")):
        row, = read_csv(path)
        vocab = json.loads((path.parent / f'vocabulary_{row["analyzer"]}_stats.json').read_bytes())
        config = vocab.pop("analyzer")
        key = (config["kind"], config["min_df"], config["max_df_ratio"])
        if key in configs:
            rows.append({**row, "min_df": config["min_df"], "max_df_ratio": config["max_df_ratio"],
                         **vocab, "size_MiB": int(row["bytes"]) / 2**20})
    if len(rows) != len(configs):
        raise ValueError("selected index or vocabulary stats are missing")
    return rows


def _plot(figures: Path, aggregates: list[dict], baselines: list[dict], indexes: list[dict]) -> None:
    def save(fig, name):
        fig.savefig(figures / f"{name}.png", dpi=180)
        plt.close(fig)

    lookup = {(r["experiment_id"], r["model_id"], r["noise_type"], r["rate"] or r["fixed_k"]): r
              for r in aggregates}
    n = baselines[0]["n_queries"]
    with plt.rc_context({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False}):
        fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
        for (model, label), color in zip(MODELS.items(), COLORS, strict=True):
            values = [lookup["E1", model, "clean", "0"]] + [
                lookup["E2", model, "mixed", str(rate)] for rate in (0.1, 0.2, 0.3, 0.5)
            ]
            ax.errorbar([0, 10, 20, 30, 50], [v["MAP_mean"] for v in values],
                        yerr=[v["MAP_std"] or 0 for v in values], label=label,
                        color=color, marker="o", capsize=3)
        ax.set(title=f"E1–E2 · Mixed spelling noise (n={n})", xlabel="Target token edit rate (%)",
               ylabel="MAP", xticks=[0, 10, 20, 30, 50])
        ax.grid(axis="y", alpha=0.23)
        ax.legend(title="Mean ± sample SD · 5 seeds for E2", frameon=False)
        save(fig, "mixed_rate_map")

        for experiment, levels, xlabel, filename in (
            ("E3", OPERATIONS, "Edit operation at 20% target rate", "error_type_drop"),
            ("E4", ("1", "2"), "Edited tokens per query", "fixed_edits_drop"),
        ):
            fig, ax = plt.subplots(figsize=(8.5, 4.5), layout="constrained")
            for i, ((model, label), color) in enumerate(zip(MODELS.items(), COLORS, strict=True)):
                values = [lookup[experiment, model, level, "0.2"] if experiment == "E3"
                          else lookup[experiment, model, "mixed", level] for level in levels]
                ax.bar([x + (i - 1.5) * 0.19 for x in range(len(levels))],
                       [100 * v["MAP_drop"] for v in values], 0.18,
                       yerr=[100 * v["MAP_std"] for v in values], capsize=2, label=label, color=color)
            cohort = values[0]["n_queries"]
            ax.set(title=f"{experiment} · MAP decrease from paired clean baseline (n={cohort})",
                   xlabel=xlabel, ylabel="MAP decrease (percentage points)",
                   xticks=range(len(levels)), xticklabels=levels)
            ax.axhline(0, color="#444444", linewidth=0.8)
            ax.grid(axis="y", alpha=0.23)
            ax.legend(title="Mean ± sample SD · 5 seeds", frameon=False, ncols=4,
                      loc="upper center", bbox_to_anchor=(0.5, -0.17))
            save(fig, filename)

        fig, axes = plt.subplots(1, 2, figsize=(8, 4), layout="constrained")
        labels = [f'{row["analyzer"]} (DF ≥ {row["min_df"]})' for row in indexes]
        for ax, values, title, ylabel in (
            (axes[0], [row["size_MiB"] for row in indexes], "Index storage", "MiB"),
            (axes[1], [float(row["build_seconds"]) for row in indexes], "Index build", "Seconds"),
        ):
            bars = ax.bar(labels, values, color="#0072B2", width=0.55)
            ax.bar_label(bars, fmt="%.2f", padding=3)
            ax.set(title=title, ylabel=ylabel, ylim=(0, max(values) * 1.2))
        save(fig, "index_cost")

        fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
        positions = range(len(baselines))
        for offset, key, label, color in (
            (-0.19, "latency_ms_median", "Median", "#0072B2"),
            (0.19, "latency_ms_p95", "P95", "#D55E00"),
        ):
            ax.bar([i + offset for i in positions], [float(row[key]) for row in baselines], 0.36,
                   label=label, color=color)
        ax.set(title=f"E1 · Clean-query latency (n={n})", ylabel="Milliseconds per query",
               xticks=positions, xticklabels=[MODELS[row["model_id"]] for row in baselines])
        ax.legend(frameon=False)
        save(fig, "query_latency")


def analyze_results(
    run: Path, data: Path, stats: Path, output: Path, *, rate: float = 0.2,
    seed: int = 42, case_count: int = 3, config: Path = DEFAULT_CONFIG,
) -> None:
    if output.exists():
        raise FileExistsError(f"{output} already exists")
    evaluation = run / "E1-E4"
    rows = read_csv(evaluation / "metrics" / "summary.csv")
    aggregates = aggregate_runs(rows, config=config)
    baselines = sorted((r for r in rows if r["experiment_id"] == "E1"), key=lambda row: row["model_id"])
    tune_dir = run / "E0"
    selection = (tune_dir / "selected_config.yaml").read_bytes()
    selected = yaml.safe_load(selection)["models"]
    hashes = {}
    for name in FILES:
        with (data / name).open("rb") as stream:
            hashes[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    manifests = evaluation / "manifests"
    if manifests.is_dir():
        for row in rows:
            record = json.loads((manifests / (row["run_id"] + ".json")).read_bytes())
            if record["data_sha256"] != hashes or record["run_id"] != row["run_id"]:
                raise ValueError(f"Dataset or run mismatch: {row['run_id']}")
            if record["selected_config_sha256"] != hashlib.sha256(selection).hexdigest():
                raise ValueError("The selected E0 configuration does not match this evaluation")
    stats_rows = read_csv(stats)
    stats_map = {r["metric"]: r["value"] for r in stats_rows}
    indexes = index_tables(tune_dir, selected)
    if any(int(r["documents"]) != int(stats_map["documents.count"]) for r in indexes):
        raise ValueError("Document count mismatch. Check --dataset-stats")
    if int(stats_map["splits.test.queries"]) != int(baselines[0]["n_queries"]) + int(baselines[0]["excluded_queries"]):
        raise ValueError("Test query count mismatch. Check --dataset-stats")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        staged = Path(temporary) / "analysis"
        figures = staged / "figures"
        figures.mkdir(parents=True)
        write_csv(staged / "aggregate.csv", aggregates)
        write_csv(staged / "baseline.csv", baselines)
        write_csv(staged / "tuning.csv", read_csv(tune_dir / "tuning.csv"))
        write_csv(staged / "index_cost.csv", indexes)
        write_csv(staged / "dataset_stats.csv", stats_rows)
        write_cases(evaluation, data, tune_dir, selected, staged, rate=rate, seed=seed, case_count=case_count)
        _plot(figures, aggregates, baselines, indexes)
        staged.rename(output)


def resolve_experiment_run(
    dataset: str,
    explicit_run: Path | None = None,
) -> Path:
    """Resolve an experiment directory without guessing between runs."""

    def is_run(path: Path) -> bool:
        return (
            (path / "E0" / "selected_config.yaml").is_file()
            and (path / "E1-E4" / "metrics" / "summary.csv").is_file()
            and (path / "E1-E4" / "runs").is_dir()
        )

    if explicit_run is not None:
        if not is_run(explicit_run):
            raise ValueError(
                f"Invalid experiment directory: {explicit_run}. "
                "Expected E0/selected_config.yaml, "
                "E1-E4/metrics/summary.csv and E1-E4/runs/."
            )
        return explicit_run

    root = PROCESSED_ROOT / dataset

    if not root.is_dir():
        raise FileNotFoundError(
            f"Missing experiment root: {root}. "
            "Run the experiments or specify --run."
        )

    candidates = []

    if is_run(root):
        candidates.append(root)

    candidates.extend(
        path for path in sorted(root.iterdir())
        if path.is_dir() and is_run(path)
    )

    if not candidates:
        raise FileNotFoundError(
            f"No experiment run found under {root}. "
            "Run tuning and experiments first or specify --run."
        )

    if len(candidates) > 1:
        paths = ", ".join(str(path) for path in candidates)
        raise ValueError(
            f"Multiple experiment runs found: {paths}. "
            "Specify the desired directory with --run."
        )

    return candidates[0]


def resolve_dataset_stats(
    dataset: str,
    run: Path,
    explicit_stats: Path | None = None,
) -> Path:
    """Prefer statistics saved with the selected experiment."""

    if explicit_stats is not None:
        if not explicit_stats.is_file():
            raise FileNotFoundError(
                f"Missing dataset statistics: {explicit_stats}"
            )
        return explicit_stats

    candidates = (
        run / "dataset_stats.csv",
        PROCESSED_ROOT / dataset / "dataset_stats.csv",
    )

    for path in candidates:
        if path.is_file():
            return path

    raise FileNotFoundError(
        f"Missing statistics for {dataset}. "
        f"Run python -m src.dataset_stats --dataset {dataset} "
        "or specify --dataset-stats."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=DATASET_PATHS, help="Default: scifact")
    parser.add_argument("--run", type=Path, help="Experiment directory. Auto-detect a unique run when omitted.")
    parser.add_argument("--data", type=Path, help="Raw dataset directory")
    parser.add_argument("--dataset-stats", type=Path)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, required=True, help="New output directory")
    parser.add_argument("--seed", type=int, default=42, choices=range(42, 47), help="Case selection only")
    parser.add_argument("--rate", type=float, default=0.2, choices=(0.1, 0.2, 0.3, 0.5),
                        help="E2 mixed rate for cases only")
    parser.add_argument("--case-count", type=int, default=3, help="Maximum cases per group")
    args = parser.parse_args()
    try:
        name, data = resolve_dataset(args.dataset, args.data)
        run = resolve_experiment_run(name, args.run)
        stats = resolve_dataset_stats(name, run, args.dataset_stats)
        analyze_results(run, data, stats, args.output, seed=args.seed, rate=args.rate,
                        case_count=args.case_count, config=args.config)
    except (OSError, ValueError, KeyError, csv.Error, yaml.YAMLError) as error:
        parser.exit(1, f"Analysis failed: {error}\n")
    print(args.output)


if __name__ == "__main__":
    main()
