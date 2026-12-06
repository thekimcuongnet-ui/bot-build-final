# Gemini AI Discord Server Builder

Discord bot chuyên BUILD, THIẾT KẾ và CHỈNH SỬA Discord server bằng duy nhất Google Gemini 3.8 Flash.

## Tính năng hiện có
- Mỗi user có Gemini API Key riêng theo cặp Discord User ID + Guild ID.
- /apikey set, change, test, status, remove. Modal nhập key và phản hồi riêng tư.
- API Key được mã hóa Fernet trong SQLite; khóa mã hóa mặc định dẫn xuất từ DISCORD_TOKEN. Nếu đổi DISCORD_TOKEN, key đã lưu không giải mã được và người dùng cần nhập lại.
- Chỉ gọi model gemini-3.8-flash; không fallback model.
- /build, /edit, /redesign, /organize, /rename-all.
- /channel create, edit, delete; /category create; /role setup, edit; /permission setup, edit.
- /server audit, preview, apply; /dashboard; /help.
- AI trả về kế hoạch JSON, bot kiểm tra trước rồi hiển thị Preview. Chỉ nút XÁC NHẬN mới thực thi; HỦY không thay đổi server.
- Tạo category, text, voice, announcement, forum, stage; tạo role; đổi tên; chỉnh topic; permission overwrite Allow/Deny/Inherit.
- Chặn thao tác xóa nếu prompt ban đầu không yêu cầu xóa rõ ràng. Không cấp Administrator cho role thường.
- SQLite lưu riêng theo user/server. Không ghi key vào log hoặc tin nhắn.

## Yêu cầu
- Python 3.11+
- Discord Application/Bot token.
- Gemini API Key do từng người dùng tự lấy từ Google AI Studio: https://aistudio.google.com/app/apikey

## Cài đặt local/VPS
1. Clone repository.
2. Cài Python 3.11 trở lên.
3. Chạy `python -m venv .venv`, kích hoạt môi trường ảo.
4. Chạy `pip install -r requirements.txt`.
5. Sao chép `.env.example` thành `.env`, điền DISCORD_TOKEN.
6. Chạy `python bot.py`.

Chỉ DISCORD_TOKEN cần được chủ bot cấu hình. Không có Gemini key dùng chung.

## Discord Developer Portal
1. Tạo Application và Bot.
2. Bật Server Members Intent không bắt buộc; bot dùng default intents.
3. Invite bot với scopes `bot` và `applications.commands`.
4. Cấp quyền tối thiểu: View Channels, Manage Channels, Manage Roles, Send Messages, Embed Links, Read Message History. Bot phải có role cao hơn các role nó cần quản lý.
5. Thêm bot vào server. Dùng /apikey set để mỗi người tự nhập key.

## Railway
- Tạo project từ GitHub repository.
- Start command: `python bot.py`.
- Thêm biến môi trường DISCORD_TOKEN.
- Gắn persistent volume và đặt DATABASE_PATH=/data/builder.sqlite3 để không mất key sau deploy/restart.
- Không cần biến Gemini API Key.

## Render
- Tạo Background Worker từ repository.
- Build command: `pip install -r requirements.txt`.
- Start command: `python bot.py`.
- Thêm DISCORD_TOKEN.
- Dùng persistent disk và DATABASE_PATH=/var/data/builder.sqlite3 để lưu SQLite bền vững. Gói hosting cần hỗ trợ disk.

## GitHub Actions
Có workflow chạy bot thủ công. Thêm repository secret DISCORD_TOKEN, sau đó vào Actions → Start Bot → Run workflow. GitHub-hosted runner có giới hạn thời gian; không phù hợp chạy bot 24/7.

## Lệnh và quy trình
1. /apikey set để lưu key cá nhân.
2. /apikey test để kiểm tra.
3. Dùng /build hoặc các lệnh chuyên biệt.
4. Đọc Preview; xác nhận bằng nút XÁC NHẬN hoặc hủy.
5. Bot báo kết quả từng thao tác.

## Lưu ý an toàn và giới hạn
- Không gửi API Key vào chat thường; chỉ nhập trong Modal ephemeral.
- SQLite nên nằm trên persistent storage và được backup an toàn.
- API Key được mã hóa bằng khóa suy ra từ Discord token hoặc GEMINI_KEY_ENCRYPTION_SECRET. Nếu thay secret, dữ liệu cũ không giải mã được.
- Discord giới hạn số lượng channel/role và rate limit; thao tác chạy tuần tự, Discord.py xử lý rate limit.
- Gemini quota miễn phí phụ thuộc chính sách và hạn mức hiện hành của Google; bot không đảm bảo quota luôn miễn phí hoặc luôn có sẵn.
- Các lệnh role/permission cần Manage Roles. Discord không cho bot chỉnh role cao hơn role cao nhất của bot.
- /server preview và /server apply là hướng dẫn; bản Preview được tạo ngay trong lệnh AI và có nút xác nhận gắn với đúng user.
- Chạy một instance bot trên cùng SQLite database; không dùng chung file SQLite qua nhiều máy.
- Đây là bản triển khai ban đầu. Cần chạy thử trên server thử nghiệm trước khi cấp quyền rộng cho bot.

## Kiểm thử
Chạy `python -m compileall bot.py src` để kiểm tra cú pháp Python. Sau đó khởi động bot và thử /apikey set/test, /build, tạo channel/role, permission và nút xác nhận trên server thử nghiệm.
