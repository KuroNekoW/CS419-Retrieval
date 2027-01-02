# CS419 · Ngữ liệu tiếng Anh về khoa học máy tính · 1.1

Đây là bản 1.1 do AI soạn và rà soát. AI đã chốt 6 cặp cần phân xử, chưa có kiểm duyệt độc lập của con người. Bốn tệp thực nghiệm giữ nguyên từng byte so với RC1. Nội dung gồm các ví dụ giả định và các bài cùng nhóm dùng chung khung diễn đạt. Không coi đây là nhật ký truy vấn thực hoặc ngữ liệu do con người tự viết hoàn toàn. Trình bày nguồn gốc và quy trình duyệt thực tế với giảng viên.

Mỗi dòng corpus.jsonl có _id, title, text, metadata. Mỗi dòng queries.jsonl có _id, text, metadata. Chủ đề trong metadata chỉ dùng khi kiểm tra, không làm đặc trưng xếp hạng. Các bảng qrels dùng tab, chỉ chứa cặp có nhãn 1. Không có trong bảng nghĩa là chưa được ghi nhận liên quan, không phải kết luận của người chấm. Dùng UTF-8, LF và kiểm tra file_sha256 trong dataset_manifest.json.

500 bài dài 101–131 token, 150 truy vấn sạch dài 6–14 token. Mỗi chủ đề gồm 5 nhóm nhỏ. Mỗi nhóm nhỏ có 10 bài, 2 truy vấn train và 1 test. Dùng chung kho tài liệu và nhóm chủ đề. Phân chia này kiểm tra truy vấn mới trong miền đã biết. Train có 203 cặp dương cho 100 truy vấn. Test có 97 cặp dương cho 50 truy vấn. 298 tài liệu nhận ít nhất một nhãn dương. Không ép mọi bài đều là đáp án.

Không dùng kết quả test để chọn tham số hoặc sửa nhãn theo điểm mô hình. Khi đổi nội dung hoặc nhãn, lưu phiên bản mới, tạo lại mã băm từ dữ liệu đã duyệt và chạy lại từ E0. Tránh dùng chỉ mục và kết quả của bản trước.
