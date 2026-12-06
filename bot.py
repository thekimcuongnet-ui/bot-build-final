import logging, re
import discord
from discord import app_commands
from discord.ext import commands
from src.config import config
from src.database import db
from src.gemini import plan, check_key, GeminiError
from src.executor import snapshot, validate, describe, apply

logging.basicConfig(level=logging.INFO)
log=logging.getLogger("gemini-server-builder")
intents=discord.Intents.default()
bot=commands.Bot(command_prefix="!",intents=intents)
pending={}

def authorized(interaction):
    if interaction.guild is None: return False
    p=interaction.user.guild_permissions
    return bool(p.manage_guild or p.manage_channels or p.manage_roles or p.administrator)

async def require_key(interaction):
    key=db.get_guild(interaction.guild_id)
    if not key:
        await interaction.followup.send("Server chưa được chủ server thiết lập Gemini API Key. Chủ server hãy dùng /apikey set.",ephemeral=True)
        return None
    return key

class KeyModal(discord.ui.Modal,title="Thiết lập Gemini API Key dùng chung"):
    key=discord.ui.TextInput(label="Gemini API Key",placeholder="Dán API Key từ Google AI Studio",style=discord.TextStyle.short,required=True,max_length=300)
    async def on_submit(self,interaction):
        if interaction.guild is None or interaction.user.id != interaction.guild.owner_id:
            await interaction.response.send_message("Chỉ chủ server mới được thiết lập API Key dùng chung.",ephemeral=True); return
        value=str(self.key).strip()
        if len(value)<20:
            await interaction.response.send_message("API Key có vẻ không hợp lệ. Không lưu key.",ephemeral=True); return
        db.set_guild(interaction.guild_id,value)
        await interaction.response.send_message("Đã lưu API Key dùng chung cho server. Thành viên có quyền dùng lệnh build/edit có thể sử dụng. Key được mã hóa và không hiển thị lại.",ephemeral=True)

class ConfirmView(discord.ui.View):
    def __init__(self,owner,guild_id,ops):
        super().__init__(timeout=180); self.owner=owner; self.guild_id=guild_id; self.ops=ops; self.done=False
    async def interaction_check(self,interaction):
        if interaction.user.id!=self.owner:
            await interaction.response.send_message("Chỉ người tạo bản xem trước mới được xác nhận.",ephemeral=True); return False
        if interaction.guild_id!=self.guild_id:
            await interaction.response.send_message("Server không khớp.",ephemeral=True); return False
        return True
    @discord.ui.button(label="XÁC NHẬN ÁP DỤNG",style=discord.ButtonStyle.success,emoji="✅")
    async def confirm(self,interaction,button):
        if self.done: await interaction.response.send_message("Bản xem trước đã được xử lý.",ephemeral=True); return
        self.done=True
        pending.pop((self.guild_id,self.owner),None)
        for item in self.children: item.disabled=True
        await interaction.response.edit_message(content="Đang thực hiện thay đổi theo thứ tự...",view=self)
        try:
            result=await apply(interaction.guild,self.ops, f"Gemini Server Builder requested by {interaction.user} ({interaction.user.id})")
            body="**Kết quả thực thi**\n"+"\n".join(result)
            await interaction.followup.send(body[:1950],ephemeral=True)
        except Exception:
            log.exception("Apply failed")
            await interaction.followup.send("Có lỗi khi áp dụng. Kiểm tra quyền bot và nhật ký máy chủ.",ephemeral=True)
    @discord.ui.button(label="HỦY",style=discord.ButtonStyle.danger,emoji="✖️")
    async def cancel(self,interaction,button):
        self.done=True
        pending.pop((self.guild_id,self.owner),None)
        for item in self.children: item.disabled=True
        await interaction.response.edit_message(content="Đã hủy. Server không bị thay đổi.",view=self)

async def make_plan(interaction,prompt):
    if not interaction.response.is_done(): await interaction.response.defer(ephemeral=True,thinking=True)
    if not authorized(interaction):
        await interaction.followup.send("Bạn cần quyền Quản lý máy chủ, Quản lý kênh hoặc Quản lý vai trò.",ephemeral=True); return
    key=await require_key(interaction)
    if not key: return
    try:
        await interaction.edit_original_response(content="Đang kết nối Gemini 3.8 Flash và phân tích yêu cầu…")
        data=await plan(key,prompt,snapshot(interaction.guild))
        allow_delete=bool(re.search(r"\b(xóa|xoá|delete|remove)\b",prompt,re.I))
        ops=validate(data["operations"],interaction.guild,allow_delete)
        if not ops:
            await interaction.followup.send("Gemini không đề xuất thay đổi nào.",ephemeral=True); return
        summary=str(data.get("summary","Kế hoạch thay đổi server"))
        pending[(interaction.guild_id,interaction.user.id)]=ops
        view=ConfirmView(interaction.user.id,interaction.guild_id,ops)
        await interaction.followup.send("**BẢN XEM TRƯỚC — CHƯA THAY ĐỔI SERVER**\n"+summary[:500]+"\n\n"+describe(ops)+"\n\nNhấn XÁC NHẬN để thực hiện hoặc HỦY để bỏ qua.",view=view,ephemeral=True)
    except (GeminiError,ValueError) as e:
        await interaction.followup.send(str(e)[:1900],ephemeral=True)
    except Exception:
        log.exception("Plan error")
        await interaction.followup.send("Không tạo được kế hoạch. Kiểm tra log máy chủ để biết lỗi chi tiết; không gửi API Key cho bất kỳ ai.",ephemeral=True)

apikey=app_commands.Group(name="apikey",description="Quản lý Gemini API Key dùng chung cho server")
@apikey.command(name="set",description="Chủ server nhập hoặc thay API Key dùng chung")
async def apikey_set(i:discord.Interaction):
    if not i.guild: await i.response.send_message("Dùng lệnh trong server.",ephemeral=True); return
    if i.user.id != i.guild.owner_id:
        await i.response.send_message("Chỉ chủ server mới được thiết lập hoặc thay API Key dùng chung.",ephemeral=True); return
    await i.response.send_modal(KeyModal())
@apikey.command(name="status",description="Kiểm tra server đã có API Key dùng chung chưa")
async def apikey_status(i):
    if not i.guild: await i.response.send_message("Dùng lệnh trong server.",ephemeral=True); return
    await i.response.send_message("API Key dùng chung: "+("Đã thiết lập." if db.has_guild(i.guild_id) else "Chưa thiết lập. Chủ server dùng /apikey set."),ephemeral=True)
@apikey.command(name="remove",description="Chủ server xóa API Key dùng chung")
async def apikey_remove(i):
    if not i.guild: await i.response.send_message("Dùng lệnh trong server.",ephemeral=True); return
    if i.user.id != i.guild.owner_id:
        await i.response.send_message("Chỉ chủ server mới được xóa API Key dùng chung.",ephemeral=True); return
    db.remove_guild(i.guild_id)
    await i.response.send_message("Đã xóa API Key dùng chung của server.",ephemeral=True)
@apikey.command(name="test",description="Kiểm tra API Key dùng chung với Gemini 3.8 Flash")
async def apikey_test(i):
    if not i.guild: await i.response.send_message("Dùng lệnh trong server.",ephemeral=True); return
    await i.response.defer(ephemeral=True,thinking=True)
    key=db.get_guild(i.guild_id)
    if not key: await i.followup.send("Server chưa có key. Chủ server dùng /apikey set.",ephemeral=True); return
    try:
        ok=await check_key(key); await i.followup.send("Kết nối Gemini 3.8 Flash thành công." if ok else "Gemini không trả lời như mong đợi.",ephemeral=True)
    except GeminiError as e: await i.followup.send(str(e),ephemeral=True)

bot.tree.add_command(apikey)

@app_commands.command(name="build",description="Xây dựng Discord server theo mô tả")
@app_commands.describe(prompt="Mô tả server bạn muốn tạo")
async def build(i,prompt:str): await make_plan(i,"BUILD SERVER: "+prompt)
@app_commands.command(name="edit",description="Chỉnh sửa cấu trúc server hiện tại")
async def edit(i,prompt:str): await make_plan(i,"EDIT SERVER: "+prompt)
@app_commands.command(name="redesign",description="Thiết kế lại giao diện và tên kênh")
async def redesign(i,prompt:str): await make_plan(i,"REDESIGN SERVER: "+prompt)
@app_commands.command(name="organize",description="Sắp xếp category và channel")
async def organize(i,prompt:str): await make_plan(i,"ORGANIZE SERVER: "+prompt)
@app_commands.command(name="rename-all",description="Đổi tên hàng loạt category/channel")
async def rename_all(i,instructions:str): await make_plan(i,"RENAME ALL CHANNELS AND CATEGORIES: "+instructions)

bot.tree.add_command(build); bot.tree.add_command(edit); bot.tree.add_command(redesign); bot.tree.add_command(organize); bot.tree.add_command(rename_all)

channel_group=app_commands.Group(name="channel",description="Tạo, sửa và xóa channel")
@channel_group.command(name="create",description="Tạo channel theo yêu cầu")
async def channel_create(i,name:str,kind:str="text",category:str=""):
    await make_plan(i,f"Tạo channel tên {name}, loại {kind}, trong category {category or 'không có'}.")
@channel_group.command(name="edit",description="Chỉnh sửa channel theo yêu cầu")
async def channel_edit(i,channel_name:str,instructions:str):
    await make_plan(i,f"Chỉnh sửa channel {channel_name}: {instructions}")
@channel_group.command(name="delete",description="Xóa channel sau xác nhận")
async def channel_delete(i,channel_id:str):
    await make_plan(i,f"Xóa channel có ID {channel_id}. Người dùng yêu cầu xóa rõ ràng.")
bot.tree.add_command(channel_group)

category_group=app_commands.Group(name="category",description="Quản lý category")
@category_group.command(name="create",description="Tạo category")
async def category_create(i,name:str): await make_plan(i,"Tạo category tên "+name)
bot.tree.add_command(category_group)

role_group=app_commands.Group(name="role",description="Thiết lập và chỉnh sửa role")
@role_group.command(name="setup",description="Tạo hệ thống role")
async def role_setup(i,instructions:str): await make_plan(i,"Thiết lập hệ thống role: "+instructions)
@role_group.command(name="edit",description="Chỉnh sửa role")
async def role_edit(i,role_name:str,instructions:str): await make_plan(i,f"Chỉnh sửa role {role_name}: {instructions}")
bot.tree.add_command(role_group)

permission_group=app_commands.Group(name="permission",description="Thiết lập quyền channel/role")
@permission_group.command(name="setup",description="Thiết lập hệ thống permission")
async def permission_setup(i,instructions:str): await make_plan(i,"Thiết lập hệ thống permission: "+instructions)
@permission_group.command(name="edit",description="Chỉnh sửa permission")
async def permission_edit(i,instructions:str): await make_plan(i,"Chỉnh sửa permission: "+instructions)
bot.tree.add_command(permission_group)

server_group=app_commands.Group(name="server",description="Kiểm tra, xem trước và áp dụng server")
@server_group.command(name="audit",description="Kiểm tra cấu trúc và quyền server")
async def server_audit(i):
    if not authorized(i): await i.response.send_message("Bạn không có quyền.",ephemeral=True); return
    s=snapshot(i.guild)
    lines=[f"Server: {s['name']}",f"Category/channel: {len(s['channels'])}",f"Role: {len(s['roles'])}"]
    lines += ["Channel không có category: "+str(sum(1 for c in s["channels"] if c["category"] is None))]
    lines += ["Role có Administrator: "+", ".join(r["name"] for r in s["roles"] if i.guild.get_role(r["id"]).permissions.administrator)]
    await i.response.send_message("\n".join(lines),ephemeral=True)
@server_group.command(name="preview",description="Hiển thị hướng dẫn xem trước thay đổi gần nhất")
async def server_preview(i):
    ops=pending.get((i.guild_id,i.user.id))
    if not ops:
        await i.response.send_message("Bạn chưa có kế hoạch đang chờ. Hãy chạy /build, /edit hoặc lệnh AI khác.",ephemeral=True); return
    await i.response.send_message("BẢN XEM TRƯỚC — CHƯA THAY ĐỔI SERVER\n"+describe(ops),view=ConfirmView(i.user.id,i.guild_id,ops),ephemeral=True)
@server_group.command(name="apply",description="Áp dụng kế hoạch đã xem trước")
async def server_apply(i):
    ops=pending.get((i.guild_id,i.user.id))
    if not ops:
        await i.response.send_message("Không có kế hoạch đang chờ. Hãy tạo bằng /build hoặc /edit trước.",ephemeral=True); return
    await i.response.send_message("Xác nhận áp dụng kế hoạch đang chờ?",view=ConfirmView(i.user.id,i.guild_id,ops),ephemeral=True)
bot.tree.add_command(server_group)

@app_commands.command(name="dashboard",description="Bảng điều khiển Gemini Server Builder")
async def dashboard(i):
    if not i.guild: await i.response.send_message("Dùng trong server.",ephemeral=True); return
    embed=discord.Embed(title="Gemini AI Server Builder",description="Công cụ chuyên build, thiết kế và chỉnh sửa Discord server.",color=discord.Color.blurple())
    embed.add_field(name="Model",value="Gemini 3.8 Flash",inline=True)
    embed.add_field(name="API Key dùng chung",value="Đã thiết lập" if db.has_guild(i.guild_id) else "Chưa thiết lập",inline=True)
    embed.add_field(name="Quyền bot",value="Quản lý kênh: "+("Có" if i.guild.me.guild_permissions.manage_channels else "Không")+"\nQuản lý vai trò: "+("Có" if i.guild.me.guild_permissions.manage_roles else "Không"),inline=False)
    await i.response.send_message(embed=embed,ephemeral=True)
bot.tree.add_command(dashboard)

@app_commands.command(name="help",description="Danh sách lệnh Server Builder")
async def help_command(i):
    text="**Gemini AI Discord Server Builder**\n/apikey set, test, status, remove (set/remove chỉ chủ server)\n/build, /edit, /redesign, /organize, /rename-all\n/channel create, edit, delete\n/category create\n/role setup, edit\n/permission setup, edit\n/server audit, preview, apply\n/dashboard\n\nMọi thao tác AI đều có bản xem trước và nút xác nhận."
    await i.response.send_message(text,ephemeral=True)
bot.tree.add_command(help_command)

@bot.event
async def on_ready():
    try:
        if config.dev_guild_ids:
            for gid in config.dev_guild_ids:
                guild_obj=discord.Object(id=gid)
                bot.tree.copy_global_to(guild=guild_obj)
                await bot.tree.sync(guild=guild_obj)
        else:
            await bot.tree.sync()
        log.info("Bot online as %s; slash commands synced.",bot.user)
    except Exception: log.exception("Slash command sync failed")

@bot.tree.error
async def on_app_command_error(interaction,error):
    log.exception("Slash command failed",exc_info=error)
    msg="Đã xảy ra lỗi khi xử lý lệnh."
    if isinstance(error,app_commands.MissingPermissions): msg="Bạn thiếu quyền cần thiết."
    try:
        if interaction.response.is_done(): await interaction.followup.send(msg,ephemeral=True)
        else: await interaction.response.send_message(msg,ephemeral=True)
    except discord.HTTPException: pass

bot.run(config.discord_token)
