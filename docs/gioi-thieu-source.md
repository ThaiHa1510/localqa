# LocalQA CRM V1 · Kiến trúc và hướng dẫn đọc source

Hai câu hỏi dưới đây dùng cùng thuật ngữ nhưng cần hai loại bằng chứng. Đây là cách nhanh nhất để hiểu nên mở file nào.

| Bạn muốn biết gì? | Bắt đầu từ đâu? | Nguồn kết quả |
|---|---|---|
| Tỷ lệ thắng cohort được định nghĩa thế nào? | [app.py](../app.py) | Dòng tài liệu trong [kho nghiệp vụ](../demo_business/rag/metric_definitions.md) |
| Tỷ lệ thắng tháng 11/2026 là bao nhiêu? | [run_report.py](../demo_business/run_report.py) | Giao dịch trong SQLite và ngày chốt |
| Model học cách đọc số và dẫn nguồn ra sao? | [campaigns.py](../demo_business/campaigns.py) | Truy vấn tổng hợp chiến dịch và mẫu JSONL |
| Sửa code xong kiểm tra bằng gì? | [accept_v1.py](../accept_v1.py) | Bộ kiểm thử, đánh giá truy xuất và tái tạo dataset |

Chạy lệnh từ thư mục có `app.py` và `README.md`. Phần đọc tài liệu và báo cáo dùng Python 3.10+ với thư viện chuẩn. Các ví dụ dưới đây chạy được khi tắt mạng.

## 1. Kiến trúc hiện tại

V1 có **ba luồng chạy độc lập**. Người dùng chọn tác vụ bằng lệnh trong Terminal. Chưa có bộ điều phối tự chuyển câu hỏi tiếng Việt sang lệnh SQL. Ví dụ, để biết “Tỷ lệ thắng tháng 11 là bao nhiêu và tính thế nào?”, bạn chạy báo cáo để lấy số rồi tra tài liệu để giải thích công thức.

### Hỏi đáp và báo cáo khi sử dụng ứng dụng

```mermaid
flowchart TD
    U["Người dùng chọn lệnh"] --> Q["app.py · Hỏi tài liệu"]
    U --> B["run_report.py · Lập báo cáo"]
    D["Tài liệu đã duyệt"] --> P["processor.py · Đọc và tách dòng"]
    Q --> P
    P --> R["research.py · Xếp hạng"]
    W["Trọng số truy xuất nếu có"] --> R
    R --> S{"Có --model và có ứng viên?"}
    S -->|Có| L["Ollama chọn mã đoạn"]
    S -->|Không| A["audit.py · Kiểm tra nguồn"]
    L --> A
    A --> O["Trích dẫn, cảnh báo hoặc từ chối"]
    B --> M["metrics_v1.py · Xác định kỳ"]
    M --> C["controls.py · Kiểm tra dữ liệu"]
    C --> K["crm và finance · Tính chỉ số"]
    DB[("SQLite · Lead, hóa đơn, thanh toán")] --> K
    K --> V["controls.py · Đối soát"]
    V -->|Khớp| F["Xuất JSON hoặc Markdown"]
    V -->|Lệch| E["Dừng xuất và báo lỗi"]
```

**Điểm cần nhớ khi debug**. Nếu câu trả lời dẫn sai đoạn, kiểm tra `rank()`, `select()` và `audit()`. Nếu con số trên báo cáo sai, bắt đầu từ `bounds()`, truy vấn SQL và `reconcile()`. Mô hình ngôn ngữ không tham gia tính số tiền. Sơ đồ mô tả lệnh xem báo cáo thông thường. Hai tùy chọn `--verify` và `--close` có nhánh xử lý riêng trong `run_report.py`.

### Chuẩn bị dữ liệu và huấn luyện

```mermaid
flowchart TD
    DOC["Tài liệu và câu hỏi đã duyệt"] --> FIT["app.py --train · fit"]
    FIT --> W[".localqa_weights.json"]
    W --> R["rank khi hỏi tài liệu"]
    DOC --> BUILD["lora/build_dataset.py"]
    BUILD --> MIX["lora/data · Tập chung"]
    CSV["Bank Marketing · CSV đã gộp"] --> CAMP["campaigns.py · campaign_counts"]
    CAMP -->|--export| CRM["Tập CRM riêng"]
    MIX --> VAL["validate_dataset.py"]
    CRM --> VAL
    VAL --> BASE["Chấm model gốc"]
    BASE --> TRAIN["MLX · Tinh chỉnh LoRA"]
    TRAIN --> AD["Adapter riêng"]
    AD --> EVAL["evaluate.py · Chấm lại cùng tập test"]
```

Sơ đồ dưới mô tả thứ tự thao tác. [run_pipeline.sh](../lora/run_pipeline.sh) tự động chạy **nhánh tập chung**. Nhánh CRM cần chọn đúng thư mục dữ liệu và đường dẫn adapter theo [hướng dẫn MLX](nguon-crm.md). Chạy `campaigns.py` không có `--export` chỉ nhập và tổng hợp dữ liệu. Kết quả LoRA chỉ có tác dụng khi tiến trình suy luận nạp adapter tương thích.

**Ranh giới dữ liệu**. Tài liệu CRM nằm trong `demo_business/rag/`. Số liệu An Phú nằm trong các bảng giao dịch. Dữ liệu Bank Marketing dùng bảng `campaign_counts` riêng dù cùng file SQLite. Việc nhập chiến dịch ngân hàng không làm tăng số lead hoặc doanh thu An Phú. [web_research.py](../web_research.py) là lệnh có truy cập mạng, lưu bằng chứng vào `evidence/` để duyệt riêng. Lệnh hỏi đáp không tự gọi trình thu thập web.

## 2. Cấu trúc thư mục và thứ tự đọc code

Các đường dẫn dưới đây tính từ thư mục gốc `LocalQA/`. Nhấp vào tên file để mở mã nguồn khi xem tài liệu trong project đã giải nén.

| Vị trí | Nội dung và cách dùng |
|---|---|
| [README.md](../README.md) và các file Python ở gốc | Điểm vào CLI, xử lý câu hỏi, tìm kiếm, kiểm chứng và chạy kiểm thử. |
| [data/](../data/) và [train.json](../train.json) | Kho mặc định về Sen và ceramic cùng các mẫu ghép câu hỏi với dòng nguồn. Khi dùng CRM, truyền cả kho và file train tương ứng. |
| [eval/](../eval/rag_eval.json) | Các câu hỏi giữ riêng để chấm bộ truy xuất mặc định. CRM có [eval.json](../demo_business/rag/eval.json) riêng. |
| [demo_business/](../demo_business/) | Chứa chương trình tạo database, nhập lead, tính KPI, xuất báo cáo và thử tải. |
| [demo_business/sql/](../demo_business/sql/) | [schema.sql](../demo_business/sql/schema.sql) khai báo bảng gốc, [seed.sql](../demo_business/sql/seed.sql) tạo ví dụ, [v1.sql](../demo_business/sql/v1.sql) bổ sung lịch sử, hoàn tiền, điều chỉnh và khóa kỳ. Hai truy vấn báo cáo nằm trong `cohort.sql` và `balances.sql`. |
| [demo_business/imports/](../demo_business/imports/leads_example.csv) và [open_data/](../demo_business/open_data/bank_sample.csv) | Một bên là mẫu CSV nhập lead An Phú. Bên còn lại là số đếm Bank Marketing theo nhóm. Hai loại CSV dùng hai trình nhập riêng. |
| [demo_business/rag/](../demo_business/rag/) | [Thuật ngữ](../demo_business/rag/glossary.md), [định nghĩa KPI](../demo_business/rag/metric_definitions.md), [quy trình dữ liệu](../demo_business/rag/data_handling.md) và [chính sách báo cáo](../demo_business/rag/report_policy.md). |
| [lora/](../lora/README.md) | Code xây dataset, cấu hình MLX và đánh giá. [data/](../lora/data/manifest.json) và [crm_v1/](../lora/crm_v1/manifest.json) có manifest riêng để truy vết từng tập. |
| `adapters/`, `runs/`, `evidence/` | Sinh ra khi huấn luyện hoặc thu thập. Tương ứng là trọng số học thêm, nhật ký và kết quả đo, tài liệu web chờ duyệt. Những thư mục này có thể chưa tồn tại khi vừa giải nén. |
| [docs/](./) | [Kiến trúc truy xuất](kien-truc.md), [nghiệp vụ V1](crm-v1.md), [đánh giá](danh-gia.md), [nghiệm thu](nghiem-thu.md) và [roadmap](roadmap.md). Roadmap mô tả cả tính năng dự kiến. |

### 12 điểm dừng khi đọc code lần đầu

| Bước | File và hàm nên mở | Câu hỏi cần trả lời khi đọc |
|---:|---|---|
| 1 | [app.py](../app.py) · `main()`, `select()` | Tham số nào chọn kho tài liệu và khi nào chương trình gọi Ollama? |
| 2 | [processor.py](../processor.py) · `read_docs()`, `tokens()` | Một dòng được gắn mã, chuẩn hóa và tách từ thế nào? |
| 3 | [research.py](../research.py) · `fit()`, `idf_table()`, `rank()` | Từ hiếm và các ví dụ đã học tác động thế nào đến thứ tự kết quả? |
| 4 | [audit.py](../audit.py) · `audit()` | Khi nào mã đoạn bị từ chối, khi nào hệ thống yêu cầu đối chiếu? |
| 5 | [db_v1.py](../demo_business/db_v1.py) · `initialize()`, `connect()`, `guards()` | Tạo bản sao, mở kết nối chỉ đọc và chặn ghi vào kỳ đã khóa ở đâu? |
| 6 | [metrics_v1.py](../demo_business/metrics_v1.py) · `compute()`, `crm()`, `finance()` | Cách phân biệt ngày phát sinh giao dịch với ngày quan sát trạng thái lead? |
| 7 | [controls.py](../demo_business/controls.py) · `check_sources()`, `reconcile()` | Dữ liệu đầu vào được kiểm tra trước khi tính ra sao và tổng nào được đối soát sau khi tính? |
| 8 | [campaigns.py](../demo_business/campaigns.py) · `aggregate()`, `install()`, `examples()` | Dòng CSV được gộp và chuyển thành câu hỏi có nguồn thế nào? |
| 9 | [lora/build_dataset.py](../lora/build_dataset.py) · `load_examples()`, `stratified_splits()`, `build()` | Tập chung được chia theo dòng nguồn và thêm tình huống nhiễu, từ chối như thế nào? |
| 10 | [lora/config.yaml](../lora/config.yaml) | Model nền, thư mục dữ liệu, số bước, rank và nơi lưu adapter được chọn ở đâu? |
| 11 | [lora/evaluate.py](../lora/evaluate.py) · `generate_all()`, `grade()`, `summarize()` | Kết quả sinh được chấm theo đáp án, mã nguồn, số liệu và hành vi từ chối ra sao? |
| 12 | [accept_v1.py](../accept_v1.py) · `run()` | Kiểm thử nào dùng database tạm, kiểm thử nào so sánh từng byte của dataset? |

Nếu chỉ cần sửa báo cáo, bắt đầu từ [run_report.py](../demo_business/run_report.py), đọc bước 5–7 rồi đến [reporting.py](../demo_business/reporting.py). Nếu đang học RAG, đi theo bước 1–4 và mở [evaluate_rag.py](../evaluate_rag.py) để xem cách đo. Khi làm việc với LoRA, đọc bước 8–11. Kết thúc mỗi thay đổi bằng bước 12. Bộ nghiệm thu ngoại tuyến không huấn luyện lại Qwen.

## 3. Chạy thử và xem hai câu trả lời

```bash
python3 demo_business/setup_database.py
python3 app.py --data-dir demo_business/rag "Tỷ lệ thắng cohort là gì"
python3 demo_business/run_report.py --month 2026-11 --json
python3 demo_business/run_report.py --month 2026-11 --as-of 2026-12-06
```

Lệnh đầu tạo `demo_business/company_v1.sqlite3` nếu chưa có và giữ nguyên file hiện hữu. Với dữ liệu mẫu, câu hỏi thứ nhất trích dòng 7 của `metric_definitions.md`. Báo cáo thứ nhất trả 20,00%. Báo cáo chốt lại ngày 06/12 trả 40,00%. Phần tiếp theo giải thích vì sao hai kết quả đều đúng.

## 4. Từ câu hỏi đến đoạn trích

Trong [app.main()](../app.py), đặt breakpoint ở ba lệnh sau nếu bạn muốn quan sát trực tiếp.

```python
hits = rank(q, docs, weights)
ids = select(q, hits, docs, args.model)
print(audit(ids, hits, docs, read_docs(folder)))
```

| Biến | Giá trị cần quan sát |
|---|---|
| `docs` | Dictionary ánh xạ mã SHA-256 sang bộ ba tên file, số dòng và nội dung. |
| `hits` | Danh sách mã đoạn đã xếp hạng. Xem `docs[hits[0]]` khi có kết quả. |
| `ids` | Vị trí đánh số từ 1 trong tối đa 5 ứng viên. Mã 1 trỏ tới `hits[0]`, không phải dòng 1 của file. |
| `current` trong audit | Bản tài liệu đọc lại trước khi trả lời. Nếu khác `docs`, hệ thống yêu cầu hỏi lại. |

**Processor.** [read_docs() và tokens()](../processor.py) đọc Markdown hoặc văn bản, chia mỗi dòng thành một đoạn, chuẩn hóa Unicode và lấy tập từ khóa. Vì từ dừng gồm cả “không”, hãy thử cả câu khẳng định và phủ định khi thêm chính sách mới.

**Retriever.** [rank()](../research.py) dùng IDF để tăng trọng số từ hiếm và cộng điểm đã học bằng perceptron. Ví dụ “hóa đơn bị hủy” có thể tìm thấy đoạn dùng từ “void” nhờ các mẫu trong [train.json](../demo_business/rag/train.json). Điểm xếp hạng chỉ dùng để chọn đoạn, không biểu thị xác suất đúng.

**RAG và Qwen.** RAG là cách đưa tài liệu tìm được vào bước xử lý câu hỏi. V1 trả trích dẫn nguyên văn. Mặc định `select()` chuyển tối đa 5 đoạn cho audit. Khi có `--model`, Ollama nhận câu hỏi và các đoạn đó để chọn mã. Ứng dụng chưa tự gọi truy vấn CRM từ câu hỏi tự nhiên. Với dữ liệu nội bộ, chỉ bật model đã xác nhận chạy cục bộ.

**Audit.** [audit.py](../audit.py) kiểm tra mã đoạn, thay đổi tài liệu và khác biệt chuỗi số. Ví dụ “500 triệu” và “500 tỷ” có cùng chuỗi chữ số nên vẫn có thể lọt qua. Các phép đối soát tài chính nằm ở một luồng khác.

## 5. Từ ngày chốt đến báo cáo CRM

Đọc [metrics_v1.py](../demo_business/metrics_v1.py) từ `monthly_report()` đến `compute()`. Hàm đầu mở một giao dịch chỉ đọc để các truy vấn nhìn thấy cùng một phiên bản dữ liệu. Hàm sau điều phối các bước sau.

1. `bounds()` tạo ba mốc ngày. Với tháng 11 và ngày chốt 06/12, `start=2026-11-01`, `cut=2026-11-30`, `asof=2026-12-06`.
2. [check_sources()](../demo_business/controls.py) chặn lỗi tham chiếu, ngày sai, thanh toán không hợp lệ và hoàn vượt khoản đã thu.
3. `crm()` dùng [cohort.sql](../demo_business/sql/cohort.sql) chọn lead tạo từ start đến cut rồi xem ai đã thắng đến asof. Truy vấn riêng đếm deal ký đúng kỳ, kể cả lead tạo trước đó.
4. `finance()` dùng [balances.sql](../demo_business/sql/balances.sql). Tiền thu, tiền hoàn và điều chỉnh được cộng riêng theo hóa đơn trước khi nối. Nếu nối thẳng hai lần thanh toán với ba lần điều chỉnh, sáu dòng kết quả có thể làm số tiền bị cộng lặp.
5. [reconcile()](../demo_business/controls.py) kiểm tra sáu nhóm tổng. [render_markdown()](../demo_business/reporting.py) định dạng kết quả. Cờ `--json` giữ nguyên dữ liệu có cấu trúc để ứng dụng khác sử dụng.

### Bài tập đọc SQL trong 2 phút

Nếu đã cài CLI SQLite, chạy truy vấn chỉ đọc sau hoặc dán phần SELECT vào công cụ quản lý SQLite.

```bash
sqlite3 -readonly -header -column demo_business/company_v1.sqlite3 "
SELECT lead_id, created_at, won_at,
       CASE WHEN won_at <= '2026-11-30' THEN 1 ELSE 0 END AS won_nov,
       CASE WHEN won_at <= '2026-12-06' THEN 1 ELSE 0 END AS won_dec
FROM leads
WHERE created_at BETWEEN '2026-11-01' AND '2026-11-30'
ORDER BY lead_id;"
```

Trong [seed.sql](../demo_business/sql/seed.sql), LED-004 ký ngày 20/11 và LED-008 ký ngày 06/12. Cùng 5 lead ban đầu, số thắng đổi từ 1 lên 2. Tổng deal ký trong tháng 11 vẫn là 3. Tiền thu tháng 11 vẫn là 132 triệu đồng. [Xem báo cáo mẫu](bao-cao-2026-11.md).

## 6. Phân biệt ba thao tác thường gọi là train

| Thao tác | Phần được thay đổi | Cách kiểm tra |
|---|---|---|
| `app.py --train` | Trọng số từ khóa của retriever trong `.localqa_weights.json` tại kho đã chọn | [evaluate_rag.py](../evaluate_rag.py) so sánh trước và sau |
| `campaigns.py --export` | Tạo train, valid, test và manifest từ dữ liệu tổng hợp | [validate_dataset.py](../lora/validate_dataset.py) kiểm tra định dạng, trùng prompt và mã nguồn |
| Tinh chỉnh LoRA bằng MLX | Tạo adapter học thêm hành vi trên model nền | [evaluate.py](../lora/evaluate.py) chấm cùng bộ test trước và sau khi gắn adapter |

**Ví dụ dữ liệu thật trong source.** Mở dòng đầu của [train.jsonl](../lora/crm_v1/train.jsonl). Câu hỏi yêu cầu số quan sát nhóm 05/05 liên hệ một lần. Ba nguồn đưa ra 40 quan sát, 0 đăng ký và 0,00% đăng ký. Đáp án cần lấy **40 quan sát [1]**. Chỉ thấy số 0 hợp lệ trong nguồn chưa đủ để kết luận nó trả lời đúng câu hỏi.

[campaigns.py](../demo_business/campaigns.py) đọc mẫu đã gộp bằng `aggregate()`, nhập vào `campaign_counts` bằng `install()`, rồi `examples()` chia nhóm ngày trước khi sinh câu hỏi. [prompt.py](../lora/prompt.py) tạo ba vai trò system, user và assistant. Các nhãn ngày của tập test được giữ riêng. Xem [nguồn mẫu và giới hạn](nguon-crm.md) trước khi dùng để đánh giá model.

**Lưu ý khi chạy script.** [run_pipeline.sh](../lora/run_pipeline.sh) tạo lại tập chung `lora/data` và ghi adapter vào `adapters/localqa-v2`. Tập CRM riêng nằm ở `lora/crm_v1`. Dùng [lệnh dành cho CRM](nguon-crm.md) nếu muốn huấn luyện tập này. Adapter MLX chưa được tự động nạp vào `app.py`.

## 7. Khi muốn sửa một tính năng

| Mục tiêu | Bắt đầu sửa | Kiểm tra hồi quy |
|---|---|---|
| Thêm cách hỏi đồng nghĩa | [Mẫu CRM](../demo_business/rag/train.json) và câu khác cách diễn đạt trong [eval.json](../demo_business/rag/eval.json) | Huấn luyện lại đúng kho, sau đó chạy đánh giá với `--strict` |
| Đổi cách tính một KPI | SQL, `metrics_v1.py`, `controls.py` và [định nghĩa](../demo_business/rag/metric_definitions.md) | Thêm ca đúng kỳ, lệch kỳ và kỳ trống vào [test_v1.py](../demo_business/test_v1.py) |
| Chỉ đổi bố cục báo cáo | [reporting.py](../demo_business/reporting.py) | JSON đầu ra phải giữ nguyên |
| Nhập lead từ CSV | [import_crm_csv.py](../demo_business/import_crm_csv.py) | Kiểm tra khóa trùng và rollback khi một dòng lỗi |
| Thử tải lớn | [scale_demo.py](../demo_business/scale_demo.py) | Dùng database riêng theo [hướng dẫn nghiệm thu](nghiem-thu.md) |

```bash
# Ghi lại trọng số truy xuất của riêng kho CRM
python3 app.py --data-dir demo_business/rag --train-file demo_business/rag/train.json --train
python3 evaluate_rag.py --data-dir demo_business/rag --train-file demo_business/rag/train.json --eval-file demo_business/rag/eval.json --strict
python3 lora/validate_dataset.py lora/crm_v1
python3 accept_v1.py
```

Để thử chốt kỳ, hãy tạo database riêng. `--close` khóa dữ liệu đến cuối tháng và chưa có lệnh mở khóa. Xem [quy tắc V1](crm-v1.md), [kiến trúc truy xuất](kien-truc.md) và [roadmap](roadmap.md) khi chuẩn bị mở rộng.
