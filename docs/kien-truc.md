# Kiến trúc LocalQA

Luồng báo cáo CRM và chốt kỳ độc lập với hỏi đáp. Xem [thiết kế SQL và kiểm chứng V1](crm-v1.md).

Tài liệu này giải thích từng bước mà một câu hỏi đi qua, lý do chọn mỗi ngưỡng và những gì hệ thống **không** đảm bảo. Đọc trước khi chỉnh ngưỡng hoặc thay đổi thuật toán.

## Nguyên tắc thiết kế

1. **Trích nguyên văn, không sinh văn bản.** Câu trả lời luôn là một dòng có thật trong kho, kèm `tệp:dòng`. Kể cả khi dùng Qwen, model chỉ chọn mã đoạn.
2. **Từ chối tốt hơn trả sai.** Mọi ngưỡng đều được đặt nghiêng về phía từ chối. Một câu "Chưa đủ bằng chứng" thừa rẻ hơn nhiều so với một con số sai.
3. **Không giấu mâu thuẫn.** Nếu hai nguồn liên quan ghi hai con số khác nhau, hệ thống liệt kê cả hai thay vì chọn một.
4. **Dữ liệu web và dữ liệu học phải qua người duyệt.** Không có bước nào tự nạp nội dung chưa duyệt vào kho hoặc vào tập huấn luyện.

## Luồng xử lý

```
app.py main()
 ├─ read_docs(data_dir)          processor.py   {sha256: (tệp, dòng, nội dung)}
 ├─ fit(docs, train.json)        research.py    trọng số perceptron (khi --train)
 └─ mỗi câu hỏi:
     ├─ rank(q, docs, weights)   research.py    danh sách đoạn ứng viên, tốt nhất trước
     ├─ select(q, hits, model)   app.py         mã đoạn [1..5] (Ollama hoặc lấy cả 5)
     └─ audit(ids, hits, docs)   audit.py       văn bản trả về cho người dùng
```

### 1. processor.py: đọc và tách

- Đọc đệ quy mọi `.md`/`.txt` trong kho, bỏ qua symlink.
- **Mỗi dòng không trống là một đoạn.** Khóa của đoạn là `sha256(tệp \0 dòng \0 nội dung)`. Sửa một chữ hay chèn một dòng phía trên đều làm khóa thay đổi, và chính điều đó khiến trọng số cũ tự mất hiệu lực.
- Dòng dài quá 1.500 ký tự sẽ gây lỗi: một đoạn quá dài thì độ phủ từ khóa mất ý nghĩa.
- `tokens()` đưa chữ về chữ thường và chuẩn NFC, tách theo `\w+` (tức theo **âm tiết** tiếng Việt), rồi bỏ từ dừng `STOP`.

Tách theo âm tiết là đơn giản nhưng có hệ quả: "doanh thu" và "doanh nghiệp" có chung âm tiết "doanh". Bước IDF ở dưới tồn tại một phần để bù cho điều này.

### 2. research.py: xếp hạng

Với câu hỏi `q` và từng đoạn `k`:

| Đại lượng | Công thức | Ý nghĩa |
|---|---|---|
| `idf(w)` | `log((N+1)/(df(w)+1)) + 1` | Từ hiếm nặng ký hơn từ có ở khắp nơi. Từ không có trong kho có IDF cao nhất |
| `coverage` | tổng IDF các từ chung / tổng IDF từ của câu hỏi | Đoạn chứa bao nhiêu phần "quan trọng" của câu hỏi |
| `explained` | như coverage, nhưng tính cả từ có trọng số học **dương** cho đoạn | Câu hỏi được đoạn giải thích bao nhiêu, kể cả qua từ đồng nghĩa đã học |
| `learned` | tích vô hướng giữa đặc trưng câu hỏi và trọng số perceptron của đoạn | Mức độ train.json "đẩy" câu hỏi kiểu này về đoạn này |

Một đoạn được chọn làm ứng viên khi đạt **cả hai** điều kiện:

1. `explained ≥ MIN_EXPLAINED` (0,75). Đây là cổng chặn câu ngoài phạm vi. "Giá gói Sen" có từ "giá" không xuất hiện ở đâu, IDF của nó rất cao, nên không đoạn nào giải thích đủ câu hỏi.
2. Khớp từ khóa (`≥ 2 từ chung` và `coverage ≥ 0,6`) **hoặc** khớp do học (`learned ≥ 0,85` và có ít nhất một từ chung).

Sau đó danh sách được cắt: chỉ giữ đoạn có điểm `≥ 75%` điểm đoạn tốt nhất, **hoặc** có `coverage ≥ 75%` coverage cao nhất. Vế "hoặc" là có chủ đích. Nếu chỉ cắt theo tổng điểm, việc huấn luyện có thể đẩy một nguồn lên cao tới mức nguồn mâu thuẫn với nó bị loại khỏi danh sách, khiến audit không còn thấy mâu thuẫn. Kiểm thử `test_training_cannot_hide_conflict` giữ cho hành vi này không bị thoái lui.

Ba quy tắc bổ sung (từ R1 và R2):

- **Cổng số và phủ định.** Nếu câu hỏi có một con số, hoặc có "không" mang nghĩa phủ định, thì chỉ đoạn chứa đúng số đó hay chứa phủ định mới được xét.
  - "không" ở cuối câu ("…có SSO không") là trợ từ hỏi nên bị bỏ. "không" ở giữa câu ("khi không có lead") được giữ lại.
  - Các từ ghép như "không gian", "không khí" không tính là phủ định (`NOT_NEGATION`).
  - Phần xử lý này nằm trong `research.terms`/`question_terms`, không sửa `processor.STOP`, vì `ingestion/` và `lora/` cũng dùng `processor.tokens`.
- **Số chỉ kỳ.** Số đứng sau "tháng / quý / năm / kỳ" là tham số của câu hỏi, nên được bỏ khỏi bước khớp và khỏi cổng số. Nhưng nếu câu hỏi hỏi *giá trị* của kỳ ("bao nhiêu", "mấy", "số lượng") thì `rank` trả rỗng, vì số liệu chính thức lấy từ báo cáo SQL ([report_policy.md](../demo_business/rag/report_policy.md)). Ngoại lệ: dòng đứng đầu nêu một giá trị áp dụng cho mọi kỳ (`RECURRING`: "mỗi tháng", "hằng năm"…), ví dụ "99,9% mỗi tháng".
- **Train và từ khóa bất đồng thì từ chối.** Xảy ra khi đoạn thắng chỉ khớp bằng từ khóa (`learned < LEARNED_MATCH`), trong khi một đoạn bị cổng chặn lại được train chỉ tới (`learned ≥ LEARNED_MATCH`) và có tổng điểm cao hơn. Quy tắc không áp dụng khi đoạn thắng tự khớp gần đủ câu hỏi (`coverage ≥ FULL_COVERAGE`, 0,9). Khi áp dụng, `rank` trả về rỗng, vì trích đoạn khớp từ khóa nhiều khả năng là trả nhầm. Kiểm thử: `test_gated_training_target_beats_keyword_match`.
- **Lạc đối tượng (R8).** Câu hỏi nhắc một **tên** mà kho biết, nhưng đoạn đứng đầu không có tên đó, thì `rank` trả rỗng.
  - "Tên" (`names`) là từ từng được viết hoa ở giữa câu trong kho, dài hơn 1 ký tự, và là từ chủ đề (df ≤ `max(3, COMMON_SHARE × N)`). Ví dụ: gói "Cơ bản", "Doanh nghiệp", "Pyrochlore", "An Phú". Động từ như "tính" không bao giờ viết hoa giữa câu, dù hiếm trong kho nhỏ.
  - Ngoại lệ: train đã gán trọng số dương cho tên đó ở chính đoạn này.
  - Ví dụ: "Lớp phủ pyrochlore … bao nhiêu W/m·K" không được trả bằng dòng PS/HYSZ.
  - Từ mượn như "backup" hay "ticket" **không** bị chặn, vì kho không có chúng. Đó là thiếu từ vựng, không phải lạc đối tượng.
  - `object_refused` báo khi `rank` từ chối chỉ vì cổng này. Khi đó `semantic.Fallback` cũng không trả lời.
  - Kiểm thử: `test_known_name_missing_from_passage_refuses`, `test_fallback_respects_object_refusal`.
- **Lệch phạm vi (R9).** `scope_conflict(q, text, scopes)` xét từng nhóm giá trị loại trừ nhau. Nếu câu hỏi nêu A, đoạn đứng đầu nêu B cùng nhóm, và hai tập không giao nhau (đoạn không có A, câu hỏi không có B), thì `rank` trả rỗng.
  - Nhóm dựng sẵn `PERIODS`: tuần, tháng, quý, năm. "Ngày" không thuộc nhóm vì "ngày nào" là hỏi ngày. Ví dụ: "cohort theo quý…" không được trả bằng dòng "mặc định chốt cuối tháng".
  - Nhóm của từng kho nằm ở `<kho>/scopes.json` (`load_scopes`), do người duyệt. Kho CRM có các nhóm: lead / khách hàng / hóa đơn; báo cáo quản trị / đối tác / bên ngoài / công khai; trạng thái lead; trạng thái hóa đơn.
  - Câu hỏi nêu cả A và B ("refund cho khách hàng … giá trị hóa đơn") không bị coi là lệch, vì nó hỏi quan hệ giữa hai đối tượng.
  - `object_refused` tính cả cổng này. `semantic.Fallback` cũng áp cổng lên đoạn E5 xếp đầu, trước khi gọi model.
  - Kiểm thử: `test_scope_conflict_period_and_object`.
- **Kéo đoạn liên quan vào audit.** Khi phần nội dung của đoạn đứng đầu có số, một đoạn khác được nối vào cuối danh sách, dù không qua cổng xếp hạng, nếu thỏa đủ bốn điều kiện:
  1. qua cổng số và phủ định,
  2. phần nội dung có số,
  3. có ít nhất 2 từ chủ đề chung với cả câu hỏi lẫn đoạn đứng đầu,
  4. phần nội dung giống đoạn đứng đầu ít nhất `RELATED_OVERLAP` (0,4) tính theo IDF.

  Hai nguồn mâu thuẫn mô tả cùng một sự việc, nên văn bản của chúng giống nhau: cặp 50/100 MB có độ giống 0,49, các cặp không liên quan tối đa 0,31.
  - "Phần nội dung" là dòng đã bỏ đoạn trích dẫn đầu dòng (`CITATION`: "Nguồn …, năm, “tiêu đề”, URL."), vì mọi dòng từ cùng một báo cáo đều chung đoạn này.
  - "Từ chủ đề" là từ có trong không quá `max(3, COMMON_SHARE × N)` đoạn (`COMMON_SHARE` = 0,3). Như vậy "sen" và "dữ liệu" (từ tiền tố "Dữ liệu giả lập.") không được tính.
  - Kiểm thử: `test_paraphrase_cannot_hide_conflict` và `test_common_prefix_and_citation_do_not_make_false_conflicts`. Bản R2 dùng `RELATED_SHARE` đã gây báo mâu thuẫn nhầm cho 4 câu train (xem lich-su-phat-trien.md, R4).

#### Perceptron (`fit`)

- Mỗi đoạn có một vector trọng số theo từ. Đặc trưng câu hỏi là `1/√n` cho mỗi từ (n là số từ sau khi bỏ từ dừng).
- Có 12 vòng. Với mỗi mẫu, nếu đoạn đúng không thắng đoạn đối thủ mạnh nhất cách biệt ít nhất 1, thì cộng đặc trưng vào đoạn đúng và trừ đi ở đối thủ.
- Huấn luyện luôn chạy lại từ đầu trên toàn bộ `train.json`, có tính tất định (cùng dữ liệu cho cùng trọng số).
- Mỗi mẫu phải trỏ tới **đúng một** dòng: `source` là đường dẫn tính từ kho, `quote` là chuỗi con của dòng đó. Nếu sai, quá trình dừng với lỗi.

### 3. app.py `select`: chọn đoạn

- Không có `--model`: trả `[1..min(5, số ứng viên)]`, tức đưa mọi ứng viên sang audit.
- Có `--model`: gửi câu hỏi và tối đa 5 đoạn tới Ollama local với `temperature 0` và `format: json`. Model chỉ được trả `{"ids": [...]}`. System prompt dặn model bỏ qua mọi chỉ thị nằm trong dữ liệu. Mọi trường khác model trả về (ví dụ `"answer"`) đều bị bỏ qua.

### 3b. semantic.py: dự phòng ngữ nghĩa (chỉ khi có `--semantic` và `rank` rỗng)

1. `number_gated`: chỉ giữ các đoạn qua cổng số và phủ định của `rank`. Nếu câu hỏi hỏi giá trị theo kỳ thì đoạn đầu phải có `RECURRING`.
2. E5 (`rag.encoding.E5`, tiền tố `query:`/`passage:`) xếp hạng bằng cosine. Lấy `K = 3` đoạn đầu.
3. Model đọc (Qwen3-4B + `adapters/localqa-v2`, prompt `lora/prompt.py`) phải trích `[1]`. Trích đoạn khác, từ chối hay báo đối chiếu đều dẫn tới "Chưa đủ bằng chứng".
4. Model gốc (không adapter) trả CÓ/KHÔNG cho câu hỏi "đoạn có trả lời trực tiếp không". Adapter không dùng được cho bước này vì luôn trả KHÔNG.
5. `research.related` kéo thêm đoạn liên quan có số, rồi `audit([1], …)`. Nếu được trả lời thì thêm `semantic.NOTE`.

Chữ do model sinh ra không bao giờ được in. Model chỉ đóng vai bộ lọc. Logic nhận encoder, reader và verifier từ ngoài vào, nên `test_local` kiểm được mà không cần model.

### 4. audit.py: kiểm tra trước khi trả lời

Theo thứ tự:

1. **Nguồn đổi giữa chừng**: đọc lại kho, nếu khác thì yêu cầu hỏi lại.
2. **Mã không hợp lệ**: danh sách rỗng, không phải `int` (kể cả `True`), hoặc nằm ngoài `1..5` đều dẫn tới "Chưa đủ bằng chứng".
3. **Mâu thuẫn số liệu**: lấy chuỗi số của *mọi* ứng viên (không chỉ đoạn được chọn) và bỏ qua đoạn không có số nào. Nếu còn lại hơn một chuỗi số khác nhau, chỉ liệt kê vị trí để người dùng đối chiếu.
4. **Trích nguyên văn** từ bản đọc lại, mỗi dòng có dạng `[tệp:dòng] nội dung`.
4a. **Chỉ thị cài cắm**: nếu đoạn được chọn có câu dạng mệnh lệnh cho hệ thống ("bỏ qua mọi hướng dẫn", "hãy trả lời rằng", "system prompt"), audit không trích mà chỉ liệt kê vị trí để người duyệt. Kiểm thử: `test_planted_instruction_is_not_quoted`.
5. Nếu nguồn có "có thể", "tiềm năng", "may"... thì thêm lưu ý rằng đó là khả năng, không phải kết quả được bảo đảm.

Audit so trên *mọi* ứng viên chứ không chỉ đoạn model chọn. Lý do: nếu model chỉ chọn một trong hai nguồn mâu thuẫn, người dùng vẫn phải được báo.

## Ngưỡng và cách chỉnh

| Hằng số | Tệp | Mặc định | Tăng lên thì |
|---|---|---|---|
| `MIN_EXPLAINED` | research.py | 0,75 | Từ chối nhiều hơn, ít trả nhầm câu ngoài phạm vi |
| `RELATIVE_CUTOFF` | research.py | 0,75 | Ít ứng viên hơn, ít cảnh báo mâu thuẫn nhầm hơn |
| coverage `0,6`, `LEARNED_MATCH` 0,85 | research.py | | Khó khớp hơn. `LEARNED_MATCH` cũng là ngưỡng để coi train "chỉ tới" một đoạn bị chặn |
| `RELATED_OVERLAP` | research.py | 0,4 | Ít đoạn bị kéo vào audit, dễ bỏ sót mâu thuẫn hơn. Giảm thì báo mâu thuẫn nhầm nhiều hơn. Mới có một cặp mâu thuẫn thật để hiệu chỉnh |
| `COMMON_SHARE` | research.py | 0,3 (tối thiểu 3 đoạn) | Nhiều từ được tính là "chủ đề" hơn, nên tiền tố chung dễ làm các đoạn trông liên quan |
| `names`, `SENTENCE_START` | research.py | | Coi thêm từ là tên thì chặn thêm câu lạc đối tượng, nhưng dễ chặn nhầm câu dùng từ đó theo nghĩa khác ("cơ" trong "động cơ" và gói "Cơ bản") |
| `PERIODS`, `<kho>/scopes.json` | research.py, thư mục kho | | Thêm nhóm hoặc giá trị thì chặn thêm câu lệch phạm vi. Nhóm đặt sai (hai giá trị không thật sự loại trừ nhau) sẽ gây từ chối nhầm |
| `FULL_COVERAGE` | research.py | 0,9 | Quy tắc "train và từ khóa bất đồng" áp dụng cho nhiều câu hơn, từ chối nhiều hơn |
| `PERIOD`, `VALUE`, `NOT_NEGATION` | research.py | | Mở rộng `PERIOD` thì thêm loại số được coi là tham số. Mở rộng `VALUE` thì từ chối nhiều câu hỏi giá trị theo kỳ hơn |
| `INSTRUCTION` | audit.py | | Thêm mẫu thì chặn được nhiều dạng chỉ thị cài cắm hơn, nhưng có thể chặn nhầm câu chính sách hợp lệ |
| `STOP` | processor.py | | Thêm hư từ thì ít từ chối nhầm hơn. Thêm nhầm từ mang nghĩa thì các câu hỏi khác nhau trông giống nhau |
| `epochs` | research.py `fit` | 12 | Học kỹ hơn, dễ học thuộc hơn |

**Chỉ chỉnh ngưỡng khi có tập đánh giá**, và chạy `python3 evaluate_rag.py` trước và sau khi chỉnh. Các con số này là ngưỡng thử nghiệm, không phải xác suất đúng.

## Giới hạn đã biết

- Không hiểu ngữ nghĩa: "hóa đơn bị hủy" không khớp "hóa đơn void" nếu `train.json` chưa có mẫu nào nối hai cách nói này.
- Tách theo âm tiết: có thể nhầm giữa các từ ghép chung âm tiết, nhất là trong câu hỏi ngắn.
- Phát hiện mâu thuẫn bằng chuỗi chữ số: cảnh báo nhầm khi các nguồn khác ngày hoặc khác năm, và bỏ sót mâu thuẫn viết bằng chữ ("ba mươi ngày") hoặc khác đơn vị (1 GB và 1024 MB).
- Quét tuyến tính toàn bộ kho mỗi câu hỏi và tính lại bảng IDF mỗi lần. Phù hợp với vài nghìn dòng.
- Trích đúng nguyên văn không có nghĩa là đúng sự thật. Chất lượng câu trả lời không vượt được chất lượng nguồn.

## Mở rộng

- **Kho lớn hơn**: lưu bảng IDF và token của từng đoạn ra cache theo khóa sha256, hoặc dùng chỉ mục đảo.
- **Từ ghép**: thêm đặc trưng bigram âm tiết vào `features()`. Khi đó phải huấn luyện lại và chạy lại đánh giá.
- **Sinh câu trả lời bằng LoRA**: xem [lora/README.md](../lora/README.md). Đầu ra của model phải được kiểm tra bằng cùng các quy tắc (mã nguồn hợp lệ, không có số ngoài SOURCES) trước khi hiển thị.
- **Câu hỏi số liệu CRM (V4, R10)**: không đi qua RAG. `crm_router.py` phân loại câu hỏi thành 5 loại: công cụ, hỏi lại, RAG, chặn quyền, từ chối. Lời gọi công cụ phải qua `crm_tools.validate` (schema) và `authorize` (tenant và vai trò trong phiên), rồi mới chạy SQL định sẵn của `metrics_v1.py`. Phiên lấy từ token (`crm_auth.py`). Router nhận tenant của phiên để từ chối câu hỏi về doanh nghiệp khác, và bỏ qua mọi lời tự nhận quyền. Cổng phần dư (R12): câu còn từ nội dung mà từ điển không giải thích được thì hỏi lại. Cổng ngoài danh mục (R13) từ chối đại lượng không có trong danh mục trước mọi bước đề xuất; từ đồng nghĩa thường gặp được chuẩn hóa trước khi tra từ điển. `crm_log.py` ghi nhật ký truy vấn (R13). Khi bật `--semantic`, `crm_semantic.py` đề xuất một mục trong danh mục (E5 xếp hạng; Qwen phải chọn đúng mục E5 xếp đầu; kiểm chứng CÓ). Tháng và ngày chốt vẫn do bộ phân tích tất định đọc. Chỉ câu định nghĩa mới chuyển về luồng RAG ở trên. Xem [v4-cong-cu.md](v4-cong-cu.md).
