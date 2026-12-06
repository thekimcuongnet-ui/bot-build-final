# Gemini AI Discord Server Builder

Discord bot chuyên BUILD, THIẾT KẾ và CHỈNH SỬA Discord server bằng duy nhất Google Gemini 3.8 Flash.

## Tính năng hiện có
- Một Gemini API Key duy nhất do chủ repo cấu hình qua GitHub Actions Secret GEMINI_API_KEY hoặc biến môi trường GEMINI_API_KEY trên hosting.
- Thành viên không cần và không có lệnh tự nhập/quản lý API Key trong Discord.
- Chỉ gọi model gemini-3.8-flash; không fallback model.
- /build, /edit, /redesign, /organize, /rename-all.
- Bộ công cụ EDIT-SERVER: /editserver, /scanner, /import, /scanner_roles, /scanner_role_channel, /import_role_channel, /reset_role_channel.
- /channel create, edit, delete; /category create; /role setup, edit; /permission setup, edit.
- /server audit, preview, apply; /dashboard; /help.
- AI trả về kế hoạch JSON, bot kiểm tra trước rồi hiển thị Preview. Chỉ nút XÁC NHẬN mới thực thi; HỦY không thay đổi server.
- Tạo category, text, voice, announcement, forum, stage; tạo role; đổi tên; chỉnh topic; permission overwrite Allow/Deny/Inherit.
- /scanner xuất danh sách kênh theo số thứ tự; /import nhận nội dung TXT/văn bản được dán vào Modal và hiển thị xem trước trước khi đổi tên hàng loạt.
- /scanner_roles xuất role kèm ID/mention; /scanner_role_channel xuất file TXT quyền role theo từng kênh.
- /import_role_channel nhập quyền theo toàn bộ kênh hoặc từng kênh, hỗ trợ allow/deny/inherit, ngoại trừ kênh chỉ định; có xem trước và xác nhận.
- /reset_role_channel xóa overwrite role sau xác nhận; overwrite theo thành viên được giữ nguyên.
- Chặn thao tác xóa nếu prompt ban đầu không yêu cầu xóa rõ ràng. Không cấp Administrator cho role thường.

## Yêu cầu
- Python 3.11+
- Discord Application/Bot token.
- Gemini API Key do chủ repo lấy từ Google AI Studio: https://aistudio.google.com/app/apikey

## Cài đặt local/VPS
1. Clone repository.
2. Cài Python 3.11 trở lên.
3. Chạy `python -m venv .venv`, kích hoạt môi trường ảo.
4. Chạy `pip install -r requirements.txt`.
5. Sao chép `.env.example` thành `.env`, điền DISCORD_TOKEN.
6. Chạy `python bot.py`.

Chủ repo cấu hình `GEMINI_API_KEY` một lần trong môi trường hosting. Thành viên không cần nhập key.

## Discord Developer Portal
1. Tạo Application và Bot.
2. Bật Server Members Intent không bắt buộc; bot dùng default intents.
3. Invite bot với scopes `bot` và `applications.commands`.
4. Cấp quyền tối thiểu: View Channels, Manage Channels, Manage Roles, Send Messages, Embed Links, Read Message History. Bot phải có role cao hơn các role nó cần quản lý.
5. Thêm bot vào server. Chủ repo cấu hình GEMINI_API_KEY trong Secrets/hosting; không có lệnh nhập API Key cá nhân trong Discord.

## Railway
- Tạo project từ GitHub repository.
- Start command: `python bot.py`.
- Thêm biến môi trường DISCORD_TOKEN và GEMINI_API_KEY.
- Gắn persistent volume và đặt DATABASE_PATH=/data/builder.sqlite3 để không mất key sau deploy/restart.
- Cấu hình GEMINI_API_KEY trong Environment Variables của hosting.

## Render
- Tạo Background Worker từ repository.
- Build command: `pip install -r requirements.txt`.
- Start command: `python bot.py`.
- Thêm DISCORD_TOKEN.
- Dùng persistent disk và DATABASE_PATH=/var/data/builder.sqlite3 để lưu SQLite bền vững. Gói hosting cần hỗ trợ disk.

## GitHub Actions
Có workflow chạy bot thủ công. Thêm repository secrets DISCORD_TOKEN và GEMINI_API_KEY, sau đó vào Actions → Start Bot → Run workflow. GitHub-hosted runner có giới hạn thời gian; không phù hợp chạy bot 24/7.

## Lệnh và quy trình
1. Chủ repo cấu hình GEMINI_API_KEY trong Secrets/hosting.
2. Dùng /build hoặc các lệnh chuyên biệt.
3. Đọc Preview; xác nhận bằng nút XÁC NHẬN hoặc hủy.
4. Bot báo kết quả từng thao tác.

## Lưu ý an toàn và giới hạn
- Không nhập Gemini API Key trong Discord. Chỉ chủ repo cấu hình GEMINI_API_KEY trong GitHub Actions Secrets hoặc biến môi trường hosting.
- SQLite nên nằm trên persistent storage và được backup an toàn.
- Không commit API Key trực tiếp vào source code hoặc file `.env` lên GitHub. Dùng GitHub Actions Secrets/hosting environment variables.
- Discord giới hạn số lượng channel/role và rate limit; thao tác chạy tuần tự, Discord.py xử lý rate limit.
- Gemini quota miễn phí phụ thuộc chính sách và hạn mức hiện hành của Google; bot không đảm bảo quota luôn miễn phí hoặc luôn có sẵn.
- Các lệnh role/permission cần Manage Roles. Discord không cho bot chỉnh role cao hơn role cao nhất của bot.
- /server preview và /server apply là hướng dẫn; bản Preview được tạo ngay trong lệnh AI và có nút xác nhận gắn với đúng user.
- Chạy một instance bot trên cùng SQLite database; không dùng chung file SQLite qua nhiều máy.
- Đây là bản triển khai ban đầu. Cần chạy thử trên server thử nghiệm trước khi cấp quyền rộng cho bot.

## Kiểm thử
Chạy `python -m compileall bot.py src` để kiểm tra cú pháp Python. Sau đó khởi động bot và thử /build, /edit, /scanner, /import, /scanner_roles, /scanner_role_channel, /import_role_channel, /reset_role_channel trên server thử nghiệm.
