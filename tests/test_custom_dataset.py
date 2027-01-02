import hashlib
import io
import json
import shutil
import sys
import unittest
from collections import Counter
from contextlib import chdir, redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import csv

import yaml

from src import cli, dataset_stats, results_analysis
from src.data_loader import FILES, load_dataset, load_splits, validate_dataset
from src.noise_generator import NoiseCondition, generate_noise

ROOT = Path(__file__).resolve().parents[1]
HEADER = "query-id\tcorpus-id\tscore\n"
DOCS = [
    {"_id": "001", "title": "Posting lists", "text": "Inverted index construction and document retrieval."},
    {"_id": "002", "title": "Phrase search", "text": "Positional index stores token positions."},
    {"_id": "003", "title": "Scheduler", "text": "Kernel scheduling allocates processor time."},
]
QUERIES = [
    {"_id": "01", "text": "document retrieval"},
    {"_id": "02", "text": "kernel scheduling"},
    {"_id": "03", "text": "inverted index construction"},
    {"_id": "04", "text": "phrase search token positions"},
    {"_id": "05", "text": "zzzzzz"},
]
TRAIN = HEADER + "01\t001\t1\n01\t003\t0\n02\t003\t1\n"
TEST = HEADER + "03\t001\t1\n04\t002\t1\n05\t003\t1\n"


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def read_json(path):
    return json.loads(path.read_bytes())


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class TestCustomDataset(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.raw = self.root / "data/raw/ngulieu"
        self.processed = self.root / "data/processed/ngulieu"
        (self.raw / "qrels").mkdir(parents=True)
        self.corpus = self.raw / "corpus.jsonl"
        self.queries = self.raw / "queries.jsonl"
        self.train = self.raw / "qrels/train.tsv"
        self.test_labels = self.raw / "qrels/test.tsv"
        self.manifest = self.raw / "dataset_manifest.json"
        write_jsonl(self.corpus, DOCS)
        write_jsonl(self.queries, QUERIES)
        self.train.write_text(TRAIN, encoding="utf-8")
        self.test_labels.write_text(TEST, encoding="utf-8")
        self.manifest.write_text(json.dumps({
            "dataset": "Ngữ liệu kiểm thử", "language": "en", "domain": "Computer science"
        }), encoding="utf-8")
        (self.root / "configs").mkdir()
        shutil.copyfile(ROOT / "configs/default.yaml", self.root / "configs/default.yaml")

    def invoke(self, module, *args, error=None):
        """Exercise real argparse handlers in a private working directory."""
        out, err = io.StringIO(), io.StringIO()
        argv = [module.__name__, *map(str, args)]
        with chdir(self.root), patch.object(sys, "argv", argv), redirect_stdout(out), redirect_stderr(err):
            if error is None:
                try:
                    module.main()
                except SystemExit as exc:
                    self.fail(f"{argv} exited with {exc.code}: {err.getvalue()}")
            else:
                with self.assertRaises(SystemExit) as caught:
                    module.main()
                self.assertNotEqual(caught.exception.code, 0)
                self.assertIn(error, err.getvalue())
        return out.getvalue().strip()

    def test_valid_splits_preserve_ids_and_binary_labels(self):
        splits = load_splits(self.raw, strict=True)
        self.assertEqual(set(splits["train"].queries), {"01", "02"})
        self.assertEqual(set(splits["test"].queries), {"03", "04", "05"})
        self.assertEqual(splits["train"].qrels["01"], {"001": 1, "003": 0})
        self.assertEqual(splits["test"].corpus["001"].title, "Posting lists")
        report = json.loads(self.invoke(cli, "validate-data", "--dataset", "ngulieu", "--strict"))
        self.assertEqual((report["documents"], report["train_queries"], report["test_queries"]), (3, 2, 3))

    def test_missing_files_listed_without_download(self):
        for name in FILES:
            (self.raw / name).unlink()
        with self.assertRaisesRegex(ValueError, "missing files") as exc:
            validate_dataset(self.raw)
        for name in FILES:
            self.assertIn(name, str(exc.exception))
            self.assertFalse((self.raw / name).exists())

    def test_duplicate_document_id(self):
        write_jsonl(self.corpus, DOCS + [DOCS[0]])
        with self.assertRaisesRegex(ValueError, "duplicate ID"):
            load_splits(self.raw)

    def test_duplicate_query_id(self):
        write_jsonl(self.queries, QUERIES + [QUERIES[0]])
        with self.assertRaisesRegex(ValueError, "duplicate ID"):
            load_splits(self.raw)

    def test_invalid_json(self):
        self.corpus.write_text("{broken", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "invalid JSON"):
            load_splits(self.raw)

    def test_blank_document(self):
        write_jsonl(self.corpus, [{**DOCS[0], "text": "  "}])
        with self.assertRaisesRegex(ValueError, "nonempty text"):
            load_splits(self.raw)

    def test_blank_query(self):
        write_jsonl(self.queries, [{"_id": "01", "text": "  "}])
        with self.assertRaisesRegex(ValueError, "nonempty text"):
            load_splits(self.raw)

    def test_bom_and_windows_newlines(self):
        for name in FILES:
            p = self.raw / name
            p.write_bytes(p.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8-sig"))
        self.assertEqual(validate_dataset(self.raw, strict=True)["documents"], 3)

    def assert_bad_qrels(self, text, message):
        self.test_labels.write_text(text, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, message):
            load_splits(self.raw)

    def test_unknown_document(self):
        self.assert_bad_qrels(TEST + "03\t999\t1\n", "unknown ID")

    def test_unknown_query(self):
        self.assert_bad_qrels(TEST + "99\t001\t1\n", "unknown ID")

    def test_duplicate_judgment(self):
        self.assert_bad_qrels(TEST + "03\t001\t0\n", "duplicate qrel")

    def test_non_binary_score(self):
        self.assert_bad_qrels(TEST.replace("03\t001\t1", "03\t001\t2"), "invalid binary")

    def test_wrong_tsv_header(self):
        self.assert_bad_qrels(TEST.replace("corpus-id", "document"), "TSV header")

    def test_train_test_overlap(self):
        self.assert_bad_qrels(TEST + "01\t002\t1\n", "train/test overlap")

    def test_strict_rejects_unassigned_query(self):
        write_jsonl(self.queries, QUERIES + [{"_id": "06", "text": "unassigned query"}])
        self.assertNotIn("06", load_dataset(self.raw, "test").queries)
        with self.assertRaisesRegex(ValueError, "without qrels"):
            validate_dataset(self.raw, strict=True)

    def test_strict_rejects_only_negative_labels(self):
        self.test_labels.write_text(TEST.replace("05\t003\t1", "05\t003\t0"), encoding="utf-8")
        self.assertEqual(load_dataset(self.raw, "test").qrels["05"], {"003": 0})
        with self.assertRaisesRegex(ValueError, "no positive qrel"):
            validate_dataset(self.raw, strict=True)

    def test_manifest_and_statistics_export(self):
        self.invoke(dataset_stats, "--dataset", "ngulieu")
        stats = read_json(self.processed / "dataset_stats.json")
        self.assertEqual(stats["dataset"], "Ngữ liệu kiểm thử")
        self.assertEqual(stats["domain"], "Computer science")
        self.assertEqual(stats["language"], "en")
        self.assertIsNone(stats["source_url"])
        self.assertEqual(stats["splits"]["train"]["score_counts"], {"0": 1, "1": 2})
        table = {r["metric"]: r["value"] for r in read_csv(self.processed / "dataset_stats.csv")}
        self.assertEqual(table["documents.count"], "3")
        self.assertEqual(table["splits.train.positive_qrels"], "2")
        self.assertEqual(table["splits.test.queries"], "3")
        self.assertFalse((self.root / "data/processed/scifact").exists())

    def test_no_manifest_does_not_inherit_scifact(self):
        self.manifest.unlink()
        stats = dataset_stats.dataset_stats(self.raw)
        self.assertEqual(stats["dataset"], "ngulieu")
        self.assertIsNone(stats["source_url"])

    def test_invalid_manifest_field(self):
        self.manifest.write_text('{"language": 42}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "language"):
            dataset_stats.dataset_stats(self.raw)

    def test_reject_conflicting_dataset_path(self):
        self.invoke(cli, "validate-data", "--dataset", "scifact", "--data", self.raw, error="conflicts")

    def test_index_isolation_and_wrong_corpus(self):
        other = self.raw.parent / "scifact"
        shutil.copytree(self.raw, other)
        write_jsonl(other / "corpus.jsonl", [{**doc, "title": "Other collection"} for doc in DOCS])
        self.invoke(cli, "build-index", "--analyzer", "word")
        legacy = self.root / "indexes/word/index.json"
        original = legacy.read_bytes()
        self.invoke(cli, "build-index", "--dataset", "ngulieu")
        custom = self.root / "indexes/ngulieu/word/index.json"
        self.assertNotEqual(read_json(custom)["corpus_sha256"], read_json(legacy)["corpus_sha256"])
        self.invoke(cli, "search", "--dataset", "ngulieu", "--indexes", "indexes",
                    "--model", "bm25", "--query", "index", error="does not match")
        self.invoke(cli, "build-index", "--dataset", "ngulieu", error="already exists")
        self.assertEqual(legacy.read_bytes(), original)

    def test_all_four_retrieval_configurations(self):
        for analyzer in ("word", "char"):
            self.invoke(cli, "build-index", "--dataset", "ngulieu", "--analyzer", analyzer)
            for model in ("vsm", "bm25"):
                hits = json.loads(self.invoke(cli, "search", "--dataset", "ngulieu",
                                             "--analyzer", analyzer, "--model", model,
                                             "--query", "kernel scheduling", "--top-k", 1))
                self.assertEqual(len(hits), 1)
                self.assertEqual((hits[0]["doc_id"], hits[0]["rank"]), ("003", 1), (model, analyzer))
                self.assertGreater(hits[0]["score"], 0)

    def test_noise_is_reproducible_and_traceable(self):
        args = ("generate-noise", "--dataset", "ngulieu", "--split", "test",
                "--noise-type", "mixed", "--seed", "42", "--rate", "0.5")
        path = self.root / self.invoke(cli, *args)
        self.assertTrue(path.is_relative_to(self.processed / "noise"))
        second = self.root / self.invoke(cli, *args, "--output", "repeat")
        self.assertEqual(path.read_bytes(), second.read_bytes())
        manifest = read_json(path.parent / "manifest.json")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), manifest["noisy_queries_sha256"])
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["qid"] for r in rows], ["03", "04", "05"])
        self.assertEqual([r["edited_count"] for r in rows], [2, 2, 1])
        for row in rows:
            words = row["original"].split()
            for edit in row["edits"]:
                i = edit["token_index"]
                self.assertEqual(words[i], edit["original_token"])
                words[i] = edit["modified_token"]
            self.assertEqual(" ".join(words), row["noisy"])

    def test_fixed_two_requires_two_eligible_tokens(self):
        result = generate_noise("05", "zzzzzz", "test", NoiseCondition("mixed", 42, target_k=2))
        self.assertEqual(result["status"], "insufficient_eligible")
        self.assertEqual(result["edited_count"], 0)
        self.assertEqual(result["original"], result["noisy"])

    def test_reject_duplicate_and_missing_runs(self):
        from src.experiments import load_protocol
        config = self.root / "configs/default.yaml"
        runs = load_protocol(config).test_runs
        rows = [{"run_id": run.run_id} for run in runs]
        rows[-1] = rows[0].copy()
        with self.assertRaisesRegex(ValueError, "unique"):
            results_analysis.aggregate_runs(rows, config=config)

    def test_noise_rejects_overwriting_existing_output(self):
        args = ("generate-noise", "--dataset", "ngulieu", "--split", "test",
                "--fixed-k", 1, "--output", "noise")
        path = self.root / self.invoke(cli, *args)
        before = path.read_bytes()
        self.invoke(cli, *args, error="already exists")
        self.assertEqual(path.read_bytes(), before)

    def test_e0_to_e4_and_analysis(self):
        # E0 must work before the test labels exist.
        self.test_labels.unlink()
        self.invoke(cli, "tune", "--dataset", "ngulieu", "--output", self.processed / "E0")
        selected = self.processed / "E0/selected_config.yaml"
        selection = yaml.safe_load(selected.read_bytes())
        self.assertEqual(selection["candidate_count"], 20)
        self.assertEqual(set(selection["models"]), {"M1", "M2", "M3", "M4"})
        self.assertNotIn("qrels/test.tsv", selection["dev_data_sha256"])
        self.test_labels.write_text(TEST, encoding="utf-8")
        self.invoke(dataset_stats, "--dataset", "ngulieu")
        evaluation = self.processed / "E1-E4"
        self.invoke(cli, "experiment", "--dataset", "ngulieu", "--selected-config", selected,
                    "--output", evaluation)
        rows = read_csv(evaluation / "metrics/summary.csv")
        self.assertEqual(Counter(r["experiment_id"] for r in rows), {"E1": 4, "E2": 80, "E3": 80, "E4": 40})
        self.assertEqual(len({r["run_id"] for r in rows}), 204)
        self.assertEqual(len(list((evaluation / "noise").rglob("noisy_queries.jsonl"))), 50)
        metrics = read_csv(evaluation / "metrics/per_query.csv")
        self.assertEqual(len(metrics), 164 * 3 + 40 * 2)
        for row in rows:
            self.assertEqual(int(row["n_queries"]), 2 if row["experiment_id"] == "E4" else 3)
            if row["experiment_id"] == "E4":
                baseline = "E1-" + row["model_id"] + "-clean"
                clean = [float(m["AP"]) for m in metrics if m["run_id"] == baseline and m["qid"] in {"03", "04"}]
                self.assertEqual(len(clean), 2)
                self.assertAlmostEqual(float(row["baseline_MAP"]), sum(clean) / 2)
        for q in metrics:
            if q["run_id"].startswith("E4-"):
                self.assertIn(q["qid"], {"03", "04"})
        with self.assertRaises(ValueError):
            results_analysis.aggregate_runs(rows[:-1], config=self.root / "configs/default.yaml")
        output = self.root / "results/ngulieu"
        args = ("--dataset", "ngulieu", "--output", output, "--rate", "0.5", "--seed", 46, "--case-count", 1)
        self.invoke(results_analysis, *args)
        self.assertEqual(len(read_csv(output / "aggregate.csv")), 44)
        self.assertEqual(len(read_csv(output / "baseline.csv")), 4)
        cases = read_json(output / "cases.json")
        self.assertEqual((cases["rate"], cases["seed"]), (0.5, 46))
        self.assertTrue(1 <= len(cases["cases"]) <= 2)
        original = {q["_id"]: q["text"] for q in QUERIES}
        for case in cases["cases"]:
            self.assertEqual(case["original"], original[case["qid"]])
            self.assertEqual(set(case["models"]), {"M2", "M4"})
            self.assertEqual(case["variant_id"], "test/mixed-rate0.5-seed46/" + case["qid"])
            detail = case["models"]["M2"]
            change = detail["noisy"]["AP"] - detail["clean"]["AP"]
            self.assertAlmostEqual(case["word_AP_change"], change)
            self.assertEqual(case["group"], "decrease" if change < 0 else "stable_or_improved")
        figures = {"mixed_rate_map", "error_type_drop", "fixed_edits_drop", "index_cost", "query_latency"}
        for name in figures:
            self.assertTrue((output / "figures" / (name + ".png")).read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        self.invoke(results_analysis, *args, error="already exists")
        # Keep the same number of documents but change the corpus after ranking.
        write_jsonl(self.corpus, [{**doc, "title": "Changed"} for doc in DOCS])
        rejected = self.root / "results/mismatch"
        self.invoke(results_analysis, "--dataset", "ngulieu", "--output", rejected,
                    error="Dataset or run mismatch")
        self.assertFalse(rejected.exists())


if __name__ == "__main__":
    unittest.main()
