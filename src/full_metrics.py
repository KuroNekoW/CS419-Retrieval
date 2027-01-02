from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math

from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, stdev
from tempfile import TemporaryDirectory

from .data_loader import load_splits
from .evaluation import evaluate


DATASETS = ("scifact", "ngulieu")

EXPECTED_RUNS = {
    "E1": 4,
    "E2": 80,
    "E3": 80,
    "E4": 40,
}

METRICS = (
    "MAP",
    "P",
    "R",
    "F1",
    "P@5",
    "P@10",
    "Recall@10",
    "F1@10",
    "nDCG@10",
    "no_result_rate",
)

DATA_FILES = (
    "corpus.jsonl",
    "queries.jsonl",
    "qrels/train.tsv",
    "qrels/test.tsv",
)


def sha256_file(path: Path) -> str:
    """Calculate SHA-256 without loading the entire file into memory."""

    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"No rows available for {path}")

    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=list(rows[0]),
        )
        writer.writeheader()
        writer.writerows(rows)


def calculate_f1(precision: float, recall: float) -> float:
    """Calculate harmonic mean for one query."""

    if precision + recall == 0:
        return 0.0

    return 2 * precision * recall / (precision + recall)


def validate_run_summary(rows: list[dict]) -> None:
    """Verify the complete E1-E4 experiment schedule."""

    expected_total = sum(EXPECTED_RUNS.values())

    if len(rows) != expected_total:
        raise ValueError(
            f"Expected {expected_total} runs, found {len(rows)}"
        )

    run_ids = [row["run_id"] for row in rows]

    if len(set(run_ids)) != len(run_ids):
        raise ValueError("Duplicate run IDs detected")

    counts = Counter(row["experiment_id"] for row in rows)

    if counts != EXPECTED_RUNS:
        raise ValueError(
            f"Invalid experiment counts: {dict(counts)}"
        )

    for row in rows:
        run_id = row["run_id"]

        if not run_id or Path(run_id).name != run_id:
            raise ValueError(f"Invalid run ID: {run_id!r}")

        if "/" in run_id or "\\" in run_id:
            raise ValueError(f"Invalid run ID: {run_id!r}")


def read_rankings(
    path: Path,
    corpus_ids: set[str],
) -> dict[str, list[str]]:
    """Read and validate complete ordered rankings."""

    rankings = {}

    with path.open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):

            if not line.strip():
                raise ValueError(
                    f"{path}: empty line at {line_number}"
                )

            record = json.loads(line)

            qid = record["qid"]
            hits = record["ranking"]

            if qid in rankings:
                raise ValueError(
                    f"{path}: duplicate query {qid}"
                )

            if not isinstance(hits, list):
                raise ValueError(
                    f"{path}: ranking must be a list"
                )

            documents = []
            seen = set()
            previous_score = math.inf

            for expected_rank, hit in enumerate(hits, 1):
                doc_id = hit["doc_id"]
                score = float(hit["score"])
                rank = hit["rank"]

                if doc_id not in corpus_ids:
                    raise ValueError(
                        f"{path}: unknown document {doc_id}"
                    )

                if doc_id in seen:
                    raise ValueError(
                        f"{path}: duplicate document {doc_id}"
                    )

                if rank != expected_rank:
                    raise ValueError(
                        f"{path}: invalid rank for {qid}"
                    )

                if not math.isfinite(score) or score <= 0:
                    raise ValueError(
                        f"{path}: invalid score for {doc_id}"
                    )

                if score > previous_score:
                    raise ValueError(
                        f"{path}: incorrect ranking order for {qid}"
                    )

                documents.append(doc_id)
                seen.add(doc_id)
                previous_score = score

            rankings[qid] = documents

    return rankings


def validate_manifest(
    manifest_path: Path,
    ranking_path: Path,
    run_id: str,
    data_hashes: dict[str, str],
) -> dict:
    """Check that rankings belong to the current dataset."""

    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8-sig")
    )

    if manifest["run_id"] != run_id:
        raise ValueError(f"Run ID mismatch: {run_id}")

    if manifest["data_sha256"] != data_hashes:
        raise ValueError(
            f"Dataset SHA-256 mismatch: {run_id}"
        )

    if manifest["ranking_sha256"] != sha256_file(ranking_path):
        raise ValueError(
            f"Ranking SHA-256 mismatch: {run_id}"
        )

    if manifest.get("split") != "test":
        raise ValueError(
            f"Expected test split: {run_id}"
        )

    if "top_k" not in manifest or manifest["top_k"] is not None:
        raise ValueError(
            f"Full ranking required: {run_id}"
        )

    if manifest["metric_cutoff"] != 10:
        raise ValueError(
            f"Expected metric cutoff 10: {run_id}"
        )

    return manifest


def calculate_query_metrics(
    ranking: list[str],
    relevant: set[str],
) -> dict:
    """Compute full-ranking Precision, Recall and F1."""

    retrieved = len(ranking)
    relevant_count = len(relevant)

    if relevant_count == 0:
        raise ValueError("Query has no relevant documents")

    matched = len(relevant.intersection(ranking))

    precision = (
        matched / retrieved
        if retrieved
        else 0.0
    )

    recall = matched / relevant_count

    f1 = calculate_f1(precision, recall)

    matched_at_10 = len(
        relevant.intersection(ranking[:10])
    )

    precision_at_10 = matched_at_10 / 10
    recall_at_10 = matched_at_10 / relevant_count

    f1_at_10 = calculate_f1(
        precision_at_10,
        recall_at_10,
    )

    return {
        "retrieved": retrieved,
        "relevant": relevant_count,
        "TP": matched,
        "FP": retrieved - matched,
        "FN": relevant_count - matched,
        "P": precision,
        "R": recall,
        "F1": f1,
        "F1@10": f1_at_10,
    }


def build_aggregate(rows: list[dict]) -> list[dict]:
    """Aggregate repeated experiments across random seeds."""

    group_fields = (
        "experiment_id",
        "model_id",
        "model",
        "analyzer",
        "noise_type",
        "rate",
        "fixed_k",
    )

    groups = defaultdict(list)

    for row in rows:
        key = tuple(row[field] for field in group_fields)
        groups[key].append(row)

    if len(groups) != 44:
        raise ValueError(
            f"Expected 44 experiment groups, found {len(groups)}"
        )

    output = []

    for key, group in sorted(groups.items()):
        record = dict(zip(group_fields, key))

        expected_count = 1 if key[0] == "E1" else 5

        if len(group) != expected_count:
            raise ValueError(
                f"Unexpected number of runs for {key}"
            )

        if key[0] != "E1":
            seeds = {int(row["seed"]) for row in group}

            if seeds != {42, 43, 44, 45, 46}:
                raise ValueError(
                    f"Invalid seed set for {key}"
                )

        record["n_runs"] = len(group)
        record["n_queries"] = int(group[0]["n_queries"])

        for metric in METRICS:
            values = [
                float(row[metric])
                for row in group
            ]

            record[f"{metric}_mean"] = fmean(values)

            record[f"{metric}_std"] = (
                stdev(values)
                if len(values) > 1
                else None
            )

        output.append(record)

    return output


def analyze_full_metrics(
    dataset: str,
    run: Path,
    output: Path,
) -> None:
    """Compute supplementary metrics without rerunning retrieval."""

    if dataset not in DATASETS:
        raise ValueError(f"Unsupported dataset: {dataset}")

    if output.exists():
        raise FileExistsError(
            f"Output already exists: {output}"
        )

    raw = Path("data/raw") / dataset
    evaluation_dir = run / "E1-E4"

    summary_path = evaluation_dir / "metrics/summary.csv"

    if not summary_path.is_file():
        raise FileNotFoundError(summary_path)

    original_rows = read_csv(summary_path)
    validate_run_summary(original_rows)

    print(f"Dataset: {dataset}")
    print(f"Experiment directory: {evaluation_dir}")
    print(f"Runs: {len(original_rows)}")

    splits = load_splits(
        raw,
        strict=(dataset == "ngulieu"),
    )

    test = splits["test"]

    corpus_ids = set(test.corpus)

    data_hashes = {
        name: sha256_file(raw / name)
        for name in DATA_FILES
    }

    per_query_rows = []
    summary_rows = []

    for index, original in enumerate(original_rows, 1):
        run_id = original["run_id"]

        ranking_path = (
            evaluation_dir
            / "runs"
            / f"{run_id}.jsonl"
        )

        manifest_path = (
            evaluation_dir
            / "manifests"
            / f"{run_id}.json"
        )

        manifest = validate_manifest(
            manifest_path,
            ranking_path,
            run_id,
            data_hashes,
        )

        rankings = read_rankings(
            ranking_path,
            corpus_ids,
        )

        excluded = set(
            manifest.get("excluded_query_ids", [])
        )

        if not excluded.issubset(test.queries):
            raise ValueError(
                f"Unknown excluded queries: {run_id}"
            )

        expected_queries = set(test.queries) - excluded

        if set(rankings) != expected_queries:
            raise ValueError(
                f"Query cohort mismatch: {run_id}"
            )

        if len(rankings) != int(original["n_queries"]):
            raise ValueError(
                f"Query count mismatch: {run_id}"
            )

        qrels = {
            qid: test.qrels[qid]
            for qid in rankings
        }

        result = evaluate(
            rankings,
            qrels,
            k=10,
        )

        if result.n_queries != len(rankings):
            raise ValueError(
                f"Unexpected excluded queries: {run_id}"
            )

        # Verify consistency with existing metrics
        existing_metrics = {
            "MAP": result.mean_ap,
            "P@5": result.mean_precision_at_5,
            "P@10": result.mean_precision_at_k,
            "Recall@10": result.mean_recall_at_k,
            "nDCG@10": result.mean_ndcg_at_k,
            "no_result_rate": result.no_result_rate,
        }

        for name, value in existing_metrics.items():
            if value is None or not math.isclose(
                value,
                float(original[name]),
                rel_tol=1e-9,
                abs_tol=1e-10,
            ):
                raise ValueError(
                    f"{name} mismatch: {run_id}"
                )

        query_metrics = []

        for qid, metrics in result.per_query.items():
            relevant = {
                doc_id
                for doc_id, score in qrels[qid].items()
                if score > 0
            }

            extra = calculate_query_metrics(
                rankings[qid],
                relevant,
            )

            query_metrics.append(extra)

            per_query_rows.append({
                "run_id": run_id,
                "experiment_id": original["experiment_id"],
                "model_id": original["model_id"],
                "qid": qid,
                "original_query": test.queries[qid],
                "AP": metrics.ap,
                **extra,
                "P@5": metrics.precision_at_5,
                "P@10": metrics.precision_at_k,
                "Recall@10": metrics.recall_at_k,
                "nDCG@10": metrics.ndcg_at_k,
                "no_results": metrics.no_results,
            })

        row = dict(original)

        for metric in ("P", "R", "F1", "F1@10"):
            row[metric] = fmean(
                item[metric]
                for item in query_metrics
            )

        row["avg_retrieved"] = fmean(
            item["retrieved"]
            for item in query_metrics
        )

        row["avg_relevant"] = fmean(
            item["relevant"]
            for item in query_metrics
        )

        summary_rows.append(row)

        if index % 20 == 0 or index == len(original_rows):
            print(
                f"Processed {index}/{len(original_rows)} runs"
            )

    aggregate_rows = build_aggregate(summary_rows)

    baseline_rows = [
        row
        for row in summary_rows
        if row["experiment_id"] == "E1"
    ]

    if len(baseline_rows) != 4:
        raise ValueError("Expected four baseline models")

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Write results only after all validation checks pass
    with TemporaryDirectory(dir=output.parent) as temporary:
        staged = Path(temporary) / "full_metrics"
        staged.mkdir()

        write_csv(
            staged / "per_query.csv",
            per_query_rows,
        )

        write_csv(
            staged / "summary.csv",
            summary_rows,
        )

        write_csv(
            staged / "aggregate.csv",
            aggregate_rows,
        )

        write_csv(
            staged / "baseline.csv",
            baseline_rows,
        )

        metadata = {
            "dataset": dataset,
            "documents": len(test.corpus),
            "test_queries": len(test.queries),
            "experiment_runs": len(summary_rows),
            "aggregate_groups": len(aggregate_rows),
            "per_query_rows": len(per_query_rows),
            "data_sha256": data_hashes,
            "full_ranking": True,
            "metric_cutoff": 10,
            "averaging": "macro-average over queries",
            "f1_definition": (
                "Mean of per-query F1 scores"
            ),
            "ranking_source": str(evaluation_dir / "runs"),
            "existing_metrics_verified": True,
        }

        (staged / "manifest.json").write_text(
            json.dumps(
                metadata,
                ensure_ascii=False,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )

        staged.rename(output)

    print("\nFull metrics completed successfully.")
    print(f"Runs: {len(summary_rows)}")
    print(f"Aggregate groups: {len(aggregate_rows)}")
    print(f"Per-query rows: {len(per_query_rows)}")
    print(f"Output: {output}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Compute full-ranking Precision, Recall, F1 "
            "and F1@10 from saved E1-E4 rankings."
        )
    )

    parser.add_argument(
        "--dataset",
        choices=DATASETS,
        required=True,
    )

    parser.add_argument(
        "--run",
        type=Path,
        required=True,
        help="Directory containing E0 and E1-E4",
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="New output directory",
    )

    args = parser.parse_args()

    try:
        analyze_full_metrics(
            dataset=args.dataset,
            run=args.run,
            output=args.output,
        )
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(
            1,
            f"Full metrics failed: {error}\n",
        )


if __name__ == "__main__":
    main()