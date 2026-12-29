# Thiệp mời sinh nhật Clara Nguyen

10/01/2027, 17:00, Ăn Cơm Uống Nước Thảo Điền.

Làm bằng HTML, CSS, Python và Flask, không dùng JavaScript. Font Arial.

## Chạy trên máy

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
flask --app app run
```

Mở http://127.0.0.1:5000

## Xem danh sách khách trả lời

Đặt biến môi trường `ADMIN_PASSWORD` trước khi chạy, rồi mở `/guests`
(tên đăng nhập gõ gì cũng được). Không đặt thì trang này tắt.

```bash
ADMIN_PASSWORD="mat-khau-cua-ban" flask --app app run
```

Câu trả lời lưu trong `instance/rsvp.db`, không được commit lên git.

## Đưa lên mạng

Cần host chạy được Python (ví dụ PythonAnywhere). GitHub Pages không chạy được Flask.
App để host trỏ vào là `create_app()` trong `app.py`. Nên đặt `SECRET_KEY` và
`ADMIN_PASSWORD` trên host. Chọn host có ổ đĩa lưu lâu dài để không mất danh sách.

## Chạy test

```bash
pip install pytest
pytest
```

## Hình ảnh

Ảnh ren, nơ, hoa lily và vân lông hồng trong `static/img` được cắt từ ảnh tham khảo sưu tầm,
chưa rõ tác giả. Thay bằng ảnh của mình trước khi dùng cho mục đích khác.
