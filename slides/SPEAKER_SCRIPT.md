# Kịch bản thuyết trình đồ án SciFact

**Thời lượng dự kiến 15 phút**, gồm một đoạn demo hoặc ảnh chụp kết quả. Mỗi phần có gợi ý nội dung để tự thiết kế slide và lời thoại có thể tập đọc. Thay phần trong ngoặc vuông bằng thông tin nhóm. Các mốc tính từ lúc bắt đầu; có thể dành phần hỏi đáp sau phút 15.

| Slide | Nội dung | Mốc nói |
|---|---|---|
| 1 | Mở đầu bằng một lỗi gõ | 0:00–0:50 |
| 2 | Câu hỏi nghiên cứu và dữ liệu | 0:50–2:05 |
| 3 | Word, character n-gram và chỉ mục | 2:05–3:25 |
| 4 | VSM, BM25 và chọn tham số | 3:25–5:15 |
| 5 | Cách sinh lỗi và giữ so sánh công bằng | 5:15–6:40 |
| 6 | Giao thức E0–E4 và cách đọc MAP | 6:40–8:30 |
| 7 | Kết quả chính theo mức nhiễu | 8:30–10:35 |
| 8 | Kết quả theo loại và số lỗi | 10:35–12:05 |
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

## Slide 3 · Word, character n-gram và chỉ mục

**Trên slide.** Dùng hai cột `cancer` và `cancre`. Ở hàng word, mỗi cột có một term. Ở hàng char, đánh dấu các đoạn chung `can`, `anc`, `canc`. Thêm một ví dụ posting list nhỏ `cancer → {D1: 2, D7: 1}`.

**Lời thoại**

Trước khi tính điểm, nhóm chuyển tài liệu và truy vấn thành term. Cả hai dùng cùng bước chuẩn hóa Unicode, chuyển chữ thường và tách dãy chữ hoặc số. Với word unigram, mỗi từ được giữ nguyên thành một term. Vì vậy, *cancer* và *cancre* không còn khớp ở cấp từ.

Với character n-gram, nhóm lấy các đoạn 3, 4 và 5 ký tự liên tiếp bên trong mỗi token. Hai từ trong ví dụ vẫn chia sẻ *can*, *anc* và *canc*. Những đoạn này cho phép truy vấn gõ sai tiếp tục khớp một phần với tài liệu. Cách biểu diễn này cũng có thể tạo khớp giữa các từ khác nghĩa nếu chúng chia sẻ đoạn ký tự.

Sau khi có term, nhóm xây chỉ mục đảo ngược. Chẳng hạn, posting của *cancer* cho biết tài liệu D1 chứa từ đó hai lần và D7 chứa một lần. Khi tìm kiếm, hệ thống đi từ term đến danh sách tài liệu ứng viên. Cùng một loại chỉ mục có thể dùng cho cả VSM và BM25.

## Slide 4 · Hai scorer và bước chọn tham số

**Trên slide.** Vẽ ma trận hai hàng VSM/BM25 và hai cột word/char. Ghi M1–M4 vào từng ô. Bên dưới chỉ giữ ba nhãn `min_df`, `k1`, `b` và các giá trị đã chọn.

**Lời thoại**

Bốn cấu hình đến từ hai lựa chọn riêng. Lựa chọn thứ nhất là biểu diễn word hay char. Lựa chọn thứ hai là cách tính điểm VSM hay BM25. Nhờ vậy, nhóm có thể giữ cùng một scorer rồi so hai biểu diễn, hoặc giữ cùng một biểu diễn rồi so hai scorer.

VSM đưa truy vấn và tài liệu về vector TF-IDF. Từ hiếm có trọng số tương đối cao hơn, sau đó cosine đo mức độ giống nhau giữa hai vector. BM25 cũng dùng tần suất và độ hiếm của term, đồng thời có cơ chế bão hòa. Nếu một từ đã xuất hiện nhiều lần, lần xuất hiện tiếp theo đóng góp thêm ít điểm hơn. BM25 còn điều chỉnh điểm theo độ dài tài liệu.

Ở E0, nhóm thử 20 cấu hình trên tập train sạch và chọn theo MAP. `min_df` là số tài liệu tối thiểu phải chứa term để giữ term trong index. Cả bốn cấu hình chọn `min_df=1`. Với BM25, `k1` điều chỉnh tác động của việc lặp term và `b` điều chỉnh chuẩn hóa độ dài. BM25 word chọn `k1=1,5` và `b=0,75`. BM25 char chọn `k1=1,2` và `b=0,5`. Hai bộ tham số BM25 được chọn riêng. Khi sang test, runner dùng các cấu hình đã khóa từ E0.

## Slide 5 · Nhiễu được tạo thế nào?

**Trên slide.** Minh họa bốn phép sửa bằng từ ngắn. Dùng một ví dụ nhỏ về tỷ lệ mục tiêu và tỷ lệ thực tế, chẳng hạn `8 token × 20% → sửa 2 token`.

**Lời thoại**

Noise trong đồ án là lỗi gõ được tạo có kiểm soát. Bốn phép sửa gồm xóa, chèn, thay một ký tự và đổi chỗ hai ký tự kề nhau khác nhau. Ở chế độ mixed, chương trình chọn giữa những phép khả thi trên token đã chọn.

Tỷ lệ lỗi tính trên số token đủ điều kiện. Ví dụ truy vấn có tám token như vậy, mục tiêu hai mươi phần trăm tương ứng một phẩy sáu token. Khi làm tròn, chương trình sửa hai token, nên tỷ lệ thực tế của truy vấn đó là hai mươi lăm phần trăm. Mỗi token được chọn tối đa một lần.

Nhóm lặp các điều kiện nhiễu với năm seed từ 42 đến 46. Cùng seed, ID và điều kiện tạo lại cùng biến thể. Trong một lượt so sánh, cả bốn cấu hình gặp cùng lỗi gõ, trên cùng tập tài liệu và cùng qrels. Điều này giúp so sánh trực tiếp những ranking sinh ra từ cùng đầu vào.

## Slide 6 · Ma trận thực nghiệm và MAP

**Trên slide.** Tách E0 khỏi bốn nhóm test. Bảng nhỏ ghi E1 sạch, E2 mixed theo tỷ lệ, E3 theo loại lỗi, E4 cố định số token. Đặt tổng **204 lượt test** dưới bảng.

**Lời thoại**

E0 dùng để chọn tham số trên train. Sau đó, E1 đo bốn baseline sạch, mỗi cấu hình có một baseline riêng. E2 thử mixed ở bốn tỷ lệ mục tiêu là mười, hai mươi, ba mươi và năm mươi phần trăm. E3 tách riêng bốn loại lỗi ở mức hai mươi phần trăm. E4 sửa đúng một hoặc hai token và so hai mức trên cùng tập truy vấn đủ điều kiện. Với SciFact, cả 300 truy vấn test đều đủ điều kiện E4.

Độ đo chính là MAP. Trước hết, AP chấm từng truy vấn. Khi gặp một tài liệu có qrel dương, ta tính precision tới vị trí đó. Cộng các precision này rồi chia cho tổng số tài liệu qrel dương của truy vấn. Cách tính này thưởng cho tài liệu liên quan xuất hiện sớm và vẫn tính đến tài liệu liên quan bị bỏ sót. MAP là trung bình AP qua các truy vấn. Nhóm tính trên ranking đầy đủ của các hit có điểm dương. Báo cáo còn có P@5, P@10, Recall@10, nDCG@10 và tỷ lệ ranking rỗng.

Trước khi chạy dữ liệu thật, nhóm dùng smoke test trên corpus nhỏ để kiểm tra các bước nối đúng từ CLI đến tệp kết quả. Số liệu ở các slide tiếp theo lấy từ 204 lượt test trên SciFact thật.

## Slide 7 · Kết quả theo mức nhiễu

**Trên slide.** Dùng [biểu đồ MAP theo tỷ lệ mixed](../results/p15-scifact-20261125/figures/mixed_rate_map.png). Nếu vẽ lại, giữ bốn đường, trục ngang là tỷ lệ mục tiêu, trục dọc là MAP và ghi rõ thanh sai số là độ lệch chuẩn mẫu qua năm seed.

**Lời thoại**

Ở trục ngang là tỷ lệ token dự kiến bị sửa. Mốc không phần trăm là baseline sạch. Với các mức nhiễu, mỗi điểm là MAP trung bình qua năm seed. Thanh sai số biểu diễn độ biến thiên giữa seed.

Đầu tiên, khi truy vấn sạch, BM25 word dẫn đầu với MAP 0,6262. Khi nhìn sang mốc mixed năm mươi phần trăm, BM25 word còn 0,4827, tức giảm khoảng 14,35 điểm phần trăm MAP. BM25 char bắt đầu thấp hơn, ở 0,5975, nhưng tại mức nhiễu đó còn 0,5577. Mức giảm của nó khoảng 3,99 điểm phần trăm.

VSM cũng cho thấy xu hướng tương tự khi so theo biểu diễn. Ở mức năm mươi phần trăm, VSM word giảm khoảng 14,14 điểm phần trăm, còn VSM char giảm khoảng 3,59 điểm. Quan sát chung trong giao thức này là char giảm ít MAP hơn word ở cả bốn tỷ lệ mixed đối với mỗi scorer.

Một điểm cần đọc đúng là chất lượng tuyệt đối và mức suy giảm từ baseline trả lời hai câu hỏi khác nhau. Nếu truy vấn sạch, BM25 word cho MAP cao nhất trong bốn cấu hình. Nếu truy vấn có nhiễu mixed ở mức cao như trong thí nghiệm này, BM25 char giữ được MAP cao hơn. Hai quan sát này cùng có thể đúng vì điểm xuất phát và tốc độ giảm của chúng khác nhau.

## Slide 8 · Loại lỗi và số token bị sửa

**Trên slide.** Dùng [biểu đồ theo loại lỗi](../results/p15-scifact-20261125/figures/error_type_drop.png) và [biểu đồ E4](../results/p15-scifact-20261125/figures/fixed_edits_drop.png). Nếu diện tích hẹp, ưu tiên biểu đồ E3 và ghi hai số BM25 của E4 bên cạnh.

**Lời thoại**

Khi tách từng loại lỗi ở E3, thứ tự theo mức giảm trung bình thay đổi tùy cấu hình. Chẳng hạn substitution gây giảm nhiều nhất cho BM25 word, khoảng 4,30 điểm phần trăm. Với BM25 char, deletion có mức giảm lớn nhất, khoảng 1,62 điểm. Một số thanh độ lệch chuẩn chồng lấn, nên nhóm xem đây là thứ tự quan sát được qua năm seed.

Ở E4, nhóm đổi từ tỷ lệ phần trăm sang số token cố định vì hai truy vấn có độ dài khác nhau có thể được sửa số từ khác nhau dù đặt cùng tỷ lệ. Khi chuyển từ sửa một token sang hai token, cả bốn cấu hình đều giảm MAP thêm. Với hai token lỗi, BM25 word giảm 5,97 điểm phần trăm, còn BM25 char giảm 1,18 điểm so với baseline của từng cấu hình trên cùng tập truy vấn. Kết quả đó bổ sung cho xu hướng đã thấy ở biểu đồ mixed.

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
