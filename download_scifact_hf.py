import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from src.data_loader import DEFAULT_PATH, FILES, SPLITS, validate_dataset

OUTPUT_DIR = DEFAULT_PATH
QRELS_DIR = OUTPUT_DIR / "qrels"
REVISIONS = {
    "BeIR/scifact": "b3b5335604bf5ee3c4447671af975ea25143d4f5",
    "BeIR/scifact-qrels": "2938d17dc3b09882fdb8c12bbbe2e2dc0e75a029"
}
LICENSE_SOURCES = {
    "BEIR dataset card": {
        "license": "CC-BY-SA-4.0",
        "url": "https://huggingface.co/datasets/BeIR/scifact"
    },
    "Original SciFact": {
        "license": "CC-BY-NC-2.0",
        "url": "https://github.com/allenai/scifact/blob/master/LICENSE.md"
    }
}
EXPECTED = {"documents": 5183, "train_queries": 809, "test_queries": 300}


def _checksums(path: Path) -> dict:
    hashes = {}
    for name in FILES:
        with (path / name).open("rb") as stream:
            hashes[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return hashes


def verify(path: Path, *, check_hashes: bool = False) -> dict:
    counts = validate_dataset(path)
    if counts != EXPECTED:
        raise ValueError(f"Unexpected SciFact counts: {counts}. Expected {EXPECTED}")
    if check_hashes:
        manifest = json.loads((path / "dataset_manifest.json").read_text(encoding="utf-8-sig"))
        expected = manifest["file_sha256"]
        bad = [name for name, digest in _checksums(path).items() if expected.get(name) != digest]
        if bad:
            raise ValueError(f"Checksum mismatch: {', '.join(bad)}. Check line endings and file contents.")
    return counts


def _fetch(path: Path) -> None:
    from datasets import load_dataset
    from huggingface_hub import hf_hub_download

    for part in ("corpus", "queries"):
        dataset = load_dataset("BeIR/scifact", part, split=part, revision=REVISIONS["BeIR/scifact"])
        dataset.to_json(str(path / f"{part}.jsonl"), orient="records", lines=True, force_ascii=False)
    (path / "qrels").mkdir()
    for split in SPLITS:
        source = hf_hub_download(repo_id="BeIR/scifact-qrels", repo_type="dataset",
                                 filename=f"{split}.tsv", revision=REVISIONS["BeIR/scifact-qrels"])
        copyfile(source, path / "qrels" / f"{split}.tsv")


def prepare(path: Path = OUTPUT_DIR, *, validate_only: bool = False, check_hashes: bool = False) -> dict:
    """Reuse valid files. Never repair or replace an existing non-empty directory."""
    path = Path(path)
    if path.resolve().name.lower() in {"ngulieu", "cranfield"}:
        raise ValueError("Choose a separate SciFact directory.")
    if validate_only or (path.exists() and any(path.iterdir())):
        return verify(path, check_hashes=check_hashes)
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as temp:
        staged = Path(temp) / "scifact"
        staged.mkdir()
        _fetch(staged)
        counts = verify(staged)
        manifest = {
            "dataset": "BEIR SciFact",
            "source_url": "https://huggingface.co/datasets/BeIR/scifact",
            "qrels_source_url": "https://huggingface.co/datasets/BeIR/scifact-qrels",
            "download_script": "download_scifact_hf.py",
            "revisions": REVISIONS,
            "validated_at_utc": datetime.now(timezone.utc).isoformat(),
            "splits": list(SPLITS),
            "file_sha256": _checksums(staged),
            "license_sources": LICENSE_SOURCES,
        }
        (staged / "dataset_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if path.exists():
            path.rmdir()  # Only succeeds for an empty directory.
        staged.rename(path)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--validate-only", action="store_true", help="Offline check without downloading")
    parser.add_argument("--check-hashes", action="store_true", help="Check existing files against their manifest")
    args = parser.parse_args()
    try:
        counts = prepare(args.path, validate_only=args.validate_only, check_hashes=args.check_hashes)
    except (OSError, ValueError, KeyError, ImportError, RuntimeError) as error:
        parser.exit(1, f"SciFact: {error}\n")
    print(json.dumps({"path": str(args.path), **counts}, indent=2))


if __name__ == "__main__":
    main()
