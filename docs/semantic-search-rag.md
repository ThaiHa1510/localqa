# Nâng cấp LocalQA thành Semantic Search và RAG

**Bài thực hành 2 · Từ truy vấn CRM đến câu trả lời có thể kiểm tra**

Giả sử người dùng hỏi **“Khách trả chậm”** nhưng tài liệu mang tiêu đề **“Công nợ quá hạn”**. Làm thế nào để tìm được tài liệu đó, xác định người hỏi có quyền đọc và tránh kết luận mọi hóa đơn chưa thanh toán đều quá hạn?

Bài này tách ba việc. **Semantic Search** tìm các đoạn gần nghĩa. **RAG** lấy bằng chứng ở thời điểm hỏi rồi đưa vào mô hình để soạn câu trả lời. **Audit** kiểm tra nguồn, quyền và các điều kiện nghiệp vụ trước khi trả kết quả. [LoRA](lora-tinh-chinh-llm.md) là bước tùy chọn khi mô hình thường xuyên làm sai dù đã nhận đúng bằng chứng.

> Các ví dụ ở mục 2, 4 và 5 gọi code có sẵn trong dự án. Mục 3 và 6 là thiết kế tích hợp tiếp theo. Bản ZIP này bổ sung tài liệu, giữ nguyên hành vi của ứng dụng.

## 1. Đọc đúng kiến trúc hiện tại

| Điểm vào | Hệ thống đang làm gì | Giới hạn cần nhớ |
|---|---|---|
| [app.py](../app.py) | Đọc TXT/Markdown, xếp hạng theo từ khóa và trọng số perceptron nếu có. Ollama có thể chọn ID của đoạn | Trả trích dẫn bằng code. Kho này độc lập với quyền đọc trong SQLite V2 |
| [processor.py search](../processor.py) | Đọc bản mới nhất được phép trong SQLite, gọi `rank(query, docs, {})` rồi `audit()` | Kết quả là trích đoạn đã chuẩn hóa. Lệnh này chưa gọi LLM sinh câu trả lời |
| [search với --lsa](../ingestion/store.py) | Khi có ít nhất hai ứng viên, dùng [LSA](../ingestion/vectors.py) sắp lại các đoạn qua ngưỡng | Đoạn trượt vòng từ khóa không được thêm lại. Các vector được tính lại theo tập được phép ở mỗi lần chạy |
| [lora/evaluate.py](../lora/evaluate.py) | Sinh câu trả lời với model MLX và adapter tùy chọn từ nguồn đã có sẵn | Đo chất lượng tầng sinh, chưa đo khả năng tìm nguồn |

### Kiến trúc đề xuất cho lần nâng cấp kế tiếp

```mermaid
flowchart TD
    F["Tài liệu qua Processor"] --> V{"Đúng phiên bản và đã duyệt?"}
    V -->|Chưa| H["Chờ duyệt hoặc thay thế"]
    V -->|Có| I["Chỉ mục từ khóa và vector"]
    Q["Câu hỏi và danh tính đã xác thực"] --> A["Giới hạn tenant, quyền và phiên bản"]
    I --> A
    A --> K["Tìm theo từ khóa"]
    A --> S["Tìm theo nghĩa"]
    K --> R["Hợp nhất và xếp lại"]
    S --> R
    R --> E{"Đủ bằng chứng và khớp nghiệp vụ?"}
    E -->|Không| N["Từ chối hoặc yêu cầu đối chiếu"]
    E -->|Có| P["Tạo SOURCES và QUESTION"]
    P --> G["LLM cục bộ, tùy chọn LoRA"]
    G --> U["Kiểm tra nguồn, quyền và số liệu"]
    U -->|Đạt| O["Trả lời kèm phiên bản và vị trí"]
    U -->|Không đạt| N
```

Với câu hỏi tổng hợp tiền, một nhánh riêng chạy truy vấn SQL đã duyệt. Đưa kết quả vào prompt cùng mã báo cáo, thời điểm chốt, bộ lọc và đơn vị. RAG có thể giải thích quy tắc, còn SQL tính kết quả trên toàn bộ bản ghi hợp lệ. Cộng tiền từ vài đoạn gần nghĩa nhất sẽ làm mất những bản ghi khác.

## 2. Tái hiện lỗi bỏ sót bằng code có sẵn

Chạy từ thư mục `LocalQA/` với môi trường [Processor V2](processor-production.md). Nếu đã thiết lập trên máy, chạy `source .venv-processor/bin/activate`. Với bản giải nén mới, cài `processor-requirements.txt` trong môi trường Python 3.12 riêng.

```bash
python - <<'PY'
from ingestion.vectors import similarities
from research import rank

q = "Khách trả chậm"
texts = [
    "Công nợ quá hạn của khách",
    "Trả chậm dẫn đến công nợ quá hạn",
    "Doanh số tháng này",
    "Báo cáo doanh số theo tháng",
]
docs = {i: ("demo", i + 1, t) for i, t in enumerate(texts)}
print("Từ khóa", rank(q, docs, {}))
_, scores = similarities(q, texts, dimensions=2)
for t, score in zip(texts, scores):
    print(f"{score:.2f}", t)
PY
```

Kết quả từ khóa là `[]`. Câu đầu chỉ có “khách”, câu thứ hai có “trả chậm”. Cả hai bị loại do không đủ độ phủ 75% theo trọng số IDF. Nếu tính LSA độc lập trên cả bốn đoạn, hai câu về công nợ đạt xấp xỉ 1,00, hai câu về doanh số xấp xỉ 0,00.

Câu thứ hai là cầu nối vì chứa cả “trả chậm” lẫn “công nợ quá hạn”. Xóa câu này rồi chạy lại để thấy kết quả phụ thuộc ngữ liệu. Ví dụ này giải thích vì sao cần **tìm theo nghĩa song song với tìm từ khóa**. Hai kết quả cùng đạt 1,00 cũng cho thấy LSA hai chiều không đủ để khẳng định một khoản cụ thể đã quá hạn.

## 3. Thêm bộ mã hóa ngữ nghĩa cục bộ

### 3.1. Từ chunk đến vector

Ở thời điểm nhập, lấy tiêu đề đã che PII và nội dung của mỗi đoạn đã duyệt, chuẩn hóa rồi mã hóa bằng một embedding model. Ở thời điểm hỏi, dùng cùng phiên bản model để mã hóa câu hỏi. Với các vector có độ dài chuẩn hóa bằng 1, tích vô hướng bằng cosine. Giá trị cao cho biết hai biểu diễn cùng hướng, chưa xác nhận sự kiện trong tài liệu là đúng.

Một lựa chọn thử nghiệm là [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small). Model này dùng tiền tố `query: ` và `passage: ` ngay cả với tiếng Việt. Quy tắc tiền tố tùy từng model. Kiểm tra độ dài bằng tokenizer của encoder, kể cả tiêu đề và tiền tố. Với E5 này, phần vượt 512 token có thể bị cắt. Bộ đếm 900 ký tự của Processor và token của Qwen phục vụ mục đích khác.

### 3.2. Ví dụ tùy chọn với E5 đã tải về

Ví dụ dưới là một thí nghiệm độc lập, chưa gắn vào CLI. Chuẩn bị một môi trường riêng có `sentence-transformers`, NumPy và bản model đầy đủ đã kiểm tra tại `models/multilingual-e5-small/`. Không có trọng số E5 trong ZIP. Đoạn code chỉ mở thư mục cục bộ, chạy trên CPU và dùng dữ liệu giả lập. Giữ riêng môi trường này với MLX để tránh xung đột phiên bản thư viện.

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python - <<'PY'
from pathlib import Path
from sentence_transformers import SentenceTransformer

path = Path("models/multilingual-e5-small").resolve(strict=True)
encoder = SentenceTransformer(str(path), device="cpu", local_files_only=True)
texts = ["Công nợ đã quá hạn thanh toán", "Doanh số theo khu vực",
         "Hóa đơn chưa đến ngày thanh toán"]
matrix = encoder.encode(["passage: " + t for t in texts],
                        normalize_embeddings=True, convert_to_numpy=True)
q = encoder.encode(["query: Khách trả chậm"], normalize_embeddings=True,
                   convert_to_numpy=True)[0]
scores = matrix @ q
for i in (-scores).argsort():
    print(round(float(scores[i]), 4), texts[i])
PY
```

Hãy thử lại với “chưa đến hạn” và kiểm tra thủ công thứ tự. Đừng lấy một ngưỡng cố định từ bài demo để dùng cho mọi model. Trên tập validation, ghi lại điểm của câu có đáp án và câu thiếu căn cứ, sau đó chọn ngưỡng theo mức chấp nhận trả sai của nghiệp vụ.

### 3.3. Lưu chỉ mục như thế nào?

Với kho nhỏ, bắt đầu bằng phép nhân ma trận NumPy trên đúng các hàng được phép. Khi thời gian tìm kiếm hoặc RAM vượt ngân sách, đo thêm phương án tìm láng giềng gần đúng trên chỉ mục vector. Giữ phép tìm chính xác làm mốc để đo tỷ lệ bỏ sót.

| Metadata đề xuất | Tác dụng |
|---|---|
| `tenant, doc_id, version, chunk_id` | Nhận diện duy nhất đoạn. V2 hiện lưu các chunk dưới dạng JSON trong `documents.payload` |
| `loc, part, section` | Mở lại đúng trang, dòng hay phần của tài liệu |
| `text_hash, encoder_revision, dimension, normalization` | Xác định khi nào cần tạo lại vector. Hai model cùng số chiều vẫn có thể có không gian khác nhau |
| `state, roles, acl_revision` | Lọc trước truy xuất và phát hiện thay đổi quyền. Bản quyền hiện hành trong kho gốc là căn cứ cuối |
| `indexed_at, index_generation` | Kiểm tra độ trễ, đổi chỉ mục và khôi phục nếu có sự cố |

Khi nhập bản mới, chỉ cho tìm bản hiện hành đã duyệt. Nếu bản mới đang chờ OCR, loại kết quả cũ ngay. Khi thay encoder, xây chỉ mục mới song song, đánh giá rồi chuyển cả encoder truy vấn và chỉ mục cùng lúc. Không trộn điểm từ hai không gian vector trong một lần tìm.

## 4. Hợp nhất hai danh sách bằng RRF

Từ khóa hữu ích cho mã `HD-101`, tên sản phẩm và mã số. Vector hữu ích cho câu diễn đạt khác cách viết trong nguồn. Hai cách cho điểm theo thang khác nhau. Reciprocal Rank Fusion (RRF) dùng thứ hạng, cộng `1 / (k + thứ_hạng)` cho mỗi danh sách chứa đoạn. Thứ hạng bắt đầu từ 1. Ví dụ dùng k = 60 để minh họa, có thể thay khi đánh giá.

```bash
python - <<'PY'
from collections import defaultdict

def rrf(*rankings, k=60):
    scores = defaultdict(float)
    for ranking in rankings:
        for pos, key in enumerate(dict.fromkeys(ranking), 1):
            scores[key] += 1 / (k + pos)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))

keywords = ["HD-101", "policy", "HD-102"]
semantic = ["policy", "reminder", "HD-101"]
for key, score in rrf(keywords, semantic):
    print(key, round(score, 6))
PY
```

`policy` đứng đầu vì có hạng 2 ở nhánh từ khóa và hạng 1 ở nhánh vector. `HD-101` đứng thứ hai. Nếu câu hỏi yêu cầu **riêng hóa đơn HD-101**, phải lọc theo đúng mã trước hoặc tách bằng chứng về chính sách khỏi dữ liệu hóa đơn. Thứ hạng cao không được thay thế điều kiện chính xác.

Khi chuyển thành code ứng dụng, dùng ID đầy đủ của chunk thay các nhãn ngắn trong ví dụ. Hai nhánh nhận cùng phạm vi quyền. Hợp nhất xong, loại trùng, kiểm tra thực thể, kỳ và trạng thái trước khi chọn nguồn. Khi cả hai nhánh rỗng, trả từ chối ngay. RRF luôn có thể xếp hạng một đoạn yếu nếu nó là kết quả duy nhất.

## 5. Thực hành RAG với kho SQLite và prompt có sẵn

Đoạn dưới dùng bộ nhớ tạm và [CSV giả lập](../examples/processor/cong-no.csv). Bạn có thể xem chính xác thông tin nào **sẽ** đi vào LLM mà chưa cần khởi động model. Hãy trở lại môi trường Processor nếu vừa chạy E5.

```bash
python - <<'PY'
from ingestion.store import database, ingest, authorized
from ingestion.normalize import clean
from research import rank
from audit import audit
from lora.prompt import messages

q = clean("Cho tôi biết công nợ quá hạn")[0]
with database(":memory:") as db:
    ingest(db, "examples/processor/cong-no.csv", "sen", "hoadon", ["finance"])
    for role in ("finance", "sales"):
        docs = authorized(db, "sen", role)
        hits = rank(q, docs, {})
        sources = [(docs[k][0] + ":" + str(docs[k][1]), docs[k][2])
                   for k in hits[:5]]
        print(role, messages(q, sources)[1]["content"])
        chosen = [1] if hits else []
        print(audit(chosen, hits, docs, authorized(db, "sen", role)))
PY
```

| Vai trò | Nội dung vào prompt | Đầu ra kiểm tra |
|---|---|---|
| `finance` | HD-101, 1250000 VND, email đã che, nguồn `hoadon@v1/CSV R2:1` | Trích lại đoạn thứ nhất có vị trí nguồn |
| `sales` | `(không có)` | Từ chối do thiếu căn cứ |

Trong ví dụ, `chosen` mô phỏng thao tác chọn đoạn đầu. Hàm [messages()](../lora/prompt.py) tạo hai lượt system và user. Nếu truyền thêm đáp án mẫu, hàm tạo lượt assistant để huấn luyện. Khi suy luận phải bỏ đáp án mẫu để tránh đưa sẵn kết quả vào prompt.

**Thử thu hồi quyền.** Trong vòng lặp, ngay trước `print(audit(...))`, nhập lại cùng tệp với quyền `["accounting"]`. Với vai trò finance, lần đọc lại thay đổi nên Audit trả “Nguồn đã thay đổi. Hãy hỏi lại.” Tình huống này minh họa khoảng thời gian quyền có thể đổi giữa truy xuất và hiển thị.

## 6. Ghép LLM và LoRA vào luồng đề xuất

Với model cục bộ, chỉ gọi sau khi kiểm tra quyền và đủ bằng chứng. Có hai cách triển khai.

- **Chọn nguồn rồi trích dẫn.** Theo mẫu [app.select()](../app.py), yêu cầu model trả danh sách ID, kiểm tra từng ID qua Audit và dựng lại nội dung từ kho. Đây là lựa chọn phù hợp nếu cần giữ nguyên câu chữ hoặc số tiền.
- **Soạn câu trả lời từ nguồn.** Dùng prompt của bộ LoRA và nhận văn bản có mã [n]. Phải kiểm tra riêng từng mệnh đề và giá trị. `audit()` hiện nhận danh sách ID, chưa xác thực được một đoạn văn do LLM tự viết.

Ví dụ hàm sinh **bản nháp** nếu đã có môi trường MLX, model và adapter tương thích. Hàm nhận danh sách `(nhãn, nội dung)` từ bước 5. Khi thử model gốc, truyền `adapter_path=None`. Nên tải model một lần khi khởi động dịch vụ.

```python
from mlx_lm import load, generate
from lora.prompt import messages, clean_output, REFUSAL

def make_drafter(model_dir, adapter_path=None):
    model, tokenizer = load(model_dir, adapter_path=adapter_path)
    def draft(question, sources):
        if not sources:
            return REFUSAL
        prompt = tokenizer.apply_chat_template(
            messages(question, sources), add_generation_prompt=True
        )
        raw = generate(model, tokenizer, prompt=prompt,
                       max_tokens=200, verbose=False)
        return clean_output(raw)
    return draft
```

Trước khi hiển thị, đối chiếu mã [n] với đúng thứ tự nguồn đã gửi. Nếu có tiền hoặc số lượng, so khớp đối tượng, ngày, chỉ số, giá trị và đơn vị với trường đã xác minh. Đọc lại quyền và phiên bản sau khi sinh. Nếu nguồn đổi, loại bản nháp. Nếu có mâu thuẫn chưa giải quyết, trả yêu cầu đối chiếu kèm vị trí được phép xem. Khi chưa xây bộ kiểm tra văn bản tự do, ưu tiên đầu ra trích dẫn của code hiện tại.

Hai điểm dễ bỏ sót trong LocalQA là `tokens()` loại cả “không” và “đã”, còn `audit()` so mọi cụm số mà chưa phân biệt mã hóa đơn với số tiền. Với báo cáo thật, truy vấn trạng thái bằng điều kiện có cấu trúc, không suy ra trạng thái từ cosine hay từ khóa. Đừng dùng `grade()` của LoRA làm bộ duyệt trực tuyến vì hàm đó cần đáp án chuẩn.

## 7. Nghiệm thu trước khi nâng cấp

Đo mốc hiện có trên kho Markdown CRM. Lệnh này chạy ngoại tuyến, so sánh trước và sau khi học perceptron.

```bash
python3 evaluate_rag.py --data-dir demo_business/rag \
  --train-file demo_business/rag/train.json --eval-file demo_business/rag/eval.json
```

Lần kiểm tra trên bộ 10 câu đi kèm cho kết quả tìm đúng 4/7 câu có đáp án trước khi học và 7/7 sau khi học. Cả hai đều từ chối đúng 3/3 câu ngoài phạm vi. Đây là mốc của luồng V1 trên tập nhỏ. Muốn đo V2, cần chạy trực tiếp trên SQLite với quyền, phiên bản và tập câu hỏi tương ứng.

| Ưu tiên | Việc cần làm | Tiêu chí đề xuất |
|---|---|---|
| P0 | Ràng buộc danh tính từ phiên đăng nhập, kiểm tra quyền trước và sau tìm kiếm | Không lộ nội dung, tiêu đề hoặc ID ngoài quyền ở kết quả, prompt, cache và log. Kiểm thử thu hồi quyền giữa truy vấn |
| P0 | Bộ câu hỏi đối chứng | Có ít nhất các cặp đã/chưa thanh toán, quá hạn/chưa đến hạn, cùng số khác đơn vị, OCR chờ duyệt, nguồn đã thay thế và thiếu bằng chứng |
| P1 | So từ khóa, vector độc lập và kết hợp RRF | Đo Recall@5 và MRR trên cùng tập. Kiểm tra riêng truy vấn diễn đạt lại và truy vấn mã chính xác |
| P1 | So model gốc với adapter trên cùng nguồn đã truy xuất | Chấm trích dẫn đúng, số và đơn vị, từ chối nhầm, khẳng định khi thiếu căn cứ. Chặn phát hành nếu trượt tình huống bắt buộc |
| P2 | Đo tải và đổi encoder | Ghi độ trễ p50/p95, RAM, kích thước chỉ mục, thời gian đồng bộ và khả năng quay về phiên bản trước |

Với mỗi câu, **Recall@5** bằng số nguồn chuẩn trong năm kết quả đầu chia cho tổng số nguồn chuẩn. Lấy trung bình trên các câu có nguồn. Nếu mỗi câu có đúng một nguồn, 8/10 câu tìm thấy trong top 5 tương ứng 80%. **MRR** lấy trung bình nghịch đảo thứ hạng của kết quả đúng đầu tiên, quy ước 0 khi không tìm thấy. Các câu không có nguồn cần chấm riêng khả năng từ chối.

**Cách khoanh vùng lỗi** — Đầu tiên kiểm tra nguồn chuẩn có được phép xem và có trong top 5 không. Nếu có, xem nó còn nằm trong prompt sau khi cắt token không. Nếu prompt đúng mà câu trả lời sai, kiểm tra model hoặc adapter. Nếu bản nháp đúng nhưng bị chặn, xem lý do Audit và đối chiếu lại các con số theo từng trường.

### Tài liệu đối chiếu

- [Lewis và cộng sự, Retrieval-Augmented Generation](https://arxiv.org/abs/2005.11401) mô tả cách phối hợp truy xuất với sinh văn bản.
- [Sentence Transformers, Semantic Search](https://www.sbert.net/examples/sentence_transformer/applications/semantic-search/README.html) giải thích tìm câu hỏi ngắn trong tài liệu dài.
- [Model card multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) trình bày tiền tố và cách tạo vector.
- [Reciprocal Rank Fusion](https://www.elastic.co/guide/en/elasticsearch/reference/current/rrf.html) giải thích công thức gộp thứ hạng.
