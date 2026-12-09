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
    with (ROOT / "results/cranfield/summary.csv").open(encoding="utf-8", newline="") as stream:
        cranfield = list(csv.DictReader(stream))
    total = 10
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

        fig = page("Chọn term · word và character n-gram", 2, total)
        points(fig, (
            ("SciFact 536 · Hypocretin → Hypccretin", "Cùng truy vấn và tài liệu dùng một quy tắc chuẩn hóa. Chỉ thay cách biểu diễn."),
            ("Word · giữ nguyên thuật ngữ", "Word unigram phân biệt các term hoàn chỉnh. Hypccretin nằm ngoài từ vựng."),
            ("Char · giữ lại đoạn con khi có lỗi", "Hai token còn 10 n-gram chung, gồm hyp (3 ký tự), cret (4) và retin (5)."),
            ("Điểm đánh đổi", "Char giữ khớp một phần. Các đoạn chung cũng có thể khớp từ khác nghĩa và làm index lớn hơn."),
        ), step=0.145)
        save(fig)

        fig = page("Hai công thức xếp hạng · SciFact 536", 3, total)
        points(fig, (
            ("Tài liệu 16056514 · word index", "TF của hypocretin là 1, DF là 1. Tài liệu dài 220 token, so với trung bình 225,22."),
            ("VSM · cosine trên TF-IDF", "Truy vấn sạch    125,0635 / (75,1778 × 14,0884) ≈ 0,11808."),
            ("BM25 · tổng điểm của các term khớp", "Hypocretin góp 8,2338. State, in và rats góp 7,3487. Tổng sạch là 15,5825."),
            ("Hạng tài liệu sau lỗi", "VSM word từ 4 xuống 50. BM25 word từ 1 xuống 31."),
        ), step=0.145)
        save(fig)

        fig = page("Lập chỉ mục và xử lý truy vấn", 4, total)
        points(fig, (
            ("Lượt 1 · phân tích corpus", "Tính TF, DF và CF, sau đó chọn vocabulary theo ngưỡng DF."),
            ("Lượt 2 · tạo posting list", "Posting thực tế hypocretin → {16056514: 1}. Lưu thêm độ dài, norm và IDF."),
            ("Truy vấn 536 · tra term và lấy ứng viên", "Hypccretin vắng trong word index. Tài liệu 16056514 vẫn khớp state, in và rats."),
            ("Tính điểm và sắp hạng", "Cộng điểm bằng VSM hoặc BM25, rồi sắp giảm dần. Khi hòa, dùng doc ID tăng dần."),
        ), step=0.145)
        save(fig)

        fig = page("E0 chọn tham số, E1–E4 đo trên test", 5, total)
        points(fig, (
            ("E0 · 20 ứng viên trên train sạch", "Chọn min_df=1 cho cả bốn. BM25 word chọn k1=1,5 và b=0,75. Char chọn 1,2 và 0,5."),
            ("E1 · 4 baseline sạch", "Mỗi cấu hình có baseline riêng để tính mức giảm tuyệt đối và tương đối."),
            ("E2 và E3 · 80 lượt mỗi nhóm", "E2 mixed 10%, 20%, 30%, 50%. E3 thử riêng bốn loại lỗi ở mức mục tiêu 20%."),
            ("E4 · 40 lượt cố định một hoặc hai lỗi", "So sánh trên cùng tập đủ hai token và ghép baseline sạch theo đúng ID."),
        ), step=0.145)
        save(fig)

        fig = page("Char giảm ít MAP hơn ở mức nhiễu cao", 6, total)
        picture(fig, "mixed_rate_map", [0.04, 0.15, 0.60, 0.63])
        fig.text(0.67, 0.72, "MAP sạch → mixed 50%", fontsize=17, weight="bold", color=TEAL)
        for i, name in enumerate(NAMES, 1):
            model = f"M{i}"
            before, after = baseline[model]["MAP"], mixed50[model]["MAP_mean"]
            fig.text(0.67, 0.73 - i * 0.095, f"{name}   {number(before)} → {number(after)}",
                     fontsize=15, color=INK)
        fig.text(0.67, 0.20, "300 truy vấn test\nMỗi mức nhiễu dùng 5 seed", fontsize=12, color=MUTED)
        save(fig)

        fig = page("Loại lỗi và số token bị sửa", 7, total)
        picture(fig, "error_type_drop", [0.035, 0.24, 0.465, 0.53])
        picture(fig, "fixed_edits_drop", [0.51, 0.24, 0.465, 0.53])
        fig.text(0.06, 0.17, "E3 · Loại gây giảm mạnh nhất thay đổi theo cấu hình.", fontsize=13, color=INK)
        fig.text(0.53, 0.17, "E4 · Hai token lỗi làm MAP giảm hơn một token.", fontsize=13, color=INK)
        save(fig)

        fig = page("Đánh giá bắt buộc trên Cranfield", 8, total)
        ax = fig.add_axes([0.065, 0.27, 0.87, 0.45])
        ax.axis("off")
        fields = ("MAP", "P", "R", "F1", "F1@10")
        table = ax.table(
            cellText=[[name, *(number(row[key]) for key in fields)]
                      for name, row in zip(NAMES, cranfield, strict=True)],
            colLabels=["Cấu hình", *fields], cellLoc="center", loc="center",
        )
        table.auto_set_font_size(False)
        table.set_fontsize(14)
        table.scale(1, 2.1)
        for (row, _), cell in table.get_celld().items():
            cell.set_edgecolor("#D4DFE7")
            cell.set_facecolor(TEAL if row == 0 else "white" if row % 2 else BG)
            cell.get_text().set_color("white" if row == 0 else INK)
        fig.text(0.065, 0.75, "225 truy vấn sạch · cùng tham số đã chọn trên SciFact", color=MUTED, fontsize=15)
        fig.text(0.065, 0.20, "MAP và P/R/F1 dùng toàn bộ hit có điểm dương. F1@10 dùng top 10.",
                 color=INK, fontsize=13)
        save(fig)

        fig = page("Demo · truy vấn 536", 9, total)
        points(fig, (
            ("Truy vấn sạch", case["original"]),
            ("Truy vấn nhiễu", case["noisy"]),
            (f"Hạng tài liệu qrel dương {relevant}", f"BM25 word {ranks[0][0]} → {ranks[0][1]}. "
             f"BM25 char {ranks[1][0]} → {ranks[1][1]}."),
            ("Đọc kết quả", "Word mất term Hypocretin. Char vẫn giữ được một số đoạn con khớp với tài liệu."),
        ), step=0.145)
        save(fig)

        fig = page("Đổi độ bền lấy chi phí chỉ mục", 10, total)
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
    parser.add_argument("--output", type=Path, default=ROOT / "slides/presentation-rubric.pdf")
    build(parser.parse_args().output)
