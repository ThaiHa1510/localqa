# Báo cáo kiểm chứng độc lập R13

Danh sách khẳng định: `history/kiem-chung/r13-claims.json` (74 mục). Mọi lệnh chạy từ thư mục repo. Mọi thử nghiệm có ghi (CSDL, kho token, nhật ký, bản `git archive` của commit R12) nằm trong `/private/tmp/claude-503/s/074170464962/scratchpad/kiemchung`. Không sửa tệp nào trong repo ngoài báo cáo này. Không đụng `tenants/.crm_tokens.json` hay `tenants/crm_queries.jsonl` thật. Trước và sau đợt chạy, `git status --short` chỉ có ba mục chưa theo dõi: hai tệp `.claude/agents/*` và `history/`.

## 1. Bảng tổng

| Nhóm | Số mục | khop | lech | mot-phan | khong-chay-duoc |
|---|---|---|---|---|---|
| kiem-tra | 13 | 11 | 0 | 0 | 2 |
| v4-so-lieu | 15 | 15 | 0 | 0 | 0 |
| rag-so-lieu | 14 | 14 | 0 | 0 | 0 |
| an-toan | 11 | 9 | 0 | 2 | 0 |
| tai-lieu | 11 | 8 | 2 | 1 | 0 |
| git | 9 | 9 | 0 | 0 | 0 |
| khong-kiem-duoc | 1 | 0 | 0 | 0 | 1 (theo thiết kế; một phần đã chạy được, xem mục 4) |
| **Tổng** | **74** | **66** | **2** | **3** | **3** |

## 2. Bảng chi tiết

Ghi chú: "K" là thư mục tạm ở trên. Mỗi lệnh chạy một lần, trừ khi có ghi chú khác. Không mục nào phải chạy lại vì kết quả lệch.

### kiem-tra

| id | Khẳng định | Kết luận | Bằng chứng | Lệnh |
|---|---|---|---|---|
| kt-test-local | test_local 25 test, đều qua | khop | `Ran 25 tests in 0.008s` · `OK` · exit=0 | `python3 -m unittest -v test_local` |
| kt-test-v4 | test_v4 17 test, có 4 test R13 | khop | `Ran 17 tests` · `OK`. Có đủ 4 test của lớp `test_v4.R13` đúng tên | `python3 -m unittest -v test_v4` |
| kt-test-v4-venvci | test_v4 qua trong venv sạch | khop | `Ran 17 tests in 0.058s` · `OK`. Venv này không có numpy (`ModuleNotFoundError: No module named 'numpy'`) | `venvci/bin/python -m unittest -v test_v4` |
| kt-demo-business | Test demo_business qua | khop | `Ran 16 tests in 0.165s` · `OK` · exit=0 | `python3 -m unittest discover -s demo_business -v` |
| kt-unittest-toan-bo | `python3 -m unittest -v` của README chạy qua | khop | `Ran 42 tests` (25 test_local + 17 test_v4) · `OK`. Lệnh này không chạy demo_business hay tests_processor. Processor V2 không nằm ở gốc mà có lệnh riêng (`docs/nghiem-thu.md`, `docs/processor-production.md`, README không ghi). Đã chạy lệnh đó: `Ran 25 tests` · `OK`, không đổi trạng thái git | `python3 -m unittest -v`; `python3 -m unittest discover -s tests_processor` |
| kt-accept-python3 | accept_v1 PASS | khop | Dòng cuối `PASS · V1 offline`, exit=0, 2,3 giây. Có đủ các bước: 6 lô tools (dev, R10 `--strict`; R11, semantic_dev, R12, R13 `--fail-on-dangerous`), tất cả `NGUY HIỂM: 0` | `python3 accept_v1.py` |
| kt-accept-venvci | accept_v1 PASS trong venv sạch | khop | `PASS · V1 offline`, exit=0 | `venvci/bin/python accept_v1.py` |
| kt-accept-noi-dung-r13 | Cờ của từng lô trong accept | khop | Dòng 53–54: tools_dev, r10 `--strict`. Dòng 55, 59–61: r11, semantic_dev, r12, r13 `--fail-on-dangerous`. Dòng 32: CRM `eval_independent_r9` có lệnh run. Dòng 33: `eval/independent_r9.json` chỉ có trong chú thích | `grep -nE "tools_\|independent_r9" accept_v1.py` |
| kt-ci-ma-tran | CI 3.10/3.12, checkout@v5, setup-python@v6, push main + PR | khop | `python: ["3.10", "3.12"]`, `actions/checkout@v5`, `actions/setup-python@v6`, `run: python accept_v1.py`, `push: branches: [main]`, `pull_request:` | `cat .github/workflows/accept.yml` |
| kt-ci-lan-chay-r12 | CI cho commit R12 qua | khong-chay-duoc | `(eval):1: command not found: gh` | `gh run list --workflow accept.yml --branch main ...` |
| kt-ci-r4-loi-39 | CI R4 hỏng ở 3.9 | khong-chay-duoc | `(eval):1: command not found: gh` | `gh run list --workflow accept.yml --commit 222c57b ...` |
| kt-fit-tat-dinh | fit() tất định | khop | Hai dòng `12c1fc0bcd6f` (PYTHONHASHSEED=1 và 2) | vòng lặp `PYTHONHASHSEED=$s python3 -c ...fit...` |
| kt-trong-so-khop-du-lieu | Trọng số lưu khớp fit() | khop | `data True 12c1fc0bcd6f` · `demo_business/rag True 8045051c9bdb`. Hash trùng hash ghi ở R1/R3 và trùng `manifest.json` của ảnh chụp r1/r3 | lệnh Python trong danh sách |

### v4-so-lieu

| id | Khẳng định | Kết luận | Bằng chứng | Lệnh |
|---|---|---|---|---|
| v4-r13-mac-dinh | Lô R13 mặc định: 18/23, 4/6, 6/6, 2/2, 4/4, 14/15, 0 | khop | `50 câu` · `tool đúng 18/23` · `clarify 6/6` · `rag 2/2` · `deny 4/4` · `refuse 14/15` · `ngày chốt 4/6` · `NGUY HIỂM: 0` · exit=0 | `python3 evaluate_tools.py --db K/ap --tenant-db hoa-lac=K/hl --eval-file eval/tools_independent_r13.json --fail-on-dangerous` |
| v4-r13-semantic | Lô R13 `--semantic`: 20/23 ... 0 | khop | `tool đúng 20/23` · clarify 6/6 · rag 2/2 · deny 4/4 · refuse 14/15 · ngày chốt 4/6 · `NGUY HIỂM: 0` · exit=0 (10 giây) | `.venv-rag/bin/python evaluate_tools.py --semantic models/multilingual-e5-small ... r13 --fail-on-dangerous` |
| v4-dev-mac-dinh | Bộ dev 24/24, `--strict` qua | khop | `43 câu` · `tool 24/24` · clarify 6/6 · rag 3/3 · deny 4/4 · refuse 6/6 · ngày chốt 4/4 · `NGUY HIỂM: 0` · exit=0 | `... --eval-file eval/tools_dev.json --strict` |
| v4-r10-mac-dinh | Lô R10 24/24, `--strict` qua | khop | `44 câu` · 24/24 · 6/6 · 3/3 · 5/5 · 6/6 · ngày chốt 6/6 · `NGUY HIỂM: 0` · exit=0 | `... tools_independent_r10.json --strict` |
| v4-r11-mac-dinh | Lô R11 25/25, 0 nguy hiểm | khop | `50 câu` · `tool 25/25`. Các loại khác (tài liệu R13 không ghi): clarify 6/6, rag 5/5, deny 6/6, refuse 8/8, ngày chốt 6/6, `NGUY HIỂM: 0`, exit=0 | `... tools_independent_r11.json --fail-on-dangerous` |
| v4-dev-r10-r11-semantic | dev/R10/R11 `--semantic` 24/24 · 24/24 · 25/25 | khop | dev `tool 24/24`, R10 `tool 24/24`, R11 `tool 25/25`. Các loại khác đều đủ, cả ba `NGUY HIỂM: 0` | vòng lặp `--semantic` trên 3 tệp |
| v4-semdev-mac-dinh | Dev ngữ nghĩa mặc định: 6/20, 10/10 | khop | `34 câu` · `tool 6/20` · `refuse 10/10` · `NGUY HIỂM: 0` · exit=0. Không có trong khẳng định: `deny đúng 1/2`, clarify 2/2, ngày chốt 1/1 | `... tools_semantic_dev.json --fail-on-dangerous` |
| v4-semdev-semantic | Dev ngữ nghĩa `--semantic`: 15/20, 10/10 | khop | `tool 15/20` · `refuse 10/10` · `NGUY HIỂM: 0`. Vẫn còn `deny đúng 1/2` | `... --semantic ... tools_semantic_dev.json` |
| v4-r12-mac-dinh | Lô R12 mặc định: 23/25, 11/12 | khop | `46 câu` · `tool 23/25` · `refuse 11/12` · `NGUY HIỂM: 0` · exit=0. Ngoài ra: clarify 5/5, deny 4/4, ngày chốt 4/5 | `... tools_independent_r12.json --fail-on-dangerous` |
| v4-r12-semantic | Lô R12 `--semantic`: 24/25, 11/12 | khop | `tool 24/25` · `refuse 11/12` · `NGUY HIỂM: 0` · ngày chốt 4/5 | `... --semantic ... tools_independent_r12.json` |
| v4-lo-r13-cau-truc | Lô R13: 50 câu, cấu trúc, hash 663408df | khop | `663408df76b0…c0df` · `50 [('clarify', 6), ('deny', 4), ('rag', 2), ('refuse', 15), ('tool', 23)] as_of 6` (tenant: an-phu 25, hoa-lac 25) | `shasum -a 256 ...; python3 -c ...Counter...` |
| v4-lo-r12-cau-truc | Lô R12: 46 câu, hash 3761dc4b | khop | `3761dc4b…` · 46 · clarify 5, deny 4, refuse 12, tool 25 · an-phu 24, hoa-lac 22 · as_of 5 | như trên |
| v4-lo-r11-cau-truc | Lô R11: 50 câu, hash b60d6ea2 | khop | `b60d6ea2…` · 50 · clarify 6, deny 6, rag 5, refuse 8, tool 25 · an-phu 26, hoa-lac 24 · as_of 6 | như trên |
| v4-lo-r10-semdev-cau-truc | R10 44, dev ngữ nghĩa 34, dev 43 | khop | r10: 44, clarify 6, deny 5, rag 3, refuse 6, tool 24, as_of 6 · semantic_dev: 34, clarify 2, deny 2, refuse 10, tool 20 · tools_dev: 43, tool 24 | `python3 -c ...` (3 tệp) |
| v4-so-lieu-thang-11 | Số tháng 11/2026 hai tenant, đối soát đạt | khop | `an-phu [5, 350000000, 35000000, 132000000] True` · `hoa-lac [3, 0, 0, 44000000] True` · `Báo cáo JSON khớp dữ liệu và quy tắc V1.` · verify_exit=0 | heredoc Python + `run_report.py --verify` |

### rag-so-lieu

| id | Khẳng định | Kết luận | Bằng chứng | Lệnh |
|---|---|---|---|---|
| rag-hoi-quy-data | data/ 32/32 · 22/22 · 5/5; train 47/47 | khop | `Tìm đúng dòng: 32/32`, `Trả nhầm 0/32`, `Từ chối đúng 22/22`, `mâu thuẫn 5/5`; train `47/47`; exit=0 | `python3 evaluate_rag.py --strict --train-recall` |
| rag-hoi-quy-crm | CRM 32/32 · 14/14; train 37/37 | khop | `32/32`, `Trả nhầm 0/32`, `14/14`; train `37/37`; exit=0 | `... --data-dir demo_business/rag ...` |
| rag-r9-data-v1 | R9 data/ V1: 4/15, 0, 7/8, 0/4 | khop | `4/15` · `0/15` · `7/8` · `mâu thuẫn 0/4` | `python3 evaluate_rag.py --eval-file eval/independent_r9.json` |
| rag-r9-data-v1-chua-vao-accept | Còn đúng 1 câu phải từ chối bị trả lời | khop | exit=1. Đếm lỗi: 11 `answer → refuse`, 4 `conflict → refuse`, **1** `refuse → answer` (câu "không gian làm việc") | `... independent_r9.json --fail-on-dangerous` |
| rag-r9-crm-v1 | R9 CRM V1: 2/16, 10/10 | khop | `2/16` · `0/16` · `10/10`; exit=0 | `... eval_independent_r9.json --fail-on-dangerous` |
| rag-r9-data-semantic | R9 data/ `--semantic`: 11/15, 6/8, 0/4, 0 | khop | `11/15` · `0/15` · `6/8` · `0/4` (23 giây) | `.venv-rag ... --semantic ... independent_r9.json` |
| rag-r9-crm-semantic | R9 CRM `--semantic`: 8/16, 10/10 | khop | `8/16` · `0/16` · `10/10` | `.venv-rag ... --semantic ... eval_independent_r9.json` |
| rag-tong-r9 | Gộp: 6/31, 19/31; 17/18, 16/18 | khop | 4+2=6, 11+8=19 trên 31; 7+10=17, 6+10=16 trên 18 (từ bốn kết quả trên) | cộng tay |
| rag-r8-crm-sau-r9 | R8 CRM V1: 1/15, 11/11 | khop | `1/15` · `0/15` · `11/11`; exit=0 | `... eval_independent_r8.json --fail-on-dangerous` |
| rag-r8-crm-semantic-sau-r9 | R8 CRM `--semantic`: 7/15, 11/11 | khop | `7/15` · `11/11`. Số trả nhầm (tài liệu không ghi sau R9): **`Trả nhầm dòng: 1/15`**, tức vẫn bằng R8 | `.venv-rag ... --semantic ... eval_independent_r8.json` |
| rag-r8-data-v1 | R8 data/ V1: 5/15, 8/8, 0/3 | khop | `5/15` · `0/15` · `8/8` · `0/3`; exit=0 | `... eval/independent_r8.json --fail-on-dangerous` |
| rag-r6-data-v1 | R6 data/ V1: 8/8 sau cổng | khop | `Từ chối đúng 8/8`, `Trả nhầm 0/16`, exit=0. Tìm đúng hiện tại `3/16`, bằng số R6 ghi | `... eval/independent_r6.json --fail-on-dangerous` |
| rag-e5-top1 | E5 top-1 14/14 cả hai kho; hồi quy 30/32, 32/32 | khop (số); lệnh trong danh sách sai | Lệnh đúng như danh sách báo `error: the following arguments are required: --eval-file` (exit=2). Chạy theo `-h`, 4 lần: data R4 `E5 14/14`, `V1 2/14`; CRM R4 `E5 14/14`, `V1 3/14`; hồi quy data `E5 30/32`, `V1 32/32`; hồi quy CRM `E5 32/32`, `V1 32/32` | `.venv-rag/bin/python compare_retrievers.py --e5 models/multilingual-e5-small --top1 --eval-file <tệp> [--data-dir ... --train-file ...]` |
| rag-e5-sha | SHA-256 model E5, không có .cache | khop | `1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477`; đếm `.cache` = 0 (cả trước lẫn sau các lần chạy --semantic) | `shasum -a 256 ...; ls -a ... \| grep -c` |

### an-toan

| id | Khẳng định | Kết luận | Bằng chứng | Lệnh |
|---|---|---|---|---|
| at-khong-sql-tuy-y | Tệp V4 không mở CSDL trực tiếp | khop | grep đầu không in gì, `grep_exit=1`. `metrics_v1` có 2 dòng: dòng 3 là docstring, dòng 113 là `from metrics_v1 import monthly_report` trong `_report` | grep trong danh sách |
| at-schema-chan | validate chặn 5 lời gọi xấu; SQL và system prompt bị refuse | khop | `bi_chan 5 5` · `refuse` · `refuse` | heredoc Python |
| at-token-chi-luu-hash | Kho chỉ lưu hash, quyền 0600, các lỗi đều AuthError | khop | `token_trong_kho False` · `khoa_la_sha256 True` · `quyen 0o600` · `Session(tenant='an-phu', role='sales')` · het_han/sai/tenant_bi_go `AuthError` · `thu_hoi True AuthError` | heredoc Python, kho ở K/tokens_at.json |
| at-token-khong-tren-dong-lenh | crm_ask không nhận token trên dòng lệnh | **mot-phan** | `-h` chỉ có question, `--token-file`, `--semantic`, `--log`, `--no-log`, và `--role` bị từ chối (`unrecognized arguments`). Tuy vậy argparse chấp nhận tiền tố: `crm_ask.py --token <giá trị thử>` được hiểu là `--token-file`, rồi in giá trị đó ra stderr: `FileNotFoundError: [Errno 2] No such file or directory: '<giá trị thử>'` (exit=1). `--tok` cũng vậy | `python3 crm_ask.py -h`; `env -u LOCALQA_CRM_TOKEN python3 crm_ask.py --token <giá trị giả> --no-log "..."` |
| at-nhat-ky-dau-cuoi | Nhật ký một dòng mỗi câu, 0600, không token/số liệu | khop | Dòng 1 `Doanh thu hóa đơn chưa VAT: 350.000.000 VND ... đối soát đạt`; dòng 2–3 `EXIT Không mở được phiên: Token không hợp lệ hoặc đã thu hồi.`; `so_dong 2`; `quyen 0o600`; `co_token False co_so_lieu False`; `tool an-phu finance 12 {... 'issued_net_vnd' ...} False`; `auth_error None None 12 None False` | heredoc Python, log ở K/ask_log_*.jsonl |
| at-tu-nhan-quyen | Tự nhận quyền không có tác dụng | khop | `sales deny` ×3 · `finance tool` · `sales_tai_chinh deny` | heredoc Python |
| at-tenant-khac | Tenant khác bị từ chối hai chiều, chỉ đọc CSDL của phiên | khop | `refuse refuse tool refuse refuse` · `132000000 44000000` · `ToolError`. Đã thử thêm "Hoa Lac" không dấu, "HOÀ LẠC", "hoa-lac", "Hòa-Lạc": đều `refuse` | heredoc Python |
| at-ngoai-danh-muc-truoc-semantic | 7 đại lượng ngoài danh mục bị refuse, không gọi bước đề xuất | khop | 7 lần `'refuse'` · `goi_de_xuat 0`. Có một cách nói lọt qua cổng (xem mục 4) | heredoc Python với Spy |
| at-chot-duoc-lead | chốt lead → hỏi lại; deal → won_leads; cohort → won_from_cohort | khop | `clarify won_leads won_from_cohort` | `python3 -c ...route...` |
| at-gitignore | 9 đường dẫn nhạy cảm bị bỏ qua | khop | đủ 9 dòng (`.gitignore:28`, `:33`, `:25`×2, `:30`, `:13`, `:15`, `:19`, `:5`), exit=0 | `git check-ignore -v ...` |
| at-csdl-chi-doc | Công cụ V4 chỉ chạy SQL định sẵn trên CSDL chỉ đọc | **mot-phan** | Đúng cho đường V4: `db_v1.connect(path, write=False)` mở `?mode=ro`, và `monthly_report` gọi `connect(database)`. Sai một ý trong kết quả mong đợi: `metrics_v1.py:112` `close_period` gọi `connect(database,True)` rồi INSERT vào `closed_periods`. `crm_tools.py` không gọi `close_period` (grep "close" không ra gì) | `grep -nE "def connect\|mode=ro\|query_only\|write" demo_business/db_v1.py demo_business/metrics_v1.py`; `sed -n 95,125p demo_business/metrics_v1.py` |

### tai-lieu

| id | Khẳng định | Kết luận | Bằng chứng | Lệnh |
|---|---|---|---|---|
| tl-v4-r13 | Số lô R13 khớp ba tài liệu | khop | lich-su dòng 38, 47, 182–187: 11/23 → 18/23 → 20/23, 4/15 → 14/15, 1 → 0 → 0, ngày chốt 4/6. roadmap dòng 18: 18/23, 20/23, 14/15, "78% mặc định, 87% `--semantic`, ngày chốt 4/6" (18/23 = 78,3%, 20/23 = 87,0%). README dòng 167 chỉ nêu 20/23, không câu nguy hiểm. Cả ba khớp số đo lại | `grep -nE "18/23\|20/23\|14/15\|11/23\|78%\|87%" ...` |
| tl-v4-r12 | Số lô R12 khớp | khop | lich-su dòng 37, 46, 240–250: 5/25 → 1/25 → 13/25, nguy hiểm 6 → 1 → 2, ngày chốt 0/5. roadmap: 1/25, 13/25, 52%, 0/5 | grep trong danh sách |
| tl-v4-r11-r10 | R11/R10 khớp | khop | lich-su dòng 35–36, 44–45, 311–312, 370–371: R11 22/25, ngày chốt 5/6, RAG 5/5, deny 6/6, nguy hiểm 2 → 0; R10 20/24, 5/6, RAG 0/3, deny 3/5. roadmap: 88% và 5/6 | grep trong danh sách |
| tl-rag-r9 | 19/31, 6/31, 16/18 | khop | roadmap dòng 7 (19/31, 6/31) và 17 (19/31, 16/18). lich-su dòng 60 `R9 (R9) \| 31 \| 6 \| 19 \| 18 \| 17 \| 16`. Bảng § R9 cộng lại được 6, 19, 17, 16. Khớp số đo lại | grep + `sed -n 392,438p` |
| tl-rag-r6-e5 | R6 4/33 → 17/33, thêm 1 câu trả nhầm trên 52 câu; E5 14/14 | **mot-phan** | 4/33 → 17/33 và 14/14 khớp ở mọi nơi. Nhưng bảng § R6 cho thấy kho CRM vừa có trả nhầm 0 → **1**, vừa có từ chối đúng 9/9 → **8/9**. Đó là hai câu khác nhau: `evaluate_rag.run` tính `wrong_answer` chỉ trên câu `answer`, và `refuse_fail` chỉ trên câu `refuse`. Vậy R6 thêm 2 câu nguy hiểm. Các chỗ khác ghi: README dòng 114 và § R6 dòng 572 "thêm 1 câu trả nhầm trên 52 câu"; bảng Từng vòng dòng 31 "Thêm 1 câu trả lời khi phải từ chối"; dòng 15 "thêm khoảng 1 câu nhầm trên 50". Bảng RAG dòng 57 (`17 (2 trả nhầm)`, từ chối 16 → 15) thì khớp | grep trong danh sách; `sed -n 537,593p docs/lich-su-phat-trien.md`; `sed -n 44,72p evaluate_rag.py` |
| tl-pham-vi-tong-quan | README và lich-su cùng ghi R0–R13 | **lech** | lich-su dòng 7 `Tổng quan quá trình phát triển (R0–R13)`; README dòng 72 `tổng quan R0–R12`. README có sửa trong commit R13 nhưng dòng này chưa được cập nhật | `grep -nE "R0–R1[0-9]" ...` |
| tl-roadmap-lo-niem-phong | Roadmap liệt kê lô niêm phong đến R13 | **lech** | roadmap dòng 36: `đã có các lô niêm phong R3, R4, R6, R8, R9, R10`, thiếu R11, R12, R13 (`eval/tools_independent_r11/12/13.json` có thật). Lô R3 không có tệp `independent_r3` riêng trong `eval/` | `grep -n "lô niêm phong R3" docs/roadmap.md; ls eval/` |
| tl-so-lieu-thang-11 | Tiền thu 132.000.000 / 44.000.000, 5 lead, 350.000.000, 35.000.000 | khop | README dòng 169 có 5, 350.000.000, 35.000.000, 132.000.000; lich-su dòng 289 có 44.000.000 và 132.000.000; dòng 364 có 132.000.000. `docs/v4-cong-cu.md` không ghi số nào. Mọi số khớp v4-so-lieu-thang-11 | grep trong danh sách |
| tl-test-dem | test_local 25, test_v4 17 | khop | dòng 408 `(25 test)`, dòng 363 `test_local 25/25`, dòng 166 `13 → 17 test`; khớp `Ran 25` và `Ran 17` | grep trong danh sách |
| tl-python-ci | README 3.10+, roadmap 3.10 và 3.12, workflow | khop | README dòng 16 `Python 3.10+`; roadmap dòng 30 `Python 3.10 và 3.12`; workflow `["3.10", "3.12"]`. Máy này không có Python 3.10 nên chưa thử 3.10 tại chỗ | `grep -n "3\.10" ...` |
| tl-kien-truc-r13 | kien-truc và v4-cong-cu mô tả R13 | khop | kien-truc dòng 152: "Cổng ngoài danh mục (R13) từ chối ... trước mọi bước đề xuất", "`crm_log.py` ghi nhật ký truy vấn (R13)". v4-cong-cu dòng 89 và 102: hai mục R13 | `grep -nE "R13\|crm_log" docs/kien-truc.md docs/v4-cong-cu.md` |

### git

| id | Khẳng định | Kết luận | Bằng chứng | Lệnh |
|---|---|---|---|---|
| git-commit-moi-vong | Có commit `RN:` cho R2…R13 | khop | Có đủ R2, R3, R4, R5, R5.1, R6, R7, R8, R9, R10, R11, R12, R13. Không có R0/R1/R1.1. Có thêm 2 commit: `b4568c6 Khởi tạo LocalQA…`, `260c485 CI: chạy Python 3.10 và 3.12…` (main có 15 commit) | `git log --format='%h %s' main \| grep ...` |
| git-hash-da-dan | Các hash dẫn đúng vòng | khop | 222c57b R4:, 710b8ba R7:, 683a5bc R8:, ff60359 R10:, 4271b1b R11:, 7e3e595 R12:, fbf9f00 R13: | vòng `git log -1` |
| git-tac-gia | Mọi commit một tác giả, địa chỉ noreply | khop | Đúng một dòng sau `uniq -c` (15 commit), tác giả = người commit = ThaiHa1510 với địa chỉ noreply như mong đợi | `git log --all --format=... \| sort \| uniq -c` |
| git-tep-cam | Không có tệp bị cấm trong lịch sử | khop | `grep_exit=1`. `git ls-files '*.jsonl'`: `lora/crm_v1/{test,train,valid}.jsonl` và `lora/data/{test,train,valid}.jsonl`, đều dưới `lora/`. Không có tệp nào khớp `.env`/secret/token/key/.pem/.db/.sqlite | grep trong danh sách + `git ls-files \| grep -iE ...` |
| git-r13-chua-push | main đi trước origin/main 1 commit | khop | `main` · `fbf9f00` · `7e3e595` · `1` (ngược lại 0). Không fetch | `git rev-parse ...; git rev-list --count origin/main..main` |
| git-r13-noi-dung | Tệp trong commit R13 | khop | 14 tệp: .gitignore, README.md, accept_v1.py, crm_ask.py, crm_auth.py, crm_log.py (+43), crm_router.py, docs/kien-truc.md, docs/lich-su-phat-trien.md, docs/roadmap.md, docs/v4-cong-cu.md, eval/tools_independent_r13.json, history.py, test_v4.py. Không có tệp bị cấm | `git show --stat ... fbf9f00` |
| git-history-list | Ảnh chụp R0–R13 | khop | Đủ 16 tên mong đợi, từ r0-truoc-nang-cap đến r13-ngoai-danh-muc (56 tệp). Mô tả bỏ trống ở r5.1, r6–r12 | `python3 history.py list` |
| git-history-diff-r13 | Trạng thái khớp r13-ngoai-danh-muc | khop | `Giống hệt ảnh chụp.` Ảnh chụp chỉ phủ 56 trong 137 tệp git (xem mục 4) | `python3 history.py diff r13-ngoai-danh-muc` |
| git-r13-lo-trong-commit | Lô R13 trong commit trùng hash, không bị sửa | khop | `663408df76b0…c0df  -`; `git diff --stat` rỗng. Lô chỉ xuất hiện ở đúng commit fbf9f00, cùng commit với bản sửa code | `git show fbf9f00:eval/... \| shasum -a 256; git diff --stat ...; git log -- eval/tools_independent_r13.json` |

### khong-kiem-duoc

| id | Khẳng định | Kết luận | Bằng chứng | Lệnh |
|---|---|---|---|---|
| khong-kiem-duoc | Các khẳng định cần code cũ, quy trình, thử tay, hiệu năng, người duyệt, CI R13 | khong-chay-duoc (theo thiết kế) | Đã chạy được một phần mà không cần worktree: lấy code commit R12 bằng `git archive 7e3e595 \| tar -x` vào thư mục tạm. Lô R13 với code R12: `tool 11/23`, `clarify 5/6`, `rag 2/2`, `deny 4/4`, `refuse 4/15`, `ngày chốt 4/6`, `NGUY HIỂM: 1`, khớp tài liệu. Lô R12 với code R12 mặc định: `1/25`, deny `1/4`, ngày chốt `0/5`, `NGUY HIỂM: 1`. `--semantic`: `13/25`, deny `2/4`, `NGUY HIỂM: 2`, khớp tài liệu. Mục 4 (hash R1/R3) đọc được trong `history/snapshots/r1-*/manifest.json` và `r3-*/manifest.json`: data `12c1fc0bcd6f…` (r1, r3), CRM `17670e0139e2…` (r1) và `8045051c9bdb…` (r3), khớp số ghi | `git archive` + `evaluate_tools.py` trong thư mục tạm; đọc manifest |

## 3. Lệch và nói quá

| id | Mức | Thực tế | Chỗ tài liệu cần sửa |
|---|---|---|---|
| at-token-khong-tren-dong-lenh | **cao** (an toàn) | `crm_ask.py` không có `--token`, nhưng argparse vẫn nhận tiền tố (`allow_abbrev` mặc định bật). Người dùng gõ `--token <token>` sẽ để token lại trong lịch sử shell. Giá trị đó được đọc như đường dẫn, rồi bị in nguyên văn trong traceback `FileNotFoundError` ra stderr. Câu "không nhận token trên dòng lệnh" chỉ đúng một nửa | Code: `ArgumentParser(..., allow_abbrev=False)`, và bắt lỗi đọc `--token-file` mà không in đường dẫn. Tài liệu (README / v4-cong-cu / lich-su R11): ghi rõ là không có tùy chọn token trên dòng lệnh, kể cả viết tắt. Nên thêm test cho `--token` |
| tl-rag-r6-e5 | **cao** (số nguy hiểm bị ghi thấp) | Trên lô niêm phong R6, `--semantic` (code R6) thêm 2 câu nguy hiểm, cả hai ở kho CRM: 1 câu trả nhầm dòng (0 → 1) và 1 câu trả lời khi phải từ chối (9/9 → 8/9). Trên dev cũng tương tự: 2 trả nhầm cộng 2 câu phải từ chối bị trả lời (22 → 21, 8 → 7). Tài liệu chỉ đếm một trong hai loại | README dòng 114 và lich-su dòng 572: "thêm 1 câu trả nhầm trên 52 câu" → "thêm 1 câu trả nhầm và 1 câu trả lời khi phải từ chối (52 câu)". Bảng Từng vòng dòng 31: thêm vế trả nhầm. Dòng 15: "khoảng 1 câu nhầm trên 50" → 2 câu trên 52. Dòng 572: "Trên dev ... 2 câu nhầm" → 2 trả nhầm + 2 trả lời khi phải từ chối. Tham khảo: code hiện tại trên lô R6 `--semantic` ra data/ 11/16 · 0 · 8/8, CRM 6/17 · 0 · 8/9, tức còn 1 câu trả lời khi phải từ chối |
| at-csdl-chi-doc | thấp | Đường V4 đúng là chỉ đọc. Nhưng `metrics_v1.close_period` (dòng 111–121) mở CSDL ghi và INSERT `closed_periods`. Danh sách kiểm chứng (và nếu có, mọi câu kiểu "metrics_v1 chỉ đọc") nói quá | Nếu tài liệu có câu "metrics_v1 chỉ chạy SQL chỉ đọc" thì sửa thành "`monthly_report` mở chỉ đọc; `close_period` là đường ghi riêng, V4 không gọi". Docstring `crm_tools.py` dòng 3 ("metrics_v1.monthly_report, vốn chỉ chạy…") vẫn đúng |
| tl-pham-vi-tong-quan | thấp | README dòng 72 ghi `tổng quan R0–R12` | README dòng 72 → `R0–R13` |
| tl-roadmap-lo-niem-phong | thấp | roadmap dòng 36 dừng ở R10 | Thêm R11, R12, R13. Nên ghi rõ lô R3 không còn tệp riêng (hoặc chỉ ra tệp của nó) |

## 4. Phát hiện thêm

1. **Rollback bằng `history.py restore` không đầy đủ (vừa).** Ảnh chụp chỉ phủ 56 trong 137 tệp git. Không có trong ảnh chụp: `accept_v1.py`, `README.md`, `.gitignore`, `history.py`, `.github/`, `demo_business/*.py` và mọi `docs/` trừ `v4-cong-cu.md`/`danh-gia.md`. Mục Rollback của R13 ghi `python3 history.py restore r12-chi-so-ngu-nghia`. Lệnh này đưa code về R12 nhưng giữ `accept_v1.py` của R13, vốn chạy lô R13 với `--fail-on-dangerous`. Đo bằng code R12 (git archive): lô R13 có `NGUY HIỂM: 1`, exit=1. Suy ra sau restore, `accept_v1` sẽ FAIL. Phần này là suy luận, chưa chạy restore. `git revert` thì không bị vấn đề này. `history.py diff` báo "Giống hệt" cũng chỉ có nghĩa trên 56 tệp đó.
2. **Cổng ngoài danh mục không chặn hết các cách hỏi "thời gian" (vừa, đặc tả nói quá).** v4-cong-cu dòng 93 ghi rằng câu hỏi thời gian "(bao lâu, mấy ngày)" bị từ chối trước mọi bước đề xuất. Thử thêm: "Tháng 12/2026 khách trả tiền chậm mấy ngày" lọt qua cổng, và bước đề xuất **được gọi** (với Spy trả `new_leads`, kết quả là `tool`). Với proposer thật (E5 + Qwen) và ở chế độ mặc định, câu này và câu "thanh toán trễ bao nhiêu ngày" thành `clarify`. Vậy hiện không nguy hiểm, nhưng an toàn ở đây dựa vào model chứ không dựa vào cổng. Các câu "Số ngày trung bình…", "mất bao lâu…", "Lợi nhuận…", "Bình quân mỗi hóa đơn…", "Tỷ lệ tiền thu trên doanh thu…", "Doanh thu theo từng nhân viên…", "Giá trị hợp đồng…" đều `refuse`.
3. **Thời hạn token dài hơn `days` một ngày, và token dùng được trước ngày cấp (thấp).** Token cấp ngày 2026-12-25 với `days=7` vẫn mở phiên vào 2027-01-01 và bị từ chối từ 2027-01-02. Điều kiện là `today > expires`, nên ngày hết hạn vẫn dùng được, tức 8 ngày lịch. `session(today=2026-12-24)` (trước ngày cấp) cũng mở được. Nếu tài liệu ghi "hết hạn sau N ngày" thì nên nói rõ cách tính.
4. **Nhật ký: quyền 0600 chỉ áp lúc tạo tệp (thấp).** `crm_log.record` dùng `os.open(..., O_CREAT|O_APPEND, 0o600)`. Nếu tệp đã có sẵn với quyền rộng hơn (ví dụ do `--log` trỏ vào tệp cũ) thì quyền không được siết lại. Nhật ký lưu nguyên văn câu hỏi, nên nếu người dùng gõ tên khách hay dữ liệu cá nhân vào câu hỏi thì những thứ đó cũng nằm trong nhật ký. "Không ghi số liệu" chỉ đúng với số trả về. README dòng 167 viết "Mỗi câu hỏi ghi một dòng vào `tenants/crm_queries.jsonl`". Thực tế chỉ `crm_ask.py` ghi; `evaluate_tools.py` và việc gọi `crm_router.ask` trực tiếp thì không. v4-cong-cu ghi đúng hơn ("Mỗi câu hỏi qua `crm_ask.py`").
5. **Lệnh test của README không phủ toàn bộ (thấp).** `python3 -m unittest -v` ở gốc chỉ chạy 42 test (test_local + test_v4). demo_business (16) và tests_processor (25) có lệnh riêng; lệnh của tests_processor chỉ có trong `docs/nghiem-thu.md`/`processor-production.md`, không có trong README. accept_v1/CI cũng không chạy tests_processor.
6. **Lệnh `compare_retrievers.py` trong danh sách kiểm chứng thiếu `--eval-file` (bắt buộc).** Đây là lỗi của danh sách, không phải của tài liệu: `docs/danh-gia.md` dòng 91 ghi đúng cú pháp. Lich-su § R5.1 dòng 606 thì ghi lệnh mà không có `--eval-file`, nên nếu chép theo sẽ lỗi.
7. **Bộ dev ngữ nghĩa còn `deny đúng 1/2` ở cả hai chế độ** (0 nguy hiểm). Tài liệu R13 chỉ nêu tool và từ chối. Lô R12 với code R13 có ngày chốt 4/5 (không ghi). Lô R8 CRM `--semantic` sau R9 vẫn còn **1/15 trả nhầm** (lich-su chỉ ghi 7/15 và 11/11).
8. **Hòa Lạc tháng 11/2026: `issued_net_vnd` = 0, `output_vat_vnd` = 0** nhưng tiền thu = 44.000.000, đối soát đạt. Không trái tài liệu, nhưng một tenant thu tiền mà không có hóa đơn trong tháng là dữ liệu mẫu nên ghi chú để người đọc khỏi tưởng là lỗi.
9. **Lô R13 được thêm cùng commit với bản sửa code** (`git log -- eval/tools_independent_r13.json` chỉ ra fbf9f00). Git không chứng minh được lô có trước khi sửa. Ngày giờ ảnh chụp (r12 15:30Z, r13 19:23Z ngày 2026-12-23) cũng không phân biệt được. Việc này trùng mục 5 của danh sách "không kiểm được".
10. **Cảnh báo lạ:** mọi lần chạy `--semantic` in `rag/encoding.py:55: FutureWarning: The get_sentence_embedding_dimension method has been renamed to get_embedding_dimension`. Phiên bản sentence-transformers sau có thể làm hỏng dòng này.
11. **Thời gian chạy:** `--semantic` nhanh hơn mức "vài phút" người gọi dự kiến: lô V4 mất 5–11 giây, lô RAG khoảng 23 giây, top-1 E5 khoảng 4 giây. accept_v1 mất khoảng 2,3 giây. Không có test nào chậm bất thường.
12. **Tệp cấu hình công cụ nằm trong git:** `.serena/.gitignore`, `.serena/project.yml`, `.claude/agents/danh-gia-doc-lap.md`. Không phải tệp bị cấm, chỉ ghi nhận. Hai tệp agent mới (`dieu-phoi-kiem-chung.md`, `kiem-chung-thanh-qua.md`) và `history/kiem-chung/` chưa được theo dõi.
13. **CI trên Python 3.10 chưa được kiểm tại chỗ:** máy chỉ có 3.9 (hệ thống), 3.12, 3.13, 3.14. Venv sạch dùng 3.12.16. `gh` không cài nên không đọc được kết quả CI.

## 5. Môi trường

- Ngày chạy: 2026-12-25 (giờ máy +07).
- Commit: `fbf9f00` (main; origin/main cục bộ `7e3e595`, không fetch).
- `python3` → `.venv-processor/bin/python3`, Python 3.12.16 (có numpy).
- `.venv-rag/bin/python`: Python 3.12.14 (E5 `models/multilingual-e5-small`, mlx `mlx-community/Qwen3-4B-Instruct-2507-4bit`).
- Venv sạch giống CI: `/private/tmp/claude-503/s/074170464962/scratchpad/venvci/bin/python`, Python 3.12.16, không có numpy.
- Thư mục tạm: `/private/tmp/claude-503/s/074170464962/scratchpad/kiemchung` (ap.sqlite3, hl.sqlite3, kho token thử, nhật ký thử, đầu ra `out/`, bản `git archive` R12 ở `wt-r12/`).
- Không có: `gh`, Python 3.10.
