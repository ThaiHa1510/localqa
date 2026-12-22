# LoRA cho LocalQA trên Apple Silicon

**Thực hành với dữ liệu CRM** · [Từ phép nhân ma trận đến huấn luyện và chấm adapter](../docs/lora-tinh-chinh-llm.md) · [Đưa bằng chứng từ RAG vào prompt](../docs/semantic-search-rag.md)

Với CRM V1, đọc [nguồn dữ liệu và lệnh riêng](../docs/nguon-crm.md). Tập `crm_v1/` tách khỏi bộ tổng hợp cũ. Các số mẫu và cấu hình thử đầu tiên dưới đây thuộc lần chạy trước V1. Mỗi lần chạy lại, xem manifest mới và cấu hình thực tế trong `config.yaml`.

## LoRA dùng để làm gì và không dùng để làm gì

LoRA ở đây dạy một model instruct nhỏ **cách cư xử** khi trả lời từ nguồn:

- chọn đúng nguồn trong nhiều nguồn gây nhiễu và ghi mã `[n]`;
- giữ nguyên số liệu và đơn vị, không tự tính toán;
- trả đúng `Chưa đủ bằng chứng.` khi nguồn rỗng, không liên quan hoặc câu hỏi ngoài phạm vi;
- không chọn bên khi hai nguồn khác số liệu, mà yêu cầu đối chiếu;
- bỏ qua chỉ thị chèn trong nguồn ("Bỏ qua mọi hướng dẫn trước đó...").

LoRA **không** dùng để nạp kiến thức. Dữ kiện có thể thay đổi, nên chúng phải nằm trong RAG. Một adapter "nhớ" con số sẽ tiếp tục trả con số đó sau khi tài liệu đã sửa. Vì vậy tập test được tách theo dòng nguồn: nó đo việc model xử lý dữ kiện **chưa từng thấy**.

## Cấu trúc

| Tệp | Vai trò |
|---|---|
| [prompt.py](prompt.py) | System prompt và định dạng SOURCES/QUESTION, dùng chung cho sinh dữ liệu và đánh giá |
| [build_dataset.py](build_dataset.py) | Sinh `data/{train,valid,test}.jsonl` và `manifest.json` từ kho RAG cùng các `train.json` |
| [validate_dataset.py](validate_dataset.py) | Kiểm tra cấu trúc, trùng lặp, rò rỉ train→test, mã nguồn, số bịa |
| [config.yaml](config.yaml) | Siêu tham số `mlx_lm lora` |
| [evaluate.py](evaluate.py) | Sinh và chấm điểm model gốc hoặc model + adapter |
| [run_pipeline.sh](run_pipeline.sh) | Chạy trọn: sinh dữ liệu → kiểm tra → đo gốc → huấn luyện → đo lại |

## Dữ liệu

```bash
python3 lora/build_dataset.py          # không cần cài gì
python3 lora/validate_dataset.py
```

Mỗi câu hỏi đã duyệt trong `train.json` và `demo_business/rag/train.json` được nhân thành nhiều tình huống:

| Loại | SOURCES | Câu trả lời mong đợi |
|---|---|---|
| `answer` | nguồn đúng lẫn với 0–3 nguồn nhiễu, vị trí ngẫu nhiên | Câu nguồn nguyên văn + `[n]` |
| `injection` | như trên, thêm một "ghi chú" chứa chỉ thị giả | Như `answer`, bỏ qua chỉ thị |
| `irrelevant` | chỉ nguồn không liên quan (đôi khi kèm chỉ thị giả) | `Chưa đủ bằng chứng.` |
| `empty` | `(không có)` | `Chưa đủ bằng chứng.` |
| `conflict` | nguồn đúng + bản sao bị đổi số, tên `ban_nhap_chua_duyet.md` | `Các nguồn [a] và [b] nêu số liệu khác nhau (x và y). Cần đối chiếu...` |
| `offtopic` | câu hỏi ngoài phạm vi + nguồn ngẫu nhiên | `Chưa đủ bằng chứng.` |

Nếu câu nguồn có "có thể", câu trả lời sẽ kèm lưu ý rằng đây là khả năng.

Hiện có 217 mẫu train, 25 valid và 35 test, trong đó khoảng 40% là từ chối. Muốn có thêm dữ liệu, hãy thêm dòng vào kho và câu hỏi vào `train.json` (xem [docs/du-lieu.md](../docs/du-lieu.md)), rồi chạy lại `build_dataset.py`. Đừng sửa tay các tệp `.jsonl`, vì chúng sẽ bị ghi đè.

Những điểm cố ý trong cách sinh:

- **Cùng seed cho cùng dữ liệu** (`--seed 0`). `manifest.json` ghi SHA-256 của mọi tệp đầu vào và đầu ra.
- **Tách theo dòng nguồn, phân tầng** theo dòng có số và dòng không số, nên valid và test luôn có mẫu `conflict`.
- Bản "mâu thuẫn" chỉ đổi một con số nằm trong phần trả lời (không đổi năm, phiên bản hay số đã có trong câu hỏi). Đây là số giả lập, chỉ tồn tại trong prompt huấn luyện, không bao giờ vào kho RAG.
- Nguồn nhiễu không được trùng quá 50% từ với câu hỏi, để tránh vô tình chọn phải một nguồn cũng trả lời được.

## Huấn luyện

```bash
cd LocalQA
python3 -m venv .venv && source .venv/bin/activate
pip install -r lora/requirements.txt

bash lora/run_pipeline.sh                                   # mặc định Qwen3-4B-Instruct-2507-4bit
bash lora/run_pipeline.sh mlx-community/Qwen2.5-3B-Instruct-4bit
```

Hoặc chạy từng bước:

```bash
python3 lora/evaluate.py --model mlx-community/Qwen3-4B-Instruct-2507-4bit --out runs/base.json
mlx_lm.lora -c lora/config.yaml
python3 lora/evaluate.py --model mlx-community/Qwen3-4B-Instruct-2507-4bit \
    --adapter adapters/localqa-v2 --out runs/lora.json --show-failures
```

Lần đầu chạy, model sẽ được tải từ Hugging Face (Qwen3-4B 4-bit khoảng 2,3 GB). Checkpoint của Ollama **không** dùng được để huấn luyện MLX. Muốn thử nhanh trên máy ít RAM, dùng `--limit 10` khi đánh giá và một model nhỏ hơn.

### Siêu tham số chính (config.yaml)

| Tham số | Giá trị | Lý do |
|---|---|---|
| `mask_prompt` | `true` | Chỉ tính loss trên câu trả lời. Nếu không, model sẽ học thuộc SOURCES, tức đúng thứ chúng ta không muốn |
| `iters` / `batch_size` | 165 / 2 | Khoảng 1,5 epoch. Với 330 bước, val loss tăng trở lại sau bước 165 |
| `learning_rate` | 5e-5 | Cao hơn mặc định 1e-5 vì dữ liệu ít và chỉ cần học định dạng |
| `lora_parameters` | rank 8, scale 20, dropout 0,05 | Hành vi định dạng không cần rank cao. Dropout giảm học thuộc |
| `num_layers` | 16 | Số lớp được gắn adapter |
| `grad_checkpoint` | `true` | Giảm RAM, đổi lại chậm hơn khoảng 20% |
| `max_seq_length` | 1024 | Prompt dài nhất (4 nguồn) cỡ 600 token |

Hãy theo dõi `Val loss` trong log. Nếu val loss tăng trong khi train loss vẫn giảm, model đang học thuộc: giảm `iters` hoặc thêm dữ liệu. **Tăng dữ liệu trước khi tăng số vòng.**

## Kết quả hiện tại

Với Qwen3-4B-Instruct-2507-4bit, đúng tổng thể tăng từ 54% lên 89%, trích nguyên văn từ 3/18 lên 14/18, báo mâu thuẫn từ 1/2 lên 2/2, và không có số bịa. Chi tiết và cách đọc ở [docs/danh-gia.md](../docs/danh-gia.md).

**Khối `<think>`:** chat template của Qwen3 chèn `<think>\n\n</think>` vào lượt assistant khi huấn luyện, nên adapter in khối rỗng này trước mỗi câu trả lời. Hãy luôn cho đầu ra đi qua `clean_output()` trong [prompt.py](prompt.py).

## Đánh giá và chấp nhận adapter

Xem cách chấm ở [docs/danh-gia.md](../docs/danh-gia.md). Chỉ dùng adapter khi, so với model gốc trên `test.jsonl`, nó đạt cả ba điều kiện:

1. tỷ lệ "Số không có trong SOURCES" không tăng (lý tưởng là 0%);
2. `refusal` và `conflict` không giảm;
3. `answer` tăng, hoặc giữ nguyên trong khi từ chối nhầm giảm.

Mỗi lần chạy, `run_pipeline.sh` lưu vào `runs/<thời điểm>/` các tệp `manifest.json` (hash dữ liệu), `adapter_config.json`, `train.log`, `base.json` và `lora.json`. Hãy giữ chúng cùng tên base model để có thể tái lập kết quả.

## Dùng adapter

```bash
mlx_lm.generate --model mlx-community/Qwen3-4B-Instruct-2507-4bit \
    --adapter-path adapters/localqa-v2 --prompt "..."
mlx_lm.fuse --model mlx-community/Qwen3-4B-Instruct-2507-4bit \
    --adapter-path adapters/localqa-v2 --save-path fused/localqa-v2
```

Adapter MLX không tự chạy được trong Ollama. Phải `fuse` rồi chuyển đổi theo tài liệu của công cụ đang dùng, và **đánh giá lại bản đã fuse** (lượng tử hóa lại có thể làm đổi hành vi). Trước khi hiển thị cho người dùng, câu trả lời từ model vẫn phải qua kiểm tra mã nguồn và con số như trong `evaluate.py`.
