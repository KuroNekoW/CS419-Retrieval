"""Export the Vietnamese presentation from the verified P15 artifacts."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

ROOT = Path(__file__).resolve().parents[1]
P15 = ROOT / "results/p15-scifact-20261125"
INK = "#14283D"
MUTED = "#42596C"
TEAL = "#007C76"
BG = "#F3F7FA"
NAMES = ("VSM word", "BM25 word", "VSM char", "BM25 char")


def read_rows(name):
    with (P15 / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def number(value, digits=4):
    return f"{float(value):.{digits}f}".replace(".", ",")


def page(title, current, total):
    fig = plt.figure(figsize=(13.33, 7.5), facecolor=BG)
    fig.text(0.06, 0.88, title, fontsize=29, weight="bold", color=INK)
    fig.text(0.06, 0.05, "Đồ án truy xuất thông tin · BEIR SciFact", fontsize=10, color=MUTED)
    fig.text(0.94, 0.05, f"{current}/{total}", ha="right", fontsize=10, color=MUTED)
    return fig


def points(fig, pairs, *, start=0.76, step=0.16):
    for i, (label, detail) in enumerate(pairs):
        y = start - i * step
        fig.text(0.06, y, label, fontsize=19, weight="bold", color=TEAL)
        fig.text(0.06, y - 0.054, detail, fontsize=14, color=INK, linespacing=1.35)


def picture(fig, name, bounds):
    ax = fig.add_axes(bounds)
    ax.imshow(plt.imread(P15 / "figures" / f"{name}.png"), interpolation="antialiased")
    ax.axis("off")


def build(output: Path):
    baseline = {r["model_id"]: r for r in read_rows("baseline.csv")}
    aggregate = read_rows("aggregate.csv")
    mixed50 = {r["model_id"]: r for r in aggregate if r["experiment_id"] == "E2" and r["rate"] == "0.5"}
    cost = {r["analyzer"]: r for r in read_rows("index_cost.csv")}
    case = next(r for r in json.loads((P15 / "cases.json").read_bytes())["cases"] if r["qid"] == "536")
    relevant, = case["relevant_doc_ids"]
    ranks = [
        tuple(case["models"][model][phase]["relevant_ranks"][relevant] for phase in ("clean", "noisy"))
        for model in ("M2", "M4")
    ]
    total = 8
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream, PdfPages(stream, metadata={
        "Title": "Ảnh hưởng của lỗi chính tả đến truy xuất tài liệu trên BEIR SciFact",
        "Subject": "Đồ án 1 · Truy xuất thông tin",
    }) as pdf:
        def save(fig):
            pdf.savefig(fig)
            plt.close(fig)

        fig = page("Ảnh hưởng của lỗi chính tả đến truy xuất tài liệu", 1, total)
        fig.text(0.06, 0.74, "VSM và BM25 trên BEIR SciFact", color=TEAL, fontsize=25, weight="bold")
        fig.text(0.06, 0.57, "Khi truy vấn bị gõ sai, character n-gram giữ được bao nhiêu chất lượng xếp hạng?",
                 color=INK, fontsize=17)
        fig.text(0.06, 0.36, "5.183 tài liệu       809 truy vấn train       300 truy vấn test",
                 color=INK, fontsize=19, weight="bold")
        fig.text(0.06, 0.17, "Đồ án 1 · Giảng viên TS. Nguyễn Trọng Chỉnh\nNhóm và mã học phần chờ xác nhận",
                 color=MUTED, fontsize=13, linespacing=1.55)
        save(fig)

        fig = page("Từ văn bản đến kết quả tìm kiếm", 2, total)
        points(fig, (
            ("1. Phân tích tài liệu và lập chỉ mục", "Ghép title với abstract. Index đảo ngược ánh xạ term đến tài liệu và TF."),
            ("2. Phân tích truy vấn bằng cùng analyzer", "Word giữ token nguyên. Char lấy các đoạn 3–5 ký tự liên tiếp trong token."),
            ("3. Tính điểm và xếp hạng", "VSM dùng cosine trên TF-IDF. BM25 dùng TF bão hòa, IDF và độ dài tài liệu."),
            ("4. Đối chiếu qrels", "MAP tính trên toàn bộ hit có điểm dương hữu hạn. Báo thêm P@5, Recall@10 và nDCG@10."),
        ), step=0.145)
        save(fig)

        fig = page("Sinh lỗi và kiểm soát phép so sánh", 3, total)
        points(fig, (
            ("Bốn phép sửa", "Xóa, chèn, thay ký tự và đổi chỗ hai ký tự kề nhau. Mixed chọn giữa các phép khả thi."),
            ("Một ví dụ", "Hypocretin → Hypccretin. Truy vấn nhiễu giữ ID và qrels của truy vấn gốc."),
            ("Tái lập với seed 42–46", "Cùng seed, ID và điều kiện tạo cùng biến thể. Bốn cấu hình dùng chung biến thể."),
            ("Làm tròn theo số token đủ điều kiện", "Ví dụ 8 token và mục tiêu 20% thì sửa 2 token, tương ứng 25% thực tế cho truy vấn đó."),
        ), step=0.145)
        save(fig)

        fig = page("E0 chọn tham số, E1–E4 đo trên test", 4, total)
        points(fig, (
            ("E0 · 20 ứng viên trên train sạch", "Chọn min_df=1 cho cả bốn. BM25 word chọn k1=1,5 và b=0,75. Char chọn 1,2 và 0,5."),
            ("E1 · 4 baseline sạch", "Mỗi cấu hình có baseline riêng để tính mức giảm tuyệt đối và tương đối."),
            ("E2 và E3 · 80 lượt mỗi nhóm", "E2 mixed 10%, 20%, 30%, 50%. E3 thử riêng bốn loại lỗi ở mức mục tiêu 20%."),
            ("E4 · 40 lượt cố định một hoặc hai lỗi", "So sánh trên cùng tập đủ hai token và ghép baseline sạch theo đúng ID."),
        ), step=0.145)
        save(fig)

        fig = page("Char giảm ít MAP hơn ở mức nhiễu cao", 5, total)
        picture(fig, "mixed_rate_map", [0.04, 0.15, 0.60, 0.63])
        fig.text(0.67, 0.72, "MAP sạch → mixed 50%", fontsize=17, weight="bold", color=TEAL)
        for i, name in enumerate(NAMES, 1):
            model = f"M{i}"
            before, after = baseline[model]["MAP"], mixed50[model]["MAP_mean"]
            fig.text(0.67, 0.73 - i * 0.095, f"{name}   {number(before)} → {number(after)}",
                     fontsize=15, color=INK)
        fig.text(0.67, 0.20, "300 truy vấn test\nMỗi mức nhiễu dùng 5 seed", fontsize=12, color=MUTED)
        save(fig)

        fig = page("Loại lỗi và số token bị sửa", 6, total)
        picture(fig, "error_type_drop", [0.035, 0.24, 0.465, 0.53])
        picture(fig, "fixed_edits_drop", [0.51, 0.24, 0.465, 0.53])
        fig.text(0.06, 0.17, "E3 · Loại gây giảm mạnh nhất thay đổi theo cấu hình.", fontsize=13, color=INK)
        fig.text(0.53, 0.17, "E4 · Hai token lỗi làm MAP giảm hơn một token.", fontsize=13, color=INK)
        save(fig)

        fig = page("Demo · truy vấn 536", 7, total)
        points(fig, (
            ("Truy vấn sạch", case["original"]),
            ("Truy vấn nhiễu", case["noisy"]),
            (f"Hạng tài liệu qrel dương {relevant}", f"BM25 word {ranks[0][0]} → {ranks[0][1]}. "
             f"BM25 char {ranks[1][0]} → {ranks[1][1]}."),
            ("Đọc kết quả", "Word mất term Hypocretin. Char vẫn giữ được một số đoạn con khớp với tài liệu."),
        ), step=0.145)
        save(fig)

        fig = page("Đổi độ bền lấy chi phí chỉ mục", 8, total)
        points(fig, (
            ("Chất lượng", "BM25 word dẫn đầu khi sạch. BM25 char đạt MAP cao nhất ở mixed 30% và 50%."),
            ("Chi phí", f'Index char {number(cost["char"]["size_MiB"], 2)} MiB, word '
             f'{number(cost["word"]["size_MiB"], 2)} MiB. Char có latency truy vấn cao hơn.'),
            ("Giới hạn", "Một benchmark khoa học, qrels thưa và lỗi gõ giả lập. Mức chênh mô tả 5 seed."),
            ("Kết luận", "Character n-gram là lựa chọn hữu ích khi cần giữ chất lượng truy xuất trước lỗi gõ."),
        ), step=0.145)
        save(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "slides/presentation.pdf")
    build(parser.parse_args().output)
