# Hướng dẫn dữ liệu

LocalQA chỉ trả lời tốt khi dữ liệu được viết đúng cách. Tài liệu này nói rõ ba loại tệp: **tài liệu nguồn** (kho), **mẫu huấn luyện** (`train.json`) và **tập đánh giá** (`eval/*.json`).

## 1. Tài liệu nguồn

### Quy tắc

- Định dạng `.md` hoặc `.txt`, mã hóa UTF-8. Thư mục con cũng được đọc. PDF, ảnh và bảng tính phải chuyển sang văn bản trước.
- **Mỗi dòng là một thông tin độc lập.** Vì câu trả lời là nguyên văn một dòng, dòng đó phải tự hiểu được khi đứng một mình: có chủ thể, đơn vị và thời điểm hoặc phiên bản.
- Tối đa 1.500 ký tự mỗi dòng. Nên giữ dưới khoảng 300 ký tự.
- Dòng tiêu đề (`# ...`) cũng là một đoạn. Nên đặt tên sản phẩm hoặc phạm vi ngay trong từng dòng, đừng chỉ ghi trên tiêu đề.
- Ghi nguồn gốc ngay trong dòng nếu là dữ liệu bên ngoài (xem `data/ceramic_research.md`).

### Ví dụ

| Không tốt | Tốt |
|---|---|
| `Thời hạn: 30 ngày.` | `Dự án Sen lưu bản sao lưu trong 30 ngày.` |
| `Như trên, áp dụng cho gói kia.` | `Gói Sen Doanh nghiệp không giới hạn số người dùng.` |
| `Giới hạn tải lên là 50 MB` *(và một tệp khác ghi 100 MB, không nói phiên bản)* | `Sổ tay phiên bản 1.4 quy định Sen giới hạn tệp tải lên tối đa 50 MB mỗi tệp.` |
| Một đoạn văn 2.000 ký tự gộp năm ý | Năm dòng, mỗi dòng một ý |

### Khi có mâu thuẫn

Nếu hai tài liệu thật sự mâu thuẫn (ví dụ chính sách cũ và mới), hệ thống sẽ báo "Các đoạn có số liệu khác nhau". Có hai cách xử lý đúng:

1. Gỡ bản đã hết hiệu lực khỏi kho, **hoặc**
2. Giữ cả hai nhưng ghi rõ phiên bản và ngày hiệu lực trong từng dòng, để người đối chiếu biết chọn bản nào.

Đừng "chữa" bằng cách thêm mẫu `train.json` để đẩy một bên lên. Retriever được thiết kế để không giấu nguồn mâu thuẫn (xem [kien-truc.md](kien-truc.md)).

Kho mẫu cố ý có một cặp mâu thuẫn để minh họa: `data/sen_handbook.md` ghi 50 MB, `data/sen_changelog.md` ghi 100 MB.

### Dữ liệu riêng tư

- Không đưa tên, email, số điện thoại hay địa chỉ thật của khách hàng vào kho dùng để huấn luyện hoặc làm mẫu. Hãy thay bằng mã định danh.
- Không commit kho riêng, `.localqa_weights.json` hay `evidence/` lên Git. `.gitignore` đã chặn các tệp trọng số và bằng chứng web.

## 2. Mẫu huấn luyện retriever: `train.json`

Mỗi mẫu dạy retriever rằng một *cách hỏi* thuộc về một *dòng*:

```json
[
  {"question": "Sen giữ backup bao lâu",
   "source": "demo.md",
   "quote": "Dự án Sen lưu bản sao lưu trong 30 ngày."}
]
```

- `source`: đường dẫn tính từ thư mục kho (ví dụ `chinhsach/backup.md`).
- `quote`: một đoạn **duy nhất** trong tệp đó, không cần cả dòng, chỉ cần đủ dài để khớp đúng một dòng.
- `question`: viết như người dùng thật sẽ hỏi. Hãy ưu tiên từ đồng nghĩa và cách nói khác với nguồn (backup ↔ sao lưu, log ↔ nhật ký, SLA ↔ thời gian hoạt động). Đó là chỗ huấn luyện có tác dụng nhất.
- Dùng `[]` nếu chưa có nhãn. Hệ thống khi đó chỉ tìm theo từ khóa.

Nên có 1–3 cách hỏi cho mỗi dòng quan trọng, và **đừng** chép câu hỏi trong tập đánh giá vào đây. `evaluate_rag.py` sẽ dừng nếu phát hiện trùng.

Sau mỗi lần sửa kho hoặc `train.json`: `python3 app.py --train`.

## 3. Tập đánh giá: `eval/rag_eval.json`

Gồm các câu hỏi **không** dùng để huấn luyện, có ba dạng:

```json
[
  {"question": "Sen lưu bản backup trong mấy ngày", "source": "demo.md", "quote": "30 ngày"},
  {"question": "Giá gói Sen Doanh nghiệp là bao nhiêu", "expect": "refuse"},
  {"question": "Giới hạn dung lượng tệp tải lên của Sen", "expect": "conflict"}
]
```

Nên giữ tỷ lệ cân bằng. Với mỗi 10 câu có đáp án, hãy có ít nhất 3–5 câu ngoài phạm vi và vài câu có nguồn mâu thuẫn. Nếu chỉ đo câu có đáp án, bạn sẽ không thấy hệ thống trả lời bừa.

Một câu ngoài phạm vi tốt là câu **trông giống** dữ liệu nhưng không có đáp án ("Giá gói Sen..."), chứ không phải câu lạc đề hoàn toàn ("Thời tiết hôm nay"). Loại thứ hai quá dễ để từ chối.

## 4. Dữ liệu LoRA

Không viết tay. `lora/build_dataset.py` sinh `lora/data/{train,valid,test}.jsonl` từ kho và `train.json` của cả hai kho mẫu. Vì vậy mọi cải thiện ở mục 1–2 tự động làm dữ liệu LoRA phong phú hơn. Chi tiết ở [lora/README.md](../lora/README.md).

## Danh sách kiểm tra trước khi nạp dữ liệu mới

- [ ] Mỗi dòng đọc riêng vẫn hiểu được (chủ thể, đơn vị, thời điểm).
- [ ] Không có dữ liệu cá nhân thật.
- [ ] Nguồn bên ngoài có ghi tên, năm và URL ngay trong dòng.
- [ ] Đã thêm câu hỏi vào `train.json` cho các dòng quan trọng.
- [ ] Đã thêm câu hỏi **khác** vào `eval/`, gồm cả câu ngoài phạm vi.
- [ ] `python3 app.py --train` chạy không lỗi.
- [ ] `python3 evaluate_rag.py` không tệ hơn lần trước.
- [ ] `python3 lora/build_dataset.py && python3 lora/validate_dataset.py` báo hợp lệ (nếu dùng LoRA).
