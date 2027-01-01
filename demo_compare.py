"""Compare document ranks between two manually entered queries."""

import argparse
from pathlib import Path
from textwrap import shorten

from src.inverted_index import load_index
from src.retrieval import search


def compare(clean_query: str, noisy_query: str, indexes: Path, top: int) -> None:
    print(f"\nTruy vấn sạch: {clean_query}")
    print(f"Truy vấn nhiễu: {noisy_query}")
    print("Thay đổi dương nghĩa là tụt hạng. — nghĩa là tài liệu không xuất hiện trong ranking.")

    for analyzer, k1, b in (("word", 1.5, 0.75), ("char", 1.2, 0.5)):
        index = load_index(indexes / analyzer / "index.json")
        clean_hits = search(clean_query, "bm25", index, k1=k1, b=b)
        noisy_hits = search(noisy_query, "bm25", index, k1=k1, b=b)
        clean_ranks = {hit.doc_id: hit.rank for hit in clean_hits}
        noisy_ranks = {hit.doc_id: hit.rank for hit in noisy_hits}
        tracked = [hit.doc_id for hit in clean_hits[:top]]
        print(f"\nBM25 {analyzer} · {len(clean_hits)} hit sạch · {len(noisy_hits)} hit nhiễu")
        if noisy_hits and noisy_hits[0].doc_id not in tracked:
            tracked.append(noisy_hits[0].doc_id)
            print("Dòng cuối theo dõi thêm tài liệu đứng hạng 1 khi có lỗi.")
        if not tracked:
            print("Cả hai truy vấn đều có ranking rỗng.")
            continue
        print(f"{'Doc ID':<12} {'Hạng sạch':>10} {'Hạng nhiễu':>11} {'Thay đổi':>9}  Tiêu đề")
        for doc_id in tracked:
            clean = clean_ranks.get(doc_id)
            noisy = noisy_ranks.get(doc_id)
            change = f"{noisy - clean:+d}" if clean is not None and noisy is not None else "—"
            title = shorten(index.titles[doc_id], width=58, placeholder="…")
            print(f"{doc_id:<12} {clean or '—':>10} {noisy or '—':>11} {change:>9}  {title}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean", help="Clean query. If omitted, prompt for input.")
    parser.add_argument("--noisy", help="Noisy query. If omitted, prompt for input.")
    parser.add_argument("--indexes", type=Path, default=Path("indexes"))
    parser.add_argument("--top", type=int, default=5, help="Number of clean hits to track.")
    args = parser.parse_args()
    if args.top < 1:
        parser.error("--top must be at least 1")
    try:
        clean = args.clean if args.clean is not None else input("Nhập truy vấn sạch: ")
        noisy = args.noisy if args.noisy is not None else input("Nhập truy vấn có lỗi: ")
        if not clean.strip() or not noisy.strip():
            parser.error("Hãy nhập cả hai truy vấn.")
        compare(clean, noisy, args.indexes, args.top)
    except (OSError, ValueError, EOFError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
