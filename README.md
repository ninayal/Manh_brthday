# Thiệp mời sinh nhật Clara Nguyen

10/01/2027, 17:00, Ăn Cơm Uống Nước Thảo Điền.

Link Thiệp: https://manh-brthday-kwp6.vercel.app/
Link check số lượng khách: https://manh-brthday-kwp6.vercel.app/guests/clara101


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

## Đưa lên Vercel

1. Push repo lên GitHub rồi import vào Vercel (không cần build command).
2. Trong project trên Vercel: tab **Storage**, tạo database Postgres (ví dụ Neon) và
   nối vào project. Vercel tự thêm biến `DATABASE_URL`.
3. Vào **Settings > Environment Variables**, thêm `ADMIN_PASSWORD`.
4. **Redeploy** để biến mới có hiệu lực.

Xem danh sách khách tại `https://<tên-web>.vercel.app/guests`, hoặc mở thẳng
link riêng `https://<tên-web>.vercel.app/guests/<ADMIN_PASSWORD>` (không hỏi mật
khẩu). Ai có link này đều xem được, nên chỉ chủ tiệc giữ và đặt giá trị dài,
chỉ gồm chữ không dấu, số và dấu gạch ngang.

Chưa nối database thì web vẫn mở được nhưng form RSVP báo chưa gửi được,
vì Vercel không giữ file trên máy chủ.

## Chạy test

```bash
pip install pytest
pytest
```

## Hình ảnh

Ảnh ren, nơ, hoa lily và vân lông hồng trong `public/static/img` được cắt từ ảnh tham khảo sưu tầm,
chưa rõ tác giả. Thay bằng ảnh của mình trước khi dùng cho mục đích khác.
