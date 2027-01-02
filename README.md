# CS419 - Information Retrieval

Đồ án môn Truy xuất thông tin (CS419.R11) — Trường Đại học Công nghệ Thông tin, ĐHQG TP.HCM.

**Đề tài:** Ảnh hưởng của lỗi chính tả đến hiệu quả truy xuất tài liệu.

Hệ thống sử dụng hai mô hình VSM và BM25, kết hợp với hai phương pháp biểu diễn Word unigram và Character n-gram để đánh giá ảnh hưởng của lỗi chính tả trong truy vấn.

## 1. Cấu trúc thư mục

| Thư mục            | Nội dung                                 |
| -------------------- | ----------------------------------------- |
| `configs/`         | Cấu hình thực nghiệm                  |
| `data/raw/`        | Ngữ liệu SciFact, Cranfield và ngulieu |
| `docs/`            | Tài liệu kiểm định ngữ liệu riêng |
| `notebooks/`       | Notebook và ngữ liệu riêng            |
| `report/`          | Báo cáo đồ án                        |
| `results/`         | Kết quả thực nghiệm và biểu đồ    |
| `src/`             | Mã nguồn chương trình                |
| `tests/`           | Các bài kiểm thử                      |
| `demo_compare.py`  | Demo so sánh thứ hạng truy vấn        |
| `requirements.txt` | Các thư viện cần thiết               |

## 2. Cài đặt môi trường

Môi trường đã kiểm thử sử dụng Python 3.12.10.

### Clone repository

```bash
git clone https://github.com/KuroNekoW/CS419-Retrieval.git
cd CS419-Retrieval
```

### Tạo môi trường ảo

```bash
python -m venv .venv
```

### Kích hoạt môi trường ảo

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux / macOS:

```bash
source .venv/bin/activate
```

### Cài đặt thư viện

```bash
python -m pip install -r requirements.txt
```

## 3. Kiểm tra ngữ liệu

Repository sử dụng ba bộ ngữ liệu.

| Dataset   | Tài liệu | Train | Test |
| --------- | ---------: | ----: | ---: |
| SciFact   |      5.183 |   809 |  300 |
| Cranfield |      1.400 |    — |  225 |
| Ngulieu   |        500 |   100 |   50 |

Kiểm tra tính hợp lệ của dữ liệu:

```bash
python -m src.cli validate-data --dataset scifact
python -m src.cli validate-data --dataset ngulieu --strict
python -m src.cranfield --validate-only
```

Kiểm tra chất lượng ngữ liệu riêng:

```bash
python -m src.dataset_quality --dataset ngulieu --strict --require-checksums --no-write
```

## 4. Chạy demo

So sánh thứ hạng tài liệu giữa truy vấn sạch và truy vấn có lỗi chính tả trên cả bốn cấu hình mô hình.

### Ngữ liệu riêng

```bash
python demo_compare.py --dataset ngulieu --all-models
```

### SciFact

```bash
python demo_compare.py --dataset scifact --all-models
```

### Sử dụng truy vấn có sẵn

Ví dụ QID Q021 — Filtering eligible nodes by required capacity and hardware.

```bash
python demo_compare.py --dataset ngulieu --qid Q021 --all-models --rate 0.2 --seed 42
```

Chương trình tự xây dựng chỉ mục trong bộ nhớ nếu chưa có chỉ mục mặc định.

## 5. Chạy thực nghiệm

Cấu hình thực nghiệm được lưu tại `configs/default.yaml`.

- E0: Lựa chọn tham số.
- E1: Đánh giá truy vấn sạch.
- E2: Đánh giá theo tỷ lệ lỗi.
- E3: Đánh giá theo loại lỗi.
- E4: Đánh giá theo số token bị lỗi.

Các lệnh dưới đây sử dụng ngữ liệu riêng.

### Thống kê ngữ liệu

```bash
python -m src.dataset_stats --dataset ngulieu
```

### Lựa chọn tham số

```bash
python -m src.cli tune --dataset ngulieu --output data/processed/ngulieu/run_01/E0
```

### Thực hiện E1–E4

```bash
python -m src.cli experiment --dataset ngulieu --selected-config data/processed/ngulieu/run_01/E0/selected_config.yaml --output data/processed/ngulieu/run_01/E1-E4
```

### Tổng hợp kết quả và biểu đồ

```bash
python -m src.results_analysis --dataset ngulieu --run data/processed/ngulieu/run_01 --output data/processed/ngulieu/run_01/analysis
```

### Tính các độ đo trên toàn bộ danh sách kết quả

```bash
python -m src.full_metrics --dataset ngulieu --run data/processed/ngulieu/run_01 --output data/processed/ngulieu/run_01/full_metrics
```

Để thực nghiệm trên SciFact, thay `ngulieu` bằng `scifact` trong các lệnh và đường dẫn tương ứng.

Khi chạy lại, sử dụng tên thư mục mới như `run_02` để tránh ghi đè kết quả trước đó.

### Đánh giá Cranfield

```bash
python -m src.cranfield
```

Kết quả trong thư mục `results/` được tổng hợp từ lần chạy tái lập của nhóm. Thời gian thực thi có thể thay đổi tùy theo cấu hình phần cứng và môi trường chạy.

## 6. Chạy bằng Jupyter Notebook

Thư mục [notebooks](notebooks/) chứa hai file:

- `test_ngulieu.ipynb`
- `Ngữ liệu.zip`

Đặt hai file trong cùng thư mục, mở notebook bằng Jupyter Notebook hoặc Google Colab và chạy lần lượt các cell từ đầu đến cuối.

Notebook được thiết kế để thực hiện thực nghiệm trên ngữ liệu riêng mà không cần clone toàn bộ repository.

## 7. Kiểm thử

Chạy toàn bộ bài kiểm thử:

```bash
python -m pytest -q
```

Chạy riêng các bài kiểm thử ngữ liệu riêng:

```bash
python -m pytest tests/test_custom_dataset.py -v
```

## 8. Kết quả

Kết quả thực nghiệm đã được lưu tại:

- [SciFact](results/scifact/)
- [Cranfield](results/cranfield/)
- [Ngữ liệu riêng](results/ngulieu/)

Các thư mục `data/processed/` và `indexes/` chứa dữ liệu trung gian được tạo trong quá trình chạy và không được đưa lên GitHub do dung lượng lớn.
