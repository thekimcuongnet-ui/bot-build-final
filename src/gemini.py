import json
from google import genai
from google.genai import types
MODEL="gemini-2.5-flash"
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
        client=genai.Client(api_key=key)
        result=await client.aio.models.generate_content(model=MODEL,contents=json.dumps({"request":prompt,"server":snapshot},ensure_ascii=False),config=types.GenerateContentConfig(system_instruction=INSTRUCTIONS,response_mime_type="application/json",temperature=0.2))
        data=json.loads(result.text or "")
        if not isinstance(data,dict) or not isinstance(data.get("operations"),list): raise GeminiError("Gemini trả về kế hoạch sai định dạng.")
        return data
    except GeminiError: raise
    except Exception as e:
        msg=str(e).lower()
        if any(x in msg for x in ["429","quota","resource_exhausted","rate limit"]): raise GeminiError("Đã hết quota hoặc vượt RPM Gemini. Hãy đợi rồi thử lại; bot không đổi model.") from None
        if any(x in msg for x in ["invalid api key","api_key_invalid","401","403","permission_denied"]): raise GeminiError("API Key không hợp lệ. Dùng /apikey set để thay key.") from None
        if "connection" in msg or "timeout" in msg: raise GeminiError("Lỗi kết nối Gemini. Thử lại sau.") from None
        raise GeminiError("Gemini gặp lỗi. Kiểm tra key và thử lại.") from None
async def check_key(key):
    try:
        c=genai.Client(api_key=key)
        r=await c.aio.models.generate_content(model=MODEL,contents="Reply exactly OK")
        return bool(r.text and "OK" in r.text.upper())
    except Exception as e:
        msg=str(e).lower()
        if "429" in msg or "quota" in msg: raise GeminiError("Key có thể chạm quota/RPM. Thử lại sau.") from None
        if "401" in msg or "invalid api key" in msg: raise GeminiError("API Key không hợp lệ.") from None
        raise GeminiError("Không thể kết nối Gemini để kiểm tra key.") from None
