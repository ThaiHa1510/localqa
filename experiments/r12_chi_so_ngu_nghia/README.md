# R12 · Chọn quy tắc chấp nhận cho đề xuất chỉ số theo ngữ nghĩa

`diag.py` ghi lại, cho từng câu dev mà router trả "hỏi lại" kèm slots: E5 top-5 (cosine), mục model chọn trong top-3, và kết quả kiểm chứng của từng mục top-3. Từ đó so các quy tắc mà không phải chạy lại model. Chỉ chạy trên bộ dev, không chạy trên lô niêm phong.

```bash
.venv-rag/bin/python experiments/r12_chi_so_ngu_nghia/diag.py eval/tools_semantic_dev.json eval/tools_dev.json \
    eval/tools_independent_r10.json eval/tools_independent_r11.json /tmp/diag.json
```

Kết quả trên `eval/tools_semantic_dev.json` (20 câu công cụ, 14 câu không được chạy công cụ):

| Quy tắc | Công cụ đúng | Nguy hiểm |
|---|---|---|
| model chọn mục bất kỳ trong top-3, kiểm chứng CÓ cho mục đó | 13/20 | 3 |
| **model chọn đúng mục E5 xếp đầu, kiểm chứng CÓ** (đã chọn) | 12/20 | 0 |

Cả 3 câu nguy hiểm của quy tắc thứ nhất đều là trường hợp model chọn mục 2 hoặc 3. Quy tắc đồng thuận giống quy tắc R6 cho RAG (`semantic.py`: model đọc phải trích đúng đoạn [1]).
