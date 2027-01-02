import argparse
import csv
import hashlib
import json
import re
from tempfile import TemporaryDirectory
from datetime import datetime
from collections import Counter
from pathlib import Path
from statistics import fmean
from tarfile import TarError, open as open_tar
from urllib.request import urlopen

import yaml

from .data_loader import Dataset, Document
from .evaluation import evaluate
from .experiments import MODELS
from .inverted_index import build_index
from .preprocessing import AnalyzerConfig
from .retrieval import search

SOURCE = "https://ir.dcs.gla.ac.uk/resources/test_collections/cran/"
DEFAULT_ARCHIVE = Path("data/raw/cranfield/cran.tar.gz")
DEFAULT_SELECTION = Path("results/scifact/selected_config.yaml")
MEMBERS = ("cran.all.1400", "cran.qry", "cranqrel")


# Snapshot of the four SciFact E0 winners in results/cranfield/manifest.json.
# Used only when the saved SciFact E0 YAML is unavailable and --selection was omitted.
FROZEN_MODELS = {'M1': {'analyzer': {'kind': 'word', 'max_df_ratio': 1, 'min_df': 1},
        'b': None,
        'candidate_id': 'M1-df1',
        'k1': None,
        'model_id': 'M1',
        'scorer': 'vsm'},
 'M2': {'analyzer': {'kind': 'word', 'max_df_ratio': 1, 'min_df': 1},
        'b': 0.75,
        'candidate_id': 'M2-df1-k1-1.5-b-0.75',
        'k1': 1.5,
        'model_id': 'M2',
        'scorer': 'bm25'},
 'M3': {'analyzer': {'kind': 'char', 'max_df_ratio': 1, 'min_df': 1},
        'b': None,
        'candidate_id': 'M3-df1',
        'k1': None,
        'model_id': 'M3',
        'scorer': 'vsm'},
 'M4': {'analyzer': {'kind': 'char', 'max_df_ratio': 1, 'min_df': 1},
        'b': 0.5,
        'candidate_id': 'M4-df1-k1-1.2-b-0.5',
        'k1': 1.2,
        'model_id': 'M4',
        'scorer': 'bm25'}}


def _selection(path: Path | None) -> tuple[bytes, str]:
    if path is None and DEFAULT_SELECTION.is_file():
        path = DEFAULT_SELECTION
    if path is not None:
        return path.read_bytes(), path.name
    snapshot = {"split": "train", "models": FROZEN_MODELS}
    return json.dumps(snapshot, sort_keys=True).encode(), "embedded SciFact E0 snapshot"


def _read_records(text: str) -> dict[str, dict[str, str]]:
    records = {}
    for record in re.split(r"(?m)^\.I[ \t]+", text)[1:]:
        header, _, body = record.partition("\n")
        record_id = str(int(header.strip()))
        if record_id in records:
            raise ValueError(f"duplicate Cranfield record {record_id}")
        pieces = re.split(r"(?m)^\.([TAWB])[ \t]*\r?$", body)
        records[record_id] = {tag: field.strip() for tag, field in zip(pieces[1::2], pieces[2::2], strict=True)}
    return records


def load_cranfield(path: Path) -> tuple[Dataset, dict]:
    with path.open("rb") as stream:
        archive_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    contents = {}
    with open_tar(path, "r:*") as archive:
        for entry in archive.getmembers():
            name = Path(entry.name).name
            if name in MEMBERS and entry.isfile():
                if name in contents:
                    raise ValueError(f"duplicate archive member: {name}")
                with archive.extractfile(entry) as stream:
                    contents[name] = stream.read()
    if set(contents) != set(MEMBERS):
        raise ValueError(f"Cranfield archive must contain {', '.join(MEMBERS)}")
    records = _read_records(contents["cran.all.1400"].decode("utf-8"))
    corpus = {doc_id: Document(fields.get("T", ""), fields.get("W", "")) for doc_id, fields in records.items()}
    # Glasgow's .I query labels differ from cranqrel IDs, which follow file order.
    query_records = _read_records(contents["cran.qry"].decode("utf-8"))
    queries = {str(i): fields.get("W", "") for i, fields in enumerate(query_records.values(), 1)}
    if len(corpus) != 1400 or len(queries) != 225 or any(not q for q in queries.values()):
        raise ValueError("expected 1,400 Cranfield documents and 225 nonempty queries")
    empty_doc_ids = sorted(doc_id for doc_id, doc in corpus.items() if not doc.content.strip())
    qrels: dict[str, dict[str, int]] = {qid: {} for qid in queries}
    scores: Counter[int] = Counter()
    for number, line in enumerate(contents["cranqrel"].decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        qid, doc_id, grade = (int(value) for value in line.split())
        qid, doc_id = str(qid), str(doc_id)
        if qid not in queries or doc_id not in corpus or grade not in {-1, 1, 2, 3, 4}:
            raise ValueError(f"invalid Cranfield judgment at line {number}")
        if doc_id in qrels[qid]:
            raise ValueError(f"duplicate Cranfield judgment at line {number}")
        qrels[qid][doc_id] = grade
        scores[grade] += 1
    if scores != {-1: 225, 1: 128, 2: 387, 3: 734, 4: 363}:
        raise ValueError(f"unexpected Cranfield judgment counts: {dict(scores)}")
    manifest = {
        "dataset": "Cranfield 1400", "source": SOURCE,
        "archive_sha256": archive_hash, "documents_sha256": hashlib.sha256(contents[MEMBERS[0]]).hexdigest(),
        "member_sha256": {name: hashlib.sha256(raw).hexdigest() for name, raw in contents.items()},
        "documents": len(corpus), "queries": len(queries), "qrel_counts_by_grade": dict(sorted(scores.items())),
        "empty_document_ids": empty_doc_ids,
    }
    return Dataset(corpus, queries, qrels), manifest


def f1(precision: float, recall: float) -> float:
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def _write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(archive: Path, selection: Path | None, output: Path) -> None:
    if output.exists():
        raise FileExistsError(f"output already exists: {output}")
    dataset, manifest = load_cranfield(archive)
    selection_bytes, origin = _selection(selection)
    config = yaml.safe_load(selection_bytes)
    if config["split"] != "train" or set(config["models"]) != set(MODELS):
        raise ValueError("expected the frozen E0 train selection for M1–M4")
    indexes = {}
    per_query = []
    summaries = []
    for model, (scorer, kind) in MODELS.items():
        candidate = config["models"][model]
        analyzer = AnalyzerConfig(**candidate["analyzer"])
        if candidate["scorer"] != scorer or analyzer.kind != kind:
            raise ValueError(f"invalid scorer or analyzer for {model}")
        if analyzer not in indexes:
            indexes[analyzer], _ = build_index(
                dataset.corpus, analyzer, corpus_sha256=manifest["documents_sha256"]
            )
        kwargs = {"k1": candidate["k1"], "b": candidate["b"]} if scorer == "bm25" else {}
        rankings = {
            qid: [hit.doc_id for hit in search(query, scorer, indexes[analyzer], **kwargs)]
            for qid, query in dataset.queries.items()
        }
        result = evaluate(rankings, dataset.qrels, k=10)
        rows = []
        for qid, metrics in result.per_query.items():
            relevant = {doc_id for doc_id, grade in dataset.qrels[qid].items() if grade > 0}
            hits = rankings[qid]
            matched = len(relevant.intersection(hits))
            precision = matched / len(hits) if hits else 0.0
            recall = matched / len(relevant)
            rows.append({
                "model_id": model, "qid": qid, "AP": metrics.ap,
                "P": precision, "R": recall, "F1": f1(precision, recall),
                "P@10": metrics.precision_at_k, "R@10": metrics.recall_at_k,
                "F1@10": f1(metrics.precision_at_k, metrics.recall_at_k),
            })
        per_query.extend(rows)
        summaries.append({
            "model_id": model, "scorer": scorer, "analyzer": kind,
            "n_queries": result.n_queries, "excluded_queries": result.excluded_query_count, "MAP": result.mean_ap,
            **{metric: fmean(row[metric] for row in rows) for metric in ("P", "R", "F1", "P@10", "R@10", "F1@10")},
        })
    manifest.update({
        "selection_source": origin,
        "selection_sha256": hashlib.sha256(selection_bytes).hexdigest(),
        "models": config["models"], "relevance": "grade > 0", "aggregation": "macro over included queries",
        "MAP_ranking": "all positive finite hits",
        "P_R_F1_set": "all positive finite hits; P@10, R@10, F1@10 also reported",
    })
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / "results"
        staged.mkdir()
        _write_csv(staged / "summary.csv", summaries)
        _write_csv(staged / "per_query.csv", per_query)
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if output.exists():
            raise FileExistsError(f"output already exists: {output}")
        staged.rename(output)


def _download(archive: Path) -> None:
    archive.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=archive.parent) as temp:
        staged = Path(temp) / "cran.tar.gz"
        with urlopen(SOURCE + "cran.tar.gz", timeout=60) as response:
            staged.write_bytes(response.read())
        load_cranfield(staged)
        if archive.exists():
            raise FileExistsError(archive)
        staged.rename(archive)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--selection", type=Path, help="Explicit E0 YAML. Default: results/scifact/selected_config.yaml or embedded SciFact winners")
    parser.add_argument("--output", type=Path, help="New directory (default: results/cranfield-<timestamp>)")
    parser.add_argument("--download", action="store_true", help="Fetch missing Glasgow archive")
    parser.add_argument("--validate-only", action="store_true", help="Check archive without running retrieval")
    args = parser.parse_args()
    try:
        if args.download and not args.archive.exists():
            _download(args.archive)
        if args.validate_only:
            _, metadata = load_cranfield(args.archive)
            print(json.dumps(metadata, indent=2))
            return
        output = args.output or Path("results") / datetime.now().strftime("cranfield-%Y%m%d-%H%M%S-%f")
        run(args.archive, args.selection, output)
        print(output / "summary.csv")
    except (OSError, ValueError, TypeError, TarError, KeyError, yaml.YAMLError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
