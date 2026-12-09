import csv
from io import BytesIO
from tarfile import TarInfo, open as open_tar

import yaml

from src.cranfield import f1, load_cranfield, run
from src.experiments import MODELS


def test_cranfield_loader_joins_qrels_by_query_order(tmp_path):
    archive_path = tmp_path / "cran.tar.gz"
    documents = "".join(f".I {i}\n.T\nTitle {i}\n.W\nText {i}\n" for i in range(1, 1401))
    queries = "".join(f".I {i + 1000}\n.W\nQuery {i}\n" for i in range(1, 226))
    grades = [-1] * 225 + [1] * 128 + [2] * 387 + [3] * 734 + [4] * 363
    qrels = "".join(f"{i % 225 + 1} {i // 225 + 1} {grade}\n" for i, grade in enumerate(grades))
    with open_tar(archive_path, "w:gz") as archive:
        for name, text in (("cran.all.1400", documents), ("cran.qry", queries), ("cranqrel", qrels)):
            contents = text.encode()
            member = TarInfo(name)
            member.size = len(contents)
            archive.addfile(member, BytesIO(contents))
    dataset, manifest = load_cranfield(archive_path)
    assert dataset.queries["1"] == "Query 1"
    assert dataset.corpus["1400"].content == "Title 1400 Text 1400"
    assert dataset.qrels["1"]["1"] == -1
    assert dataset.qrels["1"]["2"] == 1
    assert manifest["queries"] == 225 and manifest["documents"] == 1400
    selection = tmp_path / "selected.yaml"
    selection.write_text(yaml.safe_dump({
        "split": "train",
        "models": {
            model: {"scorer": scorer, "analyzer": {"kind": kind}, "k1": 1.2, "b": 0.75}
            for model, (scorer, kind) in MODELS.items()
        },
    }), encoding="utf-8")
    output = tmp_path / "results"
    run(archive_path, selection, output)
    with (output / "summary.csv").open(encoding="utf-8", newline="") as stream:
        summary = list(csv.DictReader(stream))
    assert [row["model_id"] for row in summary] == list(MODELS)
    assert all(row["n_queries"] == "225" for row in summary)
    assert all(0 <= float(row[key]) <= 1 for row in summary for key in ("MAP", "P", "R", "F1"))
    with (output / "per_query.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 900


def test_f1_uses_harmonic_mean_and_handles_empty_results():
    assert f1(0, 0) == 0
    assert f1(0.25, 0.75) == 0.375
