# Kịch bản thuyết trình đồ án SciFact

**Thời lượng dự kiến 15 phút**, gồm một đoạn demo hoặc ảnh chụp kết quả. Mỗi phần có gợi ý nội dung để tự thiết kế slide và lời thoại có thể tập đọc. Thay phần trong ngoặc vuông bằng thông tin nhóm. Các mốc tính từ lúc bắt đầu; có thể dành phần hỏi đáp sau phút 15.

Theo rubric của giảng viên, dùng slide 1–2 cho **giới thiệu**, slide 3 cho **chọn term**, slide 4 cho **mô hình và công thức**, slide 5 cho **lập chỉ mục và xử lý truy vấn**, và slide 6–10 cho **đánh giá và diễn giải**. Phần đánh giá gồm SciFact và bảng Cranfield bắt buộc.

| Slide | Nội dung | Mốc nói |
|---|---|---|
| 1 | Mở đầu bằng một lỗi gõ | 0:00–0:50 |
| 2 | Câu hỏi nghiên cứu và dữ liệu | 0:50–2:05 |
| 3 | Word và character n-gram | 2:05–3:25 |
| 4 | VSM, BM25 và chọn tham số | 3:25–5:15 |
| 5 | Lập chỉ mục và xử lý truy vấn | 5:15–6:40 |
| 6 | Giao thức E0–E4 và cách đọc MAP | 6:40–8:30 |
| 7 | Kết quả chính theo mức nhiễu | 8:30–10:35 |
| 8 | Kết quả theo loại lỗi và đối chiếu Cranfield | 10:35–12:05 |
| 9 | Demo một truy vấn thật | 12:05–13:50 |
| 10 | Chi phí, giới hạn và kết luận | 13:50–15:00 |

## Slide 1 · Một lỗi gõ có thể đổi thứ hạng

**Trên slide.** Ghi tên đề tài, nhóm và một ví dụ thật với `Hypocretin → Hypccretin`. Tô màu vị trí bị thay đổi. Để trống phần kết quả của ví dụ cho đến slide demo.

**Lời thoại**

Em chào thầy và các bạn. Nhóm em là [tên nhóm]. Hôm nay nhóm trình bày đồ án về ảnh hưởng của lỗi chính tả trong truy vấn đến kết quả tìm kiếm tài liệu.

Giả sử người dùng muốn tìm tài liệu có thuật ngữ *Hypocretin*, nhưng gõ thành *Hypccretin*. Với người đọc, đây vẫn là một lỗi gõ khá dễ nhận ra. Với hệ thống tìm kiếm dựa trên từ, hai cách viết này có thể trở thành hai term khác nhau. Chỉ một thay đổi như vậy có thể làm tài liệu liên quan tụt bao nhiêu hạng? Nếu hệ thống so khớp bằng các đoạn ký tự ngắn thì kết quả thay đổi ra sao? Cuối bài, nhóm sẽ quay lại đúng truy vấn này để minh họa.

## Slide 2 · Dữ liệu và câu hỏi nghiên cứu

**Trên slide.** Hiển thị ba số **5.183 tài liệu**, **809 truy vấn train**, **300 truy vấn test**. Bên cạnh là luồng `query → ranking → đối chiếu qrels`. 

**Lời thoại**

Nhóm dùng BEIR SciFact. Tài liệu gồm tiêu đề và tóm tắt của các bài báo. Truy vấn là các nhận định khoa học bằng tiếng Anh. Mỗi truy vấn có qrels, tức danh sách tài liệu đã được đánh giá là liên quan. Tập test có 339 nhãn liên quan dương cho 300 truy vấn.

Khi tìm kiếm, hệ thống nhận truy vấn và chỉ mục, rồi trả danh sách tài liệu có ID, thứ hạng và điểm. Qrels được dùng sau bước truy xuất để chấm kết quả. Phạm vi của đồ án là tìm tài liệu liên quan đến nhận định. Việc kết luận nhận định đúng hay sai là một bài toán khác.

Nhóm dùng 809 truy vấn train để chọn tham số và 300 truy vấn test để đo kết quả cuối. Trên test, nhóm đo mức giảm chất lượng theo tỷ lệ và loại lỗi. Từ đó, nhóm xem character n-gram có giữ được chất lượng tốt hơn word unigram hay không.

## Slide 3 · Word và character n-gram

**Trên slide.** Dùng hai cột `Hypocretin` và `Hypccretin` từ SciFact 536. Ở hàng word, đánh dấu từ nhiễu là OOV. Ở hàng char, tô các term chung `hyp`, `cret`, `retin`.

**Lời thoại**

Trước khi tính điểm, nhóm chuyển tài liệu và truy vấn thành term. Cả hai dùng cùng bước chuẩn hóa Unicode, chuyển chữ thường và tách dãy chữ hoặc số. Với word unigram, mỗi token thành một term. Ở SciFact 536, phiên bản lỗi *hypccretin* nằm ngoài từ vựng. Word là đối chứng so khớp cả từ, phù hợp khi muốn giữ nguyên các thuật ngữ khoa học.

Với character n-gram, nhóm lấy các đoạn 3, 4 và 5 ký tự liên tiếp bên trong mỗi token. Hai phiên bản của thuật ngữ còn 10 term chung, ví dụ *hyp*, *cret* và *retin*. Nhóm dùng cách này để kiểm tra liệu so khớp một phần có giữ được chất lượng khi sai một ký tự. Các đoạn ngắn cũng có thể khớp giữa những từ khác nghĩa, và số posting tăng làm index lớn hơn.

## Slide 4 · Hai scorer và bước chọn tham số

**Trên slide.** Vẽ ma trận VSM/BM25 × word/char. Dùng ô chú thích công thức và số liệu thật của truy vấn 536, tài liệu 16056514. VSM sạch dùng `125,0635 / (75,1778 × 14,0884) ≈ 0,11808`. BM25 sạch có `8,2338` điểm từ `hypocretin` và `7,3487` từ ba term khác. Chi tiết phép tính ở [báo cáo](../report/report.md#ví-dụ-tính-điểm-trên-scifact).

**Lời thoại**

Bốn cấu hình đến từ hai lựa chọn riêng. Lựa chọn thứ nhất là biểu diễn word hay char. Lựa chọn thứ hai là cách tính điểm VSM hay BM25. Nhờ vậy, nhóm có thể giữ cùng một scorer rồi so hai biểu diễn, hoặc giữ cùng một biểu diễn rồi so hai scorer.

VSM đưa truy vấn và tài liệu về vector TF-IDF. Lấy tích vô hướng chia cho tích hai norm thì tài liệu 16056514 nhận cosine khoảng 0,11808 khi truy vấn sạch. BM25 tính từng term bằng độ hiếm, TF bão hòa và độ dài tài liệu. Với cùng truy vấn và tài liệu, *hypocretin* góp khoảng 8,2338 trong tổng 15,5825 điểm. Khi gõ sai, điểm VSM còn 0,05654, còn BM25 giữ 7,3487 từ ba term khác. Xét thứ hạng trên word, VSM đi từ hạng 4 xuống 50 và BM25 đi từ hạng 1 xuống 31.

Ở E0, nhóm thử 20 cấu hình trên tập train sạch và chọn theo MAP. `min_df` là số tài liệu tối thiểu phải chứa term để giữ term trong index. Cả bốn cấu hình chọn `min_df=1`. Với BM25, `k1` điều chỉnh tác động của việc lặp term và `b` điều chỉnh chuẩn hóa độ dài. BM25 word chọn `k1=1,5` và `b=0,75`. BM25 char chọn `k1=1,2` và `b=0,5`. Hai bộ tham số BM25 được chọn riêng. Khi sang test, runner dùng các cấu hình đã khóa từ E0.

## Slide 5 · Lập chỉ mục và xử lý truy vấn

**Trên slide.** Dùng hai luồng `corpus → đếm DF/CF → ghi posting` và `truy vấn → phân tích term → tra posting → tính điểm → xếp hạng`. Trích posting thật `hypocretin → {16056514: 1}` và ghi `hypccretin` vắng trong index word.

**Lời thoại**

Để xây index, nhóm quét corpus để đếm DF và CF, lọc vocabulary, rồi quét lại để lưu TF theo tài liệu. Posting thật của *hypocretin* có một mục là tài liệu 16056514 với TF bằng một. Index cũng lưu độ dài, IDF và norm cần cho hai scorer.

Khi nhận truy vấn 536, hệ thống phân tích query bằng cùng analyzer, tra từng term trong index, lấy hợp các tài liệu ứng viên, cộng điểm và sắp thứ tự. Khi có lỗi, *hypccretin* vắng trong index word. Tài liệu 16056514 vẫn được xét nhờ các từ *state*, *in* và *rats*. Vì vậy lỗi làm tài liệu mất phần điểm của thuật ngữ chính và tụt hạng.

Giữa bản sạch và bản nhiễu, chỉ mục và qrels được dùng lại. Bốn cấu hình nhận cùng truy vấn biến thể trong một điều kiện để so sánh cách tính điểm và cách chọn term.

## Slide 6 · Ma trận thực nghiệm và MAP

**Trên slide.** Tách E0 khỏi bốn nhóm test. Bảng nhỏ ghi E1 sạch, E2 mixed theo tỷ lệ, E3 theo loại lỗi, E4 cố định số token. Đặt tổng **204 lượt test** dưới bảng.

**Lời thoại**

E0 dùng để chọn tham số trên train. Sau đó, E1 đo bốn baseline sạch, mỗi cấu hình có một baseline riêng. E2 thử mixed ở bốn tỷ lệ mục tiêu là mười, hai mươi, ba mươi và năm mươi phần trăm. E3 tách riêng bốn loại lỗi ở mức hai mươi phần trăm. E4 sửa đúng một hoặc hai token và so hai mức trên cùng tập truy vấn đủ điều kiện. Với SciFact, cả 300 truy vấn test đều đủ điều kiện E4.

Bốn phép sửa là xóa, chèn, thay và đảo hai ký tự kề nhau. Mixed chọn giữa các phép khả thi. Chương trình làm tròn số token cần sửa và chạy với seed 42–46. Cùng seed, truy vấn và điều kiện cho cùng biến thể.

Độ đo chính là MAP. Trước hết, AP chấm từng truy vấn. Khi gặp một tài liệu có qrel dương, ta tính precision tới vị trí đó. Cộng các precision này rồi chia cho tổng số tài liệu qrel dương của truy vấn. Cách tính này thưởng cho tài liệu liên quan xuất hiện sớm và vẫn tính đến tài liệu liên quan bị bỏ sót. MAP là trung bình AP qua các truy vấn. Nhóm tính trên ranking đầy đủ của các hit có điểm dương. Báo cáo còn có P@5, P@10, Recall@10, nDCG@10 và tỷ lệ ranking rỗng.

Trước khi chạy dữ liệu thật, nhóm dùng smoke test trên corpus nhỏ để kiểm tra các bước nối đúng từ CLI đến tệp kết quả. Số liệu ở các slide tiếp theo lấy từ 204 lượt test trên SciFact thật.

## Slide 7 · Kết quả theo mức nhiễu

**Trên slide.** Dùng [biểu đồ MAP theo tỷ lệ mixed](../results/p15-scifact-20261125/figures/mixed_rate_map.png). Nếu vẽ lại, giữ bốn đường, trục ngang là tỷ lệ mục tiêu, trục dọc là MAP và ghi rõ thanh sai số là độ lệch chuẩn mẫu qua năm seed.

**Lời thoại**

Ở trục ngang là tỷ lệ token dự kiến bị sửa. Mốc không phần trăm là baseline sạch. Với các mức nhiễu, mỗi điểm là MAP trung bình qua năm seed. Thanh sai số biểu diễn độ biến thiên giữa seed.

Đầu tiên, khi truy vấn sạch, BM25 word dẫn đầu với MAP 0,6262. Khi nhìn sang mốc mixed năm mươi phần trăm, BM25 word còn 0,4827, tức giảm khoảng 14,35 điểm phần trăm MAP. BM25 char bắt đầu thấp hơn, ở 0,5975, nhưng tại mức nhiễu đó còn 0,5577. Mức giảm của nó khoảng 3,99 điểm phần trăm.

VSM cũng cho thấy xu hướng tương tự khi so theo biểu diễn. Ở mức năm mươi phần trăm, VSM word giảm khoảng 14,14 điểm phần trăm, còn VSM char giảm khoảng 3,59 điểm. Quan sát chung trong giao thức này là char giảm ít MAP hơn word ở cả bốn tỷ lệ mixed đối với mỗi scorer.

Một điểm cần đọc đúng là chất lượng tuyệt đối và mức suy giảm từ baseline trả lời hai câu hỏi khác nhau. Nếu truy vấn sạch, BM25 word cho MAP cao nhất trong bốn cấu hình. Nếu truy vấn có nhiễu mixed ở mức cao như trong thí nghiệm này, BM25 char giữ được MAP cao hơn. Hai quan sát này cùng có thể đúng vì điểm xuất phát và tốc độ giảm của chúng khác nhau.

## Slide 8 · Loại lỗi, số lỗi và đối chiếu Cranfield

**Trên slide.** Ưu tiên bảng dưới đây. Dùng một chú thích ngắn cho E3/E4 hoặc để [biểu đồ theo loại lỗi](../results/p15-scifact-20261125/figures/error_type_drop.png) và [biểu đồ E4](../results/p15-scifact-20261125/figures/fixed_edits_drop.png) ở slide dự phòng.

| Cranfield sạch | MAP | P | R | F1 |
|---|---:|---:|---:|---:|
| VSM word | **0,2816** | 0,0053 | 0,9956 | 0,0105 |
| BM25 word | 0,2794 | 0,0053 | 0,9956 | 0,0105 |
| VSM char | 0,2666 | 0,0051 | 0,9997 | 0,0102 |
| BM25 char | 0,2542 | 0,0051 | 0,9997 | 0,0102 |

**Lời thoại**

Trên SciFact, loại lỗi gây giảm nhiều nhất thay đổi theo cấu hình. Ở E4, khi chuyển từ sửa một token sang hai token, cả bốn cấu hình đều giảm MAP thêm.

Theo yêu cầu của đồ án, nhóm đánh giá thêm 225 truy vấn sạch trên Cranfield với nguyên cấu hình đã chọn trên SciFact. VSM word đạt MAP cao nhất, khoảng 0,2816. P, R và F1 ở bảng này tính trên toàn bộ hit có điểm dương. Cách lấy này đạt recall gần một vì tìm thấy hầu hết tài liệu liên quan, đồng thời precision thấp vì trả về nhiều tài liệu khác. Khi nhìn top 10, BM25 word có F1@10 cao nhất, khoảng 0,2604. Kết quả Cranfield bổ sung một phép đối chiếu trên truy vấn sạch. Để thấy lỗi gõ thay đổi ranking cụ thể thế nào, em chuyển sang demo SciFact 536.

## Slide 9 · Demo truy vấn 536

**Trên slide.** Hiện truy vấn thật, tô màu từ bị gõ sai và đặt bảng hai hàng. Dùng cùng ID tài liệu `16056514` cho toàn bộ so sánh.

| Cấu hình | Hạng khi sạch | Hạng khi nhiễu |
|---|---:|---:|
| BM25 word | 1 | 31 |
| BM25 char | 1 | 1 |

**Lời thoại**

Em quay lại ví dụ mở đầu. Truy vấn 536 là “Hypocretin neurones induce panicprone state in rats.” Trong biến thể mixed hai mươi phần trăm với seed 42, từ đầu tiên đổi thành *Hypccretin*. Qrels đánh dấu tài liệu 16056514 là liên quan.

[Chỉ vào bảng hoặc kết quả CLI.] Khi truy vấn sạch, cả BM25 word và BM25 char đưa tài liệu đó lên hạng một. Sau lỗi gõ, BM25 word đưa nó xuống hạng 31. Cấu hình char vẫn giữ tài liệu ở hạng một. Cách giải thích phù hợp với dữ liệu ca này là word mất khớp của cả thuật ngữ, trong khi char vẫn giữ được một số đoạn con của nó.

Nhóm cũng thấy ca ngược lại. Ở truy vấn 127, BM25 word đưa tài liệu liên quan từ hạng hai lên hạng một khi có lỗi, còn BM25 char đẩy tài liệu đó từ hạng 23 xuống 30. Các ca này cho thấy cùng một phép nhiễu có thể thay đổi tài liệu cạnh tranh theo những cách khác nhau. Kết luận chung vì vậy dựa vào MAP toàn tập, còn demo giúp nhìn thấy cơ chế ở từng truy vấn.

**Chuẩn bị demo.** Lệnh có sẵn trong [FINAL_REVIEW.md](../docs/FINAL_REVIEW.md). Chạy trước buổi thuyết trình và lưu ảnh bốn dòng kết quả. Nếu trình diễn trực tiếp, lấy ít nhất top 31 để thấy tài liệu ở biến thể BM25 word nhiễu. Dùng ảnh đã lưu nếu thời gian chuyển terminal quá lâu.

## Slide 10 · Chi phí và kết luận

**Trên slide.** Đặt hai cột **Word 12,93 MiB** và **Char 73,35 MiB**, kèm một dòng về latency hoặc một phần [biểu đồ chi phí](../results/p15-scifact-20261125/figures/index_cost.png). Kết bài bằng một câu ngắn về độ bền.

**Lời thoại**

Lợi ích của character n-gram đi kèm chi phí. Trên bộ dữ liệu này, index char khoảng 73,35 MiB, so với 12,93 MiB của word. Thời gian truy vấn cũng cao hơn. Chẳng hạn trung vị của BM25 char là khoảng 2,53 mili giây, so với 0,84 mili giây của BM25 word trong phép đo của nhóm.

Tóm lại, BM25 word đạt MAP cao nhất trên truy vấn sạch. Character n-gram giúp giữ MAP tốt hơn khi lỗi mixed tăng, với chi phí lưu trữ và truy vấn cao hơn. Kết quả giới hạn ở SciFact, với qrels tương đối thưa và lỗi gõ tổng hợp. Bước tiếp theo có thể thử lỗi gõ tự nhiên và đánh giá lại trên corpus khác. Nhóm em cảm ơn thầy và các bạn đã lắng nghe. Nhóm em xin nhận câu hỏi.

## Câu hỏi có thể gặp

- **Tại sao gọi là tune?** Nhóm thử một lưới tham số và chọn theo MAP train. VSM và BM25 vẫn tính điểm bằng công thức đã định.
- **Tại sao giữ qrels gốc?** Mục tiêu là xem lỗi gõ ảnh hưởng đến việc tìm tài liệu cho cùng một nhu cầu. Dùng chung qrels giúp đo mức thay đổi đó. Một số lỗi có thể tạo từ thật hoặc đổi nghĩa, đây là giới hạn của nhiễu tổng hợp.
- **Vì sao MAP giảm 14,35 điểm phần trăm?** Đổi chênh lệch MAP 0,1435 sang thang 0–100. Nếu tính tỷ lệ giảm tương đối so với baseline BM25 word, kết quả khoảng 22,92%.
- **Char có luôn tốt hơn không?** Về MAP sạch, BM25 word dẫn đầu. Char giảm ít hơn ở các mức mixed trong thí nghiệm này, và vẫn có truy vấn riêng lẻ mà char xếp hạng kém đi.

Đối chiếu số liệu ở [báo cáo](../report/report.md), [kết quả E0](../results/p15-scifact-20261125/tuning.csv), [baseline](../results/p15-scifact-20261125/baseline.csv), [tổng hợp](../results/p15-scifact-20261125/aggregate.csv) và [ca truy vấn](../results/p15-scifact-20261125/cases.csv).
