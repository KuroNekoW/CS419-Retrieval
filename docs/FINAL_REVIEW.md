# Rà soát cuối và bàn giao

Ngày kiểm tra 30/11/2026. Phạm vi là so sánh VSM và BM25 trên BEIR SciFact khi truy vấn có lỗi gõ, với giao thức E0–E4. Báo cáo và slide dùng số liệu P14 đã xác minh. [Báo cáo](../report/report.md) · [Slide PDF](../slides/presentation.pdf) · [Kết quả phân tích](../results/p15-scifact-20261125/analysis.md)

| Hạng mục §16 | Bằng chứng hoặc việc còn lại |
|---|---|
| Phạm vi, mã môn và nhóm | Phạm vi kỹ thuật đã đối chiếu đặc tả. Mã học phần, danh sách 2–3 thành viên, lớp và MSSV chờ nhóm xác nhận. |
| Dataset và nguồn | Đọc thống kê corpus/split và đối chiếu SHA-256 của cả bốn tệp nguồn với manifest. |
| Chọn term và từ vựng | Có thuật toán, DF/CF, tỷ lệ giữ term và TSV ứng viên/term giữ lại cho cả hai analyzer của E0. |
| Index word và char | Có JSON schema, lưu/tải index, thống kê dung lượng và postings. |
| VSM và BM25 | Đối chiếu công thức với mã nguồn và kiểm thử tính tay. Batch scorer có test khớp điểm và thứ tự với scorer truy vấn. |
| CLI và demo | Demo bốn lượt sạch/nhiễu khớp kết quả lưu. Bộ test có ca truy vấn OOV, ranking rỗng và tie-break. |
| Noise và seed | Kiểm tra SHA-256 của 50 bộ biến thể; bốn mô hình cùng điều kiện dùng chung biến thể. |
| E0 | Có 20 ứng viên train và cấu hình thắng đã khóa cho M1–M4. |
| E1–E4 | Đối chiếu đủ 204 manifest và SHA-256 của 204 ranking. Tất cả có 300 truy vấn, gồm tập đủ điều kiện E4. |
| Metric | Có 61.200 dòng per-query, MAP đầy đủ và metric ở cutoff. P12 đã đối chiếu với `ir-measures`. |
| Bảng, biểu đồ và ca truy vấn | Tạo lại 12 tệp P15 khớp SHA-256. Kiểm tra các bảng báo cáo khớp 4 baseline và 40 ô điều kiện nhiễu. |
| Báo cáo | Tám chương, ba sơ đồ, năm biểu đồ, sáu ca truy vấn. Kiểm tra 34 liên kết nội bộ và các nguồn trích dẫn ở P16. |
| Mã và tái lập | Có mã, cấu hình, requirements, README, log test và manifest. Runner chạy lại được theo nhóm với thư mục mới. Chế độ tiếp tục và bỏ qua từng run đã xong chưa có. |
| Thuyết trình và nộp bài | Có slide PDF 8 trang, mã tạo slide và demo chạy được. Phân công thực tế, định dạng và quy định nộp chờ nhóm xác nhận. |

Bộ kiểm tra cuối cho kết quả **30 test và 6 subtest đạt**, `pip check` đạt. [Log test](../results/p18-final-review/tests.log) · [Kết quả xác minh](../results/p18-final-review/verification.json)

## Demo có thể trình bày

Truy vấn 536 trong SciFact có tài liệu qrel dương `16056514`. Bộ nhiễu mixed 20%, seed 42 tạo lỗi `Hypocretin → Hypccretin`. Trên BM25 word, tài liệu này từ hạng 1 xuống 31. Trên BM25 char, nó giữ hạng 1. Đây là một ca minh họa. So sánh trên toàn tập có trong báo cáo. [JSON demo đã kiểm tra](../results/p18-final-review/demo.json)

Nếu chưa có index cục bộ, chạy hai lệnh `build-index` ở mục 3 của README với `--indexes indexes`. Sau đó chạy các lệnh sau từ thư mục gốc. Lấy đủ 31 hit để thấy tài liệu qrel trong biến thể nhiễu word.

```powershell
$py = '.\.venv\Scripts\python.exe'
$clean = 'Hypocretin neurones induce panicprone state in rats.'
$noisy = 'Hypccretin neurones induce panicprone state in rats.'
foreach ($query in @($clean, $noisy)) {
    (& $py -m src.cli search --model bm25 --analyzer word --k1 1.5 --b 0.75 --query $query --top-k 31 |
        ConvertFrom-Json) | Where-Object doc_id -eq '16056514' | Select-Object doc_id, rank, score
    (& $py -m src.cli search --model bm25 --analyzer char --k1 1.2 --b 0.5 --query $query --top-k 31 |
        ConvertFrom-Json) | Where-Object doc_id -eq '16056514' | Select-Object doc_id, rank, score
}
```

## Phạm vi gói bàn giao

Gói ZIP chứa mã nguồn, cấu hình, kiểm thử, tài liệu, báo cáo Markdown, slide PDF, bảng/hình, danh sách term E0, kết quả E0, metric từng lượt và từng truy vấn, các manifest, log và bằng chứng kiểm tra. Corpus gốc, venv, index JSON và khoảng 18,55 GB ranking đầy đủ vẫn nằm trong workspace cục bộ. Khi cần tái chạy ở máy khác, lấy SciFact và làm theo README. Có thể xác minh file ranking gốc bằng manifest P14 hoặc tái tạo sau khi tải dữ liệu.

## Cập nhật theo rubric giảng viên

Bản làm việc hiện tại bổ sung bảng Cranfield chạy trên 225 truy vấn, đồng thời dùng ví dụ SciFact 536 cho cả chọn term, tính điểm và lập chỉ mục. Dùng báo cáo, kịch bản và bộ slide theo rubric dưới đây. Gói ZIP ngày 30/11 là bản rà soát trước đợt cập nhật này. [Báo cáo](../report/report.md) · [Kịch bản](../slides/SPEAKER_SCRIPT.md) · [Slide theo rubric](../slides/presentation-rubric.pdf) · [Kết quả Cranfield](../results/cranfield/summary.csv)
