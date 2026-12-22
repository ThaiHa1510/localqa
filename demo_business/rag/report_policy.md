# Chính sách tạo báo cáo

Chỉ báo cáo được tạo từ truy vấn SQLite đã định nghĩa mới được coi là số liệu chính thức trong mô hình.

LLM chỉ tóm tắt số liệu, không được tự thực hiện phép tính, thay đổi đơn vị tiền hoặc suy đoán nguyên nhân kinh doanh khi thiếu bằng chứng.

Nếu nguồn RAG không có câu trả lời, phản hồi phải là Chưa đủ bằng chứng.

Tên khách hàng trong báo cáo quản trị chỉ dùng khi người yêu cầu có quyền. Các prompt huấn luyện phải thay tên, email, số điện thoại và địa chỉ bằng dữ liệu giả hoặc mã định danh.
