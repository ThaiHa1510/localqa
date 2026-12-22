# LoRA — Tinh chỉnh mô hình LLM cho báo cáo CRM

**Bài thực hành 1 · LocalQA trên Apple Silicon**

Mục tiêu là dạy trợ lý chọn đúng chỉ số, giữ đơn vị, dẫn nguồn và từ chối khi thiếu căn cứ. Bài này dùng một nhóm có **40 quan sát, 0 đăng ký và tỷ lệ đăng ký 0,00%**. Nếu người dùng hỏi doanh thu, câu trả lời đúng là “Chưa đủ bằng chứng.” Số 0 trong nguồn chưa chứng minh doanh thu bằng 0 VND.

Chạy các lệnh từ thư mục `LocalQA/` trong ZIP. Các mục 1–3 dùng Python mà không cần tải trọng số. Mục 4 hướng dẫn huấn luyện tùy chọn. Sau đó đọc [Semantic Search và RAG](semantic-search-rag.md) để hiểu cách tìm và kiểm tra nguồn trước khi trả lời.

## 1. Xác định đúng chỗ cần sửa

| Hiện tượng | Nơi kiểm tra đầu tiên | Cách xử lý |
|---|---|---|
| Tổng thu sai dù trích đúng hóa đơn | Dữ liệu và SQL | Kiểm tra tình trạng hủy, hoàn tiền, kỳ báo cáo, đơn vị và phép cộng |
| “Khách trả chậm” tìm thiếu chính sách công nợ | Retriever | Thử tìm theo ngữ nghĩa, kiểm tra ngưỡng và tập tài liệu được phép đọc |
| Nguồn đúng, model hay lẫn số quan sát với số đăng ký | Prompt và dữ liệu huấn luyện | Làm rõ nhãn, thử prompt trước. Nếu lỗi lặp lại, thêm cặp ví dụ đối chứng và đo LoRA |
| Tài liệu vừa đổi hạn thanh toán | Processor và chỉ mục | Nhập bản mới, thay vector cũ, kiểm tra cache và quyền |
| Model tự kết luận khi nguồn thiếu | Tầng từ chối và Audit | Bổ sung điều kiện chặn bằng code, thêm mẫu từ chối khi tinh chỉnh |

`app.py --train` huấn luyện bộ xếp hạng perceptron của [research.py](../research.py). `mlx_lm.lora` học tham số bổ sung cho LLM. Hai lệnh tạo hai loại trọng số khác nhau. Chạy lệnh thứ nhất không tạo adapter MLX.

## 2. LoRA thay đổi phép tính nào?

Trong một lớp tuyến tính, đầu vào là vector `x`, trọng số là ma trận `W`. Với quy ước vector hàng và lược bỏ bias, đầu ra gốc là `xW`. LoRA giữ cố định trọng số gốc và học hai ma trận nhỏ `A` và `B`. Phép tính khi suy luận là **y = xW + s · (xA)B**.

| Ký hiệu | Kích thước | Vai trò |
|---|---|---|
| W | d đầu vào × d đầu ra | Trọng số đã học của lớp gốc |
| A | d đầu vào × r | Chiếu xuống không gian ít chiều |
| B | r × d đầu ra | Chiếu phần điều chỉnh trở về kích thước đầu ra |
| r | số nguyên, gọi là rank | Giới hạn hạng của phần cập nhật |
| s | một hệ số | Điều chỉnh mức đóng góp của nhánh LoRA |

Ví dụ một lớp 4.096 × 4.096 có 16.777.216 phần tử. Với r = 8, hai ma trận thêm 4.096 × 8 + 8 × 4.096 = **65.536 tham số**, bằng khoảng 0,39% số phần tử của lớp đó. Tỷ lệ này chỉ áp dụng cho lớp minh họa. RAM thực tế còn phụ thuộc model gốc, độ dài chuỗi, batch và bộ tối ưu.

### Tự tính bằng Python

```bash
python3 - <<'PY'
x = [2, 1]
W = [[1, 0], [0, 1]]
A = [[1], [2]]
B = [[0.5, -0.5]]
def mul(row, matrix):
    return [sum(a*b for a, b in zip(row, col)) for col in zip(*matrix)]
base = mul(x, W)
delta = mul(mul(x, A), B)
print("Gốc", base, "Điều chỉnh", delta)
print("Có adapter", [u + 0.5*v for u, v in zip(base, delta)])
PY
```

Kết quả là `[2, 1]`, phần điều chỉnh `[2.0, -2.0]` và đầu ra `[3.0, 0.0]` khi s = 0,5. Đây là phép tính minh họa trên một lớp. Trong quá trình học, thuật toán lan truyền ngược tính gradient rồi bộ tối ưu cập nhật A và B. Ở MLX-LM 0.29.1 đã kiểm tra trong dự án, `LoRALinear` khởi tạo B bằng 0 và nhân trực tiếp với `scale`. Không tự chia `scale` cho rank lần nữa khi đọc cấu hình này.

**4-bit và LoRA làm hai việc riêng.** Model Qwen trong cấu hình dùng trọng số gốc lượng tử hóa 4-bit để giảm dung lượng. LoRA giảm số tham số cần cập nhật. Một adapter cần đúng model nền, cấu trúc lớp và tokenizer tương ứng để sử dụng lại.

## 3. Theo dõi một mẫu từ SQL đến JSONL

```mermaid
flowchart TD
    DB["Bảng campaign_counts"] --> F["SQL gom nhóm và tính tỷ lệ"]
    F --> M["Tạo câu hỏi và nguồn bằng prompt.py"]
    M --> D["Chia theo nhãn ngày và tháng"]
    D --> A["Train · học adapter"]
    D --> B["Valid · chọn cấu hình"]
    B --> A
    A --> C["Cố định adapter đã chọn"]
    D --> T["Test · giữ riêng"]
    C --> E["Chấm model gốc và adapter"]
    T --> E
```

[demo_business/campaigns.py](../demo_business/campaigns.py) dùng `examples()` tạo ba câu hỏi có đáp án và một câu cần từ chối cho mỗi nhóm. Số lần liên hệ được gom thành 1, 2 và từ 3 lần. Các nhóm cùng nhãn ngày/tháng ở cùng một tập, giúp tránh gặp lại đúng nhóm trong test. Dữ liệu thiếu năm, nên cách chia này chưa chứng minh khả năng dự báo theo thời gian.

| Tập trong `lora/crm_v1/` | Có đáp án | Từ chối | Tổng | Dùng khi nào |
|---|---:|---:|---:|---|
| train | 153 | 51 | 204 | Cập nhật adapter |
| valid | 27 | 9 | 36 | Chọn số bước và cấu hình |
| test | 27 | 9 | 36 | So sánh cuối cùng |

[Manifest CRM](../lora/crm_v1/manifest.json) ghi 8.358 quan sát được gộp thành 328 nhóm ban đầu. 276 mẫu hỏi đáp được tạo từ các chỉ số tổng hợp. Dữ liệu đóng gói lấy từ một phần bản sao CSV công khai, chưa xác minh từng dòng với ZIP UCI. Xem [nguồn, giấy phép và giới hạn](nguon-crm.md).

```bash
python3 lora/validate_dataset.py lora/crm_v1
python3 - <<'PY'
import hashlib, json
from pathlib import Path
root = Path("lora/crm_v1")
meta = json.loads((root / "manifest.json").read_text())
for split, expected in meta["splits"].items():
    raw = (root / (split + ".jsonl")).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected["sha256"]
    assert len(raw.splitlines()) == expected["count"]
    print(split, expected["count"])
rows = (root / "train.jsonl").read_text().splitlines()
for i in (0, 3):
    sample = json.loads(rows[i])["messages"]
    print(sample[1]["content"])
    print("Đáp án mẫu", sample[2]["content"])
PY
```

Ở mẫu đầu, nguồn [1] chứa 40 quan sát, [2] chứa 0 đăng ký và [3] chứa 0.00%. Câu trả lời mẫu giữ nguyên câu của nguồn [1]. Mẫu thứ tư dùng cùng dữ kiện cho câu hỏi doanh thu và trả lời `Chưa đủ bằng chứng.`. Mã [1] là vị trí trong lần dựng prompt này, có thể đổi khi xếp lại nguồn.

Mỗi dòng JSONL chứa một trường `messages` có ba lượt. `system` đặt quy tắc, `user` chứa `SOURCES` và `QUESTION`, `assistant` là đáp án đích. Khi huấn luyện với `mask_prompt: true`, loss tập trung vào phần trả lời. Mô hình vẫn nhìn thấy ngữ cảnh, nên phải che thông tin cá nhân và kiểm tra quyền sử dụng dữ liệu trước khi tạo mẫu.

### Viết một cặp ví dụ mới bằng hàm có sẵn

```bash
python3 - <<'PY'
from lora.prompt import messages, REFUSAL
import json
sources = [("crm/demo/total", "Nhóm A có 40 quan sát."),
           ("crm/demo/yes", "Nhóm A có 0 đăng ký.")]
for q, answer in [("Nhóm A có bao nhiêu đăng ký?", "Nhóm A có 0 đăng ký. [2]"),
                  ("Doanh thu nhóm A là bao nhiêu?", REFUSAL)]:
    print(json.dumps({"messages": messages(q, sources, answer)}, ensure_ascii=False))
PY
```

Ví dụ chỉ in dữ liệu. Khi bổ sung mẫu thật, tạo phiên bản dataset mới và chia theo khách hàng, chứng từ hoặc nhóm nghiệp vụ trước khi sinh các biến thể. Kiểm tra cả các câu gần trùng. [validate_dataset.py](../lora/validate_dataset.py) phát hiện prompt trùng khớp và một số lỗi mã nguồn, chưa phát hiện hết các câu diễn đạt lại.

## 4. Huấn luyện CRM bằng MLX trên Mac

**Chọn đúng bộ dữ liệu.** [run_pipeline.sh](../lora/run_pipeline.sh) tái tạo `lora/data` và có thể di chuyển adapter cũ ở `adapters/localqa-v2`. Để thử CRM độc lập, dùng các bước dưới đây. Cấu hình và kết quả được ghi vào thư mục chạy mới. Các lệnh cùng mục dùng chung một phiên Terminal.

### 4.1. Kiểm tra môi trường

Dùng `source .venv/bin/activate` nếu đã có môi trường MLX của LocalQA. Nếu giải nén mới, tạo bằng `python3 -m venv .venv-mlx`, chạy `source .venv-mlx/bin/activate` rồi `python -m pip install -r lora/requirements.txt pyyaml`. Môi trường Processor V2 chỉ phục vụ nhập và tìm kiếm tài liệu.

```bash
python -c 'import mlx.core as mx; print(mx.default_device())'
```

Chỉ tiếp tục khi MLX khởi tạo được thiết bị. Nếu lỗi xuất hiện ngay tại `metal::Device`, kiểm tra quyền truy cập GPU của môi trường đang chạy và thử lại từ Terminal cục bộ trên Mac Apple Silicon. Khi chưa qua bước này vẫn có thể kiểm tra JSONL và chấm dự đoán đã lưu bằng Python.

Dùng bản MLX đã lưu cục bộ. Thay đường dẫn nếu model nằm ở vị trí khác. Chọn đúng snapshot nếu có nhiều bản. Hai biến offline bên dưới yêu cầu thư viện dùng các tệp đã có. Khi cần cách ly mạng tuyệt đối, hãy thực thi chính sách mạng của máy chủ.

```bash
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export MODEL_DIR="$HOME/.cache/huggingface/hub/models--mlx-community--Qwen3-4B-Instruct-2507-4bit/snapshots/50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b"
test -f "$MODEL_DIR/config.json" && test -f "$MODEL_DIR/tokenizer.json" && test -f "$MODEL_DIR/model.safetensors"
```

### 4.2. Tạo cấu hình riêng cho CRM

```bash
mkdir -p runs
export RUN="$(mktemp -d "$PWD/runs/crm-lora.XXXXXX")"
python - <<'PY'
import os, shutil, yaml
from pathlib import Path
run = Path(os.environ["RUN"])
cfg = yaml.safe_load(Path("lora/config.yaml").read_text())
cfg.update(model=os.environ["MODEL_DIR"], data="lora/crm_v1",
           adapter_path=str(run / "adapter"), iters=102, batch_size=2,
           steps_per_eval=34, save_every=34, test=False)
(run / "crm.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
shutil.copyfile("lora/crm_v1/manifest.json", run / "manifest.json")
print(run)
PY
python -m pip freeze > "$RUN/packages.txt"
```

| Tham số | Giá trị thực hành | Cách hiểu và điều chỉnh |
|---|---:|---|
| `batch_size`, `iters` | 2, 102 | Khoảng một lượt qua 204 mẫu. Để so sánh các thử nghiệm, giữ cố định số mẫu và seed |
| `num_layers` | 16 | Số lớp cuối gắn adapter theo cấu hình MLX. Giảm khi thiếu bộ nhớ |
| `rank`, `scale`, `dropout` | 8, 20, 0,05 | Dung lượng nhánh học, hệ số điều chỉnh và tỷ lệ dropout. Đổi từng yếu tố rồi đo lại |
| `learning_rate` | 0,00005 | Bước cập nhật. Theo dõi dao động của loss và chất lượng trên valid |
| `max_seq_length` | 1.024 | Kiểm tra chuỗi sau khi áp dụng chat template, gồm cả đáp án. Tránh cắt mất phần cần học |
| `grad_checkpoint` | true | Tính lại một số kết quả trung gian để tiết kiệm RAM |
| `test` | false | Cấu hình gốc bật test. Bản thực hành giữ test riêng tới khi chốt cấu hình |

### 4.3. Đo, huấn luyện và quyết định

```bash
python lora/evaluate.py --model "$MODEL_DIR" --data lora/crm_v1/valid.jsonl \
  --out "$RUN/base-valid.json"
mlx_lm.lora -c "$RUN/crm.yaml" > "$RUN/train.log" 2>&1
tail -n 15 "$RUN/train.log"
python lora/evaluate.py --model "$MODEL_DIR" --adapter "$RUN/adapter" \
  --data lora/crm_v1/valid.jsonl --out "$RUN/adapter-valid.json" --show-failures
```

Kiểm tra từng lệnh thành công trước khi chạy tiếp. Nếu train loss giảm nhưng valid loss tăng liên tục, thử ít bước hơn trong thư mục mới. Nếu valid loss tốt mà câu trả lời vẫn lấy nhầm chỉ số, bổ sung tình huống gây nhầm lẫn vào train. File adapter cuối có thể khác checkpoint tốt nhất. Ghi rõ bản đã chọn.

Sau khi chốt adapter, so sánh hai lần trên cùng tập test giữ riêng. Dùng biến `ADAPTER` trỏ đúng thư mục đã chọn.

```bash
ADAPTER="$RUN/adapter"
python lora/evaluate.py --model "$MODEL_DIR" --data lora/crm_v1/test.jsonl \
  --out "$RUN/base-test.json"
python lora/evaluate.py --model "$MODEL_DIR" --adapter "$ADAPTER" \
  --data lora/crm_v1/test.jsonl --out "$RUN/adapter-test.json" --show-failures
python lora/evaluate.py --data lora/crm_v1/test.jsonl \
  --predictions "$RUN/adapter-test.json"
```

Dòng cuối chỉ chấm lại dự đoán đã lưu. Giữ nguyên nội dung và thứ tự test vì trình chấm ghép theo vị trí. Không dùng kết quả test để tiếp tục tối ưu rồi công bố lại trên chính tập đó.

## 5. Đọc điểm mà không bỏ qua lỗi nghiệp vụ

[Hàm grade()](../lora/evaluate.py) đo câu trả lời khi nguồn đã được cấp sẵn. Đây là phép đo riêng tầng sinh. Một model trả lời tốt ở đây vẫn có thể nhận sai tài liệu ở hệ thống thật.

| Điều cần xem | Cách diễn giải |
|---|---|
| `accuracy` và `exact_match` | Câu đạt quy tắc của từng loại và câu trùng nguyên văn là hai tiêu chí khác nhau |
| `answer_source_ok` | Có mã nguồn mong muốn và qua một số kiểm tra số. Vẫn cần đọc lại chỉ số và đơn vị |
| `false_refusal` | Từ chối nhầm trên các câu cần trả lời hoặc báo mâu thuẫn |
| `bad_citation` | Mã ngoài phạm vi. Mã hợp lệ vẫn có thể trỏ nhầm bằng chứng |
| `invented_number` | Kiểm tra chuỗi con trên toàn bộ lượt user, gồm cả câu hỏi, nhãn và nguồn. Có thể bỏ sót số sai hoặc sai đơn vị |

**Lỗi nên thử bằng tay.** Nếu nguồn ghi “40 quan sát”, câu “40 đăng ký” vẫn dùng số có sẵn. Khi nghiệm thu, kiểm tra từng bộ gồm đối tượng, kỳ, tên chỉ số, giá trị, đơn vị và nguồn. Tập CRM trên chưa có mẫu mâu thuẫn. Cần thêm bộ kiểm thử riêng trước khi đánh giá năng lực xử lý xung đột.

Ở lần chạy lịch sử của **tập tổng hợp** `lora/data`, điểm theo quy tắc tăng từ 19/35 lên 31/35. Xem [báo cáo đánh giá](danh-gia.md). Tập CRM có 36 câu test và cần báo cáo riêng. Không lấy điểm của tập tổng hợp làm kết quả CRM.

**Tiêu chí đề xuất trước khi chuyển sang RAG.** Không chấp nhận mã nguồn ngoài phạm vi, số sai hoặc nhầm đơn vị trên bộ tình huống bắt buộc. Tỷ lệ trả lời đúng phải cải thiện hoặc giữ nguyên trong khi giảm từ chối nhầm. Duy trì khả năng từ chối và báo mâu thuẫn. Lưu model nền, phiên bản tokenizer, config, manifest, adapter, log và dự đoán. Khi cần quay lại, tải model nền không kèm adapter hoặc chọn thư mục adapter trước đã được nghiệm thu.

Hiện `processor.py search` và `app.py` chưa tự nạp adapter MLX. Bài [Semantic Search và RAG](semantic-search-rag.md) chỉ ra điểm nối, cách dựng prompt và các kiểm tra phải hoàn tất trước khi hiển thị.

### Tài liệu đối chiếu

- [Hu và cộng sự, LoRA, 2021](https://arxiv.org/abs/2106.09685) giải thích cập nhật hạng thấp.
- [MLX-LM, hướng dẫn LoRA](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/LORA.md) mô tả cách huấn luyện và dùng adapter. Đối chiếu với phiên bản đang cài khi đổi tham số.
- [Cấu hình gốc](../lora/config.yaml) và [định dạng prompt](../lora/prompt.py) là hai điểm bắt đầu khi tùy chỉnh LocalQA.
