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

### Kết quả hiện tại (2026-12-22, R2)

Tập hồi quy, chạy kèm `--strict`:

| Kho | Giai đoạn | Tìm đúng | Trả nhầm | Từ chối nhầm | Từ chối đúng | Mâu thuẫn |
|---|---|---|---|---|---|---|
| `data/` (24 đoạn, 47 mẫu, 50 câu) | sau huấn luyện | **27/27** | 0/27 | 0/27 | **19/19** | **4/4** |
| `demo_business/rag/` (35 đoạn, 37 mẫu, 36 câu) | sau huấn luyện | **25/25** | 0/25 | 0/25 | **11/11** | – |

Các câu đánh giá có thể mang trường `category` (phủ định, khác đơn vị, nguồn hết hiệu lực, kỳ giao nhau) để lọc theo nhóm. Lịch sử từng vòng, cách đo và lý do thay đổi xem trong [lich-su-phat-trien.md](lich-su-phat-trien.md).

**Đo khách quan R2.** Một lô 23 câu mới được chạy bằng cả code R1.1 lẫn code R2. Hai bản cho **kết quả giống nhau**: tìm đúng 10/14, trả nhầm 1, từ chối đúng 7/7, mâu thuẫn 1/2. Nghĩa là các quy tắc R2 sửa được những ca đã biết mà không làm hỏng câu nào, nhưng chưa giúp gì thêm với cách hỏi chưa gặp.

### Khoảng trống đã biết

`eval/rag_eval_gaps.json` (7 câu) và `demo_business/rag/eval_gaps.json` (9 câu) chứa các câu hệ thống còn trả lời sai. Hai tệp này **không** chạy trong `--strict` hay `accept_v1.py`, nhưng nên đo sau mỗi thay đổi và chuyển một câu sang tập chính khi nó đã đạt:

```bash
python3 evaluate_rag.py --eval-file eval/rag_eval_gaps.json
python3 evaluate_rag.py --data-dir demo_business/rag \
    --train-file demo_business/rag/train.json --eval-file demo_business/rag/eval_gaps.json
```

Các lỗi cần ưu tiên:

- **Trả nhầm vì mất từ phủ định:** câu "Tỷ lệ thắng khi không có lead thì sao" trích `glossary.md:9`. Từ "không" nằm trong `STOP`, nên câu hỏi chỉ còn "tỷ lệ thắng lead".
- **Từ chối nhầm câu hỏi theo kỳ** (3 câu): nguyên nhân là cổng số, vì dòng định nghĩa không chứa "tháng 10" hay "tháng 11".
- **Báo mâu thuẫn nhầm:** câu "Hóa đơn issued nghĩa là gì".
- Các câu còn lại bị từ chối nhầm vì dùng từ chưa có trong nguồn và chưa được học.

Kết quả trên chạy không dùng Ollama. Xem [nghiệm thu V1](nghiem-thu.md) để chạy lại và kiểm tra riêng báo cáo SQL.

Tập đánh giá còn nhỏ, nên các con số trên chỉ cho thấy xu hướng, chưa đủ để kết luận thống kê. Hãy mở rộng `eval/` cùng lúc với kho.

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
