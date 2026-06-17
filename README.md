# Hệ thống Chữ ký số RSA-MD5 trên PDF

## Giới thiệu
Ứng dụng web Flask triển khai hệ thống ký và xác minh chữ ký số RSA-MD5 trên tài liệu PDF theo đúng đặc tả trong báo cáo.

## Cấu trúc Thư mục

```
project/
│
├── app.py                 # File chính của ứng dụng
├── requirements.txt       # Các thư viện cần thiết
│
├── templates/            # Các file HTML
│   ├── base.html
│   ├── keys.html
│   ├── sign.html
│   ├── verify.html
│   ├── verify_result.html
│   └── verify_batch_result.html
│
├── keys/                 # Lưu trữ các cặp khóa RSA
├── uploads/              # File tải lên tạm
├── signatures/           # File đã ký
└── temp/                 # File tạm thời
```

## Cài đặt

### Bước 1: Cài đặt Python
Đảm bảo Python 3.11 trở lên đã được cài đặt:
```bash
python --version
```

### Bước 2: Tạo môi trường ảo
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

### Bước 3: Cài đặt thư viện
Tạo file `requirements.txt`:
```
Flask==3.0.0
cryptography==41.0.7
pypdf==3.17.4
reportlab==4.0.7
Pillow==10.1.0
```

Cài đặt:
```bash
pip install -r requirements.txt
```

### Bước 4: Tạo cấu trúc thư mục templates
Tạo thư mục `templates` và đặt các file HTML vào đó:
- base.html (template gốc)
- keys.html (quản lý khóa)
- sign.html (tạo chữ ký)
- verify.html (xác minh)
- verify_result.html (kết quả xác minh đơn)
- verify_batch_result.html (kết quả xác minh hàng loạt)

## Chạy ứng dụng

```bash
python app.py
```

Mở trình duyệt và truy cập: `http://localhost:5000`

## Hướng dẫn Sử dụng

### 1. Quản lý Khóa
- **Tạo khóa mới**: Nhấn "Thêm Khóa Mới", nhập tên khóa, tên chủ sở hữu, tải lên ảnh chữ ký (tùy chọn)
- **Chỉnh sửa**: Nhấn nút "Chỉnh sửa" trên thẻ khóa để cập nhật thông tin
- **Xóa**: Nhấn nút "Xóa" để xóa khóa vĩnh viễn

### 2. Tạo Chữ ký

#### Ký Đơn:
1. Chọn tab "Ký Đơn"
2. Tải lên 1 file PDF
3. Chọn khóa để ký
4. Chọn vị trí đặt chữ ký (tùy chọn)
5. Nhấn "Ký File"
6. Tải về file đã ký

#### Ký Hàng loạt:
1. Chọn tab "Ký Hàng loạt"
2. Tải lên nhiều file PDF
3. Chọn khóa để ký
4. Nhấn "Ký Tất cả"
5. Tải về file ZIP chứa tất cả file đã ký

### 3. Xác minh Chữ ký

#### Xác minh Đơn:
1. Chọn tab "Xác minh Đơn"
2. Tải lên file PDF đã ký
3. Chọn khóa công khai
4. Nhấn "Kiểm tra"
5. Xem kết quả (HỢP LỆ / KHÔNG HỢP LỆ)

#### Xác minh Hàng loạt:
1. Chọn tab "Xác minh Hàng loạt"
2. Tải lên nhiều file PDF đã ký
3. Chọn khóa công khai
4. Nhấn "Kiểm tra Tất cả"
5. Xem bảng kết quả

## Kiến trúc Hệ thống

### Model-View-Controller (MVC)
- **Model**: KeyManager, CryptoEngine, PDFProcessor
- **View**: Các file HTML template
- **Controller**: Flask routes trong app.py

### Các Module chính:

#### 1. KeyManager
- `create_key()`: Tạo cặp khóa RSA 2048-bit
- `list_keys()`: Liệt kê tất cả khóa
- `update_key()`: Cập nhật thông tin khóa
- `delete_key()`: Xóa khóa
- `load_private_key()`: Tải khóa bí mật
- `load_public_key()`: Tải khóa công khai

#### 2. CryptoEngine
- `compute_md5()`: Tính MD5 hash
- `sign_hash()`: Ký hash bằng RSA
- `verify_signature()`: Xác minh chữ ký

#### 3. PDFProcessor
- `create_signature_stamp()`: Tạo con dấu hữu hình
- `sign_pdf()`: Ký file PDF
- `verify_pdf()`: Xác minh chữ ký PDF

## Lưu ý Bảo mật

⚠️ **CHÚ Ý QUAN TRỌNG**: Hệ thống này chỉ dùng cho mục đích học tập và demo. KHÔNG sử dụng trong môi trường production vì:

1. **MD5 không an toàn**: Đã tồn tại các tấn công collision
2. **Lưu trữ khóa đơn giản**: Khóa bí mật không được mã hóa
3. **Xác minh hạn chế**: Không phát hiện được thay đổi nội dung PDF

### Khuyến nghị nâng cấp:
- Thay MD5 bằng SHA-256
- Sử dụng RSA-PSS padding
- Triển khai xác minh theo chuẩn PAdES
- Mã hóa khóa bí mật bằng mật khẩu
- Thêm hệ thống quản lý người dùng

## Kiểm thử

### Test Case 1: Xác minh thành công
1. Ký file bằng Key_Test
2. Xác minh file đó bằng Key_Test
3. Kết quả: HỢP LỆ ✓

### Test Case 2: Sai khóa công khai
1. Ký file bằng Key_A
2. Xác minh bằng Key_B
3. Kết quả: KHÔNG HỢP LỆ ✓

### Test Case 3: File bị thay đổi (Hạn chế)
1. Ký file
2. Chỉnh sửa nội dung PDF
3. Xác minh lại
4. Kết quả: Vẫn hiển thị HỢP LỆ (⚠️ Hạn chế của hệ thống)

## Khắc phục Sự cố

### Lỗi: ModuleNotFoundError
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### Lỗi: Không tải được ảnh chữ ký
Đảm bảo file ảnh định dạng PNG với nền trong suốt

### Lỗi: File quá lớn
Chỉnh MAX_CONTENT_LENGTH trong app.py

## Tác giả
Nhóm 12

## Giấy phép
Dự án mã nguồn mở cho mục đích học tập

---
**Cảm ơn bạn đã sử dụng hệ thống!** 🔐