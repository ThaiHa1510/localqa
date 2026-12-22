# Lịch sử phát triển RAG

Mỗi vòng nâng cấp retriever, dữ liệu, train, eval hoặc trọng số được ghi một mục ở đây. Mỗi mục có mục tiêu, nguồn yêu cầu, thay đổi, cách kiểm chứng, kết quả và cách quay lại. Ảnh chụp dùng để rollback do [history.py](../history.py) tạo.

Mục mới nhất đặt ở trên cùng. Không sửa mục cũ. Nếu phát hiện sai sót, thêm dòng "Đính chính" vào chính mục đó và ghi ngày.

## Quy trình cho mỗi vòng

```bash
# 1. Trước khi sửa: xác nhận trạng thái hiện tại khớp ảnh chụp mới nhất
python3 history.py list
python3 history.py diff <ảnh-chụp-mới-nhất>    # phải in "Giống hệt ảnh chụp."

# 2. Sửa code, dữ liệu, train hoặc eval

# 3. Kiểm chứng và lưu trọng số (chỉ ghi khi không còn câu sai)
python3 -m unittest -v test_local
python3 evaluate_rag.py --strict --save-weights
python3 evaluate_rag.py --strict --save-weights --data-dir demo_business/rag \
    --train-file demo_business/rag/train.json --eval-file demo_business/rag/eval.json
python3 evaluate_rag.py --eval-file eval/rag_eval_gaps.json         # theo dõi, không chặn
python3 accept_v1.py                                                # phải in PASS · V1 offline

# 4. Chụp trạng thái mới và ghi mục nhật ký bên dưới
python3 history.py snapshot rN-ten-ngan --note "Mục tiêu một dòng"
```

Nếu ở bước 1 lệnh `diff` báo khác, nghĩa là có người đã sửa mà chưa ghi nhật ký. Khi đó chụp trạng thái hiện tại thành một ảnh riêng, ví dụ `rN-chua-ghi`, rồi mới bắt đầu vòng mới.

## Rollback

```bash
python3 history.py diff r0-truoc-nang-cap              # xem sẽ đổi những gì
python3 history.py restore r0-truoc-nang-cap --dry-run
python3 history.py restore r0-truoc-nang-cap
python3 accept_v1.py
```

- Trước khi ghi đè, `restore` **tự chụp** trạng thái hiện tại thành `pre-restore-<thời điểm>`. Vì vậy có thể quay lại bằng chính lệnh `restore pre-restore-…`.
- Lệnh chép lại đúng từng byte, xóa các tệp theo dõi không có trong ảnh chụp (ví dụ `*_gaps.json` khi quay về r0), rồi so SHA-256 với `manifest.json`. Sau đó lệnh huấn luyện lại trong bộ nhớ để xác nhận trọng số khớp dữ liệu. Nếu không khớp, nó in cảnh báo và gợi ý chạy `--save-weights`.
- Sau khi rollback, ghi một mục nhật ký mới: lý do, ảnh chụp đích, kết quả `accept_v1.py`.

**Ảnh chụp gồm:** `app.py`, `audit.py`, `processor.py`, `research.py`, `evaluate_rag.py`, `test_local.py`, `train.json`, `eval/*.json`, `data/**` (`.md`/`.txt`), `demo_business/rag/` (`.json`, `.md`, `.txt`), `docs/danh-gia.md`, và hai tệp `.localqa_weights.json`.

**Ảnh chụp không gồm:** CRM SQLite, `lora/`, adapter, Processor V2 (`ingestion/`), `evaluate_v3.py` và các tài liệu khác. Phần LoRA truy vết bằng `lora/data/manifest.json` và `runs/`.

`history/snapshots/` chứa bản sao dữ liệu nguồn và trọng số nên đã nằm trong `.gitignore`. Thư mục này **không** phải bản sao lưu ngoài máy. Khi dự án chuyển sang git, vẫn nên giữ nhật ký này, vì git lưu được code nhưng không lưu trọng số và không giải thích *vì sao* mỗi vòng thay đổi.

## Mẫu mục nhật ký

```markdown
## RN · YYYY-MM-DD · Tên ngắn
**Ảnh chụp:** `rN-…` (trước: `rN-1-…`) · **Người thực hiện:** …
**Mục tiêu và nguồn yêu cầu:** … (dẫn mục trong roadmap.md, danh-gia.md, yêu cầu nghiệp vụ)
**Thay đổi:** tệp và lý do
**Kiểm chứng:** lệnh đã chạy và kết quả
**Kết quả:** bảng chỉ số trước và sau
**Còn mở:** lỗi đã biết, việc vòng sau
**Rollback:** `python3 history.py restore rN-1-…`, lưu ý đặc biệt
```

---

## R1.1 · 2026-12-22 · Lưu lịch sử, rollback và trọng số xác định

**Ảnh chụp:** `r1.1-lich-su` (trước: `r1-eval-cong-so`). Hai ảnh chụp chỉ khác nhau ở `docs/danh-gia.md`, phần quy trình có thêm bước chụp và ghi nhật ký. Bản sửa `features()` đã có sẵn trong `r1-eval-cong-so`.

**Mục tiêu:** truy xuất được mỗi vòng nâng cấp đã làm gì, dựa trên tài liệu nào, kiểm chứng ra sao, và quay lại được một vòng bất kỳ.

**Thay đổi**
- Thêm [history.py](../history.py) với các lệnh `snapshot`, `list`, `diff`, `restore` (có `--dry-run`, tự chụp `pre-restore-*`). Thêm tài liệu này. Thêm `history/snapshots/` vào `.gitignore`.
- `research.features()` sắp xếp từ trước khi tạo vector. Trước đây hai lần `app.py --train` liên tiếp trên cùng dữ liệu ra hai hash khác nhau (`86ab691d…`, `de4bc5a6…`), vì thứ tự `set` thay đổi theo `PYTHONHASHSEED`. Nội dung trọng số vẫn bằng nhau, nhưng thứ tự khóa và thứ tự cộng số thực thì không, nên không thể so hash khi rollback.

**Kiểm chứng**
- Hai lần `fit()` liên tiếp cho cùng hash `12c1fc0b…`.
- `test_local` 11/11 OK. Hai lệnh `evaluate_rag.py --strict` cho chỉ số giống hệt R1. `accept_v1.py` ra PASS.
- Thử đi và về trên một **bản sao** dự án: r1 → r0 cho `data/` 6/7 → 7/7, r0 → r1 cho 15/20 → 20/20. Sau mỗi lần, `diff` in "Giống hệt ảnh chụp".

**Rollback:** gỡ `history.py`, khôi phục phiên bản `features()` cũ. Không ảnh hưởng chỉ số.

---

## R1 · 2026-12-22 · Mở rộng eval, cổng số, `--save-weights`

**Ảnh chụp:** `r1-eval-cong-so` (trước: `r0-truoc-nang-cap`)

**Mục tiêu và nguồn yêu cầu**
- [roadmap.md](roadmap.md), backlog P1: xây bộ câu hỏi viết tay (phủ định, kỳ giao nhau, số khác đơn vị, nguồn hết hiệu lực, chỉ thị lạ), đo trước và sau.
- [danh-gia.md](danh-gia.md): mở rộng `eval/`. Thứ tự ưu tiên: không tăng trả nhầm, không giảm từ chối đúng hay mâu thuẫn, sau đó mới đến tìm đúng.
- [du-lieu.md](du-lieu.md): không chép câu eval vào train, mỗi dòng 1–3 cách hỏi.
- Yêu cầu của người dùng: cập nhật Perceptron và `.localqa_weights.json` qua `evaluate_rag.py` bằng dữ liệu mới.

**Thay đổi**
- `research.rank`: số trong câu hỏi phải có trong đoạn trích. Đã thêm `test_number_in_question_must_match_source`.
- `evaluate_rag.py --save-weights [PATH]`: khi chạy kèm `--strict`, chỉ ghi trọng số nếu không còn câu sai.
- Train: `train.json` từ 30 lên 47 mẫu, `demo_business/rag/train.json` từ 26 lên 37 mẫu.
  - Vòng 1: 11 + 9 mẫu, chia cặp train/eval *trước khi* đo.
  - Vòng 2: 6 + 2 mẫu bù từ vựng, viết *sau khi* xem lỗi eval.
- Eval: `eval/rag_eval.json` từ 12 lên 32 câu, `demo_business/rag/eval.json` từ 10 lên 25 câu.
- Thêm `eval/rag_eval_gaps.json` (5 câu) và `demo_business/rag/eval_gaps.json` (4 câu): các câu còn sai, có theo dõi nhưng không chặn khi chạy `--strict`.

**Kiểm chứng**

Đã chạy: `test_local`, kiểm tra trùng câu train/eval, `evaluate_rag.py --strict` trên hai kho, `accept_v1.py` (PASS), và một lô 16 câu mới chưa từng dùng khi chỉnh.

**Kết quả** (sau huấn luyện)

| Kho | R0 | R1, tập hồi quy | R1, lô câu mới |
|---|---|---|---|
| `data/` tìm đúng | 7/7 | 20/20 | 4/6 |
| `data/` trả nhầm | 0 | 0 | 0 |
| `data/` từ chối đúng | 4/4 | 11/11 | 3/3 |
| `demo_business/rag/` tìm đúng | 7/7 | 17/17 | 2/5 |
| `demo_business/rag/` trả nhầm | 0 | 0 | 0 |
| `demo_business/rag/` từ chối đúng | 3/3 | 8/8 | 2/2 |

Lỗi đã sửa: câu "YSZ ở 2000 °C" từng trích dòng 1000 °C (trả nhầm), nay từ chối đúng.

Tập hồi quy đạt 100% là con số lạc quan, vì một phần train được viết sau khi xem lỗi. Lô câu mới (tìm đúng 6/11) phản ánh sát hơn.

**Còn mở**
- Trả nhầm: "An Phú dùng phiên bản định nghĩa chỉ số nào" trích `data_handling.md:13`, đúng phải là `metric_definitions.md:3`.
- Bỏ sót mâu thuẫn: "Sen cho tải tệp lớn tối đa bao nhiêu MB" không tìm thấy dòng 100 MB.
- 7 câu bị từ chối nhầm vì từ chưa học bị cổng `MIN_EXPLAINED` chặn. Câu "Hóa đơn issued nghĩa là gì" thì bị báo mâu thuẫn nhầm.
- Các nhóm P1 chưa làm: phủ định, kỳ giao nhau, số khác đơn vị, tài liệu có chỉ thị lạ.
- `lora/build_dataset.py` sẽ cho hash `train.json` mới trong manifest LoRA. Chưa build lại.

**Hash (12 ký tự đầu)**

| Tệp | r0 | r1 |
|---|---|---|
| `research.py` | `71b7fec57182` | `e4ccb9fcc791` |
| `evaluate_rag.py` | `1f64901fad48` | `fc294ff89969` |
| `train.json` | `0d175867384f` | `f0299f8dddf9` |
| `eval/rag_eval.json` | `48c9f2d36196` | `de6b8b77b71e` |
| `demo_business/rag/train.json` | `36e89a00e58a` | `f9899e5a256b` |
| `demo_business/rag/eval.json` | `caff5580f4ed` | `89ab1a0e0a83` |
| `data/.localqa_weights.json` | `d739f602d525` | `12c1fc0bcd6f` |
| `demo_business/rag/.localqa_weights.json` | `ae87b266d3ed` | `17670e0139e2` |

**Rollback:** `python3 history.py restore r0-truoc-nang-cap`. Lệnh này xóa hai tệp `*_gaps.json` và trả train/eval/trọng số về R0.

---

## R0 · 2026-12-22 · Kiểm tra trọng số trước nâng cấp

**Ảnh chụp:** `r0-truoc-nang-cap`

**Mục tiêu:** người dùng yêu cầu cập nhật Perceptron và `.localqa_weights.json` qua `evaluate_rag.py` bằng dữ liệu mới.

**Kiểm chứng:** trọng số ở `data/` (24 đoạn) và `demo_business/rag/` (35 đoạn) khớp đủ mọi dòng. `fit()` chạy lại cho trọng số bằng với tệp đã lưu. Các tệp mới hơn trọng số chỉ thuộc Processor V2 (`ingestion/`, `docs/`, `examples/processor/`), không phải kho RAG.

**Kết quả:** không cần cập nhật. `data/` đạt 6/7 → 7/7, `demo_business/rag/` đạt 4/7 → 7/7, từ chối đúng 4/4 và 3/3, mâu thuẫn 1/1.

**Đính chính (2026-12-22):** ảnh chụp r0 được tạo *sau* R1, bằng cách dựng lại từ bản sao lưu train/eval/trọng số và đảo ngược đúng các chỉnh sửa code của R1. Bản dựng lại đã được xác minh: nó cho đúng số liệu R0 ở trên. Tệp `data/.localqa_weights.json` trong ảnh chụp là tệp gốc (`d739f602…`).
