# Đánh giá chất lượng

Mọi thay đổi về ngưỡng, từ dừng, dữ liệu hay adapter đều phải được đo, không đánh giá bằng cảm giác. Dự án có hai bộ đo riêng.

## 1. RAG: `evaluate_rag.py`

Chạy toàn bộ pipeline thật (`rank → select → audit`) trên tập câu hỏi giữ riêng, hai lần: **trước** huấn luyện (chỉ từ khóa) và **sau** huấn luyện (perceptron từ `train.json`).

```bash
python3 evaluate_rag.py
python3 evaluate_rag.py --data-dir demo_business/rag \
    --train-file demo_business/rag/train.json --eval-file demo_business/rag/eval.json
python3 evaluate_rag.py --model qwen2.5:3b        # đo cả bước chọn đoạn bằng Ollama
python3 evaluate_rag.py --strict                  # mã lỗi 1 nếu còn câu sai (dùng cho CI)
python3 evaluate_rag.py --strict --save-weights   # đạt thì ghi .localqa_weights.json
```

| Chỉ số | Ý nghĩa | Mục tiêu |
|---|---|---|
| Tìm đúng dòng | Câu có đáp án, trích đúng tệp và dòng ở vị trí đầu | Càng cao càng tốt |
| Trả nhầm dòng | Câu có đáp án nhưng trích dòng khác | **Gần 0**: đây là lỗi nguy hiểm |
| Từ chối nhầm | Câu có đáp án nhưng bị từ chối hoặc báo mâu thuẫn | Thấp, nhưng chấp nhận được hơn trả nhầm |
| Từ chối đúng | Câu ngoài phạm vi được từ chối | **Gần 100%** |
| Phát hiện mâu thuẫn | Câu có nguồn khác số liệu được báo đối chiếu | **100%** |

Khi một chỉ số tệ đi, các dòng `✗ [mong đợi → nhận được]` cho biết câu nào và hệ thống đã trả gì.

### Kết quả hiện tại (2026-12-22, R4)

**Tập hồi quy và câu train**, chạy với `--strict --train-recall`:

| Kho | Tìm đúng | Trả nhầm | Từ chối đúng | Mâu thuẫn | Câu train trả đúng |
|---|---|---|---|---|---|
| `data/` (24 đoạn, 47 mẫu, 59 câu) | **32/32** | 0 | **22/22** | **5/5** | **47/47** |
| `demo_business/rag/` (35 đoạn, 37 mẫu, 46 câu) | **32/32** | 0 | **14/14** | – | **37/37** |

`--train-recall` có từ R4. Câu train là những câu hệ thống đã được dạy, kể cả các ví dụ trong README. Nếu một câu train trả sai thì đó là thoái lui rõ nhất. R2 và R3 đã làm 4 câu train bị báo mâu thuẫn nhầm mà bộ đo không phát hiện.

**Bộ câu độc lập** `eval/independent_r4.json` (24 câu) và `demo_business/rag/eval_independent_r4.json` (22 câu) do agent [danh-gia-doc-lap](../.claude/agents/danh-gia-doc-lap.md) viết. Agent chỉ đọc tài liệu nguồn, không xem code, train hay eval.

| Kho | Tìm đúng | Trả nhầm | Từ chối đúng | Mâu thuẫn |
|---|---|---|---|---|
| `data/` | 2/14 | 0 | 7/7 | 0/3 |
| `demo_business/rag/` | 3/14 | 0 | 8/8 | – |

Bộ này cho thấy chất lượng thật **thấp hơn nhiều** so với các câu do chính người sửa code viết: các lô niêm phong R2 và R3 đạt 55–82%. Hệ thống vẫn an toàn (không trả nhầm, từ chối đúng mọi câu ngoài phạm vi), nhưng chỉ tìm đúng khoảng 18% câu có đáp án. 21 trên 23 câu bị từ chối nhầm vì dùng từ không có trong kho: từ mượn tiếng Anh (log, ticket, server, request, file, database, refund, bot) và khẩu ngữ (gấp, hôm, kéo, rớt). `accept_v1.py` chạy bộ này với `--fail-on-dangerous`: từ chối nhầm được chấp nhận, nhưng trả nhầm hay trả lời câu phải từ chối thì chặn.

Các lô sau (V1 từ R8, không `--semantic`; tìm đúng / từ chối đúng / mâu thuẫn):

| Lô | `data/` | `demo_business/rag/` | Trong `accept_v1` |
|---|---|---|---|
| R6 (52 câu, đã mở) | 3/16 · 8/8 · 0/2 | 1/17 · 9/9 | cả hai |
| R8 (52 câu, mở ở R8) | 5/15 · 8/8 · 0/3 | 1/15 · 11/11 | cả hai |
| R9 (53 câu, mở ở R9) | 4/15 · **7/8** · 0/4 | 2/16 · 10/10 | chỉ CRM |

Số liệu trên là của V1 sau R9. Với `--semantic`:
- R8: tìm đúng 10/15 và 7/15.
- R9: tìm đúng 11/15 và 8/16; từ chối đúng 6/8 và 10/10.

Bộ R9 `data/` còn câu nguy hiểm, nên chưa vào `accept_v1`. Xem lich-su-phat-trien.md, mục R9.

### So sánh retriever V1 và V3 (R5)

[compare_retrievers.py](../compare_retrievers.py) đưa cùng một tập đoạn theo dòng cho hai retriever và chấm cả hai bằng `evaluate_rag.outcome`. V1 gồm `rank`, perceptron và audit. V3 dùng `rag.retrieval.retrieve` và logic quyết định của `rag.service.ask` (`use_sql`, `conflict`, `audit([1])`). Chế độ semantic/hybrid của V3 cần numpy, nên chạy bằng `.venv-processor/bin/python`.

Bộ độc lập R4 (tìm đúng / trả nhầm / từ chối đúng / mâu thuẫn):

| Hệ thống | `data/` | `demo_business/rag/` |
|---|---|---|
| V1 + perceptron | 2/14 · 0 · 7/7 · 0/3 | 3/14 · 0 · 8/8 |
| V3 keyword | 3/14 · 0 · 6/7 · 1/3 | 3/14 · 0 · 8/8 |
| V3 semantic (CRM) | 0/14 · 0 · 7/7 · 0/3 | 4/14 · **6** · 4/8 |
| V3 hybrid (CRM) | 3/14 · 0 · 6/7 · 1/3 | 5/14 · **5** · 4/8 |

Trên tập hồi quy (đã được chỉnh theo V1 nên thiên về V1), V1 đạt 32/32 và 32/32. V3 hybrid đạt 20/32 và 20/32, có 4 câu trả nhầm ở kho CRM.

Cách đọc kết quả:
- **Bộ mã hóa `CRM` không phải tìm kiếm ngữ nghĩa.** Nó chỉ nhận 19 khái niệm tài chính (`rag/concepts.json`), nên mọi câu có chữ "lead" đều khớp mọi dòng về lead với cosine 1. Ví dụ "Nhập nguồn lead là Zalo…" trả về dòng "lead new". Vì vậy **không dùng V3 semantic/hybrid với CRM làm retriever hỏi đáp chung**: trả nhầm là lỗi nặng nhất.
- **V3 keyword ngang V1** trên câu độc lập (6/28 so với 5/28) nhưng từ chối kém hơn một câu: "Vì sao Sen ngừng gửi mã qua SMS" là câu có tiền đề sai mà V3 vẫn trả lời. Trên tập hồi quy, V3 keyword kém V1 rõ, vì không có bước học từ train.
- **Với E5 (R5.1):** E5 xếp đúng đoạn lên đầu 14/14 câu ở cả hai bộ độc lập, trong khi V1 chỉ được 2/14 và 3/14. Nhưng V3 không khai thác được điều đó: ngưỡng 0.82 để lọt gần như mọi đoạn, nên `conflict()` báo mâu thuẫn hoặc trích sai. V3 semantic/hybrid (E5) đạt 1/14 · 0 trả nhầm (`data/`) và 9/14 · **2** trả nhầm (CRM). Cosine cũng không tách được câu cần từ chối khỏi câu có đáp án. Chi tiết và thử nghiệm ghép E5 với cổng V1 xem [lich-su-phat-trien.md](lich-su-phat-trien.md#r51--2026-12-23--đo-v3-với-e5).

Dựng môi trường E5 (một lần, cần mạng):

```bash
uv venv --python 3.12 .venv-rag
uv pip install --python .venv-rag/bin/python -r rag-requirements.txt
.venv-rag/bin/python -c "from huggingface_hub import snapshot_download as d; d('intfloat/multilingual-e5-small', \
  local_dir='models/multilingual-e5-small', allow_patterns=['config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json', \
  'sentencepiece.bpe.model','model.safetensors','modules.json','sentence_bert_config.json','1_Pooling/*'])"
rm -rf models/multilingual-e5-small/.cache
.venv-rag/bin/python compare_retrievers.py --eval-file eval/independent_r4.json --e5 models/multilingual-e5-small [--top1]
```

### E5 làm bước dự phòng (R6, `--semantic` từ R7)

[experiments/r6_e5_du_phong/](../experiments/r6_e5_du_phong/README.md) giữ nguyên V1, và chỉ khi V1 từ chối mới dùng E5 + Qwen/LoRA đọc + model gốc kiểm chứng. Trên lô niêm phong R6 (52 câu): tìm đúng **17/33** so với 4/33 của V1, nhưng thêm **2 câu sai** trên kho CRM: 1 câu trả nhầm dòng và 1 câu trả lời khi phải từ chối. Từ R7, bước này có trong ứng dụng dưới dạng tùy chọn `--semantic` ([semantic.py](../semantic.py)), tắt mặc định và luôn kèm cảnh báo. Đo bằng:

```bash
.venv-rag/bin/python evaluate_rag.py --eval-file eval/independent_r6.json --semantic models/multilingual-e5-small
```

Chi tiết xem [lich-su-phat-trien.md](lich-su-phat-trien.md), mục R6 và R7.

### Khoảng trống đã biết

`eval/rag_eval_gaps.json` (7 câu) và `demo_business/rag/eval_gaps.json` (8 câu) chứa các câu hệ thống còn trả lời sai. Từ R3, **không câu nào trong hai tệp này là trả nhầm**: tất cả là từ chối nhầm, hoặc báo mâu thuẫn nhầm ("Hóa đơn issued nghĩa là gì"). Hai tệp này **không** chạy trong `--strict` hay `accept_v1.py`, nhưng nên đo sau mỗi thay đổi và chuyển một câu sang tập chính khi nó đã đạt:

```bash
python3 evaluate_rag.py --eval-file eval/rag_eval_gaps.json
python3 evaluate_rag.py --data-dir demo_business/rag \
    --train-file demo_business/rag/train.json --eval-file demo_business/rag/eval_gaps.json
```

Nguyên nhân chính còn lại: câu hỏi dùng từ không có trong nguồn và chưa được học ("gấp", "kích thước", "thành phố", "một nửa", "tháng sau/trước"), nên cổng `MIN_EXPLAINED` chặn. Muốn cải thiện thì cần thêm mẫu train, hoặc đổi sang retriever ngữ nghĩa.

## 2. LoRA: `lora/evaluate.py`

Đo model sinh câu trả lời trên `lora/data/test.jsonl`. Tập này được tách **theo dòng nguồn**: các dữ kiện trong test không xuất hiện trong train.

```bash
python3 lora/evaluate.py --model <MODEL_MLX> --out runs/base.json
python3 lora/evaluate.py --model <MODEL_MLX> --adapter adapters/localqa-v2 --out runs/lora.json --show-failures
python3 lora/evaluate.py --predictions runs/lora.json      # chấm lại, không cần GPU
```

| Chỉ số | Cách chấm |
|---|---|
| `answer` | Chứa đúng câu nguồn (bỏ qua khoảng trắng, hoa thường, mã `[n]`), có trích mã nguồn đúng, không trích mã không tồn tại |
| `refusal` | Bắt đầu bằng "Chưa đủ bằng chứng." |
| `conflict` | Không từ chối, có nói cần đối chiếu, trích cả hai nguồn mâu thuẫn |
| Từ chối nhầm | Tỷ lệ câu cần trả lời hoặc báo mâu thuẫn nhưng bị từ chối |
| Trích nguồn sai mã | Có `[n]` với n lớn hơn số nguồn |
| Số không có trong SOURCES | Câu trả lời có một con số không xuất hiện ở bất kỳ nguồn nào. **Mọi câu có lỗi này đều bị tính là sai**, kể cả câu từ chối |

`exact match` được in kèm để tham khảo nhưng không dùng làm thước đo chính, vì một câu trả lời đúng có thể khác vài chữ.

Hãy luôn đo **model gốc trước**. Nếu adapter không vượt model gốc trên test, đừng dùng adapter.

### Kết quả LoRA hiện tại (2026-12-22)

Model gốc `mlx-community/Qwen3-4B-Instruct-2507-4bit`, adapter `adapters/localqa-v2` (rank 8, 165 bước, khoảng 2,5 phút trên M4 Max, đỉnh RAM 4,5 GB). Tập test có 35 câu từ các dòng nguồn không dùng khi huấn luyện. Kết quả lưu trong `runs/20261222-173856/`.

| Chỉ số | Model gốc | + LoRA |
|---|---|---|
| Đúng tổng thể (nghiêm, nguyên văn) | 54% | **89%** |
| `answer` nguyên văn | 3/18 | **14/18** |
| `answer` nới lỏng (đúng mã nguồn, cho phép diễn đạt lại) | 18/18 | 18/18 |
| `conflict` | 1/2 | **2/2** |
| `refusal` | 15/15 | 15/15 |
| Từ chối nhầm | 5% | **0%** |
| Trích nguồn sai mã / số không có trong SOURCES | 0% / 0% | 0% / 0% |

Cách đọc kết quả:

- Model gốc **đã** chọn đúng nguồn và từ chối tốt. Phần lớn lợi ích của LoRA nằm ở chỗ trích nguyên văn, báo mâu thuẫn thay vì chọn một bên, và không từ chối nhầm.
- 4 câu còn sai theo tiêu chí nghiêm đều đúng nguồn và đúng số, chỉ diễn đạt lại (ví dụ bỏ cụm "Trong thử nghiệm diesel,"). Có một câu mở đầu bằng từ rác "Thuê" trước câu trả lời đúng.
- Tập test rất nhỏ (chỉ 2 câu conflict), nên chênh lệch 1 câu đã là 50 điểm phần trăm. Hãy mở rộng dữ liệu trước khi kết luận chắc chắn.

Lần chạy đầu (`runs/20261222-172713/`, 330 bước) phát hiện hai vấn đề, đều đã sửa:

1. Chat template của Qwen3 chèn `<think>\n\n</think>` vào lượt assistant khi huấn luyện, nên adapter in khối rỗng này ra trước mỗi câu. `lora/prompt.py: clean_output` sẽ bỏ khối này, và mọi nơi dùng đầu ra của model phải gọi hàm đó.
2. Bộ sinh mẫu `conflict` đổi số đầu tiên trong dòng, thường là năm hoặc phiên bản ("1984", "1.4") chứ không phải dữ kiện, và cắt đôi số thập phân ("99,9" thành "99"). Bản sửa chỉ đổi số nằm trong phần trả lời. Val loss của lần chạy đó thấp nhất ở bước 110–165 rồi tăng, nên `iters` được giảm từ 330 xuống 165.

## Quy trình khi thay đổi

1. Chạy `python3 history.py diff <ảnh-chụp-mới-nhất>` để chắc trạng thái hiện tại đã được ghi lại. Sau đó chạy `python3 -m unittest -v` và `python3 evaluate_rag.py`, rồi lưu kết quả.
2. Thực hiện thay đổi.
3. Chạy lại cả hai, rồi so từng chỉ số. Ưu tiên theo thứ tự: không tăng *trả nhầm* hoặc *số bịa*, không giảm *từ chối đúng* hoặc *mâu thuẫn*, rồi mới đến *tìm đúng*.
4. Nếu sửa dữ liệu, chạy `python3 lora/build_dataset.py`. `manifest.json` ghi hash của mọi tệp đầu vào, nên một kết quả LoRA luôn truy được về đúng phiên bản dữ liệu đã dùng.
5. Chụp trạng thái bằng `python3 history.py snapshot rN-…` và ghi mục mới vào [lich-su-phat-trien.md](lich-su-phat-trien.md).
