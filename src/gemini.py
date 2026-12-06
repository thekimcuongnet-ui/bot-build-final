import json, asyncio
from google import genai
from google.genai import types
MODEL="gemini-3.8-flash"
INSTRUCTIONS="""Bạn là AI chuyên build, thiết kế và chỉnh sửa Discord server. Chỉ trả JSON {"summary":"...","operations":[...]}.
Operation hợp lệ:
{"type":"create_category","name":"..."}
{"type":"create_channel","name":"...","kind":"text|voice|announcement|forum|stage","category":"... hoặc null","topic":"..."}
{"type":"rename_channel","channel_id":123,"name":"..."}
{"type":"edit_channel","channel_id":123,"topic":"..."}
{"type":"create_role","name":"...","color":"#RRGGBB","hoist":false,"mentionable":false}
{"type":"rename_role","role_id":123,"name":"..."}
{"type":"set_permissions","target":"@everyone hoặc tên role","channel":"tên kênh/category","permissions":{"view_channel":"allow|deny|inherit","send_messages":"allow|deny|inherit","read_message_history":"allow|deny|inherit","connect":"allow|deny|inherit","speak":"allow|deny|inherit"}}
{"type":"delete_channel","channel_id":123}
{"type":"delete_role","role_id":123}
Không bịa ID. Chỉ đề xuất xóa khi người dùng yêu cầu xóa rõ ràng. Không cấp Administrator cho role thường. Không làm mất quyền chủ server/bot. Giữ nguyên tiếng Việt và dấu. Không tạo trùng. Không trả markdown.
"""
class GeminiError(Exception): pass
async def plan(key,prompt,snapshot):
    try:
        client=genai.Client(api_key=key, http_options=types.HttpOptions(timeout=60000))
        result=await asyncio.wait_for(client.aio.models.generate_content(model=MODEL,contents=json.dumps({"request":prompt,"server":snapshot},ensure_ascii=False),config=types.GenerateContentConfig(system_instruction=INSTRUCTIONS,response_mime_type="application/json",temperature=0.2,max_output_tokens=8192,thinking_config=types.ThinkingConfig(thinking_level="LOW"))),timeout=70)
        data=json.loads(result.text or "")
        if not isinstance(data,dict) or not isinstance(data.get("operations"),list): raise GeminiError("Gemini trả về kế hoạch sai định dạng.")
        return data
    except GeminiError: raise
    except asyncio.TimeoutError: raise GeminiError("Gemini xử lý quá 70 giây nên bot đã dừng chờ. Thử yêu cầu ngắn hơn hoặc kiểm tra trạng thái/quota API.") from None
    except Exception as e:
        msg=str(e).lower()
        if any(x in msg for x in ["429","quota","resource_exhausted","rate limit"]): raise GeminiError("Đã hết quota hoặc vượt RPM Gemini. Hãy đợi rồi thử lại; bot không đổi model.") from None
        if any(x in msg for x in ["invalid api key","api_key_invalid","401"]): raise GeminiError("API Key không hợp lệ hoặc đã bị thu hồi. Hãy tạo key mới trong Google AI Studio rồi cập nhật GEMINI_API_KEY trong Secrets/hosting.") from None
        if "403" in msg or "permission_denied" in msg or "free tier" in msg:
            raise GeminiError("Google từ chối quyền gọi API (403). Kiểm tra dự án có Gemini API Free Tier hay không, key có thuộc đúng project và API key restrictions có cho phép Generative Language API không. Tạo key mới không khắc phục được nếu project không đủ điều kiện Free Tier.") from None
        if "404" in msg or "not_found" in msg or "not found" in msg:
            raise GeminiError("Google không tìm thấy model gemini-3.8-flash cho project/key này (404). Kiểm tra model có được hỗ trợ trong AI Studio và project đang dùng Gemini Developer API.") from None
        if "400" in msg or "invalid_argument" in msg:
            raise GeminiError("Google từ chối yêu cầu (400). Có thể model hoặc cấu hình request không tương thích. Kiểm tra lại model gemini-3.8-flash và thử /apikey test.") from None
        if "connection" in msg or "timeout" in msg: raise GeminiError("Lỗi kết nối Gemini. Thử lại sau.") from None
        raise GeminiError("Gemini gặp lỗi không xác định. Kiểm tra log máy chủ để xem mã HTTP; không chia sẻ API Key.") from None
async def check_key(key):
    try:
        c=genai.Client(api_key=key, http_options=types.HttpOptions(timeout=20000))
        r=await asyncio.wait_for(c.aio.models.generate_content(model=MODEL,contents="Reply exactly OK",config=types.GenerateContentConfig(max_output_tokens=16,thinking_config=types.ThinkingConfig(thinking_level="LOW"))),timeout=25)
        return bool(r.text and "OK" in r.text.upper())
    except asyncio.TimeoutError: raise GeminiError("Kiểm tra Gemini quá 25 giây không có phản hồi. Thử lại sau.") from None
    except Exception as e:
        msg=str(e).lower()
        if "429" in msg or "quota" in msg: raise GeminiError("Key có thể chạm quota/RPM. Thử lại sau.") from None
        if "401" in msg or "invalid api key" in msg: raise GeminiError("API Key không hợp lệ hoặc đã bị thu hồi. Tạo key mới rồi cập nhật GEMINI_API_KEY trong Secrets/hosting.") from None
        if "403" in msg or "permission_denied" in msg or "free tier" in msg: raise GeminiError("Google từ chối quyền API (403). Kiểm tra Free Tier của project, đúng project chứa key và API key restrictions.") from None
        if "404" in msg or "not_found" in msg or "not found" in msg: raise GeminiError("Không tìm thấy model gemini-3.8-flash (404) cho project/key này.") from None
        if "400" in msg or "invalid_argument" in msg: raise GeminiError("Yêu cầu Gemini không hợp lệ (400). Kiểm tra model gemini-3.8-flash và cấu hình API.") from None
        raise GeminiError("Không thể kết nối Gemini để kiểm tra key.") from None
