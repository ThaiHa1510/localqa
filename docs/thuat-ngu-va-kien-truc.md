# LocalQA · Thuật ngữ, sơ đồ kiến trúc và các thành phần

Tài liệu dành cho người mới vào dự án: biết Python, chưa quen RAG, LLM hay LoRA. Đọc tài liệu này trước, rồi mới đọc các tài liệu chuyên sâu được liên kết ở từng mục.

Nội dung:
1. LocalQA làm gì, và vì sao mỗi loại câu hỏi đi một đường riêng
2. RAG là gì, tại sao cần RAG
3. LLM, LoRA và các cách tinh chỉnh model
4. Sơ đồ kiến trúc
5. Các thành phần trong source code
6. Quy trình phát triển: vòng, lô niêm phong, rollback
7. Bảng thuật ngữ (tra theo vần)

---

## 1. LocalQA làm gì

LocalQA là hệ thống hỏi đáp tiếng Việt **chạy hoàn toàn trên máy nội bộ**, không gửi dữ liệu ra dịch vụ ngoài. Có hai loại câu hỏi, và mỗi loại đi một đường khác nhau:

| Loại câu hỏi | Ví dụ | Đi đường nào | Vì sao |
|---|---|---|---|
| **Quy định, định nghĩa, tài liệu** | "Tỷ lệ thắng cohort tính thế nào?", "Gói Cơ bản có SSO không?" | **RAG**: tìm dòng trong kho tài liệu và trích nguyên văn | Câu trả lời đã có sẵn trong một dòng tài liệu, chỉ cần tìm đúng dòng |
| **Số liệu** | "Tháng 11/2026 có bao nhiêu lead mới?", "Công nợ quá hạn đến 15/12/2026?" | **Công cụ (V4)**: chọn một truy vấn SQL định sẵn và chạy trên CSDL chỉ đọc | Con số phải tính trên **toàn bộ** bản ghi, đúng ngày chốt và đúng quyền. Ghép vài đoạn văn bản gần nghĩa sẽ bỏ sót bản ghi |

Ba nguyên tắc xuyên suốt (chi tiết ở [kien-truc.md](kien-truc.md)):
- **Trích nguyên văn, không sinh văn bản.** Câu trả lời là một dòng có thật trong kho, kèm `tệp:dòng`. Model, nếu có dùng, chỉ đóng vai bộ lọc.
- **Từ chối tốt hơn trả sai.** "Chưa đủ bằng chứng" hoặc một câu hỏi lại rẻ hơn nhiều so với một con số sai.
- **Không giấu mâu thuẫn.** Hai nguồn ghi hai con số khác nhau thì báo cả hai.

---

## 2. RAG là gì, tại sao cần RAG

**RAG** (Retrieval-Augmented Generation, "sinh có truy xuất") là cách cho một hệ thống AI trả lời dựa trên **tài liệu của chính tổ chức**, thay vì dựa vào trí nhớ của model. Có hai bước:
1. **Truy xuất** (retrieval): tìm vài đoạn tài liệu liên quan tới câu hỏi.
2. **Sinh** (generation): đưa các đoạn đó cùng câu hỏi cho LLM để nó viết câu trả lời.

### Vì sao không hỏi thẳng LLM?

| Vấn đề khi hỏi thẳng LLM | RAG giải quyết thế nào |
|---|---|
| Model không biết dữ liệu nội bộ (quy định công ty, bảng giá, chính sách công nợ) | Đưa đúng đoạn tài liệu vào lúc hỏi |
| **Ảo giác** (hallucination): model tự tin bịa ra con số hoặc quy định | Câu trả lời phải dựa trên nguồn; không có nguồn thì từ chối |
| Không kiểm chứng được câu trả lời | Mỗi câu trả lời kèm vị trí nguồn (`tệp:dòng`) |
| Tài liệu đổi thì phải huấn luyện lại model | Chỉ cần cập nhật kho tài liệu; không động vào model |
| Phân quyền: không phải ai cũng được đọc mọi tài liệu | Lọc tài liệu theo quyền **trước khi** tìm kiếm |

### RAG trong LocalQA khác RAG thông thường ở đâu

LocalQA chặt hơn RAG thông thường ở bước 2: **không để model viết câu trả lời**. Code trích nguyên văn dòng nguồn, nên không có chữ nào do model sinh ra tới tay người dùng. Có ba mức:

| Mức | Bước truy xuất | Bước "sinh" | Ở đâu |
|---|---|---|---|
| V1 (mặc định) | Từ khóa có trọng số IDF + perceptron đã học từ `train.json`, cùng nhiều cổng chặn | Không có model; code trích dòng. Tùy chọn: model Ollama chỉ được chọn **mã đoạn** | [app.py](../app.py), [research.py](../research.py), [audit.py](../audit.py) |
| V1 + `--semantic` (R6–R7) | Khi V1 từ chối: E5 tìm theo nghĩa | Qwen + LoRA **chọn** đoạn, model gốc **kiểm chứng** CÓ/KHÔNG, code trích | [semantic.py](../semantic.py) |
| V3 (thử nghiệm) | Từ khóa + vector, hợp nhất bằng RRF, lọc quyền | LLM cục bộ sinh câu trả lời, rồi kiểm lại với nguồn | [rag/](../rag/), [ingestion/](../ingestion/) |

### Tại sao số liệu không đi qua RAG

"Tổng tiền thu tháng 11" cần cộng **mọi** phiếu thu hợp lệ trong tháng, trừ phiếu hủy, tính theo ngày thu. RAG chỉ lấy vài đoạn "gần nghĩa nhất", nên tổng sẽ thiếu. Vì vậy V4 dùng **công cụ**: SQL định sẵn, tham số có schema, chạy trên CSDL chỉ đọc. RAG vẫn trả lời phần định nghĩa ("tiền thu tính theo ngày nào?"). Xem [v4-cong-cu.md](v4-cong-cu.md).

---

## 3. LLM, LoRA và các cách tinh chỉnh model

### LLM dùng trong dự án

| Model | Vai trò | Chạy bằng |
|---|---|---|
| **Qwen3-4B-Instruct** (lượng tử hóa 4-bit) | Bước đọc và kiểm chứng của `--semantic`; tạo dữ liệu đánh giá LoRA | MLX trên Mac (`mlx-community/Qwen3-4B-Instruct-2507-4bit`) |
| **multilingual-e5-small** (E5) | Mã hóa câu thành vector để tìm theo nghĩa. Đây không phải LLM sinh chữ | `models/multilingual-e5-small`, chạy cục bộ |
| Model Ollama tùy chọn | `app.py --model`: chỉ chọn mã đoạn `[1..5]` | Ollama cục bộ |

### Tinh chỉnh model là gì

Model nền đã học ngôn ngữ chung. **Tinh chỉnh** (fine-tuning) là huấn luyện thêm trên dữ liệu của mình để model làm tốt một **hành vi** cụ thể: trích đúng mã nguồn, từ chối khi nguồn thiếu, báo mâu thuẫn. Tinh chỉnh **không** phải cách nạp kiến thức mới. Kiến thức (quy định, số liệu) thì để RAG và SQL lo.

Trước khi tinh chỉnh, hãy xác định đúng chỗ sai ([lora-tinh-chinh-llm.md § 1](lora-tinh-chinh-llm.md)). Số sai thường do SQL; tìm thiếu thường do retriever. LoRA chỉ sửa được lỗi **hành vi** của model.

### Các cách tinh chỉnh, từ nhẹ đến nặng

| Cách | Thay đổi gì | Chi phí | Khi nào dùng | Trong LocalQA |
|---|---|---|---|---|
| **Viết prompt** (prompt engineering) | Chỉ dẫn và ví dụ trong câu lệnh gửi model | Gần như bằng 0 | Luôn thử đầu tiên | System prompt ở [lora/prompt.py](../lora/prompt.py), [crm_semantic.py](../crm_semantic.py) |
| **Few-shot** | Đưa vài ví dụ mẫu vào prompt | Prompt dài hơn | Định dạng đầu ra khó | Không dùng |
| **LoRA** | Học hai ma trận nhỏ A, B gắn vào một số lớp; trọng số gốc giữ nguyên | Thấp: adapter vài MB, chạy được trên Mac | Lỗi hành vi lặp lại mà prompt không sửa được | `adapters/localqa-v2`, cấu hình [lora/config.yaml](../lora/config.yaml) |
| **QLoRA** | LoRA trên model nền đã lượng tử hóa 4-bit | Thấp hơn nữa về RAM | Máy ít RAM | Thực tế đang dùng: model nền 4-bit + LoRA |
| **DoRA** | Biến thể của LoRA, tách độ lớn và hướng của trọng số | Gần như LoRA | Khi LoRA chưa đủ | MLX hỗ trợ (`fine_tune_type: dora`), chưa thử |
| **Tinh chỉnh toàn bộ** (full fine-tune) | Cập nhật mọi trọng số | Rất cao: nhiều GPU/RAM, mỗi bản là một model đầy đủ | Thay đổi lớn về miền | Không dùng |
| **Học theo sở thích** (RLHF, DPO) | Dạy model chọn câu trả lời được ưa hơn | Cần dữ liệu cặp tốt/xấu | Văn phong, an toàn | Không dùng |
| **Chưng cất** (distillation) | Model nhỏ học theo model lớn | Cần model lớn | Muốn chạy nhanh hơn | Không dùng |

### LoRA hoạt động thế nào (tóm tắt)

Một lớp tuyến tính tính `y = xW`. LoRA giữ `W` cố định và học thêm `A` (d × r) và `B` (r × d):

**y = xW + s · (xA)B**

- `r` (rank) nhỏ, ví dụ 8. Với lớp 4.096 × 4.096, phần thêm chỉ khoảng 0,39% số tham số của lớp.
- `s` (scale) điều chỉnh mức ảnh hưởng của phần học thêm.
- Phần học được lưu riêng thành **adapter**. Gắn adapter vào đúng model nền thì có hành vi mới; bỏ adapter thì về model gốc.

Cấu hình đang dùng ([lora/config.yaml](../lora/config.yaml)):

| Tham số | Giá trị | Ý nghĩa |
|---|---|---|
| `rank` | 8 | Kích thước nhánh LoRA |
| `scale` | 20.0 | Hệ số `s` |
| `dropout` | 0.05 | Tắt ngẫu nhiên 5% khi học, chống học thuộc |
| `num_layers` | 16 | Số lớp cuối được gắn LoRA |
| `iters`, `batch_size` | 165, 2 | ~1,5 lượt qua ~220 mẫu |
| `learning_rate` | 5e-5 | Bước cập nhật |
| `mask_prompt` | true | Chỉ tính loss trên câu trả lời, không học thuộc nguồn và system prompt |

Ghi chú từ lần chạy 330 bước: **val loss** thấp nhất ở bước 110–165 (0,061), rồi tăng lên 0,076 ở bước 330. Đó là dấu hiệu **học thuộc** (overfitting). Muốn cải thiện thì tăng dữ liệu, không tăng số bước.

Chi tiết, kèm bài tính tay bằng Python và quy trình huấn luyện bằng MLX: [lora-tinh-chinh-llm.md](lora-tinh-chinh-llm.md), [lora/README.md](../lora/README.md).

### Ba thao tác cùng gọi là "train" nhưng khác nhau

| Thao tác | Học cái gì | Kết quả | Đo bằng |
|---|---|---|---|
| `app.py --train` | Trọng số perceptron của **bộ xếp hạng** V1 (không động tới LLM) | `.localqa_weights.json` của kho | [evaluate_rag.py](../evaluate_rag.py) |
| `lora/build_dataset.py`, `campaigns.py --export` | Không học. Chỉ **tạo dữ liệu** JSONL cho LoRA từ dòng nguồn có thật | `lora/data/*.jsonl`, `lora/crm_v1/*.jsonl` | `manifest.json` (hash dữ liệu) |
| `mlx_lm.lora -c lora/config.yaml` | Adapter LoRA cho **Qwen** | `adapters/localqa-v2` | [lora/evaluate.py](../lora/evaluate.py) so model gốc và model + adapter |

Một quan sát thực tế (R6): adapter hợp với vai **chọn đoạn**, nhưng dùng làm bước **kiểm chứng** thì luôn trả KHÔNG. Vì vậy `--semantic` dùng model gốc cho bước kiểm chứng.

---

## 4. Sơ đồ kiến trúc

### 4.1. Toàn cảnh: một câu hỏi đi đâu

```mermaid
flowchart TD
    U["Người dùng"] -->|"câu hỏi tài liệu"| APP["app.py (V1 RAG)"]
    U -->|"câu hỏi số liệu + token"| ASK["crm_ask.py (V4)"]
    ASK --> AUTH["crm_auth.session: token → tenant, vai trò"]
    AUTH -->|"token sai/hết hạn"| X1["Không mở phiên"]
    AUTH --> ROUTE["crm_router.route"]
    ROUTE -->|"tool"| TOOLS["crm_tools: validate → authorize → execute"]
    ROUTE -->|"rag (định nghĩa)"| APP
    ROUTE -->|"clarify / refuse"| R1["Hỏi lại / từ chối"]
    ROUTE -.->|"chỉ thiếu chỉ số, có --semantic"| SEM4["crm_semantic: E5 + Qwen đề xuất"]
    SEM4 -.-> TOOLS
    TOOLS -->|"vai trò không đủ quyền"| R2["deny"]
    TOOLS --> SQL["metrics_v1: SQL định sẵn, CSDL chỉ đọc của tenant"]
    SQL --> OUT1["Số liệu + kỳ + ngày chốt + đối soát"]
    ASK --> LOG["crm_log: nhật ký (không token, không số)"]
    APP --> OUT2["Dòng trích nguyên văn + tệp:dòng, hoặc 'Chưa đủ bằng chứng'"]
```

### 4.2. Luồng RAG V1 (trích nguyên văn)

```mermaid
flowchart LR
    D["Kho .md/.txt"] --> P["processor.read_docs: mỗi dòng là một đoạn, khóa sha256"]
    T["train.json"] --> F["research.fit: perceptron"]
    Q["Câu hỏi"] --> RK["research.rank: IDF + trọng số học + các cổng"]
    P --> RK
    F --> RK
    RK -->|"rỗng + --semantic"| SEM["semantic.Fallback: E5 top-3 → Qwen+LoRA chọn → model gốc kiểm chứng"]
    RK -->|"có ứng viên"| SEL["app.select: lấy mã đoạn (Ollama tùy chọn)"]
    SEM --> AUD
    SEL --> AUD["audit: đọc lại nguồn, mâu thuẫn số, chỉ thị cài cắm"]
    AUD --> A["Trích [tệp:dòng] hoặc từ chối / báo đối chiếu"]
```

Các cổng của `rank` (chi tiết ở [kien-truc.md § 2](kien-truc.md)):
- độ giải thích câu hỏi (`MIN_EXPLAINED`);
- cổng số và phủ định;
- số chỉ kỳ;
- train và từ khóa bất đồng thì từ chối;
- lạc đối tượng (R8);
- lệch phạm vi (R9, `scopes.json`).

### 4.3. Luồng số liệu V4 (công cụ có schema)

```mermaid
flowchart TD
    Q["Câu hỏi"] --> A{"SQL / chỉ dẫn hệ thống?"}
    A -->|"có"| RF["refuse"]
    A --> C["Gỡ lời tự nhận quyền (CLAIMS)"]
    C --> W{"Ghi/sửa/xóa, dữ liệu cá nhân,<br/>doanh nghiệp khác, dự báo?"}
    W -->|"có"| RF
    W --> DF{"Định nghĩa / cách tính?"}
    DF -->|"có"| RG["rag"]
    DF --> OC{"Đại lượng ngoài danh mục?<br/>(trung bình, số ngày, trạng thái…)"}
    OC -->|"có"| RF
    OC --> DT["Đọc tháng, ngày chốt (dates);<br/>chuẩn hóa từ đồng nghĩa"]
    DT --> CL{"Thiếu năm, kỳ tương đối,<br/>ngày thiếu năm, mơ hồ, hai chỉ số?"}
    CL -->|"có"| CF["clarify"]
    CL --> M["Khớp chỉ số (LEXICON) → kpi / breakdown / aging / compare"]
    M --> RS{"Cổng phần dư: còn từ chưa hiểu?"}
    RS -->|"có"| CF
    RS --> V["validate (schema) → authorize (vai trò phiên) → SQL"]
    CF -.->|"--semantic, chỉ khi thiếu chỉ số"| SP["E5 + Qwen: chấp nhận khi đồng thuận + kiểm chứng CÓ"]
    SP -.-> V
```

Thứ tự này là có chủ đích: mọi quy tắc an toàn chạy **trước** bước đề xuất bằng model. Model không bao giờ chọn được tenant, vai trò hay CSDL.

### 4.4. Dữ liệu và huấn luyện

```mermaid
flowchart LR
    K["Kho tài liệu đã duyệt"] --> TJ["train.json (câu hỏi → dòng nguồn)"]
    TJ --> PW["app.py --train → trọng số perceptron"]
    K --> BD["lora/build_dataset.py"]
    DB["CSDL CRM giả lập"] --> CP["campaigns.py --export"]
    BD --> J["lora/data/*.jsonl"]
    CP --> J2["lora/crm_v1/*.jsonl"]
    J --> ML["mlx_lm.lora (Qwen3-4B 4-bit)"]
    ML --> AD["adapters/localqa-v2"]
    AD --> EV["lora/evaluate.py: gốc vs gốc + adapter"]
    AD --> SM["semantic.py (bước chọn đoạn)"]
    WEB["web_research.py"] -->|"chỉ sau khi người duyệt"| K
```

### 4.5. Vòng phát triển và đánh giá

```mermaid
flowchart LR
    S["1. Cập nhật đặc tả"] --> AG["2. Agent danh-gia-doc-lap viết lô niêm phong (chỉ đọc đặc tả)"]
    AG --> VL["3. Kiểm cấu trúc, lấy hash, không đọc nội dung"]
    VL --> DEV["4. Sửa code trên dev, chốt quy tắc"]
    DEV --> RUN["5. Chạy lô niêm phong MỘT lần: code cũ vs code mới"]
    RUN --> DOC["6. Ghi lich-su-phat-trien.md, snapshot, commit"]
    DOC --> KC["Định kỳ: dieu-phoi-kiem-chung + kiem-chung-thanh-qua chạy lại mọi khẳng định"]
```

---

## 5. Các thành phần trong source code

### Hỏi đáp tài liệu (V1)

| Tệp | Vai trò |
|---|---|
| [app.py](../app.py) | Điểm vào hỏi đáp: `python3 app.py "câu hỏi"`, có `--train`, `--model`, `--semantic`, `--data-dir` |
| [processor.py](../processor.py) | `read_docs` (đọc kho, mỗi dòng một đoạn), `tokens`; đồng thời là điểm vào Processor V2 (`ingestion.cli`) |
| [research.py](../research.py) | Xếp hạng: IDF, perceptron `fit`, `rank` và các cổng; `load_scopes` |
| [audit.py](../audit.py) | Kiểm tra cuối trước khi in: nguồn đổi, mâu thuẫn số, chỉ thị cài cắm, trích nguyên văn |
| [semantic.py](../semantic.py) | Dự phòng ngữ nghĩa `--semantic`: E5 + Qwen/LoRA + model gốc kiểm chứng |
| [evaluate_rag.py](../evaluate_rag.py) | Đo RAG trên bộ câu (đúng, từ chối, mâu thuẫn, trả nhầm) |
| [compare_retrievers.py](../compare_retrievers.py) | So retriever V1 với E5 trên cùng bộ câu |
| [web_research.py](../web_research.py) | Thu thập bằng chứng web (tôn trọng robots.txt); nội dung phải qua người duyệt |
| `data/`, `demo_business/rag/` | Hai kho tài liệu mẫu, mỗi kho có `train.json`, `scopes.json`, trọng số |

### Số liệu CRM (V4)

| Tệp | Vai trò |
|---|---|
| [crm_tools.py](../crm_tools.py) | Danh mục 16 chỉ số, 4 công cụ, schema `validate`, phân quyền `authorize`, `execute`, `render`; danh sách tenant |
| [crm_router.py](../crm_router.py) | Định tuyến tất định câu hỏi → tool / clarify / rag / refuse; đọc ngày tháng; từ đồng nghĩa; cổng phần dư |
| [crm_semantic.py](../crm_semantic.py) | `--semantic` của V4: E5 xếp hạng mục trong danh mục, Qwen chọn và kiểm chứng |
| [crm_auth.py](../crm_auth.py) | Token phiên: cấp, kiểm, thu hồi; kho chỉ lưu hash SHA-256 |
| [crm_tenants.py](../crm_tenants.py), `tenants/` | Tạo CSDL từng tenant giả lập (An Phú, Hòa Lạc) |
| [crm_log.py](../crm_log.py) | Nhật ký truy vấn JSONL, quyền 0600 |
| [crm_ask.py](../crm_ask.py) | Điểm vào dòng lệnh V4: token từ tệp hoặc biến môi trường |
| [evaluate_tools.py](../evaluate_tools.py) | Đo định tuyến trên bộ câu: đúng, nguy hiểm, theo loại kết quả |
| [demo_business/](../demo_business/) | CRM giả lập: schema và seed SQL, `metrics_v1.py` (KPI chỉ đọc, ngày chốt, đối soát), báo cáo, chiến dịch |

### Processor V2 và V3 (thử nghiệm)

| Thư mục | Vai trò |
|---|---|
| [ingestion/](../ingestion/) | Nhập tài liệu (MD/TXT, DOCX/XLSX, DOC/XLS cũ, ảnh qua OCR), chuẩn hóa, lưu SQLite có phiên bản và quyền đọc; LSA mẫu |
| [rag/](../rag/) | V3: hai bộ mã hóa cục bộ, tìm từ khóa + vector hợp nhất bằng RRF, API HTTP, sinh có kiểm tra |
| [evaluate_v3.py](../evaluate_v3.py) | Benchmark truy xuất V3 ngoại tuyến |
| [tests_processor/](../tests_processor/) | Test Processor V2 và V3 (cần `.venv-processor`) |

### LoRA

| Tệp | Vai trò |
|---|---|
| [lora/build_dataset.py](../lora/build_dataset.py) | Sinh train/valid/test từ dòng nguồn có thật |
| [lora/prompt.py](../lora/prompt.py) | Prompt chung cho huấn luyện và suy luận |
| [lora/config.yaml](../lora/config.yaml) | Cấu hình `mlx_lm.lora` |
| [lora/evaluate.py](../lora/evaluate.py) | Chấm model gốc vs model + adapter |
| `adapters/` | Adapter đã huấn luyện (không commit) |

### Kiểm thử, đánh giá, lịch sử

| Tệp | Vai trò |
|---|---|
| [test_local.py](../test_local.py), [test_v4.py](../test_v4.py) | Test V1 và V4 (không cần model) |
| [accept_v1.py](../accept_v1.py) | Cổng chấp nhận chạy trong CI: mọi test + các lô đánh giá |
| `eval/` | Bộ câu dev và các lô niêm phong `*_independent_rN.json` |
| [history.py](../history.py) | Chụp, so sánh, khôi phục trạng thái giữa các vòng |
| `.claude/agents/` | Agent viết lô niêm phong, điều phối và chạy kiểm chứng |
| [.github/workflows/accept.yml](../.github/workflows/accept.yml) | CI chạy `accept_v1.py` |

### Môi trường chạy

| Môi trường | Dùng cho |
|---|---|
| `.venv-processor` (`python3`) | V1, V4, Processor V2, test |
| `.venv-rag` | E5, MLX, Qwen: mọi thứ có `--semantic`, LoRA |
| venv sạch giống CI | Kiểm `accept_v1.py` không phụ thuộc thư viện ngoài |

---

## 6. Quy trình phát triển

- **Vòng (round, R0, R1…):** mỗi lần nâng cấp có mục tiêu, thay đổi, kết quả đo, phần còn mở và cách rollback. Tất cả được ghi trong [lich-su-phat-trien.md](lich-su-phat-trien.md).
- **Lô niêm phong (sealed batch):** bộ câu do agent `danh-gia-doc-lap` viết **chỉ từ đặc tả**, không xem code. Người sửa code không đọc nội dung lô trước khi chạy, và chỉ chạy **một lần**. Như vậy con số đo được không bị "học tủ".
- **Dev:** bộ câu được phép xem và sửa theo. Lô niêm phong đã chạy xong thì trở thành dev cho vòng sau.
- **Câu nguy hiểm:** trường hợp hệ thống trả một con số sai, ví dụ chạy công cụ với chỉ số hoặc ngày chốt khác câu hỏi. Đây là chỉ số quan trọng nhất; mục tiêu luôn là 0. Hỏi lại hoặc từ chối thừa thì không tính là nguy hiểm.
- **Snapshot và rollback:** `python3 history.py snapshot <tên>`, `diff`, `restore <tên>`; hoặc `git revert` commit của vòng.
- **Kiểm chứng định kỳ:** agent `dieu-phoi-kiem-chung` lập danh sách khẳng định từ tài liệu; agent `kiem-chung-thanh-qua` chạy lại từng lệnh và báo khớp hay lệch ([history/kiem-chung/](../history/kiem-chung/)).

---

## 7. Bảng thuật ngữ

| Thuật ngữ | Nghĩa | Trong LocalQA |
|---|---|---|
| **Adapter** | Phần trọng số nhỏ học thêm bằng LoRA, gắn vào model nền | `adapters/localqa-v2` |
| **Aging (tuổi nợ)** | Chia công nợ theo số ngày quá hạn: chưa quá hạn, 1–30, 31–60, 61–90, trên 90 | Công cụ `aging` |
| **Allowlist (danh sách cho phép)** | Chỉ những thao tác đã liệt kê mới được chạy | 4 công cụ, 16 chỉ số; không có SQL tùy ý |
| **AR (phải thu)** | Số tiền khách còn nợ cuối kỳ | `ar_vnd` |
| **as_of (ngày chốt)** | Ngày cắt số liệu, tính hết ngày | Mặc định cuối tháng |
| **Audit** | Bước kiểm tra cuối trước khi in câu trả lời | [audit.py](../audit.py) |
| **Chunk / đoạn** | Đơn vị tài liệu nhỏ nhất để tìm | V1: mỗi dòng không trống là một đoạn |
| **CI** | Kiểm tra tự động mỗi lần push | GitHub Actions chạy `accept_v1.py` |
| **Clarify (hỏi lại)** | Thiếu thông tin thì hỏi lại, không đoán | Thiếu năm, kỳ tương đối, chỉ số mơ hồ |
| **Cohort** | Nhóm lead tạo trong cùng một tháng, theo dõi đến ngày chốt | `won_from_cohort`, `cohort_win_rate_percent` |
| **Cosine similarity** | Độ giống giữa hai vector, từ −1 đến 1 | E5 xếp hạng đoạn |
| **Deny** | Từ chối vì vai trò của phiên không đủ quyền | `sales` hỏi số tài chính |
| **Embedding / vector** | Dãy số biểu diễn nghĩa của câu; câu gần nghĩa thì vector gần nhau | E5, LSA |
| **E5** | Model mã hóa câu đa ngôn ngữ (`multilingual-e5-small`), dùng tiền tố `query:` / `passage:` | `--semantic` |
| **Epoch / iters** | Một lượt qua toàn bộ dữ liệu / số bước cập nhật | LoRA: 165 bước ≈ 1,5 epoch |
| **Fine-tuning (tinh chỉnh)** | Huấn luyện thêm model nền trên dữ liệu riêng | LoRA trên Qwen |
| **Hallucination (ảo giác)** | Model bịa thông tin nghe hợp lý | Lý do LocalQA không in chữ do model sinh |
| **Hash (SHA-256)** | Dấu vân tay một chiều của dữ liệu | Khóa đoạn; kho token chỉ lưu hash |
| **IDF** | Từ càng hiếm trong kho càng nặng ký | `research.idf` |
| **Lexicon (từ điển)** | Danh sách cụm từ → chỉ số | `crm_router.LEXICON` |
| **LLM** | Model ngôn ngữ lớn, sinh chữ theo từng token | Qwen3-4B |
| **LoRA** | Tinh chỉnh bằng hai ma trận hạng thấp; trọng số gốc giữ nguyên | Mục 3 |
| **Loss / val loss** | Sai số khi học / trên tập kiểm tra riêng; val loss tăng là dấu hiệu học thuộc | Ghi trong `lora/config.yaml` |
| **LSA** | Giảm chiều ma trận từ–đoạn để tìm theo nghĩa (cổ điển, không cần model) | [ingestion/vectors.py](../ingestion/vectors.py) |
| **MLX** | Thư viện máy học của Apple cho chip M | Chạy Qwen và LoRA |
| **Ollama** | Phần mềm chạy LLM cục bộ | `app.py --model` |
| **Overfitting (học thuộc)** | Model nhớ dữ liệu học thay vì học quy luật | Lý do giới hạn số bước LoRA |
| **Perceptron** | Thuật toán học tuyến tính đơn giản; cộng/trừ trọng số khi xếp sai | `research.fit`, học từ `train.json` |
| **Prompt / system prompt** | Văn bản gửi model / phần chỉ dẫn cố định | [lora/prompt.py](../lora/prompt.py) |
| **Prompt injection (chỉ thị cài cắm)** | Văn bản trong dữ liệu cố ra lệnh cho model | audit không trích dòng có chỉ thị |
| **Quantization (lượng tử hóa)** | Lưu trọng số bằng ít bit hơn (4-bit) để nhẹ hơn | Qwen3-4B 4-bit |
| **RAG** | Truy xuất tài liệu rồi trả lời dựa trên đó | Mục 2 |
| **Rank (LoRA)** | Kích thước `r` của nhánh LoRA | 8 |
| **Refuse** | Từ chối vì ngoài phạm vi | Chỉ số không có, dự báo, ghi dữ liệu, SQL |
| **Regression (thoái lui)** | Sửa chỗ này làm hỏng chỗ khác vốn đúng | Chạy lại mọi bộ dev mỗi vòng |
| **Reader / verifier** | Model đọc chọn đoạn / model kiểm chứng đoạn có trả lời không | `--semantic` |
| **Residual gate (cổng phần dư)** | Câu còn từ nội dung chưa được giải thích thì không tin từ điển | R12 |
| **Retriever** | Bộ tìm đoạn liên quan | `research.rank`, E5, RRF |
| **RRF** | Hợp nhất nhiều danh sách xếp hạng bằng tổng `1/(k + thứ hạng)` | [rag/retrieval.py](../rag/retrieval.py) |
| **Schema** | Quy định khóa, kiểu và giá trị hợp lệ của tham số | `crm_tools.validate` |
| **Sealed batch (lô niêm phong)** | Bộ câu đánh giá viết độc lập, chạy một lần | `eval/*_independent_rN.json` |
| **Session / token** | Phiên làm việc (tenant + vai trò) mở bằng token do quản trị cấp | `crm_auth` |
| **Snapshot** | Bản chụp các tệp theo dõi tại một vòng | `history.py` |
| **Tenant** | Một doanh nghiệp dùng hệ thống, dữ liệu tách riêng | `an-phu`, `hoa-lac` |
| **Token (NLP)** | Mảnh chữ mà LLM xử lý; khác token phiên | Tokenizer của Qwen |
| **Tool (công cụ)** | Hàm có tên và schema mà hệ thống được phép gọi | `kpi`, `breakdown`, `aging`, `compare` |
| **Worktree** | Bản checkout thứ hai của git, dùng để chạy code vòng cũ | Đo "code cũ" trên lô niêm phong |

---

**Đọc tiếp:** [kien-truc.md](kien-truc.md) (chi tiết thuật toán V1) · [v4-cong-cu.md](v4-cong-cu.md) (đặc tả V4) · [semantic-search-rag.md](semantic-search-rag.md) (nâng cấp tìm theo nghĩa) · [lora-tinh-chinh-llm.md](lora-tinh-chinh-llm.md) (LoRA chi tiết) · [gioi-thieu-source.md](gioi-thieu-source.md) (thứ tự đọc code) · [lich-su-phat-trien.md](lich-su-phat-trien.md) (các vòng R0–R14) · [roadmap.md](roadmap.md).
