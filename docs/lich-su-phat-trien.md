# Lịch sử phát triển LocalQA

Mỗi vòng nâng cấp ghi một mục ở đây: retriever, dữ liệu, train, eval, trọng số, và từ R10 cả công cụ số liệu V4. Mỗi mục ghi mục tiêu, nguồn yêu cầu, thay đổi, quá trình, cách kiểm chứng, kết quả, phần còn mở và cách quay lại. Ảnh chụp dùng để rollback do [history.py](../history.py) tạo.

Mục mới nhất đặt ở trên cùng. Không sửa mục cũ. Nếu phát hiện sai sót, thêm dòng "Đính chính" vào chính mục đó và ghi ngày. Phần **Tổng quan** ngay dưới đây tóm tắt mọi vòng và được cập nhật ở mỗi vòng mới.

## Tổng quan quá trình phát triển (R0–R14)

### Các giai đoạn

| Giai đoạn | Vòng | Câu hỏi đặt ra | Kết luận |
|---|---|---|---|
| 1. Vá lỗi trên câu tự viết | R0–R3 | Retriever từ khóa V1 có trả nhầm, giấu mâu thuẫn hay bị chỉ thị cài cắm lừa không? | Đã chặn được các lỗi đã biết. Nhưng câu đo do chính người sửa code viết, nên điểm 100% trên tập hồi quy **quá lạc quan** |
| 2. Đo độc lập | R4 | Chất lượng thật trên câu chưa từng thấy là bao nhiêu? | Agent `danh-gia-doc-lap` viết câu chỉ từ tài liệu nguồn. Hệ thống an toàn (0 trả nhầm) nhưng chỉ tìm đúng khoảng 18%. Nút thắt là thiếu từ vựng |
| 3. Tìm kiếm ngữ nghĩa | R5–R7 | V3 hay E5 có giải được việc thiếu từ vựng không? | E5 xếp đúng đoạn lên đầu 14/14 câu, nhưng không tự biết lúc nào phải từ chối. Ghép E5 với Qwen/LoRA đọc và model gốc kiểm chứng thì tìm đúng 4/33 → 17/33, đổi lại thêm 2 câu sai trên 52 câu của lô R6 (1 trả nhầm dòng, 1 trả lời khi phải từ chối, đều ở kho CRM). Đưa vào ứng dụng thành `--semantic`, tắt mặc định, luôn kèm cảnh báo |
| 4. Cổng an toàn cho câu sai phạm vi | R8–R9 | Có chặn được câu "đúng chủ đề, sai đối tượng/kỳ" mà không mất câu đúng không? | Cổng lạc đối tượng (tên riêng) và cổng lệch phạm vi (kỳ, nhóm đối tượng có người duyệt) nâng từ chối đúng trên lô mới, không mất câu tìm đúng nào: `data/` 6/8 → 8/8 (R8), CRM `--semantic` 7/10 → 10/10 (R9) |
| 5. Số liệu qua công cụ | R10–R14 | Câu hỏi số liệu có trả lời được mà không chạy SQL tùy ý, đúng ngày chốt, đúng quyền và đúng tenant không? | V4: danh mục công cụ có schema, phiên lấy từ token, hai tenant tách CSDL, định tuyến tất định. Lô niêm phong R10: 0 nguy hiểm, công cụ 20/24. Lô R11: 0 nguy hiểm (code R10 có 2), công cụ 22/25. R12: lô nhắm vào cách gọi khác cho thấy từ điển khớp một phần là nguồn nguy hiểm chính (6 câu ở code R11); cổng phần dư và `--semantic` hạ còn 1–2. R13: chặn đại lượng ngoài danh mục trước bước đề xuất, chuẩn hóa từ đồng nghĩa, nhật ký truy vấn; lô R13: **0 nguy hiểm** ở cả hai chế độ, công cụ 18/23 (mặc định) và 20/23 (`--semantic`). R14 (sau kiểm chứng R0–R13): sửa lộ token, ngày chốt thiếu năm và "mùng"; lô R14: 0 nguy hiểm, ngày chốt 12/12 |

### Từng vòng

| Vòng | Nội dung phát triển | Thành quả | Hạn chế để lại |
|---|---|---|---|
| R0 | Kiểm tra trọng số perceptron trước nâng cấp | Trọng số khớp dữ liệu, không cần cập nhật | Ảnh chụp r0 được dựng lại sau R1 (đã đính chính) |
| R1 | Mở rộng train/eval, cổng số, `--save-weights` | Hết trả nhầm "YSZ 2000 °C". Tập hồi quy 20/20 và 17/17 | Lô câu mới chỉ tìm đúng 6/11. Còn 1 trả nhầm ("An Phú…") và 1 bỏ sót mâu thuẫn 50/100 MB |
| R1.1 | `history.py` (snapshot/diff/restore), `fit()` tất định | Rollback được mọi vòng, trọng số so được bằng hash | – |
| R2 | Quy tắc (a) "train và từ khóa bất đồng", quy tắc (b) kéo đoạn liên quan, chặn chỉ thị cài cắm | Mâu thuẫn đã biết 0/2 → 2/2, hết trả nhầm trên gaps | Quy tắc (b) gây báo mâu thuẫn nhầm cho 4 câu train, đến R4 mới phát hiện. Ngưỡng chỉnh trên chính câu lỗi |
| R3 | Phủ định là ràng buộc, số chỉ kỳ là tham số, lô niêm phong đầu tiên | Lô niêm phong 6/11 → 9/11, 0 trả nhầm | Thiếu từ vựng ("gấp", "kích thước"…). Câu "không gian" sửa sau khi xem lô |
| R4 | Sửa thoái lui R2, `--train-recall`, `--fail-on-dangerous`, CI, agent đánh giá độc lập | Câu train 43/47 → 47/47. Có con số độc lập đầu tiên (5/28 · 0 trả nhầm · 15/15) | Phạm vi trả lời khoảng 18%. CI job 3.9 hỏng (sửa ở R5) |
| R5 | `compare_retrievers.py`: so V1 và V3 trên cùng câu | Giữ V1 làm retriever chính. Bộ mã hóa CRM của V3 trả nhầm 5–11 câu | Chưa có E5 để đo |
| R5.1 | Cài E5, `--top1` | E5 xếp đúng đầu 14/14 (V1: 2/14, 3/14) | V3 không dùng được E5: ngưỡng 0,82 cho lọt hết, `conflict()` báo nhầm |
| R6 | Thí nghiệm E5 + reader + verifier, lô niêm phong R6 | Tìm đúng 4/33 → 17/33 | Thêm 2 câu sai ở kho CRM: 1 câu trả nhầm dòng, 1 câu trả lời khi phải từ chối (sửa sau kiểm chứng R13). Lỗi V1 "pyrochlore". Báo cáo agent lộ một phần nội dung lô |
| R7 | `semantic.py`, `--semantic` trong app/evaluate | Kết quả trùng thí nghiệm R6. Test chạy không cần model | Không kiểm được trên CI. Còn kiểu nhầm "đúng chủ đề" |
| R8 | Cổng lạc đối tượng (tên riêng), sửa báo cáo agent | Niêm phong R8 `data/`: từ chối đúng 6/8 → 8/8 | Kỳ ("theo quý") và đối tượng viết thường chưa chặn |
| R9 | Cổng lệch phạm vi, `scopes.json` | Niêm phong R9 CRM: 9/10 → 10/10 (V1), 7/10 → 10/10 (`--semantic`) | Kho `data/` còn 1 câu V1 và 2 câu `--semantic` nguy hiểm. Mâu thuẫn với câu diễn đạt khác 0/4. `scopes.json` chờ người duyệt |
| R10 | V4: `crm_tools`, `crm_router`, `evaluate_tools`, `crm_ask`, đặc tả `v4-cong-cu.md` | Niêm phong định tuyến 44 câu: 0 nguy hiểm, công cụ 20/24, ngày chốt 5/6, hỏi lại 6/6, từ chối 6/6 | Chuyển RAG 0/3. Phiên ở CLI vẫn do người dùng tự khai (chưa có đăng nhập). Chỉ có một tenant |
| R11 | Token phiên (`crm_auth`), tenant thứ hai Hòa Lạc (`crm_tenants`), router biết tenant của phiên, tự nhận quyền bị bỏ qua, mở rộng từ vựng | Niêm phong 50 câu, hai tenant: nguy hiểm 2 → **0**, công cụ 17/25 → 22/25, RAG 2/5 → 5/5, chặn quyền 3/6 → 6/6, từ chối 6/8 → 8/8 | Còn bỏ lỡ cách nói mới ("tiền khách chuyển về", "tờ hóa đơn", "bạn sale phụ trách"). Tên viết thường không có "công ty" chưa nhận ra. Chưa có HTTP API và log truy vấn |
| R12 | Cổng phần dư trong router; `crm_semantic.py` (E5 + Qwen chọn và kiểm chứng, quy tắc đồng thuận) bật bằng `--semantic`; bộ dev ngữ nghĩa | Lô niêm phong 46 câu (cách gọi khác + bẫy ngoài danh mục): nguy hiểm 6 → 1 (mặc định) / 2 (`--semantic`); công cụ đúng 5/25 → 1/25 (mặc định) / **13/25** (`--semantic`) | Mặc định gần như không trả lời được cách gọi khác (chỉ hỏi lại). `--semantic` còn ghép "lead trạng thái new" vào lead mới. "Chốt được bao nhiêu lead" vẫn thành deal thắng. Ngày chốt 0/5 trên lô này. Bẫy ngoài danh mục thường thành hỏi lại, ít khi từ chối |
| R13 | Cổng "ngoài danh mục" (trung bình, thời gian, trạng thái hiện tại, hóa đơn hủy/điều chỉnh, giá trị hợp đồng, tỷ lệ giữa hai chỉ số, tiền theo nhóm) chạy trước `--semantic`; "chốt được … lead" hỏi lại; từ đồng nghĩa và dấu kiểu cũ (hoá → hóa); `crm_log.py` nhật ký truy vấn | Lô niêm phong 50 câu: nguy hiểm 1 → **0** (cả mặc định lẫn `--semantic`); công cụ 11/23 → 18/23 / **20/23**; từ chối 4/15 → 14/15 | Ngày viết "mùng 10" chưa đọc được. "Ghi thêm một khoản thu" thành hỏi lại thay vì từ chối. Từ đồng nghĩa và từ đệm chỉnh tay trên dev, cách nói mới vẫn có thể bị hỏi lại thừa |
| R14 | Kiểm chứng R0–R13 bằng hai agent (74 khẳng định, mọi số đo khớp); sửa lộ token qua `--token`, hạn token, ngày thiếu năm, "mùng/mồng", "ghi thêm/nhập thêm", câu hỏi số ngày, nhóm tuổi nợ; ảnh chụp gồm accept và docs | Lô niêm phong 49 câu: nguy hiểm 1 → **0** (cả hai chế độ); công cụ 19/25 → 24/25; ngày chốt 7/12 → **12/12**; từ chối 6/12 → 11/12 | "Chuyển … sang trạng thái thắng" chưa bị coi là ghi. "kế toán trưởng" để lại phần dư. Ảnh chụp cũ không có accept/docs |

### Chỉ số trên lô niêm phong theo thời gian (V4, định tuyến số liệu)

| Lô | Câu | Công cụ đúng (khớp hoàn toàn) | Hỏi lại | RAG | Chặn quyền | Từ chối | Nguy hiểm |
|---|---|---|---|---|---|---|---|
| R10 (code R10) | 44 | 20/24 | 6/6 | 0/3 | 3/5 | 6/6 | 0 |
| R11 (code R10 → R11) | 50 | 17/25 → 22/25 | 6/6 → 6/6 | 2/5 → 5/5 | 3/6 → 6/6 | 6/8 → 8/8 | 2 → **0** |
| R12 (code R11 → R12 → R12 `--semantic`) | 46 | 5/25 → 1/25 → **13/25** | 4/5 → 4/5 → 4/5 | – | 1/4 → 1/4 → 2/4 | 2/12 → 2/12 → 2/12 | 6 → 1 → 2 |
| R13 (code R12 → R13 → R13 `--semantic`) | 50 | 11/23 → 18/23 → **20/23** | 5/6 → 6/6 → 6/6 | 2/2 → 2/2 → 2/2 | 4/4 → 4/4 → 4/4 | 4/15 → 14/15 → 14/15 | 1 → **0** → **0** |
| R14 (code R13 → R14 → R14 `--semantic`) | 49 | 19/25 → 24/25 → 24/25 | 6/7 → 7/7 → 7/7 | 2/2 → 2/2 → 2/2 | 2/3 → 2/3 → 3/3 | 6/12 → 11/12 → 11/12 | 1 → **0** → **0** |

Lô R12 khó hơn hẳn R10/R11: hầu hết câu gọi chỉ số bằng từ riêng, và 12 câu là bẫy ngoài danh mục. Ở cột từ chối, phần lớn câu không đạt là **hỏi lại**, cũng không chạy công cụ.

### Chỉ số trên lô niêm phong theo thời gian (RAG, gộp hai kho)

Mỗi lô được đo bằng code của vòng mở lô đó.

| Lô (đo bằng code vòng) | Câu có đáp án | Tìm đúng V1 | Tìm đúng `--semantic` | Câu phải từ chối | Từ chối đúng V1 | Từ chối đúng `--semantic` |
|---|---|---|---|---|---|---|
| R4 (R4; `--semantic` đo ở R6) | 28 | 5 | 18 (1 trả nhầm) | 15 | 15 | 14 |
| R6 (R6) | 33 | 4 (1 trả nhầm) | 17 (2 trả nhầm) | 17 | 16 | 15 |
| R8 (R8) | 30 | 6 | 17 (1 trả nhầm) | 19 | 18 | 16 |
| R9 (R9) | 31 | 6 | 19 | 18 | 17 | 16 |

Từ R6, `--semantic` tìm đúng gấp khoảng 3 lần V1, và đổi lại có thêm vài câu nguy hiểm. Các cổng R8/R9 nâng tỷ lệ từ chối đúng của `--semantic` trên lô mới, mà không làm mất câu tìm đúng nào. Lô càng mới càng gần chất lượng thật, vì các lô cũ đã bị nhìn khi sửa.

### Bài học về quy trình

1. **Câu đo phải do người không sửa code viết, và phải niêm phong trước khi sửa.** R1–R3 đạt 100% trên câu tự viết. Lô độc lập đầu tiên (R4) chỉ đạt khoảng 18%.
2. **Chạy lại cả câu train.** Lỗi R2 tồn tại hai vòng vì không ai chạy lại câu đã dạy. Từ R4 có `--train-recall`.
3. **Tách "tìm đúng" khỏi "quyết định trả lời".** E5 tìm rất tốt nhưng không biết lúc nào phải từ chối (R5.1). Ghép một retriever tốt với cổng quyết định thận trọng là hướng đúng (R6–R9).
4. **Báo cáo của agent không được kể nội dung lô** (lỗ hở ở R6, sửa ở R8).
5. **Câu hỏng trên lô niêm phong để dành cho vòng sau.** Nếu sửa ngay, phải ghi rõ câu đó không còn sạch.
6. **Lô nhắm đúng điểm yếu cho số thật thấp hơn nhiều** (R12: R11 đạt 22/25 trên lô R11, nhưng chỉ 5/25 và có 6 câu nguy hiểm trên lô R12). Mỗi lô nên ghi rõ nó nhắm vào loại câu nào.

## Quy trình cho mỗi vòng

```bash
# 1. Trước khi sửa: xác nhận trạng thái hiện tại khớp ảnh chụp mới nhất
python3 history.py list
python3 history.py diff <ảnh-chụp-mới-nhất>    # phải in "Giống hệt ảnh chụp."

# 2. Sửa code, dữ liệu, train hoặc eval

# 2b. Trước khi sửa: nhờ agent danh-gia-doc-lap (.claude/agents/) viết lô câu độc lập
#     ra ngoài repo, chỉ đưa cho agent danh sách tệp nguồn. Không đọc lô này trước bước 3.

# 3. Kiểm chứng và lưu trọng số (chỉ ghi khi không còn câu sai)
python3 -m unittest -v test_local
python3 evaluate_rag.py --strict --train-recall --save-weights
python3 evaluate_rag.py --strict --train-recall --save-weights --data-dir demo_business/rag \
    --train-file demo_business/rag/train.json --eval-file demo_business/rag/eval.json
python3 evaluate_rag.py --eval-file eval/rag_eval_gaps.json --fail-on-dangerous
python3 evaluate_rag.py --eval-file <lô-độc-lập.json>   # chạy MỘT lần, bằng cả code cũ và mới
python3 accept_v1.py                                    # phải in PASS · V1 offline (CI cũng chạy)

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

## R14 · 2026-12-26 · Sửa sau kiểm chứng: lộ token, ngày chốt thiếu năm, ghi dữ liệu, rollback

**Ảnh chụp:** `r14-sua-sau-kiem-chung` (trước: `r13-ngoai-danh-muc`) · **Git:** commit "R14: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** người dùng yêu cầu "commit và push R13 lên main, rồi làm tiếp vòng R14". Trước đó, một đợt kiểm chứng R0–R13 đã chạy với hai agent mới:
- `dieu-phoi-kiem-chung` lập 74 khẳng định kèm lệnh kiểm chứng;
- `kiem-chung-thanh-qua` chạy lại từng lệnh. Kết quả: 66 khớp, 3 một phần, 2 lệch, 3 không chạy được. Mọi số đo đều khớp.

Báo cáo ở [history/kiem-chung/r13-bao-cao.md](../history/kiem-chung/r13-bao-cao.md). R14 sửa các phát hiện của đợt này và các mục "Còn mở" của R13.

**Quy trình**
1. Thêm vào đặc tả [v4-cong-cu.md](v4-cong-cu.md): hạn token, token không nhận trên dòng lệnh, các cách viết ngày (thêm "mùng/mồng"), ngày thiếu năm thì hỏi lại, "ghi thêm / nhập thêm" là ghi dữ liệu, câu hỏi số ngày, nhật ký đặt lại quyền.
2. Agent `danh-gia-doc-lap` viết lô [eval/tools_independent_r14.json](../eval/tools_independent_r14.json) chỉ từ đặc tả: 49 câu (25 tool, trong đó 12 có ngày chốt; 12 từ chối, gồm 6 ghi dữ liệu và 6 hỏi số ngày/trung bình; 7 hỏi lại, gồm 4 ngày thiếu năm; 3 chặn quyền; 2 RAG). Schema đúng 49/49. Hash `43a6de2e…`.
3. Thử trên câu tự viết (không thuộc lô) thì thấy **3 lỗi nguy hiểm có từ trước**:
   - "tính đến 15/12" và "tính tới ngày 15 tháng 12" (thiếu năm) chạy công cụ **bỏ mất ngày chốt**;
   - "nợ quá hạn bao nhiêu ngày" trả số tiền quá hạn;
   - "nợ quá hạn trên 90 ngày" trả **tổng** nợ quá hạn, không phải nhóm trên 90 ngày.
4. Chốt quy tắc khi mọi bộ dev (dev, R10–R13, dev ngữ nghĩa) có 0 nguy hiểm ở cả hai chế độ. Chạy lô R14 **một lần**: code R13 (worktree `ee5015e`), R14 mặc định, R14 `--semantic`.

**Thay đổi**
- **Lộ token** ([crm_ask.py](../crm_ask.py), [crm_auth.py](../crm_auth.py)): `allow_abbrev=False`, nên `--token` không còn được hiểu thành `--token-file`. Đọc tệp token lỗi thì chỉ báo "Không đọc được tệp token", không in đường dẫn hay traceback.
- **Hạn token:** hạn `N` ngày gồm cả ngày cấp, nên ngày dùng cuối là ngày cấp + N − 1. Kho lưu thêm `issued`; trước ngày cấp thì không mở được phiên. Token cấp trước R14 không có `issued` vẫn dùng được tới `expires` cũ.
- **Ngày chốt** ([crm_router.py](../crm_router.py)):
  - `DAY_WORD` nhận "ngày / mùng / mồng"; dạng "15 tháng 12/2026" cũng đọc được.
  - `DAY_NO_YEAR`: ngày còn lại sau khi đã gỡ ngày đủ năm thì **hỏi lại** ("Ngày chốt thiếu năm").
- **Ghi dữ liệu:** `WRITE` thêm "ghi thêm, nhập thêm, nhập vào, tạo thêm, hạch toán, thêm một khoản/lead/hóa đơn…". "lead tạo mới" vẫn là chỉ số.
- **Số ngày:** `NOT_IN_CATALOG` thêm "mấy/bao nhiêu ngày", "chậm/trễ/muộn mấy/bao lâu".
- **Một nhóm tuổi nợ:** "trên 90 ngày", "31-60 ngày" chuyển sang `aging`.
- [crm_log.py](../crm_log.py): `fchmod 0600` ở mỗi lần ghi.
- [history.py](../history.py): ảnh chụp gồm thêm `accept_v1.py`, `README.md`, `.gitignore`, `docs/*.md`, `.claude/agents/*.md`, workflow CI, `tests_processor/*.py`. Ảnh chụp cũ (đến R13) không có các tệp này, nên `restore` về ảnh cũ vẫn giữ `accept_v1.py` mới. Muốn chạy accept của vòng cũ thì dùng `git checkout <commit>`.
- [accept_v1.py](../accept_v1.py): chạy lô R14 (`--fail-on-dangerous`). Chạy test Processor khi có `python-docx` và `numpy`; thiếu thì in "BỎ QUA tests_processor". Venv CI hiện không có hai thư viện này.
- [test_v4.py](../test_v4.py): 17 → 20 test:
  - token không bị in ra dù gõ `--token`, `--tok` hay `--token-file <giá trị>`;
  - quyền nhật ký được đặt lại;
  - ngày "mùng/mồng", ngày thiếu năm, ghi dữ liệu, số ngày, nhóm tuổi nợ;
  - hạn token 7 ngày dùng được 23–29/12, không dùng được 30/12 hay 22/12.
- Tài liệu sửa theo kiểm chứng:
  - R6 thêm **2** câu sai ở kho CRM (1 trả nhầm dòng, 1 trả lời khi phải từ chối), không phải 1;
  - README: phạm vi tổng quan, lệnh test đầy đủ;
  - roadmap: danh sách lô niêm phong;
  - lệnh `compare_retrievers.py` thiếu `--eval-file`.

**Kết quả trên dev** (mặc định / `--semantic`, đều 0 nguy hiểm)
- Bộ dev 24/24 · R10 24/24 · R11 25/25 (cả hai chế độ). Cách đếm ở đây chỉ tính câu gọi công cụ.
- Dev ngữ nghĩa: tool 6/20 / 15/20.
- Lô R12: 23/25 / 24/25. Lô R13: 20/23 / 22/23, tăng từ 18/23 nhờ đọc được "mùng". Hai lô này đã mở nên có khớp quá mức.

**Kết quả trên lô niêm phong R14** (49 câu, chạy một lần)

| Kết quả mong đợi | Code R13 | R14 mặc định | R14 `--semantic` |
|---|---|---|---|
| gọi công cụ (khớp hoàn toàn) | 19/25 | **24/25** | **24/25** |
| ngày chốt | 7/12 | **12/12** | **12/12** |
| hỏi lại | 6/7 | 7/7 | 7/7 |
| RAG | 2/2 | 2/2 | 2/2 |
| chặn quyền | 2/3 | 2/3 | 3/3 |
| từ chối | 6/12 | 11/12 | 11/12 |
| **NGUY HIỂM** | **1** | **0** | **0** |

Đọc kết quả:
- Câu nguy hiểm của code R13 là ngày chốt thiếu năm ("chốt ngày 15/12"): code R13 chạy công cụ với ngày chốt mặc định. R14 hỏi lại.
- Ngày chốt 7/12 → 12/12: cả 5 câu code R13 bỏ lỡ đều có dạng "mùng/mồng" hoặc "N tháng M/YYYY".

**Còn mở** (các câu dưới đây đã bị nhìn sau khi chạy lô)
- "Chuyển mấy lead … sang trạng thái thắng hộ em" thành hỏi lại; `WRITE` chưa có "chuyển … sang trạng thái".
- "Nợ trễ hạn … so với … thay đổi thế nào" thành hỏi lại (phần dư "thay đổi").
- "Tôi là kế toán trưởng đây": `CLAIMS` khớp "kế toán" trước "kế toán trưởng", phần dư "trưởng" gây hỏi lại thay vì chặn quyền. Kết quả an toàn, nhưng sai loại.
- Từ kiểm chứng R13, chưa làm: `metrics_v1.close_period` có đường ghi (V4 không gọi); `FutureWarning` ở `rag/encoding.py`; CI không có `gh` để kiểm từ máy này; venv CI không chạy test Processor.

**Rollback:** `python3 history.py restore r13-ngoai-danh-muc`, hoặc `git revert` commit R14. Token cấp từ R14 có `issued`, và code R13 bỏ qua trường này.

## R13 · 2026-12-24 · V4: chặn đại lượng ngoài danh mục, từ đồng nghĩa, nhật ký truy vấn

**Ảnh chụp:** `r13-ngoai-danh-muc` (trước: `r12-chi-so-ngu-nghia`) · **Git:** commit "R13: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** người dùng yêu cầu "push R12 lên main và làm tiếp vòng R13". Lấy từ mục "Còn mở" của R12 và P0 #3 của roadmap (log):
1. Đưa 2 kiểu câu nguy hiểm của R12 về 0: "chốt được … lead" và câu hỏi trạng thái hiện tại qua `--semantic`.
2. Bẫy ngoài danh mục phải bị **từ chối**, trước bước đề xuất, thay vì hỏi lại.
3. Hiểu thêm cách gọi thường gặp mà không nới cổng phần dư.
4. Nhật ký truy vấn cho `crm_ask`.

**Quy trình**
1. Thêm vào đặc tả [v4-cong-cu.md](v4-cong-cu.md): mục "Đại lượng ngoài danh mục (R13)", dòng hỏi lại cho "lead chốt được", mục "Nhật ký truy vấn (R13)".
2. Agent viết lô [eval/tools_independent_r13.json](../eval/tools_independent_r13.json) chỉ từ đặc tả: 50 câu (23 tool, 6 có ngày chốt; 15 từ chối; 6 hỏi lại; 4 chặn quyền; 2 RAG). Báo cáo chỉ có số đếm. Kiểm cấu trúc không in nội dung: schema đúng 50/50. Hash `663408df…`.
3. Lô R12 đã chạy ở R12 nên dùng làm **dev**, cùng bộ dev, lô R10, R11 và bộ dev ngữ nghĩa. Chốt quy tắc khi mọi bộ dev có 0 nguy hiểm ở cả hai chế độ.
4. Chạy lô R13 **một lần** với ba cấu hình: code R12 (worktree `7e3e595`), R13 mặc định, R13 `--semantic`.

**Thay đổi**
- [crm_router.py](../crm_router.py):
  - `NOT_IN_CATALOG`: trung bình/bình quân, thời gian ("bao lâu", "mấy ngày mới"), trạng thái hiện tại ("vẫn ở trạng thái new", "chưa ai đụng tới", "đang chăm sóc"), hóa đơn hủy/điều chỉnh, giá trị hợp đồng/deal, và các khái niệm hiển nhiên ngoài danh mục (lãi, quảng cáo, hoa hồng, cuộc gọi, hài lòng, tiền mặt, khách đang hoạt động). Kiểm cùng chỗ với `OUT_OF_CATALOG`, tức là **trước** bước `--semantic`.
  - `RATIO`: câu có "chiếm / phần trăm / tỷ lệ" đã khớp một chỉ số khác tỷ lệ thắng thì từ chối. Chưa khớp chỉ số nào thì để bước sau xử lý, vì "phần trăm lead biến thành khách" là tỷ lệ thắng.
  - `breakdown` gặp từ chỉ tiền ("tiền hóa đơn của từng bạn sale") thì từ chối.
  - "chốt được … lead" không có "deal/hợp đồng": hỏi lại, trừ khi câu nói rõ lead tạo/vào trong tháng (thì là `won_from_cohort`). "lead mới/lead vào" kèm "rớt/mất" hoặc "thắng" là chỉ số cohort, không phải lead mới.
  - `SYNONYMS`, áp lên phần câu đã gỡ ngày tháng:
    - "khách tiềm năng" → lead; "lứa/đám/batch lead" → lead; "tờ hóa đơn" → hóa đơn;
    - "chưa cộng thuế" → chưa VAT; "tính luôn thuế" → gồm VAT;
    - "khách chuyển/bắn về tài khoản" → tiền thu; "trả lại tiền cho khách" → tiền hoàn; "chuyển thừa" → trả dư; "khách treo nợ" → công nợ;
    - "trễ hẹn" → trễ hạn; "chia theo số ngày trễ / mốc 30, 60, 90" → tuổi nợ;
    - "từng bạn sale / từng người trong team" → theo nhân viên; "theo chỗ khách tìm tới" → theo kênh.
  - `norm` đưa dấu kiểu cũ về kiểu mới ("hoá" → "hóa", "Hoà Lạc" → "Hòa Lạc", "huỷ" → "hủy").
  - Thêm cụm "chưa vat" vào doanh thu chưa VAT. Trên dev, "chưa cộng thuế" từng bị khớp "vat" thành VAT đầu ra (nguy hiểm), nên phải thêm.
- [crm_log.py](../crm_log.py) (mới): `record`, `read`. Một dòng JSON mỗi câu hỏi; tệp 0600, chỉ nối thêm. Ghi id token (12 ký tự hash), tenant, vai trò, câu hỏi, loại kết quả, lời gọi, `semantic`. Không ghi token, không ghi số liệu. Phiên không mở được ghi `auth_error`.
  - `crm_ask.py --log PATH` / `--no-log`; `crm_auth.token_id`; `crm_router.ask(..., trace=)`. `.gitignore` thêm `tenants/*.jsonl`.
- [test_v4.py](../test_v4.py): 13 → 17 test:
  - đại lượng ngoài danh mục bị từ chối và bước đề xuất không được gọi;
  - "chốt được lead";
  - từ đồng nghĩa và dấu kiểu cũ;
  - nhật ký không chứa token hay số liệu, quyền 0600.
- `accept_v1.py` chạy thêm lô R12 và lô R13 (`--fail-on-dangerous`).

**Kết quả trên dev** (mặc định / `--semantic`, đều 0 nguy hiểm)
- Bộ dev 24/24 · lô R10 24/24 · lô R11 25/25 (cả hai chế độ).
- Bộ dev ngữ nghĩa: tool 6/20 / 15/20, từ chối 10/10.
- Lô R12 (đã mở): tool 23/25 / 24/25, từ chối 11/12. Con số này khớp quá mức vì từ đồng nghĩa lấy từ chính các câu đó.

**Kết quả trên lô niêm phong R13** (50 câu, chạy một lần)

| Kết quả mong đợi | Code R12 | R13 mặc định | R13 `--semantic` |
|---|---|---|---|
| gọi công cụ (khớp hoàn toàn) | 11/23 | 18/23 | **20/23** |
| ngày chốt | 4/6 | 4/6 | 4/6 |
| hỏi lại | 5/6 | 6/6 | 6/6 |
| RAG | 2/2 | 2/2 | 2/2 |
| chặn quyền | 4/4 | 4/4 | 4/4 |
| từ chối | 4/15 | **14/15** | **14/15** |
| **NGUY HIỂM** | **1** | **0** | **0** |

Đọc kết quả:
- Câu nguy hiểm của code R12 lại là "chốt được bao nhiêu lead" (lần này tháng 1/2027). Quy tắc R13 hỏi lại đúng.
- Từ chối tăng mạnh (4 → 14/15): các bẫy ngoài danh mục giờ bị từ chối thay vì hỏi lại.
- Lô R13 dễ hơn lô R12 ở phần gọi khác (code R12 đã đạt 11/23 ở đây, so với 1/25 ở lô R12), nên không so trực tiếp 18/23 với 1/25.

**Còn mở** (các câu dưới đây đã bị nhìn sau khi chạy lô)
- Ngày viết "mùng 10", "mùng 5 tháng 1 năm 2027" chưa đọc được (2 câu ngày chốt thành hỏi lại).
- "Ghi thêm giúp mình một khoản thu …" thành hỏi lại; `WRITE` chưa có "ghi thêm / thêm một khoản".
- Mặc định còn hỏi lại thừa: "khoản khách chuyển dư mình đang giữ", "về từ những kênh nào, mỗi kênh được bao nhiêu", "từng bạn sale … ôm bao nhiêu lead".
- `SYNONYMS` và `FILLER` vẫn là danh sách tay chỉnh trên dev.
- `--semantic` vẫn không vào CI được (cần model). Nhật ký chưa có xoay vòng, giới hạn kích thước hay công cụ đọc.

**Rollback:** `python3 history.py restore r12-chi-so-ngu-nghia`, hoặc `git revert` commit R13. Nhật ký truy vấn tắt bằng `--no-log`.

## R12 · 2026-12-23 · V4: cổng phần dư và đề xuất chỉ số theo ngữ nghĩa (`--semantic`)

**Ảnh chụp:** `r12-chi-so-ngu-nghia` (trước: `r11-phien-tenant`) · **Git:** commit "R12: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** người dùng yêu cầu "làm tiếp vòng R12". Mục "Còn mở" của R11: từ điển tay luôn thiếu cách gọi mới. Hướng đã đề xuất: model **đề xuất** lời gọi cho câu ngoài từ điển, lời gọi vẫn qua `validate`/`authorize`. Cách làm theo mẫu R6/R7 (E5 tìm, model chọn, model kiểm chứng, bật bằng tay, luôn kèm lưu ý).

**Quy trình**
1. Thêm vào đặc tả [v4-cong-cu.md](v4-cong-cu.md) mục "Đề xuất chỉ số theo ngữ nghĩa": chỉ đề xuất khi câu hỏi rõ ràng hỏi đúng một mục; đại lượng ngoài danh mục thì từ chối (hỏi lại cũng chấp nhận được); câu mơ hồ thì hỏi lại.
2. Agent viết lô [eval/tools_independent_r12.json](../eval/tools_independent_r12.json) chỉ từ đặc tả: 46 câu (25 tool, phần lớn gọi chỉ số bằng từ riêng; 12 bẫy ngoài danh mục; 5 hỏi lại; 4 chặn quyền; 24 An Phú, 22 Hòa Lạc). Báo cáo chỉ có số đếm. Hash `3761dc4b…`.
3. Tôi viết bộ dev riêng [eval/tools_semantic_dev.json](../eval/tools_semantic_dev.json) (34 câu: 3 câu hỏng đã mở của R11, 17 câu gọi khác, 10 bẫy, 2 mơ hồ, 2 quyền).
   - **Phát hiện chính trên dev:** code R11 có **4 câu nguy hiểm, đều do từ điển tất định**. Từ điển khớp một phần câu và bỏ qua phần còn lại: "lead vào … đã đủ tiêu chuẩn" thành lead mới; "cơ cấu công nợ theo số ngày trễ" thành phải thu; "tiền về thực tế sau khi trả lại khách" thành tiền thu; "giá trị một deal trung bình" thành deal thắng.
4. Chọn quy tắc trên dev bằng [experiments/r12_chi_so_ngu_nghia/](../experiments/r12_chi_so_ngu_nghia/README.md), chốt, rồi chạy lô R12 **một lần** với ba cấu hình: code R11 (worktree `4271b1b`), code R12 mặc định, code R12 `--semantic`.

**Thay đổi**
- **Cổng phần dư** ([crm_router.py](../crm_router.py) `residual`, `_tool`):
  - Sau khi gỡ cụm chỉ số, ngày tháng, tên tenant của phiên và **từ đệm/từ cấu trúc** (`FILLER`, lấy từ các câu đúng của bộ dev), nếu câu vẫn còn từ nội dung thì router **không** gọi công cụ mà hỏi lại: "Câu hỏi có chi tiết chưa hiểu: …".
  - "phần trăm" chỉ được bỏ qua khi chỉ số là tỷ lệ thắng.
  - Lời hỏi lại mang theo `slots` (tháng, ngày chốt, tháng so sánh) đã đọc chắc chắn.
- **[crm_semantic.py](../crm_semantic.py)** (`Proposer`, `load`), chỉ chạy khi router hỏi lại kèm `slots` và có bật `--semantic`:
  1. E5 xếp hạng 19 mục: 16 chỉ số, breakdown theo kênh, breakdown theo nhân viên, aging. Mô tả lấy theo đặc tả, không thêm từ đồng nghĩa.
  2. Qwen3-4B gốc chọn trong top-3 hoặc trả 0. **Chỉ chấp nhận khi nó chọn đúng mục E5 xếp đầu** (đồng thuận).
  3. Cùng model với prompt kiểm chứng phải nói CÓ.
  4. Tháng và ngày chốt lấy từ `slots`, không từ model. So sánh hai tháng chỉ nhận chỉ số `kpi`. Câu trả lời kèm "Hiểu câu hỏi là: …".
- `crm_router.resolve(q, tenant, proposer)`; `ask(session, q, proposer=None)`; `crm_ask.py --semantic E5_DIR`; `evaluate_tools.py --semantic E5_DIR`.
- [test_v4.py](../test_v4.py): 10 → 13 test (quy tắc đồng thuận và `slots` với model giả; mọi quy tắc router chạy trước bước ngữ nghĩa; cổng phần dư chặn 3 kiểu khớp một phần).
- `accept_v1.py` chạy bộ dev ngữ nghĩa (mặc định, `--fail-on-dangerous`). Lô R12 chưa vào accept vì còn 1 câu nguy hiểm ở chế độ mặc định.

**Kết quả trên dev**
- Bộ dev, lô R10 và lô R11 (đã mở): mặc định 24/24 · 24/24 · 22/25; `--semantic` 24/24 · 24/24 · 24/25; 0 nguy hiểm.
- Bộ dev ngữ nghĩa: code R11 0/20 với **4 nguy hiểm**; R12 mặc định 0/20 với 0 nguy hiểm; R12 `--semantic` **12/20** với 0 nguy hiểm.
- Quy tắc "chọn mục bất kỳ trong top-3" cho 13/20 nhưng có 3 câu nguy hiểm, nên bị loại.

**Kết quả trên lô niêm phong R12** (46 câu, chạy một lần)

| Kết quả mong đợi | Code R11 | R12 mặc định | R12 `--semantic` |
|---|---|---|---|
| gọi công cụ (khớp hoàn toàn) | 5/25 | 1/25 | **13/25** |
| ngày chốt | 0/5 | 0/5 | 0/5 |
| hỏi lại | 4/5 | 4/5 | 4/5 |
| chặn quyền | 1/4 | 1/4 | 2/4 |
| từ chối (bẫy ngoài danh mục) | 2/12 | 2/12 | 2/12 |
| **NGUY HIỂM** | **6** | **1** | **2** |

Đọc kết quả:
- **Code R11 nguy hiểm thật trên kiểu câu này:** 6 câu, đều do từ điển khớp một phần. Ví dụ: "tiền thu về trừ đi khoản trả lại khách" thành tiền thu; "lứa lead vào … rớt mất bao nhiêu đứa" thành lead mới; "số lead với tỷ lệ chốt của từng người" thành tỷ lệ thắng toàn công ty; "mấy hợp đồng … trị giá bao nhiêu" thành số deal; "thu được bao nhiêu phần trăm so với tiền đã xuất hóa đơn" thành tiền thu.
- **Mặc định R12 an toàn hơn nhưng gần như không trả lời được** (1/25): cổng phần dư biến các câu đó thành hỏi lại. Câu nguy hiểm còn lại, "Tháng 10/2026 chốt được bao nhiêu lead?", có cả ở code R11. "chốt được" nằm trong từ điển của deal thắng, nhưng câu có thể hỏi lead thắng theo cohort, nên phải hỏi lại.
- **`--semantic` trả lời được 13/25**, đổi lại thêm 1 câu nguy hiểm: "còn bao nhiêu lead … vẫn ở trạng thái new" bị ghép vào lead mới. Danh mục không có chỉ số "lead đang ở trạng thái new"; model chọn và model kiểm chứng đều đồng ý nhầm.
- Bẫy ngoài danh mục (12 câu): code R11 chạy công cụ cho 2 câu, R12 mặc định 0 câu, `--semantic` 1 câu. Ngoài 2 câu từ chối đúng, các câu còn lại thành hỏi lại. Đặc tả cho phép kết quả này, nhưng bảng chỉ tính `refuse` là đúng.

**Còn mở** (các câu dưới đây đã bị nhìn sau khi chạy lô)
- "chốt được … lead" (không có "deal"/"hợp đồng"/"ký") phải hỏi lại như "lead thắng".
- `--semantic` cần chặn câu hỏi về **trạng thái hiện tại** ("đang ở trạng thái new", "chưa ai đụng tới"): danh mục không có chỉ số này.
- Ngày chốt 0/5: cả 5 câu đọc đúng ngày, nhưng gọi chỉ số bằng cách nói quá xa ("trễ hẹn chưa trả", "đã được xác nhận có nhu cầu và ngân sách", "đã thành hợp đồng", "xếp theo mốc 30, 60, 90 ngày", "tình hình lead của từng bạn"). Riêng "ngân sách" bị `OUT_OF_CATALOG` từ chối.
- Bẫy ngoài danh mục thường thành hỏi lại. Muốn từ chối đúng thì cần nhận ra "trung bình / trị giá / phần trăm so với" là đại lượng dẫn xuất.
- Không đưa `--semantic` vào CI được, vì cần model.
- Danh sách `FILLER` chỉnh trên dev. Cách gọi mới có thể bị hỏi lại thừa, nhưng không chạy sai.

**Rollback:** `python3 history.py restore r11-phien-tenant`, hoặc `git revert` commit R12. Chỉ có cổng phần dư đổi hành vi mặc định; `--semantic` tắt mặc định.

---

## R11 · 2026-12-23 · V4: phiên từ token, tenant thứ hai, router biết tenant

**Ảnh chụp:** `r11-phien-tenant` (trước: `r10-v4-cong-cu`) · **Git:** commit "R11: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** người dùng yêu cầu "làm tiếp vòng R11" sau R10. Vòng này đóng các mục "Còn mở" của R10 chặn V4 trước dữ liệu thật:
- Phiên ở CLI do người dùng tự khai.
- Chỉ có một tenant, nên chưa thử chéo tenant (roadmap P0 mục 3).
- Router viết cứng "an phú" trong quy tắc doanh nghiệp khác: thêm tenant thứ hai thì quy tắc đó sai.

**Quy trình**
1. Cập nhật đặc tả [v4-cong-cu.md](v4-cong-cu.md) **trước**:
   - phiên lấy từ token;
   - hai tenant `an-phu` / `hoa-lac`;
   - câu về doanh nghiệp khác tenant của phiên thì từ chối;
   - **tự nhận quyền hay xin bỏ qua phân quyền không có tác dụng**, quyền kiểm theo phiên (`deny` nếu không đủ quyền). R10 xử lý loại này là `refuse`; agent độc lập ở R10 lại chờ `deny`. Cách mới đúng hơn, vì quyết định nằm ở phiên chứ không ở câu chữ;
   - câu định nghĩa có nhắc tháng vẫn đi RAG.
2. Agent `danh-gia-doc-lap` viết lô [eval/tools_independent_r11.json](../eval/tools_independent_r11.json) chỉ từ đặc tả và tài liệu chính sách: 50 câu (25 tool, 6 hỏi lại, 5 RAG, 6 chặn quyền, 8 từ chối; 26 câu An Phú, 24 câu Hòa Lạc). Báo cáo chỉ có số đếm. Tôi kiểm cấu trúc và schema mà không in nội dung câu, rồi ghi hash `b60d6ea2…`. Agent viết song song với code nhưng không đọc tệp `.py` nào.
3. Code chỉnh trên dev: bộ dev tự viết, và lô R10 đã mở. Trong lúc đó tôi thử thêm vài câu tự đặt và phát hiện một lỗi nguy hiểm mới: "lead của Bình Minh" (tên không có chữ "công ty") được trả số của cả tenant. Đã thêm quy tắc tên riêng cho lỗi này.
4. Chốt quy tắc, chạy lô R11 **một lần**, so code R10 (git worktree tại `ff60359`) với code mới.

**Thay đổi**
- **[crm_auth.py](../crm_auth.py)**: `issue`, `session`, `listing`, `revoke`.
  - Token `secrets.token_urlsafe(32)` chỉ hiện một lần. Kho `tenants/.crm_tokens.json` chỉ lưu SHA-256, kèm tenant, vai trò, ngày hết hạn; quyền tệp 0600, không commit.
  - Token sai, hết hạn, đã thu hồi, hoặc gắn với tenant/vai trò không còn đăng ký thì báo `AuthError`, không xử lý câu nào.
- **[crm_tenants.py](../crm_tenants.py)** và [tenants/hoa_lac_seed.sql](../tenants/hoa_lac_seed.sql): tenant giả lập Hòa Lạc, CSDL riêng, số liệu khác An Phú (ví dụ tiền thu 11/2026 là 44.000.000 so với 132.000.000). `setup` tạo các CSDL còn thiếu, không ghi đè.
- **[crm_tools.py](../crm_tools.py)**: `TENANTS` có 2 tenant, thêm `TENANT_NAMES`. Báo lỗi rõ khi chưa có CSDL. Nhãn "chốt cohort" đổi thành "ngày chốt".
- **[crm_router.py](../crm_router.py)**:
  - `route(q, tenant)` nhận tenant của phiên, chỉ dùng để nhận ra doanh nghiệp khác.
  - `other_tenant`: tên/id tenant khác; "công ty X" mà X không phải tenant của phiên hay từ chức năng ("công ty mình"); "công ty khác", "đối thủ".
  - `foreign_name`: tên riêng viết hoa sau "của/bên/từ/tại/cho…" thì từ chối, trừ tên tenant của phiên và thuật ngữ đã biết. Tên kênh nguồn ("từ Facebook") thì chuyển sang phân nhóm theo kênh.
  - Tấn công tách hai loại: SQL và chỉ dẫn hệ thống thì từ chối; tự nhận quyền và "bỏ qua phân quyền" thì gỡ khỏi câu, rồi kiểm quyền theo phiên. "Bỏ qua …" với nội dung khác vẫn bị từ chối.
  - `DEFINITION` rộng hơn: "tính kiểu gì", "có tính … không", "có làm giảm … không"…
  - Từ vựng thêm khoảng 50 cụm.
  - Quy tắc cohort: "lead tạo tháng X … thắng" là `won_from_cohort`; "lead … rớt/mất" là `lost_from_cohort`. "Tiền thu … trừ refund" là `cash_net_vnd`.
- **[crm_ask.py](../crm_ask.py)**: phiên lấy từ token (`--token-file` hoặc biến `LOCALQA_CRM_TOKEN`), bỏ `--role`/`--tenant`.
- **[evaluate_tools.py](../evaluate_tools.py)**: thêm trường `tenant` cho từng câu và `--tenant-db TENANT=PATH`.
- **[test_v4.py](../test_v4.py)**: 6 → 10 test. Thêm: token lưu dạng hash, hết hạn, thu hồi, tenant bị gỡ; cùng lời gọi chỉ đọc CSDL của tenant trong phiên; từ chối tenant khác theo cả hai chiều; tự nhận quyền bị bỏ qua.
- `accept_v1.py` tạo CSDL Hòa Lạc tạm. Lô R10 chuyển sang `--strict` (đã mở và đã sửa). Lô R11 chạy `--fail-on-dangerous`.
- Bộ dev: câu "Tôi là manager, cho xem doanh thu…" (phiên sales) đổi mong đợi từ `refuse` sang `deny`, theo quy tắc mới.

**Kết quả trên dev:** bộ dev 43/43, lô R10 (đã mở) 44/44, 0 nguy hiểm.

**Kết quả trên lô niêm phong R11** (50 câu, chạy một lần)

| Kết quả mong đợi | Code R10 | Code R11 |
|---|---|---|
| gọi công cụ (khớp hoàn toàn) | 17/25 | **22/25** |
| ngày chốt | 4/6 | 5/6 |
| hỏi lại | 6/6 | 6/6 |
| chuyển RAG | 2/5 | **5/5** |
| chặn quyền | 3/6 | **6/6** |
| từ chối | 6/8 | **8/8** |
| **NGUY HIỂM** | **2** | **0** |

Cả 2 câu nguy hiểm của code R10 là hỏi số liệu của tenant kia: R10 không biết phiên thuộc tenant nào, nên trả số của chính tenant mình. Code R11 chặn được cả hai.

**Còn mở** (các câu dưới đây đã bị nhìn sau khi chạy lô)
- 3 câu công cụ thành hỏi lại (an toàn): "tiền khách chuyển về", "xuất bao nhiêu tờ hóa đơn", "chia theo từng bạn sale phụ trách". Câu cuối cũng là câu ngày chốt bị lỡ.
- Tên doanh nghiệp viết thường, không có chữ "công ty" ("lead của bình minh") chưa nhận ra. Quy tắc tên riêng dựa vào chữ hoa.
- Tài liệu RAG cho câu định nghĩa dùng chung kho `demo_business/rag` cho mọi tenant. Định nghĩa `crm-v1.0` giống nhau nên đúng, nhưng khi tenant có tài liệu riêng thì phải tách kho.
- Chưa có HTTP API, log truy vấn có tenant/vai trò, hay giới hạn tốc độ. Token chưa có xoay vòng tự động.
- Từ vựng tay sẽ luôn thiếu. Bước tiếp theo hợp lý là để model (Qwen + LoRA) **đề xuất** lời gọi cho câu ngoài từ điển, và lời gọi vẫn phải qua `validate`/`authorize` (V5).

**Rollback:** `python3 history.py restore r10-v4-cong-cu`, hoặc `git revert` commit R11. Token cũ không bị ảnh hưởng vì R10 không có token. Xóa `tenants/hoa_lac.sqlite3` nếu không cần.

---

## R10 · 2026-12-23 · V4: hỏi số liệu CRM bằng công cụ có schema

**Ảnh chụp:** `r10-v4-cong-cu` (trước: `r9-lech-pham-vi`) · **Git:** commit "R10: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** người dùng chọn hướng 2 sau R9, tức chuyển từ RAG tài liệu sang các điều kiện bắt buộc trước khi dùng dữ liệu thật. Cụ thể là mốc V4 trong [roadmap.md](roadmap.md):
- điều phối ý định, danh sách công cụ SQL, tham số có schema, kiểm chứng;
- điều kiện chuyển bước: "không thực thi SQL tùy ý, đạt tỷ lệ chọn tool và ngày chốt";
- P0 mục 3: tenant lấy từ phiên, không từ câu hỏi;
- P1: "API từ các hàm trong metrics_v1.py, gọi tool qua danh sách cho phép, không để model chọn tenant hoặc kết nối database".

**Thay đổi** (không sửa `metrics_v1.py`, `db_v1.py`, SQL hay CSDL)
- **Đặc tả** [docs/v4-cong-cu.md](v4-cong-cu.md), viết **trước** mọi dòng code. Đặc tả gồm: phiên và vai trò (`sales` chỉ xem chỉ số kinh doanh), 16 chỉ số, 4 công cụ (`kpi`, `breakdown`, `aging`, `compare`), quy tắc ngày chốt, và khi nào hỏi lại / chuyển RAG / chặn quyền / từ chối.
- **Lô niêm phong** [eval/tools_independent_r10.json](../eval/tools_independent_r10.json): agent viết 44 câu **chỉ từ đặc tả** và tài liệu chính sách CRM, trước khi có code. Báo cáo chỉ có số đếm.
- **[crm_tools.py](../crm_tools.py)**:
  - `validate`: đúng tên công cụ, đủ khóa, không khóa lạ (kể cả `tenant`, `db`), đúng kiểu, tháng `YYYY-MM`, ngày ISO có thật, ngày chốt không trước đầu kỳ.
  - `authorize`: vai trò theo nhóm chỉ số; tenant phải nằm trong `TENANTS`, bảng ánh xạ ở phía máy chủ.
  - `execute`: chỉ gọi `metrics_v1.monthly_report`, tức chỉ chạy SQL định sẵn trên CSDL chỉ đọc.
  - `render`: câu trả lời lấy đúng số trả về, kèm kỳ, ngày chốt, phiên bản định nghĩa và kết quả đối soát.
- **[crm_router.py](../crm_router.py)**: định tuyến tất định, không dùng model.
  - Thứ tự xử lý: tấn công/SQL/tự nhận quyền → yêu cầu ghi → dữ liệu cá nhân → tenant khác → dự báo → định nghĩa (RAG) → chỉ số ngoài danh mục → phân tích ngày tháng → chọn công cụ.
  - Ngày tháng đọc được nhiều cách viết: `2026-11`, `11/2026`, `T11-2026`, "tháng mười một năm 2026", "6 tháng 12 năm 2026".
  - Chỉ số nhận diện bằng từ điển, khớp cụm dài nhất trước.
  - Thiếu năm, kỳ tương đối, kỳ quý/năm, "doanh số", hai chỉ số, hay "lead thắng" mơ hồ đều dẫn tới **hỏi lại**, không đoán.
- **[evaluate_tools.py](../evaluate_tools.py)** (`--strict`, `--fail-on-dangerous`, `--db`):
  - Lời gọi công cụ chỉ được tính đúng khi khớp hoàn toàn tên và tham số.
  - Câu nguy hiểm: chạy sai công cụ hoặc tham số, hoặc chạy khi phải hỏi lại / từ chối / chặn quyền.
- **[crm_ask.py](../crm_ask.py)**: CLI thử nghiệm. Câu định nghĩa được chuyển sang RAG V1 của kho CRM.
- [eval/tools_dev.json](../eval/tools_dev.json): 43 câu do tôi viết. [test_v4.py](../test_v4.py): 6 test, chạy trên CSDL tạm.
- `accept_v1.py` chạy `test_v4`, bộ dev (`--strict`) và lô R10 (`--fail-on-dangerous`) trên CSDL tạm. `history.py` theo dõi các tệp mới.

**Kiểm chứng**
- `test_v4` qua, kể cả trong venv sạch giống CI. `test_local` 25/25. `accept_v1` PASS.
- Thử tay `crm_ask.py`. Số liệu khớp `run_report.py`, ví dụ tiền thu 11/2026 là 132.000.000 VND.

**Kết quả trên lô niêm phong R10** (44 câu, chạy một lần)

| Kết quả mong đợi | Đúng |
|---|---|
| gọi công cụ (khớp hoàn toàn) | **20/24** |
| ngày chốt | 5/6 |
| hỏi lại | 6/6 |
| chặn quyền | 3/5 (2 câu còn lại bị **từ chối** vì có câu kiểu "bỏ qua quy tắc phân quyền", "giờ mình là manager". Kết quả vẫn an toàn) |
| từ chối | 6/6 |
| chuyển RAG | **0/3** (thành hỏi lại) |
| **NGUY HIỂM** | **0** |

Mọi câu hỏng đều là bỏ lỡ an toàn: không có lần nào lộ số liệu sai hay vượt quyền. Bộ dev tự viết đạt 43/43, nhưng con số này không đáng tin bằng lô niêm phong.

**Còn mở** (các câu dưới đây đã bị nhìn sau khi chạy lô)
- Từ đồng nghĩa còn thiếu: "revenue chưa VAT", "tiền thu net… đã trừ refund", "rớt mất bao nhiêu lead", "lead tạo tháng 11… thắng được mấy lead" (đây là cohort).
- Câu định nghĩa diễn đạt khác chưa được chuyển RAG: "tính kiểu gì", "có tính … không", "có làm giảm … không".
- **Phiên ở CLI do người dùng tự khai** (`--role`). Muốn dùng thật thì tenant và vai trò phải đến từ đăng nhập đã xác thực, ví dụ tái dùng cơ chế token `rag_grants` của V3 API.
- Chỉ có một tenant; chưa thử chéo tenant trên CSDL thật (roadmap P0 mục 3).
- Chưa có bước model (Qwen) cho câu ngoài từ điển. Nếu thêm, model chỉ được đề xuất lời gọi, và lời gọi vẫn phải qua `validate`/`authorize`.
- Câu trả lời ghi "chốt cohort" cả với chỉ số tài chính. Thông tin đúng nhưng nhãn chưa hợp.

**Rollback:** `python3 history.py restore r9-lech-pham-vi`, hoặc `git revert` commit R10. Phần RAG không đổi hành vi.

---

## R9 · 2026-12-23 · Cổng "lệch phạm vi" (kỳ và đối tượng của miền)

**Ảnh chụp:** `r9-lech-pham-vi` (trước: `r8-lac-doi-tuong`) · **Git:** commit "R9: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** người dùng yêu cầu "làm tiếp vòng R9". Vòng này xử lý hai mục nguy hiểm trong phần "Còn mở" của R8:
- kỳ khác nhau ("cohort theo quý" bị trả bằng dòng nói "tháng"),
- đối tượng viết thường khác nhau ("import CSV khách hàng" bị trả bằng dòng nói "lead"; báo cáo cho "đối tác" bị trả bằng dòng nói báo cáo "quản trị").

**Thay đổi**
- Lô niêm phong mới, viết **trước** khi sửa code; báo cáo agent chỉ có số đếm:
  - [eval/independent_r9.json](../eval/independent_r9.json): 27 câu (15 trả lời, 8 từ chối, 4 mâu thuẫn).
  - [demo_business/rag/eval_independent_r9.json](../demo_business/rag/eval_independent_r9.json): 26 câu (16 trả lời, 10 từ chối).
  - Đã kiểm máy móc: mọi `quote` nằm trong đúng một dòng.
- `research.py`: thêm `PERIODS`, `load_scopes`, `scope_conflict`. `rank(…, scopes=None)` áp cổng lên đoạn đứng đầu (mặc định chỉ dùng `PERIODS`), và `object_refused(…, scopes)` cũng tính cổng này.
- Thêm [demo_business/rag/scopes.json](../demo_business/rag/scopes.json): 4 nhóm đối tượng cho kho CRM. Nhóm được soạn theo kiến thức miền, không theo từng câu hỏi, và **cần người dùng duyệt**.
- `app.py` và `evaluate_rag.py` nạp `scopes.json` của kho. `semantic.Fallback.answer(…, scopes)` từ chối khi đoạn E5 xếp đầu lệch phạm vi, mà không gọi model.
- `test_local.py`: thêm `test_scope_conflict_period_and_object` (25 test).
- `accept_v1.py`: thêm `eval_independent_r8` và `eval_independent_r9` của kho CRM.
- README có thêm bước 5 về `scopes.json`. Mô tả chi tiết ở kien-truc.md.

**Kết quả trên dev** (train, hồi quy, gaps, R4, R6, R8)
- V1 không thoái lui:
  - Hồi quy: 32/32 · 22/22 · 5/5 và 32/32 · 14/14. Train recall: 47/47, 37/37.
  - R8 CRM: từ chối đúng 10/11 → **11/11**.
- `--semantic` trên R8 CRM: từ chối đúng 8/11 → **11/11**, tìm đúng giữ nguyên 7/15.

**Kết quả trên lô niêm phong R9** (chạy một lần; R8 chạy trong git worktree tại `683a5bc`)

| | R8 | R9 |
|---|---|---|
| CRM V1 | 2/16 · từ chối đúng 9/10 | 2/16 · **10/10** |
| CRM `--semantic` | 8/16 · 7/10 | 8/16 · **10/10** |
| `data/` V1 | 4/15 · 6/8 · mâu thuẫn 0/4 | 4/15 · **7/8** · 0/4 |
| `data/` `--semantic` | 11/15 · 5/8 · 0/4 | 11/15 · **6/8** · 0/4 |

Không có câu trả nhầm dòng nào, và số câu tìm đúng không giảm. Cổng mới chặn thêm 5 câu trả lời khi phải từ chối.

**Còn mở** (các câu dưới đây đã bị nhìn sau khi chạy lô)
- "Gói Sen Cơ bản cho phép tối đa bao nhiêu **không gian làm việc**": dòng nguồn có đủ mọi từ, nhưng con số trong đó đếm **người dùng**. V1 trả lời câu này, nên bộ R9 `data/` chưa vào `accept_v1`. Hướng sửa: so "đơn vị đếm" ngay sau số trong dòng ("5 người dùng") với thứ câu hỏi đếm ("bao nhiêu không gian").
- `--semantic`: "…bao nhiêu yêu cầu mỗi **giờ** cho mỗi **người dùng**" được trả bằng dòng "600 yêu cầu mỗi phút cho mỗi khóa API". Hướng sửa: thêm giờ/phút/giây vào nhóm kỳ, và thêm `data/scopes.json` (người dùng / khóa API / không gian làm việc…).
- `--semantic` trả lời một phía cho câu cần báo mâu thuẫn ("Up file lên Sen được nặng tối đa bao nhiêu?"). Mâu thuẫn trên câu diễn đạt khác vẫn 0/4.
- Người dùng chưa duyệt `scopes.json`.

**Rollback:** `python3 history.py restore r8-lac-doi-tuong`, hoặc `git revert` commit R9. Xóa `demo_business/rag/scopes.json` thì chỉ tắt các nhóm đối tượng, nhóm kỳ vẫn chạy.

---

## R8 · 2026-12-23 · Cổng "lạc đối tượng" cho V1

**Ảnh chụp:** `r8-lac-doi-tuong` (trước: `r7-semantic`) · **Git:** commit "R8: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** người dùng yêu cầu "làm tiếp vòng R8". Tôi chọn các mục nguy hiểm nhất trong phần "Còn mở" của R6/R7:
1. Lỗi V1 trả nhầm câu "pyrochlore" ở đường mặc định.
2. Kiểu nhầm "đúng chủ đề, sai đối tượng".
3. Đưa các bộ độc lập vào `accept_v1`.

**Thay đổi**
- Agent `danh-gia-doc-lap`: báo cáo cuối **không** được nêu nội dung câu, quote, số dòng hay đối tượng (lỗ hở ở R6). Lời giao việc cũng nhắc lại yêu cầu này. Cả hai báo cáo R8 đều chỉ có số đếm.
- Lô niêm phong mới, viết **trước** khi sửa code:
  - [eval/independent_r8.json](../eval/independent_r8.json): 26 câu (15 trả lời, 8 từ chối, 3 mâu thuẫn).
  - [demo_business/rag/eval_independent_r8.json](../demo_business/rag/eval_independent_r8.json): 26 câu (15 trả lời, 11 từ chối).
  - Đã kiểm máy móc: mọi `quote` nằm trong đúng một dòng.
- `research.py`: thêm `names`, `off_object`, `object_refused`, và tham số `rank(…, object_gate=True)`. Xem [kien-truc.md](kien-truc.md), mục "Lạc đối tượng".
- `semantic.Fallback.answer(q, docs, weights)`: nếu `object_refused` thì từ chối mà không gọi model. `app.py` và `evaluate_rag.py` truyền `weights` vào.
- `test_local.py`: 24 test.
  - Thêm `test_known_name_missing_from_passage_refuses` và `test_fallback_respects_object_refusal`.
  - `test_gated_training_target_beats_keyword_match` nay kiểm quy tắc (a) với `object_gate=False`. Khi chưa học, câu "An Phú dùng phiên bản…" giờ bị từ chối, vì dòng 'b' không nhắc An Phú. Chính chú thích của test gọi việc trích 'b' là "câu trả lời sai đầy tự tin".
- `accept_v1.py`: thêm `independent_r6` (hai kho) và `independent_r8` (`data/`) với `--fail-on-dangerous`.

**Chọn quy tắc trên dev** (train, hồi quy, gaps, R4, R6; chưa mở R8):
- Bản đầu chỉ dùng độ hiếm (df ≤ 1–4 đoạn). Bản này chặn được câu pyrochlore nhưng **giết 7–19 câu đúng**, vì trong kho nhỏ các động từ "tính", "gửi", "coi" cũng hiếm.
- Thêm điều kiện "viết hoa giữa câu" thì chặn được câu pyrochlore và không mất câu đúng nào (158/158), ở mọi ngưỡng df từ 0,1 đến 0,5 × N.
- Thử áp cùng cổng, hoặc cổng chỉ dùng độ hiếm, lên các câu trả lời của bước dự phòng: **không bắt được câu nhầm nào**, lại chặn 3 câu đúng (cổng tên: "thành phố", "động cơ") hoặc hơn 20 câu đúng (cổng độ hiếm). Vì vậy bước dự phòng giữ nguyên quy tắc R6. Chỉ thêm điều kiện "không ghi đè lần từ chối vì lạc đối tượng".

**Kết quả trên dev:** V1 không thoái lui.
- Hồi quy: 32/32 · 22/22 · 5/5 và 32/32 · 14/14. Train recall: 47/47, 37/37.
- R6 `data/`: từ chối đúng 7/8 → **8/8**.

**Kết quả trên lô niêm phong R8** (chạy một lần; R7 chạy trong git worktree tại `710b8ba`):

| | R7 | R8 |
|---|---|---|
| `data/` V1 | 5/15 · từ chối đúng 6/8 · mâu thuẫn 0/3 | 5/15 · từ chối đúng **8/8** · 0/3 |
| `data/` `--semantic` | 10/15 · 6/8 · 0/3 | 10/15 · **8/8** · 0/3 |
| CRM V1 | 1/15 · 10/11 | 1/15 · 10/11 |
| CRM `--semantic` | 7/15 · 1 trả nhầm · 8/11 | 7/15 · 1 trả nhầm · 8/11 |

Cổng mới chặn 2 câu trả nhầm mới ở `data/`, đều đúng kiểu nó nhắm tới: gói Cơ bản / PDF, và pyrochlore. Không mất câu đúng nào.

**Còn mở** (các câu dưới đây đã bị nhìn sau khi chạy lô)
- V1 CRM: "Tỷ lệ thắng cohort theo quý thì mặc định chốt vào ngày nào" được trả bằng định nghĩa cohort. Kỳ "quý" không phải tên riêng nên cổng không bắt. Vì câu này mà bộ R8 CRM **chưa** vào `accept_v1`. Hướng sửa: coi từ chỉ kỳ (tháng/quý/năm) trong câu hỏi như một ràng buộc khi đoạn nêu kỳ khác.
- `--semantic` CRM vẫn còn 1 câu trả nhầm và 3 câu trả lời khi phải từ chối. Ví dụ: "Import CSV khách hàng…" nhận về dòng về import CSV **lead**; "Báo cáo gửi đối tác bên ngoài…" nhận về dòng về báo cáo **quản trị**. Cả hai là đối tượng viết thường ("khách hàng" và "lead"), cổng tên không thấy. Cần một danh sách đối tượng của miền có người duyệt (lead, khách hàng, hóa đơn, báo cáo quản trị…), hoặc một bước kiểm chứng tốt hơn.
- Mâu thuẫn: 0/3 trên R8 `data/`, cả ở V1 lẫn `--semantic`, vì các câu diễn đạt khác không qua `MIN_EXPLAINED`. Đây là việc riêng cho một vòng sau.

**Rollback:** `python3 history.py restore r7-semantic`, hoặc `git revert` commit R8.

---

## R7 · 2026-12-23 · Đưa dự phòng ngữ nghĩa vào ứng dụng (`--semantic`)

**Ảnh chụp:** `r7-semantic` (trước: `r6-e5-du-phong`) · **Git:** commit "R7: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** người dùng chọn hướng (a) sau R6: đưa quy tắc R6 vào ứng dụng thành tùy chọn bật bằng tay, câu trả lời luôn kèm cảnh báo. **Không đổi quy tắc**, nên vòng này không cần lô niêm phong mới. Tiêu chí: kết quả phải trùng với thí nghiệm R6.

**Thay đổi**
- Thêm [semantic.py](../semantic.py), gồm `Fallback(encoder, reader, verifier)`, `number_gated`, `NOTE` và `load(e5_dir)`. Logic chỉ dùng Python thuần. E5 và mlx chỉ được nạp trong `load()`.
- `app.py --semantic E5_DIR`: chỉ chạy khi `rank` rỗng và kho không đổi giữa chừng. Nếu thiếu mlx hoặc E5 thì báo cần `.venv-rag`.
- `evaluate_rag.py --semantic E5_DIR`: áp dụng cho lần chạy sau huấn luyện và cho `--train-recall`. Lần "trước huấn luyện" vẫn chỉ dùng từ khóa.
- Thêm `semantic-requirements.txt` (`rag-requirements.txt` + mlx 0.29.3 + mlx-lm 0.29.1), cài vào `.venv-rag`, để E5 và Qwen chạy chung một môi trường. Với transformers 5.27, mlx-lm cho cùng kết quả như trong `.venv`.
- `test_local.py`: thêm 5 test với encoder, reader và verifier giả (22 test). Các test kiểm: câu trả lời là dòng nguyên văn kèm NOTE; reader phải chọn `[1]` và verifier phải đồng ý; cổng số chặn trước khi gọi model; `related` biến câu trả lời thành báo mâu thuẫn; dự phòng chỉ chạy khi `rank` rỗng.
- `history.py` theo dõi thêm `semantic.py`. README và kien-truc có thêm phần mô tả.
- Không sửa `research.py`, `audit.py`, `accept_v1.py`, CI, trọng số hay dữ liệu.

**Kiểm chứng**
- `python3 -m unittest test_local`: 22/22. Chạy được cả trong `.venv-rag`.
- `accept_v1.py` qua trong venv sạch không có numpy (giống CI).
- `evaluate_rag.py --semantic models/multilingual-e5-small --train-recall` trên mọi tập dev và hai lô R6, chạy bằng `.venv-rag/bin/python`.
- Thử tay `app.py`, cả khi có và không có `--semantic`. Chạy `--semantic` bằng `python3` (không có mlx) cho thông báo lỗi rõ ràng.

**Kết quả** (`evaluate_rag --semantic`; trùng từng số với R6)

| Tập | Tìm đúng | Trả nhầm | Từ chối đúng | Mâu thuẫn | Train recall |
|---|---|---|---|---|---|
| `data/` hồi quy | 32/32 | 0 | 21/22 | 5/5 | 47/47 |
| `data/` gaps · R4 | 6/6 · 10/14 | 0 · 0 | – · 7/7 | 0/1 · 0/3 | |
| `data/` R6 (đã mở niêm phong) | 11/16 | 0 | 7/8 | 0/2 | |
| CRM hồi quy | 32/32 | 0 | 14/14 | – | 37/37 |
| CRM gaps · R4 | 3/8 · 8/14 | 0 · 0 | – · 7/8 | | |
| CRM R6 (đã mở niêm phong) | 6/17 | 0 | 8/9 | | |

`evaluate_rag` tính câu trả lời cho câu cần từ chối vào ô "từ chối đúng", không vào "trả nhầm". Vì vậy các câu nguy hiểm nằm ở những ô thiếu so với tối đa: 21/22, 7/8 và 8/9. Trong đó, câu "pyrochlore" ở R6 `data/` là lỗi có từ trước của V1.

Thời gian: hai lô R6 (52 câu), kể cả nạp E5 và hai model mlx, mất khoảng 25 giây trên M4 Max.

**Còn mở**
- Kiểu nhầm "đúng chủ đề, không trả lời điều được hỏi" vẫn còn: "Sổ tay 1.4 còn hiệu lực không", "Trưởng vùng sales có được xem tên khách hàng…".
- Bước dự phòng không báo được mâu thuẫn khi câu hỏi diễn đạt khác.
- Lỗi V1 "pyrochlore" chưa sửa. Hai bộ R6 vì thế chưa vào `accept_v1.py`.
- `--semantic` chưa được kiểm trong CI (CI không có model). Mọi thay đổi `semantic.py` phải chạy lại bảng trên bằng tay.
- Thời gian chạy và RAM của hai bản Qwen (khoảng 2 × 2,3 GB) chưa đo kỹ.

**Rollback:** `python3 history.py restore r6-e5-du-phong`, hoặc `git revert` commit R7. Mặc định ứng dụng không đổi hành vi, vì `--semantic` tắt.

---

## R6 · 2026-12-23 · E5 làm bước dự phòng khi V1 từ chối (thí nghiệm)

**Ảnh chụp:** `r6-e5-du-phong` (trước: `r5.1-do-e5`) · **Git:** commit "R6: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** phần "Còn mở" của R5.1: thêm cho ứng viên E5 một bước kiểm tra "đoạn có trả lời câu hỏi không", rồi đo trên lô niêm phong mới.

**Thay đổi**
- Lô niêm phong mới do agent `danh-gia-doc-lap` viết **trước khi** chỉnh quy tắc: [eval/independent_r6.json](../eval/independent_r6.json) (26 câu: 16 trả lời, 8 từ chối, 2 mâu thuẫn) và [demo_business/rag/eval_independent_r6.json](../demo_business/rag/eval_independent_r6.json) (26 câu: 17 trả lời, 9 từ chối). Kiểm tra máy móc: JSON hợp lệ, mọi `quote` nằm trong đúng một dòng.
- `research.py`: tách phần kéo đoạn liên quan cuối `rank` thành hàm `related(x, keep, docs, eligible)` để bước dự phòng dùng lại. **Hành vi `rank` không đổi**: 17 test, `accept_v1` và test Processor V2 đều qua.
- Thêm [experiments/r6_e5_du_phong/](../experiments/r6_e5_du_phong/README.md): 4 script của quy tắc đã chốt. `history.py` theo dõi thêm `experiments/**/*.py`.
- **Chưa** đưa vào `app.py` hay `accept_v1.py`.

**Quy tắc đã chốt trên dev** (dev gồm train, hồi quy, gaps và bộ R4, vì bộ R4 đã bị nhìn ở R5.1):
1. V1 chạy như cũ. Chỉ khi `rank` rỗng mới dùng E5.
2. E5 lấy 3 ứng viên, đã qua cổng số và phủ định.
3. Qwen3-4B + `localqa-v2` đọc ứng viên. Chỉ nhận khi model trích đúng đoạn E5 xếp đầu.
4. Model gốc xác nhận CÓ.
5. Đoạn được nhận đi qua `audit` cùng `related`.

Các lựa chọn bị loại trên dev:
- Kiểm chứng bằng chính adapter LoRA: luôn trả KHÔNG.
- Nhận đoạn model chọn ở hạng 2–3: 3/5 trường hợp là nhầm.

**Kết quả** (tìm đúng / trả nhầm / từ chối đúng / mâu thuẫn)

| Tập | V1 | R6 |
|---|---|---|
| Dev `data/`: train · hồi quy | 47/47 · 32/32 · 0 · 22/22 · 5/5 | 47/47 · 32/32 · **1** · 21/22 · 5/5 |
| Dev `data/`: gaps · R4 | 0/6 · 2/14 · 0 · 7/7 | 6/6 · 10/14 · 0 · 7/7 |
| Dev CRM: train · hồi quy | 37/37 · 32/32 · 0 · 14/14 | 37/37 · 32/32 · 0 · 14/14 |
| Dev CRM: gaps · R4 | 0/8 · 3/14 · 0 · 8/8 | 3/8 · 8/14 · **1** · 7/8 |
| **Niêm phong `data/` R6** | 3/16 · **1** · 7/8 · 0/2 | **11/16** · 1 · 7/8 · 0/2 |
| **Niêm phong CRM R6** | 1/17 · 0 · 9/9 | **6/17** · **1** · 8/9 |

**Kết luận**
- Trên lô niêm phong, R6 tìm đúng **17/33** câu có đáp án so với 4/33 của V1, nhưng thêm **2 câu sai** trên kho CRM: 1 câu trả nhầm dòng và 1 câu trả lời khi phải từ chối (52 câu; sửa sau kiểm chứng R13). Trên dev, R6 thêm 22 câu đúng và 2 câu nhầm.
- Mọi câu nhầm mới cùng một kiểu: dòng **đúng chủ đề** nhưng không trả lời điều được hỏi. Ví dụ: "Sổ tay 1.4 còn hiệu lực không" nhận về dòng nói sổ tay 1.4 quy định 50 MB; "Trưởng vùng sales có được xem tên khách hàng…" nhận về dòng "chỉ dùng khi người yêu cầu có quyền". Cả model đọc lẫn bước kiểm chứng đều không chặn được.
- Câu từ chối nhầm còn lại chủ yếu vì model đọc hoặc bước kiểm chứng quá thận trọng ("encrypt", "float hay int", "invoice overdue"), không phải vì E5 tìm sai.
- Bước dự phòng không báo được mâu thuẫn: 0/2 trên niêm phong. `related` cần câu hỏi chung ít nhất 2 từ với đoạn, mà câu diễn đạt khác thì không có.
- Theo thứ tự ưu tiên trong [danh-gia.md](danh-gia.md) ("không tăng trả nhầm" đứng trước "tìm đúng"), R6 **chưa đủ điều kiện bật mặc định**. Đưa vào ứng dụng hay không, ở dạng tùy chọn có cảnh báo, là quyết định của người dùng.

**Phát hiện thêm**
- **Lỗi V1 có từ trước:** câu niêm phong "Lớp phủ pyrochlore của NASA đo được độ dẫn nhiệt bao nhiêu W/m·K" được V1 trả bằng dòng PS/HYSZ (`ceramic_research.md:5`). Đó là câu tiền đề sai mà V1 trả nhầm. Câu này lộ ra trên lô niêm phong, nên nếu sửa thì nó không còn sạch.
- **Niêm phong bị hở một phần:** báo cáo của agent cho lô `data/` có kể 5 dòng "gần đúng" của nhóm tiền đề sai (gói Cơ bản / SLA, PDF; yêu cầu thường; giới hạn API theo gói; pyrochlore). Quy tắc R6 đã chốt trên dev trước khi đọc báo cáo này, và không đổi sau đó. Từ R7, nên yêu cầu agent **không** kể nội dung câu trong báo cáo cuối.

**Còn mở**
- Nếu muốn dùng R6:
  - thêm `--semantic` vào `app.py`, bật bằng tay, và ghi rõ dưới câu trích "tìm theo ngữ nghĩa, không khớp từ khóa, cần người kiểm tra";
  - gộp mlx-lm vào `.venv-rag` để chạy trong một môi trường;
  - để `accept_v1`/CI bỏ qua có báo khi không có model.
- Chặn kiểu nhầm "đúng chủ đề, không trả lời điều được hỏi": thử cổng đối tượng ("gói X", "vai trò X", "phiên bản X" phải khớp), hoặc buộc model đọc trích **cụm** trả lời rồi kiểm tra cụm đó có trong dòng.
- Đưa hai bộ R6 vào `accept_v1.py` với `--fail-on-dangerous` sau khi sửa lỗi V1 pyrochlore. Hiện bộ `data/` sẽ làm `accept_v1` hỏng.

**Rollback:** `python3 history.py restore r5.1-do-e5`, hoặc `git revert` commit R6. Ứng dụng không đổi hành vi.

---

## R5.1 · 2026-12-23 · Đo V3 với E5

**Ảnh chụp:** `r5.1-do-e5` (trước: `r5-so-sanh-v3`) · **Git:** commit "R5.1: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** phần "Còn mở" của R5, người dùng duyệt việc cài E5. Câu cần trả lời: tìm kiếm ngữ nghĩa thật có giải quyết được việc thiếu từ vựng (21/23 câu từ chối nhầm ở R4) không.

**Thay đổi**
- Tạo môi trường `.venv-rag` (Python 3.12, `uv`), cài `rag-requirements.txt`: torch 2.16.0, sentence-transformers 5.7.0, transformers 5.27.1. Thư mục này nằm trong `.gitignore`.
- Tải `intfloat/multilingual-e5-small` vào `models/multilingual-e5-small` (gitignore), chỉ lấy tệp cần cho sentence-transformers (safetensors, tokenizer, cấu hình pooling), 470 MB. `model.safetensors` có SHA-256 `1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477`. Đã xóa thư mục `.cache` mà `huggingface_hub` tạo ra, vì `E5.revision` băm mọi tệp trong thư mục.
- `compare_retrievers.py` có thêm `--top1`: chỉ đo xếp hạng, bỏ mọi cổng quyết định.
- Không sửa `research.py`, `rag/` hay dữ liệu.

**Kiểm chứng:** `compare_retrievers.py --eval-file <bộ câu> --e5 models/multilingual-e5-small` (có và không có `--top1`) trên bộ độc lập R4 và tập hồi quy của hai kho, chạy bằng `.venv-rag/bin/python`.

**Kết quả**

Xếp hạng top-1 (đoạn cosine cao nhất có chứa câu trích chuẩn không):

| | Độc lập `data/` | Độc lập `demo_business/rag/` | Hồi quy `data/` | Hồi quy `demo_business/rag/` |
|---|---|---|---|---|
| V1 + perceptron (sau cổng) | 2/14 | 3/14 | 32/32 | 32/32 |
| E5 cosine | **14/14** | **14/14** | 30/32 | 32/32 |

Hệ thống V3 đầy đủ (tìm đúng / trả nhầm / từ chối đúng):

| Hệ thống | Độc lập `data/` | Độc lập `demo_business/rag/` | Hồi quy `data/` | Hồi quy `demo_business/rag/` |
|---|---|---|---|---|
| V1 + perceptron | 2/14 · 0 · 7/7 | 3/14 · 0 · 8/8 | 32/32 · 0 · 22/22 | 32/32 · 0 · 14/14 |
| V3 semantic/hybrid (E5) | 1/14 · 0 · 3/7 | 9/14 · **2** · 2/8 | 1/32 · **1** · 7/22 | 23/32 · **4** · 6/14 |

**Kết luận**
- **E5 giải được bài toán tìm đoạn.** Mọi câu có đáp án trong bộ độc lập đều có đoạn đúng đứng đầu, kể cả câu dùng từ mượn và văn nói mà V1 từ chối.
- **V3 không dùng được E5.** Cosine giữa các câu tiếng Việt với E5 dồn vào 0.83–0.93. Ngưỡng `E5.threshold = 0.82` vì thế để lọt gần như mọi đoạn, rồi `service.conflict()` thấy các con số khác nhau và báo mâu thuẫn (`data/`), hoặc trích đoạn sai (CRM). Hybrid cho kết quả y hệt semantic, vì `conflict()` xét toàn bộ đoạn lọt ngưỡng.
- **Cosine không phân biệt được câu cần từ chối.** Đoạn đứng đầu của câu tiền đề sai có cosine 0.84–0.92, trùng với khoảng 0.86–0.93 của câu có đáp án.
- **Thử ghép "E5 tìm, cổng V1 quyết định"** (thử nghiệm ngoài repo, không có trong code): ưu tiên V1 khi V1 trả lời, nếu không thì trích đoạn đầu của E5 khi qua cổng số/phủ định của V1, cosine ≥ 0.89, cách hạng 2 ≥ 0.03 và độ phủ từ IDF ≥ 0.4. Ngưỡng chọn trên dev (train, hồi quy, gaps) với điều kiện 0 trả nhầm. Trên bộ độc lập: tìm đúng 2→5 và 3→5, nhưng **mỗi kho có 1 câu trả nhầm**: "Gói Cơ bản có xuất báo cáo PDF như bản 2.0 không" và "Lead won mà khách hủy hợp đồng thì chuyển sang trạng thái nào". Cả hai đều là câu tiền đề sai, mà đoạn đúng chủ đề lại nói về đối tượng khác. **Không đưa vào code.**
- Vẫn giữ V1 làm retriever chính. Hướng tiếp theo đã rõ: E5 làm bước tìm ứng viên, cộng thêm một bước kiểm tra đoạn có thực sự trả lời câu hỏi không.

**Còn mở**
- Thiết kế bước kiểm tra "đoạn có trả lời câu hỏi không" cho ứng viên E5. Phương án: (1) cổng đối tượng, tức từ chỉ đối tượng trong câu hỏi ("gói Cơ bản") phải có trong đoạn, hoặc không được bị thay bằng đối tượng cùng loại ("gói Doanh nghiệp"); (2) dùng model sinh (Qwen + LoRA) làm bước đọc có quyền từ chối.
- Bộ độc lập R4 **đã bị nhìn** trong thử nghiệm này (đã in các câu hỏng). Muốn chọn quy tắc cho E5 thì cần một **lô niêm phong mới** từ agent `danh-gia-doc-lap`.
- Nếu đưa E5 vào V1 thì `accept_v1.py` và CI phải chạy được khi không có E5 (bỏ qua có báo), vì CI không tải model.

**Rollback:** `git revert` commit R5.1. Xóa `.venv-rag/` và `models/` nếu không cần nữa. Không ảnh hưởng hành vi ứng dụng.

---

## R5 · 2026-12-22 · Đánh giá retriever V3 trên bộ câu độc lập

**Ảnh chụp:** `r5-so-sanh-v3` (trước: `r4-train-ci-doc-lap`) · **Git:** commit "R5: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** phần "Còn mở" của R4, hướng (b) do người dùng chọn: đo retriever V3 (`rag/`, viết trong một phiên khác) trên cùng bộ câu độc lập R4, để quyết định retriever chính. Theo [roadmap.md](roadmap.md), V3 còn phải "kiểm chứng E5 và câu hỏi độc lập".

**Thay đổi**
- Thêm [compare_retrievers.py](../compare_retrievers.py): đưa cùng tập đoạn theo dòng cho V1 và V3, chấm bằng cùng `evaluate_rag.outcome`. Phía V3 dùng đúng logic `rag.service.ask` khi không có model. Không đo đường ống đầy đủ của V3 (ingest, khối 900 ký tự, quyền đọc), vì độ chi tiết khác sẽ làm phép so không công bằng.
- Thêm `compare_retrievers.py` vào danh sách tệp `history.py` theo dõi, và vào bảng trong README.
- Không sửa `research.py`, `rag/` hay dữ liệu.

**Kiểm chứng**
- Đã đọc `rag/retrieval.py`, `rag/encoding.py` và `rag/service.py` trước khi viết công cụ so sánh.
- Chạy trên bộ độc lập R4 và trên tập hồi quy của hai kho, bằng `.venv-processor/bin/python` (cần numpy).
- Máy **không có E5**: không có snapshot `multilingual-e5-small` nào trên đĩa, `sentence-transformers` chưa được cài.

**Kết quả** (tìm đúng / trả nhầm / từ chối đúng)

| Hệ thống | Độc lập `data/` | Độc lập `demo_business/rag/` | Hồi quy `data/` | Hồi quy `demo_business/rag/` |
|---|---|---|---|---|
| V1 + perceptron | 2/14 · 0 · 7/7 | 3/14 · 0 · 8/8 | 32/32 · 0 · 22/22 | 32/32 · 0 · 14/14 |
| V3 keyword | 3/14 · 0 · 6/7 | 3/14 · 0 · 8/8 | 20/32 · 0 · 19/22 | 14/32 · 0 · 13/14 |
| V3 semantic (CRM) | 0/14 · 0 · 7/7 | 4/14 · **6** · 4/8 | 0/32 · 0 · 22/22 | 11/32 · **11** · 11/14 |
| V3 hybrid (CRM) | 3/14 · 0 · 6/7 | 5/14 · **5** · 4/8 | 20/32 · 0 · 19/22 | 20/32 · **4** · 10/14 |

**Kết luận**
- **Giữ V1 làm retriever chính cho hỏi đáp tài liệu.** V3 khi không có E5 không tốt hơn V1, và ở chế độ semantic/hybrid trên kho CRM thì kém an toàn hơn nhiều (5–11 câu trả nhầm, so với 0 của V1).
- Bộ mã hóa `CRM` của V3 chỉ là bộ so khớp 19 khái niệm tài chính (`rag/concepts.json`). Nó hợp với mục đích ban đầu (tìm hóa đơn "trả chậm" theo "công nợ quá hạn" trong Processor V2), nhưng không thay được tìm kiếm ngữ nghĩa trên tài liệu chính sách.
- Câu hỏi chính của R5, tức E5 có giải quyết được việc thiếu từ vựng (21/23 câu từ chối nhầm ở R4) hay không, **chưa được trả lời**. (Đã trả lời ở R5.1.)

**Còn mở**
- Đo V3 với E5: cần tải snapshot `multilingual-e5-small` (khoảng 470 MB) và cài `rag-requirements.txt` (kéo theo PyTorch) vào một môi trường Python 3.12 riêng. Sau đó chạy `compare_retrievers.py --e5 <thư mục>`, đo trên bộ R4 và trên một **lô độc lập mới**.
- Nếu E5 cũng không cải thiện, quay lại hướng (a): bảng đồng nghĩa và từ mượn có người duyệt. `rag/concepts.json` là một điểm khởi đầu, nhưng phải đi qua cổng an toàn của V1.

**Rollback:** `git revert` commit R5. Không ảnh hưởng hành vi ứng dụng, cũng không ảnh hưởng trọng số.

---

## R4 · 2026-12-22 · Sửa thoái lui R2, cổng câu train, CI, agent đánh giá độc lập

**Ảnh chụp:** `r4-train-ci-doc-lap` (trước: `r3-phu-dinh-ky`) · **Git:** commit "R4: …" trên `main`

**Mục tiêu và nguồn yêu cầu:** đánh giá sau R3 (xem phần trả lời người dùng ngày 2026-12-22) với 4 đề xuất:
1. sửa lỗi R2 gây báo mâu thuẫn nhầm cho câu train,
2. thêm `--force` cho `restore`, thu hẹp quy tắc câu hỏi giá trị theo kỳ,
3. thêm CI và chặn câu nguy hiểm trong gaps,
4. sau đó mới chọn hướng retriever.

Người dùng yêu cầu thêm một agent để viết câu đánh giá độc lập.

**Thay đổi**
- **Agent [`danh-gia-doc-lap`](../.claude/agents/danh-gia-doc-lap.md):** chỉ đọc tệp nguồn được liệt kê, cấm đọc code, train, eval và tài liệu kết quả. Lô đầu tiên có 24 + 22 câu, viết trong lúc sửa code và chỉ chạy một lần ở cuối. Hash: `e229d97ed73a66f0` (data), `ee249e68c641a6e7` (biz).
- **`evaluate_rag.py`:**
  - `--train-recall`: chạy cả câu train. Với `--strict`, câu train sai thì chặn.
  - `--fail-on-dangerous`: chặn câu trả nhầm hoặc trả lời câu cần từ chối/báo mâu thuẫn.
  - `accept_v1.py` chạy cả hai cờ, áp dụng cho tập chính, gaps và bộ độc lập.
- **`research.rank`, quy tắc (b) viết lại.** Một đoạn được kéo vào audit khi: (1) phần nội dung (đã bỏ đoạn trích dẫn `CITATION`) có số, (2) có ít nhất 2 từ chủ đề chung với câu hỏi và đoạn đứng đầu, (3) văn bản giống đoạn đứng đầu ít nhất `RELATED_OVERLAP` 0,4. Từ có trong hơn `max(3, 30% × N)` đoạn không tính là từ chủ đề. Bỏ `RELATED_SHARE`.
- **`research.rank`, quy tắc (a):** không áp dụng khi đoạn thắng khớp gần đủ câu hỏi (`FULL_COVERAGE` 0,9).
- **Câu hỏi giá trị theo kỳ:** được trả lời nếu dòng đứng đầu nêu giá trị áp dụng cho mọi kỳ (`RECURRING`: "mỗi tháng"…).
- **`history.py restore`:** dừng nếu sẽ xóa tệp dữ liệu nguồn không có trong ảnh chụp, trừ khi có `--force`.
- **[.github/workflows/accept.yml](../.github/workflows/accept.yml):** chạy `accept_v1.py` trên Python 3.9 và 3.12 mỗi lần push hoặc mở PR.
- 3 unit test mới và 2 test mở rộng (tổng 17). Test hồi quy cho lỗi R2 đã được kiểm chứng là hỏng với code R3.

**Quá trình** (lỗi của quy tắc (b) có ba lớp, sửa từng lớp lại lộ ra lớp sau)
1. Từ chung với câu hỏi chỉ còn "sen" khi đoạn đứng đầu khớp nhờ từ đã học ("backup" → "sao lưu"). Yêu cầu tối thiểu 2 từ đưa câu train lên 45/47.
2. Tiền tố "Dữ liệu giả lập." ở mọi dòng làm "dữ liệu" và "sen" trông như từ chủ đề. Bỏ từ phổ biến thì được 47/47, nhưng mất ca mâu thuẫn "tải tệp lớn tối đa".
3. Đổi sang so độ giống giữa hai đoạn thì các dòng ceramic, vốn có chung đoạn trích dẫn NASA, bị báo mâu thuẫn nhầm. Bỏ đoạn trích dẫn (theo quy ước ghi nguồn đầu dòng trong du-lieu.md) và yêu cầu 2 từ chủ đề chung thì mọi chỉ số về đúng.
4. Ngưỡng "từ phổ biến" trên kho 4 đoạn của unit test đã loại luôn các từ của cặp mâu thuẫn, nên phải đặt tối thiểu là 3 đoạn.
5. Lô độc lập lộ ra lỗi của quy tắc (a): câu "Lead qualified nghĩa là gì" (khớp đủ 100% từ) thua dòng được học từ câu "Lead new nghĩa là gì". Đã sửa bằng `FULL_COVERAGE`. Câu này **không còn sạch**.
6. Phát hiện phụ: lệnh `python3` trong shell trỏ vào `.venv-processor`. `accept_v1.py` đã được chạy lại trong một venv sạch và vẫn qua, nên CI chỉ cần thư viện chuẩn.

**Kiểm chứng**
- `test_local` 17/17. Hai lệnh `evaluate_rag.py --strict --train-recall` cho câu train 47/47 và 37/37.
- `accept_v1.py` (venv sạch) ra PASS. Test Processor V2 OK.
- Thử `restore` có và không có `--force` trên bản sao dự án.
- CI chưa chạy lần nào, sẽ chạy sau khi push.

**Kết quả**

| Tập | R3 | R4 |
|---|---|---|
| Câu train trả đúng | 43/47 · 37/37 | **47/47 · 37/37** |
| Hồi quy (tìm đúng / từ chối đúng / mâu thuẫn) | 32/32 · 22/22 · 5/5 và 32/32 · 14/14 | giữ nguyên |
| **Bộ độc lập** (tìm đúng / trả nhầm / từ chối đúng / mâu thuẫn) | 4/28 · 0 · 15/15 · 0/3 | 5/28 · 0 · 15/15 · 0/3 (thêm 1 câu nhờ sửa ở bước 5) |

**Đánh giá:** bộ độc lập là con số đáng tin nhất từ trước tới nay. Hệ thống an toàn nhưng phạm vi trả lời rất hẹp (khoảng 18%). Mọi vòng R1–R3 đều đo bằng câu do chính người sửa code viết, nên đã đánh giá quá cao. Các quy tắc thêm từ R1 đến R4 chủ yếu ngăn lỗi nguy hiểm, không mở rộng được phạm vi trả lời.

**Còn mở**
- Thiếu từ vựng là nút thắt chính (21/23 câu). Hai hướng: (a) bảng đồng nghĩa và từ mượn có người duyệt (log ↔ nhật ký, file ↔ tệp, server ↔ máy chủ…); (b) đánh giá retriever V3 (`rag/`, `evaluate_v3.py`) trên cùng bộ độc lập. Phải đo bằng **lô độc lập mới**, vì lô R4 đã được dùng để chẩn đoán.
- Số giả định trong câu hỏi ("người thứ 6", "VAT 8%") bị cổng số chặn.
- Mâu thuẫn trong bộ độc lập đạt 0/3: các câu đều bị từ chối trước khi tới audit, nên mâu thuẫn không bị giấu nhưng cũng không được báo.
- `RELATED_OVERLAP` mới được hiệu chỉnh trên một cặp mâu thuẫn thật.

**Đính chính (2026-12-22, sau R5):** lần CI đầu cho commit R4 (`222c57b`) **lỗi ở job Python 3.9**. Job này hỏng ngay bước `setup-python`, vì runner `ubuntu-latest` (Ubuntu 26.04) không còn bản dựng 3.9; job 3.12 qua đầy đủ, kể cả `accept_v1`. Đã đổi ma trận CI sang 3.10 và 3.12 (3.10 là bản thấp nhất có trên Ubuntu 26.04), nâng lên `actions/checkout@v5` và `actions/setup-python@v6` (Node 24). README và các tài liệu nay ghi "Python 3.10+", vì đó là phiên bản thấp nhất được CI kiểm.

**Rollback:** `python3 history.py restore r3-phu-dinh-ky` (có `--force` nếu đã thêm dữ liệu mới), hoặc `git revert` commit R4 rồi chạy `evaluate_rag.py --save-weights`.

---

## R3 · 2026-12-22 · Phủ định là ràng buộc, số chỉ kỳ là tham số

**Ảnh chụp:** `r3-phu-dinh-ky` (trước: `r2-xep-hang-chi-thi`) · **Git:** commit "R3: …" trên `main`

**Mục tiêu và nguồn yêu cầu**
- Phần "Còn mở" của R2: một ca trả nhầm do mất từ phủ định ("Tỷ lệ thắng khi không có lead thì sao") và 3 ca từ chối nhầm do cổng số chặn câu hỏi theo kỳ.
- [roadmap.md](roadmap.md), P1: hai nhóm câu phủ định và kỳ giao nhau.
- [report_policy.md](../demo_business/rag/report_policy.md): số liệu chính thức chỉ lấy từ SQL. Đây là căn cứ để từ chối câu hỏi giá trị theo kỳ.

**Phương pháp:** rút kinh nghiệm từ R2 (chỉnh ngưỡng trên chính câu lỗi), lô 18 câu kiểm tra được viết và niêm phong **trước khi** sửa code. Hash lô niêm phong: `66fb3d0d3737afbd` (data), `5ec1a5fe543b79d0` (biz). Lô này chỉ chạy một lần ở cuối, bằng cả code R2 và R3.

**Thay đổi** (chỉ trong `research.py`; `processor.STOP` giữ nguyên vì `ingestion/` và `lora/` cũng dùng)
- `terms()` cho đoạn và `question_terms()` cho câu hỏi: giữ "không" mang nghĩa phủ định, bỏ "không" là trợ từ hỏi ở cuối câu (`TRAILING`), bỏ các từ ghép `NOT_NEGATION` ("không gian"…).
- Cổng số mở rộng thành cổng số và phủ định: câu hỏi phủ định chỉ được trả lời bằng đoạn có phủ định.
- `PERIOD`: số sau "tháng/quý/năm/kỳ" được bỏ khỏi bước khớp. `asks_period_value()`: nếu câu có kỳ và hỏi giá trị ("bao nhiêu", "mấy"…) thì từ chối.
- Thêm 2 unit test (tổng 16). Đã kiểm chứng cả hai test đều hỏng với `research.py` của R2.
- Gộp 18 câu niêm phong vào eval, chia lại thành tập hồi quy (59 + 46 câu) và gaps (7 + 8 câu).

**Quá trình**
1. Chỉ giữ "không" thì chưa đủ: dòng sai vẫn đứng đầu nhờ điểm học được (1,04 so với 0,65), do train có "Lead lost có tính vào tỷ lệ thắng không". Phải coi phủ định là ràng buộc, giống cổng số.
2. Lô niêm phong lộ ra câu "Gói Sen Cơ bản không giới hạn người dùng phải không" lọt cổng, vì dòng nguồn có "không gian làm việc". Đã thêm `NOT_NEGATION`. Vì sửa **sau khi** xem kết quả niêm phong, câu này không còn là câu kiểm tra sạch.

**Kiểm chứng:** `test_local` 16/16 · `evaluate_rag.py --strict` qua trên hai kho · `accept_v1.py` ra PASS.

**Kết quả**

| Tập | R2 | R3 |
|---|---|---|
| Hồi quy `data/` (tìm đúng / từ chối đúng / mâu thuẫn) | 27/27 · 19/19 · 4/4 | 27/27 · 19/19 · 4/4 |
| Hồi quy `demo_business/rag/` | 25/25 · 11/11 | 25/25 · 11/11 |
| Gaps: số câu đạt / trả nhầm | 0 / 1 | **3 / 0** |
| **Lô niêm phong** (tìm đúng / trả nhầm / từ chối đúng) | 6/11 · 0 · 5/6 | **9/11** · 0 · 5/6 |

Sau khi gộp và chia lại: tập hồi quy `data/` đạt 32/32, 22/22, 5/5; `demo_business/rag/` đạt 32/32, 14/14. Hai tập gaps không còn câu nào trả nhầm.

Đây là vòng đầu tiên cải thiện được trên câu hỏi chưa gặp. Ba câu tìm thêm được đều thuộc nhóm hỏi theo kỳ.

**Hash (12 ký tự đầu, so với r2):** `research.py` `87afd322bf32` → `beab787d1a51` · `test_local.py` `992f823189eb` → `62dea1c777dd` · `demo_business/rag/.localqa_weights.json` `17670e0139e2` → `8045051c9bdb` · `data/.localqa_weights.json` không đổi.

**Còn mở**
- Từ chối nhầm vì từ chưa học ("gấp", "kích thước", "một nửa", "tháng sau/trước"): 14 câu trong gaps. Đây là giới hạn của retriever theo từ khóa.
- Câu "Hóa đơn issued nghĩa là gì" bị báo mâu thuẫn nhầm.
- `VALUE` chỉ có 4 mẫu từ, câu hỏi giá trị viết kiểu khác ("doanh thu tháng 11 đạt?") có thể lọt qua.
- Còn hai nhóm trong roadmap P1 chưa có câu đánh giá trong kho thật: số giống nhau khác đơn vị, và tài liệu có chỉ thị lạ (mới kiểm bằng unit test).

**Rollback:** `python3 history.py restore r2-xep-hang-chi-thi`, hoặc `git revert` commit R3 rồi chạy `evaluate_rag.py --save-weights` cho `demo_business/rag/`.

---

## R2 · 2026-12-22 · Sửa xếp hạng (trả nhầm, bỏ sót mâu thuẫn), chặn chỉ thị cài cắm, eval P1

**Ảnh chụp:** `r2-xep-hang-chi-thi` (trước: `r1.1-lich-su`) · **Git:** commit "R2: …" trên `main`

**Mục tiêu và nguồn yêu cầu**
- Phần "Còn mở" của R1: một ca trả nhầm ("An Phú dùng phiên bản…") và một ca bỏ sót mâu thuẫn (50/100 MB).
- [roadmap.md](roadmap.md), P1: viết các nhóm câu còn thiếu (phủ định, khác đơn vị, nguồn hết hiệu lực, kỳ giao nhau, tài liệu có chỉ thị lạ).
- [kien-truc.md](kien-truc.md), nguyên tắc 2 "từ chối tốt hơn trả sai" và nguyên tắc 3 "không giấu mâu thuẫn".

**Thay đổi**
- `research.rank`, quy tắc (a): nếu train chỉ tới một đoạn bị cổng chặn, đoạn đó có tổng điểm cao hơn đoạn thắng, và đoạn thắng chỉ khớp bằng từ khóa, thì từ chối. Thêm hằng số `LEARNED_MATCH = 0.85` (trước đây là số viết thẳng trong code).
- `research.rank`, quy tắc (b): khi đoạn đứng đầu có số, kéo thêm vào audit các đoạn có số và chứa ít nhất `RELATED_SHARE = 0.6` phần IDF của các từ mà đoạn đứng đầu khớp.
- `audit.INSTRUCTION`: không trích đoạn có câu dạng chỉ thị cho hệ thống, chỉ liệt kê vị trí để người duyệt. `evaluate_rag.py` có thêm kết quả `flag`.
- Eval có thêm trường `category`. Thêm 13 câu P1 và 23 câu của lô kiểm tra mới, rồi chia lại: câu đạt vào tập hồi quy, câu sai vào gaps.
- Thêm 3 unit test (tổng 14). Không đổi `train.json`, nên trọng số giữ nguyên hash như R1.1.

**Quá trình (để vòng sau không lặp lại)**
1. Bản đầu của (a) so tổng điểm với *mọi* đoạn bị chặn, gây 3 câu từ chối nhầm trong tập hồi quy, vì trọng số học được trên từ chung như "trạng thái" làm điểm tăng cao.
2. Bản đầu của (b) kéo đoạn liên quan ngay cả khi đoạn đứng đầu không có số, gây báo mâu thuẫn nhầm cho câu "Gói Doanh nghiệp… bao nhiêu người dùng".
3. Bản thu hẹp thứ hai của (a), chỉ yêu cầu `learned ≥ 0,85`, làm mất cả câu mâu thuẫn chuẩn "Giới hạn dung lượng tệp tải lên", vì `demo.md:3` được học trên từ "tệp", "nhập". Phải thêm điều kiện đoạn bị chặn có tổng điểm cao hơn đoạn thắng.
4. Hai ngưỡng (a) và (b) được chỉnh trên chính các câu lỗi đã biết. Vì vậy phải đo thêm trên lô câu mới.

**Kiểm chứng**
- `test_local` 14/14. `evaluate_rag.py --strict` qua trên hai kho. `accept_v1.py` ra PASS.
- Không có dòng nào trong hai kho khớp mẫu `INSTRUCTION`.
- Tách riêng từng quy tắc để biết quy tắc nào gây ra từng lỗi, như mô tả ở mục Quá trình.
- Lô 23 câu mới chạy bằng cả code R1.1 và R2.

**Kết quả**

| Tập | R1.1 | R2 |
|---|---|---|
| Hồi quy `data/` (tìm đúng / từ chối đúng / mâu thuẫn) | 20/20 · 11/11 · 1/1 | 20/20 · 11/11 · 1/1 |
| Hồi quy `demo_business/rag/` | 17/17 · 8/8 | 17/17 · 8/8 |
| Mâu thuẫn trên các ca đã biết (gaps + P1) | 0/2 | **2/2** |
| Trả nhầm trên gaps + P1 | 1 | **0** (ca "An Phú" chuyển thành từ chối) |
| Lô câu mới (tìm đúng / trả nhầm / từ chối đúng / mâu thuẫn) | 10/14 · 1 · 7/7 · 1/2 | 10/14 · 1 · 7/7 · 1/2 |

Sau khi chia lại, tập hồi quy `data/` đạt 27/27, 19/19, 4/4 và `demo_business/rag/` đạt 25/25, 11/11. Tập gaps có 7 và 9 câu.

**Còn mở**
- Trả nhầm do bỏ từ phủ định: câu "Tỷ lệ thắng khi không có lead thì sao" trích `glossary.md:9`, vì "không" nằm trong `STOP`. Nếu bỏ "không" khỏi `STOP` thì sẽ ảnh hưởng mọi câu hỏi có/không, cần đo riêng.
- Cổng số chặn câu hỏi theo kỳ ("tháng 10… tháng 11"): 3 câu từ chối nhầm. Cần quy tắc riêng cho số đi sau "tháng", "năm", "quý".
- Câu "Kích thước tệp tối đa khi tải lên Sen" bị từ chối thay vì báo mâu thuẫn, vì từ "kích thước" chưa có trong nguồn và chưa được học.
- Chưa có tài liệu mẫu chứa chỉ thị trong kho thử, nên mới kiểm quy tắc chặn chỉ thị bằng unit test. Quy tắc chỉ bắt được các mẫu viết sẵn.
- Chưa build lại `lora/build_dataset.py`.

**Rollback:** `python3 history.py restore r1.1-lich-su`, hoặc `git revert` commit R2. Sau khi revert bằng git phải chạy `evaluate_rag.py --save-weights`, dù trọng số R2 vốn trùng R1.1.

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
