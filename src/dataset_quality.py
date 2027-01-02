"""Read-only quality audit for the CS419 English BEIR-style collections.

Run from the repository root: python -m src.dataset_quality --dataset ngulieu
Add --strict for the custom collection. Exact duplicates, copied sentences
and any E4 exclusions are errors. Similarity candidates require review.
--require-checksums and --fail-on-warning remain independent options.
Exit codes: 0 success (including warnings), 1 data errors, 2 usage or output
failure, 3 warnings with --fail-on-warning. Reports never replace existing runs.

Document similarity uses unique word trigrams of the body. Query similarity
uses unique words. Both use Jaccard, not semantic similarity. Exact matches
compare ordered normalized tokens. Word OOV uses the entire unfiltered corpus
(title + body). Only test queries with a positive qrel are evaluable for E4.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean, median
from tempfile import TemporaryDirectory

from .data_loader import DATASET_PATHS, FILES, NGULIEU_PATH, load_splits, resolve_dataset
from .noise_generator import eligible_token_count
from .preprocessing import tokenize


@dataclass(frozen=True)
class Limits:
    document_min: int = 100
    document_max: int = 200
    query_min: int = 5
    query_max: int = 20
    document_similarity: float = 0.80
    query_similarity: float = 0.80
    max_oov: float = 0.30
    max_relevant: int = 5
    topic_ratio: float = 2.0

    def __post_init__(self):
        if not (1 <= self.document_min <= self.document_max and
                1 <= self.query_min <= self.query_max and self.max_relevant >= 1):
            raise ValueError("Invalid length bounds or relevant-document limit")
        if not (0 < self.document_similarity <= 1 and 0 < self.query_similarity <= 1
                and 0 <= self.max_oov <= 1 and 1 <= self.topic_ratio < float("inf")):
            raise ValueError("Invalid similarity, OOV or topic ratio threshold")


def distribution(values):
    values = list(values)
    if not values:
        return {"count": 0}
    return {"count": len(values), "min": min(values), "median": median(values),
            "mean": fmean(values), "max": max(values)}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def topics(path):
    """The existing loader validates IDs. Read optional metadata separately."""
    result = {}
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            row = json.loads(line)
            metadata = row.get("metadata")
            value = metadata.get("topic") if isinstance(metadata, dict) else None
            if not value:
                value = row.get("topic")
            result[row["_id"]] = value.strip() if isinstance(value, str) else ""
    return result


def similar_pairs(records, size, threshold):
    """Exact Jaccard over candidate pairs sharing at least one feature."""
    postings = defaultdict(list)
    lengths = {}
    for key in sorted(records):
        words = records[key]
        if not words:
            continue
        n = min(size, len(words))
        features = {tuple(words[i:i+n]) for i in range(len(words) - n + 1)}
        common = Counter()
        for feature in features:
            common.update(postings[feature])
            postings[feature].append(key)
        lengths[key] = len(features)
        for previous in sorted(common):
            hits = common[previous]
            score = hits / (lengths[previous] + lengths[key] - hits)
            if score >= threshold:
                yield previous, key, score, words == records[previous]


def verify_manifest(path, report, flag, required):
    manifest = path / "dataset_manifest.json"
    level = "ERROR" if required else "WARNING"
    hashes = {name: digest(path / name) for name in FILES}
    report["file_sha256"] = hashes
    report["checksums_verified"] = False
    if not manifest.is_file():
        flag(level, "missing_manifest", "No dataset_manifest.json. Hashes calculated only.")
        return
    try:
        info = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except ValueError as exc:
        flag("ERROR", "invalid_manifest", str(exc))
        return
    if not isinstance(info, dict):
        flag("ERROR", "invalid_manifest", "Manifest must be a JSON object")
        return
    for field in ("dataset", "language", "domain", "source_url"):
        if info.get(field) is not None and not isinstance(info[field], str):
            flag("ERROR", "invalid_metadata", f"{field} must be a string")
    report["dataset_label"] = info.get("dataset") or path.name
    expected = info.get("file_sha256")
    if expected is None:
        flag(level, "missing_checksums", "No file_sha256 mapping in manifest")
        return
    if not isinstance(expected, dict):
        flag("ERROR", "invalid_checksums", "file_sha256 must be a JSON object")
        return
    matches = 0
    for name, value in hashes.items():
        if name not in expected:
            flag(level, "missing_checksum", name)
        elif not isinstance(expected[name], str) or expected[name].lower() != value:
            flag("ERROR", "checksum_mismatch", f"{name}: SHA-256 differs from manifest")
        else:
            matches += 1
    report["checksums_verified"] = matches == len(FILES)


def uniqueness(scope, records):
    """Count nonempty normalized rows. Excess duplicates differ from pairs."""
    counts = Counter(tuple(words) for words in records.values() if words)
    valid = sum(counts.values())
    return {
        "scope": scope, "total": len(records), "nonempty": valid,
        "empty": len(records) - valid, "distinct": len(counts),
        "duplicate_excess": valid - len(counts),
        "duplicate_groups": sum(n > 1 for n in counts.values()),
        "rows_in_duplicate_groups": sum(n for n in counts.values() if n > 1),
        "exact_pairs": sum(n * (n - 1) // 2 for n in counts.values()),
        "uniqueness_pct": 100 * len(counts) / valid if valid else None,
    }


# Lightweight boundaries for English prose. Treat decimal points inside numbers
# as part of the same sentence. Abbreviations may still require human review.
_BOUNDARY = re.compile(r"""[.!?…]+["'”’)]*(?=\s|$)|[\r\n]+""")


def check_originality(report, corpus, texts, assigned, bodies, query_words, flag):
    titles = {did: tokenize(doc.title) for did, doc in corpus.items()}
    scopes = {"document_body": bodies, "document_title": titles, "query": query_words}
    for split in ("train", "test"):
        scopes[split + "_query"] = {q: words for q, words in query_words.items()
                                    if assigned[q] == split}
    report["uniqueness"] = [uniqueness(scope, rows) for scope, rows in scopes.items()]
    report["summary"]["uniqueness"] = {row["scope"]: row for row in report["uniqueness"]}

    groups = defaultdict(list)
    for did, words in titles.items():
        if not words:
            flag("WARNING", "empty_title", "No normalized title tokens", did)
            continue
        key = tuple(words)
        for previous in groups[key]:
            flag("ERROR", "exact_title", "Same normalized title", previous, did)
            report["pairs"].append(dict(
                kind="title", first=previous, second=did, first_split="", second_split="",
                cross_split=False, exact=True, jaccard=1.0,
                first_text=corpus[previous].title, second_text=corpus[did].title))
        groups[key].append(did)

    # Index the short queries once instead of comparing every sentence with every query.
    lookup = defaultdict(list)
    for qid, words in query_words.items():
        if words:
            lookup[tuple(words)].append(qid)
    for did, doc in sorted(corpus.items()):
        for sentence in _BOUNDARY.split(doc.text):
            key = tuple(tokenize(sentence))
            for qid in lookup.get(key, ()):
                flag("ERROR", "copied_sentence", "Query matches a normalized body sentence",
                     qid, did, assigned[qid])
                report["copied_sentences"].append(dict(
                    qid=qid, split=assigned[qid], query=texts[qid], doc_id=did,
                    title=doc.title, sentence=sentence.strip()))
    report["summary"]["copied_sentences"] = len(report["copied_sentences"])


def audit_dataset(path=NGULIEU_PATH, *, limits=None, require_checksums=False,
                  strict=False, cross_split_similarity=None):
    """Explicit Limits override preset defaults. No raw file is ever modified."""
    path = Path(path)
    if limits is None:
        limits = Limits(document_similarity=0.60, query_similarity=0.70) if strict else Limits()
    if cross_split_similarity is None:
        cross_split_similarity = 0.60 if strict else limits.query_similarity
    if not 0 < cross_split_similarity <= 1:
        raise ValueError("Cross-split threshold must be in (0, 1]")
    report = {
        "dataset": path.name, "path": str(path), "limits": asdict(limits),
        "checked_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS", "completed": False, "checksums_verified": False,
        "summary": {}, "issues": [], "pairs": [], "documents": [], "queries": [],
        "overlap": [],
    }

    report.update(strict=strict, require_checksums=require_checksums)
    report["limits"]["cross_split_similarity"] = cross_split_similarity
    if strict:
        report.update(uniqueness=[], copied_sentences=[])

    def flag(level, code, message, item="", other="", split=""):
        report["issues"].append(dict(level=level, code=code, message=message,
                                     item=item, other=other, split=split))
        if level == "ERROR" or report["status"] == "PASS":
            report["status"] = level

    def finish():
        levels = Counter(row["level"] for row in report["issues"])
        report["errors"] = levels["ERROR"]
        report["warnings"] = levels["WARNING"]
        report["issue_counts"] = dict(Counter(x["code"] for x in report["issues"]))
        return report

    missing = [name for name in FILES if not (path / name).is_file()]
    for name in missing:
        flag("ERROR", "missing_file", name)
    if missing:
        return finish()
    try:
        verify_manifest(path, report, flag, require_checksums)
        splits = load_splits(path)
        doc_topics = topics(path / "corpus.jsonl")
        query_topics = topics(path / "queries.jsonl")
    except (OSError, ValueError, csv.Error) as exc:
        flag("ERROR", "invalid_input", str(exc))
        return finish()

    summary = report["summary"]
    corpus = splits["train"].corpus
    bodies = {}
    doc_terms = {}
    vocabulary = set()
    for did, doc in sorted(corpus.items()):
        words = tokenize(doc.text)
        bodies[did] = words
        doc_terms[did] = set(tokenize(doc.content))
        vocabulary.update(doc_terms[did])
        report["documents"].append(dict(doc_id=did, title=doc.title, topic=doc_topics[did],
                                        body_tokens=len(words)))
        if not words:
            flag("ERROR", "empty_body_tokens", "No usable body tokens", did)
        elif not limits.document_min <= len(words) <= limits.document_max:
            flag("WARNING", "document_length", f"{len(words)} body tokens", did)

    def topic_counts(label, ids, mapping):
        counts = Counter(mapping[key] for key in ids)
        absent = counts.pop("", 0)
        if absent:
            flag("WARNING", "missing_topic", f"{label}: {absent} missing topic labels")
        if counts and max(counts.values()) > limits.topic_ratio * min(counts.values()):
            flag("WARNING", "topic_imbalance", f"{label}: largest/smallest exceeds {limits.topic_ratio:g}")
        return {"counts": dict(sorted(counts.items())), "unlabeled": absent}

    summary["documents"] = len(corpus)
    summary["body_length"] = distribution(map(len, bodies.values()))
    summary["vocabulary_size"] = len(vocabulary)
    summary["document_topics"] = topic_counts("documents", corpus, doc_topics)
    summary["splits"] = {}
    assigned = {qid: split for split, data in splits.items() for qid in data.queries}
    for qid in sorted(query_topics.keys() - assigned.keys()):
        flag("ERROR", "unassigned_query", "No train/test qrels", qid)
    query_words = {}
    positives = set()
    for split, data in splits.items():
        rows = []
        for qid, text in sorted(data.queries.items()):
            words = tokenize(text)
            query_words[qid] = words
            unique = set(words)
            relevant = sorted(d for d, grade in data.qrels[qid].items() if grade > 0)
            positives.update(relevant)
            eligible = eligible_token_count(text)
            oov = [word for word in words if word not in vocabulary]
            ratio = len(oov) / len(words) if words else None
            row = dict(split=split, qid=qid, query=text, topic=query_topics[qid],
                       tokens=len(words), eligible_tokens=eligible,
                       e4_eligible=(split == "test" and eligible >= 2 and bool(relevant)),
                       positive_qrels=len(relevant), judgments=len(data.qrels[qid]),
                       oov_count=len(oov), oov_rate=ratio, oov_words=" ".join(sorted(set(oov))))
            rows.append(row)
            if not words:
                flag("ERROR", "empty_query_tokens", "No searchable tokens", qid, split=split)
            elif not limits.query_min <= len(words) <= limits.query_max:
                flag("WARNING", "query_length", f"{len(words)} tokens", qid, split=split)
            if not relevant:
                flag("ERROR", "no_positive_qrel", "No positive label", qid, split=split)
            elif len(relevant) > limits.max_relevant:
                flag("WARNING", "many_positive_qrels", f"{len(relevant)} positives", qid, split=split)
            if ratio is not None and ratio > limits.max_oov:
                flag("WARNING", "high_word_oov", f"{ratio:.2%} of word occurrences", qid, split=split)
            if split == "test" and eligible < 2:
                flag("ERROR" if strict else "WARNING", "e4_excluded", f"{eligible} eligible tokens", qid, split=split)
            for did in relevant:
                shared = unique & doc_terms[did]
                coverage = len(shared) / len(unique) if unique else None
                report["overlap"].append(dict(split=split, qid=qid, query=text, doc_id=did,
                    title=corpus[did].title, query_term_coverage=coverage,
                    shared_terms=" ".join(sorted(shared))))
                if not shared:
                    flag("WARNING", "zero_word_overlap", "Positive pair has no shared words", qid, did, split)
        report["queries"].extend(rows)
        total = sum(r["tokens"] for r in rows)
        stats = {
            "queries": len(rows), "qrels": sum(r["judgments"] for r in rows),
            "positive_qrels": sum(r["positive_qrels"] for r in rows),
            "relevant_per_query": distribution(r["positive_qrels"] for r in rows),
            "positive_histogram": dict(Counter(str(r["positive_qrels"]) for r in rows)),
            "query_length": distribution(r["tokens"] for r in rows),
            "eligible_tokens": distribution(r["eligible_tokens"] for r in rows),
            "word_oov_rate": sum(r["oov_count"] for r in rows) / total if total else None,
            "topics": topic_counts(split, data.queries, query_topics),
            "positive_pair_coverage": distribution(r["query_term_coverage"] for r in report["overlap"]
                                                    if r["split"] == split and r["query_term_coverage"] is not None),
        }
        summary["splits"][split] = stats
        if split == "test":
            stats["e4_eligible"] = sum(r["e4_eligible"] for r in rows)
            stats["e4_fraction"] = stats["e4_eligible"] / len(rows)
            if not stats["e4_eligible"]:
                flag("ERROR", "empty_e4", "No evaluable test query has two eligible tokens")
    summary["documents_without_positive_qrels"] = len(corpus.keys() - positives)

    texts = {q: text for data in splits.values() for q, text in data.queries.items()}
    if strict:
        # Include queries missing from both qrel files in the originality audit.
        if len(query_topics) != len(assigned):
            with (path / "queries.jsonl").open(encoding="utf-8-sig") as stream:
                for line in stream:
                    row = json.loads(line)
                    q = row["_id"]
                    if q not in assigned:
                        assigned[q] = "unassigned"
                        texts[q] = row["text"]
                        query_words[q] = tokenize(row["text"])
        check_originality(report, corpus, texts, assigned, bodies, query_words, flag)

    for kind, records, width, threshold in (
        ("document", bodies, 3, limits.document_similarity),
        ("query", query_words, 1, limits.query_similarity),
    ):
        floor = min(threshold, cross_split_similarity) if kind == "query" else threshold
        for first, second, score, exact in similar_pairs(records, width, floor):
            left, right = (assigned[first], assigned[second]) if kind == "query" else ("", "")
            cross = {left, right} == {"train", "test"}
            if score < (cross_split_similarity if cross else threshold):
                continue
            code = ("exact_" if exact else "near_") + ("cross_split_query" if cross else kind)
            level = "ERROR" if exact and (strict or cross) else "WARNING"
            flag(level, code, f"Jaccard={score:.4f}", first, second, left)
            report["pairs"].append(dict(kind=kind, first=first, second=second,
                first_split=left, second_split=right, cross_split=cross, exact=exact, jaccard=score,
                first_text=texts[first] if left else corpus[first].title,
                second_text=texts[second] if right else corpus[second].title))
    summary["cross_split_pairs"] = sum(r["cross_split"] for r in report["pairs"])
    if strict:
        pairs = report["pairs"]
        summary["near_pairs"] = sum(not r["exact"] for r in pairs)
        summary["exact_cross_split_pairs"] = sum(r["exact"] and r["cross_split"] for r in pairs)
        summary["near_cross_split_pairs"] = summary["cross_split_pairs"] - summary["exact_cross_split_pairs"]
        test_ids = {r["first"] if r["first_split"] == "test" else r["second"]
                    for r in pairs if r["cross_split"] and r["exact"]}
        summary["test_queries_matching_train"] = len(test_ids)
        summary["test_queries_matching_train_pct"] = 100 * len(test_ids) / len(splits["test"].queries)
    report["completed"] = True
    return finish()


COLUMNS = {
    "issues": "level code message item other split",
    "pairs": "kind first second first_split second_split cross_split exact jaccard first_text second_text",
    "documents": "doc_id title topic body_tokens",
    "queries": ("split qid query topic tokens eligible_tokens e4_eligible positive_qrels "
                "judgments oov_count oov_rate oov_words"),
    "overlap": "split qid query doc_id title query_term_coverage shared_terms",
}


def _csv_value(value):
    # Keep imported dataset text from becoming a spreadsheet formula.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _flatten(values, prefix=""):
    for name, value in values.items():
        key = f"{prefix}.{name}" if prefix else name
        if isinstance(value, dict):
            yield from _flatten(value, key)
        else:
            yield key, value


def write_report(report, output):
    """Publish all files together. The JSON retains unmodified text and string IDs."""
    output = Path(output)
    if output.exists():
        raise FileExistsError(f"{output} already exists. Choose a new --output directory.")
    if output.resolve().is_relative_to(Path(report["path"]).resolve()):
        raise ValueError("Output must be outside the raw dataset directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / "quality"
        staged.mkdir()
        (staged / "quality_report.json").write_text(
            json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
        with (staged / "summary.csv").open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["metric", "value"])
            for key in ("status", "completed", "errors", "warnings", "checksums_verified"):
                writer.writerow([key, report[key]])
            for key, value in _flatten(report["summary"]):
                writer.writerow([key, _csv_value(value)])
        columns = COLUMNS.copy()
        if report.get("strict"):
            columns["uniqueness"] = ("scope total nonempty empty distinct duplicate_excess "
                                     "duplicate_groups rows_in_duplicate_groups exact_pairs uniqueness_pct")
            columns["copied_sentences"] = "qid split query doc_id title sentence"
        for name, fields in columns.items():
            with (staged / f"{name}.csv").open("x", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields.split())
                writer.writeheader()
                for row in report[name]:
                    writer.writerow({k: _csv_value(v) for k, v in row.items()})
        staged.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", choices=DATASET_PATHS, help="Default: ngulieu")
    parser.add_argument("--data", "--path", type=Path, help="Custom BEIR directory")
    parser.add_argument("--output", type=Path, help="New output directory, outside the source data")
    parser.add_argument("--require-checksums", action="store_true", help="Require all four manifest hashes")
    parser.add_argument("--fail-on-warning", action="store_true", help="Exit 3 on warnings alone")
    parser.add_argument("--no-write", action="store_true", help="Console check only")
    parser.add_argument("--strict", action="store_true",
                        help="Check originality, unique titles and 100%% E4 eligibility")
    parser.add_argument("--cross-split-similarity", type=float,
                        help="Train/test Jaccard (strict: 0.60, otherwise follows query threshold)")
    for name, default in asdict(Limits()).items():
        parser.add_argument("--" + name.replace("_", "-"), default=None, type=type(default),
                            help=f"Review threshold (regular default: {default})")
    args = parser.parse_args()
    if args.no_write and args.output:
        parser.error("Choose either --no-write or --output")
    try:
        name, path = resolve_dataset(args.dataset or ("ngulieu" if args.data is None else None), args.data)
        settings = {"document_similarity": 0.60, "query_similarity": 0.70} if args.strict else {}
        settings.update({key: getattr(args, key) for key in asdict(Limits()) if getattr(args, key) is not None})
        limits = Limits(**settings)
        report = audit_dataset(path, limits=limits, require_checksums=args.require_checksums,
                               strict=args.strict, cross_split_similarity=args.cross_split_similarity)
        if not args.no_write:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            output = args.output or Path("data/processed") / (name or "custom") / "quality" / stamp
            write_report(report, output)
            print("Report:", output / "quality_report.json")
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print(f"{report['status']} | errors={report['errors']} | warnings={report['warnings']}")
    if report["completed"]:
        summary = report["summary"]
        train, test = summary["splits"]["train"], summary["splits"]["test"]
        print(f"Documents={summary['documents']} | train={train['queries']} | "
              f"test={test['queries']} | E4={test['e4_eligible']}/{test['queries']}")
        if args.strict:
            for row in report["uniqueness"]:
                pct = row["uniqueness_pct"]
                label = f"{pct:.3f}%" if pct is not None else "N/A"
                print(f"{row['scope']}: distinct={row['distinct']}/{row['nonempty']} "
                      f"unique={label} empty={row['empty']}")
            print(f"Exact train/test pairs={summary['exact_cross_split_pairs']} | "
                  f"near train/test pairs={summary['near_cross_split_pairs']} | "
                  f"copied sentences={summary['copied_sentences']}")
    for level in ("ERROR", "WARNING"):
        issues = [item for item in report["issues"] if item["level"] == level]
        for issue in issues[:8]:
            print(level, issue["code"], issue["item"], issue["other"], issue["message"])
        if len(issues) > 8:
            print(f"... {len(issues) - 8} additional {level} findings")
    if report["errors"]:
        return 1
    if args.fail_on_warning and report["warnings"]:
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
