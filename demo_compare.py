"""Compare clean and noisy query rankings on SciFact and ngulieu.

Examples:
    python demo_compare.py --dataset ngulieu --qid Q021 --all-models
    python demo_compare.py --dataset scifact --all-models
    python demo_compare.py --dataset ngulieu --clean "..." --noisy "..."

The demo uses the configurations selected during E0.
Missing default indexes are built in memory.
Existing experiment results are never modified.
"""

import argparse
import hashlib
from pathlib import Path
from textwrap import shorten

import yaml

from src.data_loader import DATASET_PATHS, load_dataset
from src.inverted_index import build_index, load_index
from src.noise_generator import NoiseCondition, generate_noise
from src.preprocessing import AnalyzerConfig
from src.retrieval import search


def show(index, model, clean, noisy, relevant, top):
    """Compare complete rankings and display selected documents."""

    params = (
        {
            "k1": model["k1"],
            "b": model["b"],
        }
        if model["scorer"] == "bm25"
        else {}
    )

    def ranks(text):
        hits = search(
            text,
            model["scorer"],
            index,
            **params,
        )

        return {
            hit.doc_id: hit.rank
            for hit in hits
        }

    clean_ranks = ranks(clean)
    noisy_ranks = ranks(noisy)

    # Preserve the original demo behavior and additionally
    # display all positively judged documents.
    tracked = list(
        dict.fromkeys(
            list(clean_ranks)[:top]
            + list(noisy_ranks)[:1]
            + sorted(relevant)
        )
    )

    print("\n" + "=" * 90)

    print(
        f"{model['model_id']} | "
        f"{model['scorer'].upper()} | "
        f"{index.config.kind.upper()}"
    )

    print(
        f"min_df = {index.config.min_df} | "
        f"max_df_ratio = {index.config.max_df_ratio}"
    )

    if params:
        print(
            f"k1 = {params['k1']} | "
            f"b = {params['b']}"
        )

    print(
        f"Truy vấn sạch: {len(clean_ranks)} tài liệu | "
        f"Truy vấn nhiễu: {len(noisy_ranks)} tài liệu"
    )

    print("-" * 90)

    if not tracked:
        print("Không tìm thấy tài liệu.")
        return

    print(
        f"  {'Doc ID':<14} "
        f"{'Sạch':>7} "
        f"{'Nhiễu':>8} "
        f"{'Thay đổi':>10}  "
        f"Tiêu đề"
    )

    print("-" * 90)

    for doc_id in tracked:
        clean_rank = clean_ranks.get(doc_id)
        noisy_rank = noisy_ranks.get(doc_id)

        if clean_rank is not None and noisy_rank is not None:
            change = f"{noisy_rank - clean_rank:+d}"
        else:
            change = "-"

        marker = "*" if doc_id in relevant else " "

        title = shorten(
            index.titles[doc_id],
            width=48,
            placeholder="...",
        )

        print(
            f"{marker} {doc_id:<14} "
            f"{clean_rank or '-':>7} "
            f"{noisy_rank or '-':>8} "
            f"{change:>10}  "
            f"{title}"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Compare clean and noisy document rankings."
    )

    parser.add_argument(
        "--dataset",
        choices=DATASET_PATHS,
        default="scifact",
        help="Dataset to use. Default: scifact.",
    )

    group = parser.add_mutually_exclusive_group()

    group.add_argument(
        "--qid",
        help="Query ID from the test split.",
    )

    group.add_argument(
        "--clean",
        help="Manually entered clean query.",
    )

    parser.add_argument(
        "--noisy",
        help="Manually entered noisy query.",
    )

    parser.add_argument(
        "--top",
        type=int,
        default=5,
        help="Number of clean results to track.",
    )

    parser.add_argument(
        "--indexes",
        type=Path,
        help="Optional index root directory.",
    )

    parser.add_argument(
        "--all-models",
        action="store_true",
        help="Compare M1, M2, M3 and M4.",
    )

    parser.add_argument(
        "--rate",
        type=float,
        default=0.2,
        help="Mixed noise target rate. Default: 0.2.",
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for noise generation.",
    )

    args = parser.parse_args()

    if args.top < 1:
        parser.error("--top must be at least 1.")

    if not 0 <= args.rate <= 1:
        parser.error("--rate must be between 0 and 1.")

    root = DATASET_PATHS[args.dataset]

    base = args.indexes or Path(
        "indexes"
        if args.dataset == "scifact"
        else "indexes/ngulieu"
    )

    selection = (
        Path("results")
        / args.dataset
        / "selected_config.yaml"
    )

    try:
        if not selection.is_file():
            raise FileNotFoundError(
                f"Missing E0 configuration: {selection}"
            )

        cfg = yaml.safe_load(selection.read_bytes())

        if cfg["split"] != "train":
            raise ValueError(
                "The selected configuration must use train data."
            )

        if set(cfg["models"]) != {"M1", "M2", "M3", "M4"}:
            raise ValueError(
                "Expected four selected models."
            )

        # Verify that the corpus matches the E0 configuration.
        with (root / "corpus.jsonl").open("rb") as stream:
            digest = hashlib.file_digest(
                stream,
                "sha256",
            ).hexdigest()

        if cfg["dev_data_sha256"]["corpus.jsonl"] != digest:
            raise ValueError(
                "Corpus checksum differs from the E0 configuration. "
                "Check the dataset version and file encoding."
            )

        data = load_dataset(root, "test")

        relevant = set()
        noisy = args.noisy

        print("\n" + "=" * 90)
        print("CS419 - INFORMATION RETRIEVAL DEMO")
        print("=" * 90)

        print(f"Dataset: {args.dataset}")
        print(f"Documents: {len(data.corpus)}")
        print(f"Configuration: {selection}")

        # ----------------------------------------------------
        # Query from the real test collection
        # ----------------------------------------------------

        if args.qid is not None:
            if args.qid not in data.qrels:
                raise ValueError(
                    f"Unknown test query ID: {args.qid}"
                )

            clean = data.queries[args.qid]

            relevant = {
                doc_id
                for doc_id, score in data.qrels[args.qid].items()
                if score > 0
            }

            print(f"\nQID {args.qid} - {clean}")
            print(f"Relevant documents: {len(relevant)}")

            if noisy is None:
                condition = NoiseCondition(
                    "mixed",
                    args.seed,
                    target_rate=args.rate,
                )

                row = generate_noise(
                    args.qid,
                    clean,
                    "test",
                    condition,
                )

                noisy = row["noisy"]

                print("\nThông tin sinh lỗi")
                print(f"Noise type: mixed")
                print(f"Seed: {args.seed}")
                print(f"Target rate: {args.rate:.1%}")
                print(f"Eligible tokens: {row['eligible_count']}")
                print(f"Edited tokens: {row['edited_count']}")
                print(f"Actual rate: {row['actual_rate']:.1%}")
                print(f"Status: {row['status']}")

        # ----------------------------------------------------
        # Manually entered query
        # ----------------------------------------------------

        else:
            clean = (
                args.clean
                if args.clean is not None
                else input("Nhập truy vấn sạch: ")
            )

        if noisy is None:
            noisy = input("Nhập truy vấn có lỗi: ")

        if not clean.strip() or not noisy.strip():
            raise ValueError(
                "Hai truy vấn không được để trống."
            )

        print("\n" + "-" * 90)

        print(f"Truy vấn sạch : {clean}")
        print(f"Truy vấn nhiễu: {noisy}")

        if clean == noisy:
            print(
                "Lưu ý: Hai truy vấn giống nhau."
            )

        print("\nChú thích")
        print("  *   Tài liệu được gán nhãn liên quan trong qrels.")
        print("  +   Tài liệu bị tụt hạng.")
        print("  -n  Tài liệu được cải thiện thứ hạng.")
        print("  +0  Tài liệu giữ nguyên thứ hạng.")
        print("  -   Không có thứ hạng hoặc không thể tính chênh lệch.")

        if args.qid is None:
            print(
                "\nTruy vấn nhập thủ công không sử dụng nhãn qrels."
            )

        # ----------------------------------------------------
        # Compare selected models
        # ----------------------------------------------------

        model_ids = (
            ("M1", "M2", "M3", "M4")
            if args.all_models
            else ("M2", "M4")
        )

        index = None

        for model_id in model_ids:
            model = cfg["models"][model_id]

            config = AnalyzerConfig(
                **model["analyzer"]
            )

            # Reuse an index when the analyzer configuration
            # is identical between VSM and BM25.
            if index is None or index.config != config:
                index = None

                index_path = (
                    base
                    / config.kind
                    / "index.json"
                )

                if index_path.is_file():
                    print(
                        f"\nLoading index: {index_path}",
                        flush=True,
                    )

                    index = load_index(index_path)

                    if index.corpus_sha256 != digest:
                        raise ValueError(
                            f"Index belongs to another corpus: "
                            f"{index_path}"
                        )

                    if index.config != config:
                        raise ValueError(
                            f"Index configuration mismatch: "
                            f"{index_path}"
                        )

                elif args.indexes is not None:
                    raise FileNotFoundError(
                        f"Missing index: {index_path}"
                    )

                else:
                    print(
                        f"\nBuilding {config.kind} index in memory...",
                        flush=True,
                    )

                    index = build_index(
                        data.corpus,
                        config,
                        corpus_sha256=digest,
                    )[0]

            show(
                index,
                model,
                clean,
                noisy,
                relevant,
                args.top,
            )

        print("\n" + "=" * 90)
        print("DEMO COMPLETED")
        print("=" * 90)

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        EOFError,
        yaml.YAMLError,
    ) as error:
        parser.exit(1, f"Demo failed: {error}\n")


if __name__ == "__main__":
    main()