import io
import re
import discord
from discord import app_commands

CHAT_BLOCKED_FOR_EVERYONE = {
    "send_messages", "send_messages_in_threads",
    "create_public_threads", "create_private_threads",
}
VALID_PERMISSIONS = set(discord.Permissions.VALID_FLAGS)


def ordered_channels(guild):
    return sorted(guild.channels, key=lambda c: (c.position, c.id))


def can_manage_channels(interaction):
    p = interaction.user.guild_permissions
    return bool(p.manage_channels or p.administrator)


def can_manage_roles(interaction):
    p = interaction.user.guild_permissions
    return bool(p.manage_roles or p.administrator)


def bot_can_manage_roles(guild):
    me = guild.me
    return bool(me and (me.guild_permissions.manage_roles or me.guild_permissions.administrator))


async def send_chunks(interaction, lines, header=""):
    chunks, current = [], header
    for line in lines:
        addition = line + "\n"
        if len(current) + len(addition) > 1850 and current:
            chunks.append(current.rstrip())
            current = ""
        current += addition
    if current:
        chunks.append(current.rstrip())
    if not chunks:
        chunks = ["Không có dữ liệu."]
    await interaction.response.send_message(chunks[0], ephemeral=True)
    for chunk in chunks[1:]:
        await interaction.followup.send(chunk, ephemeral=True)


class ConfirmActionView(discord.ui.View):
    def __init__(self, owner_id, guild_id, action, description):
        super().__init__(timeout=180)
        self.owner_id = owner_id
        self.guild_id = guild_id
        self.action = action
        self.description = description
        self.done = False

    async def interaction_check(self, interaction):
        if interaction.user.id != self.owner_id or interaction.guild_id != self.guild_id:
            await interaction.response.send_message("Chỉ người tạo bản xem trước trong server này được xác nhận.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="XÁC NHẬN", style=discord.ButtonStyle.success, emoji="✅")
    async def confirm(self, interaction, button):
        if self.done:
            await interaction.response.send_message("Thao tác đã được xử lý.", ephemeral=True)
            return
        self.done = True
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content="Đang áp dụng thay đổi...", view=self)
        result = await self.action(interaction)
        await interaction.followup.send(result[:1900], ephemeral=True)

    @discord.ui.button(label="HỦY", style=discord.ButtonStyle.secondary, emoji="✖️")
    async def cancel(self, interaction, button):
        self.done = True
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content="Đã hủy. Server không bị thay đổi.", view=self)


def resolve_role(guild, raw):
    token = raw.strip()
    mention = re.fullmatch(r"<@&(\d+)>", token)
    if mention:
        return guild.get_role(int(mention.group(1)))
    if token.isdigit():
        return guild.get_role(int(token))
    if token.casefold() in {"@everyone", "everyone"}:
        return guild.default_role
    wanted = token[1:] if token.startswith("@") else token
    matches = [r for r in guild.roles if r.name.casefold() == wanted.casefold()]
    return matches[0] if len(matches) == 1 else None


def parse_permissions(raw):
    changes = {}
    aliases = {
        "xem_kênh": "view_channel", "xem_kenh": "view_channel",
        "gửi_tin_nhắn": "send_messages", "gui_tin_nhan": "send_messages",
        "đọc_lịch_sử_chat": "read_message_history", "doc_lich_su_chat": "read_message_history",
        "view": "view_channel", "chat": "send_messages", "history": "read_message_history",
    }
    values = {
        "cho phép": "allow", "cho_phep": "allow", "cho": "allow", "allow": "allow",
        "từ chối": "deny", "tu_choi": "deny", "cấm": "deny", "cam": "deny", "deny": "deny",
        "trung lập": "inherit", "trung_lap": "inherit", "inherit": "inherit", "/": "inherit",
    }
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        sep = "=" if "=" in part else ":"
        if sep not in part:
            raise ValueError(f"Thiếu dấu = hoặc : trong '{part}'")
        perm, value = [x.strip() for x in part.split(sep, 1)]
        perm = aliases.get(perm.casefold(), perm.casefold())
        value = values.get(value.casefold(), value.casefold())
        if perm not in VALID_PERMISSIONS:
            raise ValueError(f"Quyền không hợp lệ: {perm}")
        if value not in {"allow", "deny", "inherit"}:
            raise ValueError(f"Giá trị phải là allow/deny/inherit: {value}")
        changes[perm] = {"allow": True, "deny": False, "inherit": None}[value]
    if not changes:
        raise ValueError("Chưa khai báo quyền.")
    return changes


def install(bot):
    @bot.tree.command(name="editserver", description="Kiểm tra trạng thái công cụ chỉnh sửa server")
    async def editserver(interaction: discord.Interaction):
        if not interaction.guild or not can_manage_channels(interaction):
            await interaction.response.send_message("Dùng trong server và cần quyền Quản lý kênh.", ephemeral=True)
            return
        await interaction.response.send_message("EDIT-SERVER tools đang hoạt động.", ephemeral=True)

    @bot.tree.command(name="scanner", description="Quét toàn bộ kênh theo số thứ tự để đổi tên hàng loạt")
    async def scanner(interaction: discord.Interaction):
        if not interaction.guild or not can_manage_channels(interaction):
            await interaction.response.send_message("Bạn cần quyền Quản lý kênh.", ephemeral=True)
            return
        channels = ordered_channels(interaction.guild)
        lines = [f"{i:02d}. #{c.name} | ID: {c.id} | Loại: {c.type}" for i, c in enumerate(channels, 1)]
        await send_chunks(interaction, lines, "DANH SÁCH KÊNH ĐÃ QUÉT\nDùng /import và nhập: 01. Đổi thành: ten-kenh-moi\n\n")

    class ImportChannelsModal(discord.ui.Modal, title="Import tên kênh"):
        changes = discord.ui.TextInput(
            label="Danh sách đổi tên theo số thứ tự", style=discord.TextStyle.paragraph,
            placeholder="01. Đổi thành: ten-kenh-moi\n02. Đổi thành: ten-kenh-khac",
            required=True, max_length=4000,
        )

        async def on_submit(self, interaction):
            if not interaction.guild or not can_manage_channels(interaction):
                await interaction.response.send_message("Bạn không có quyền.", ephemeral=True)
                return
            channels = ordered_channels(interaction.guild)
            parsed, errors, seen = [], [], set()
            patterns = [
                re.compile(r"^\s*(\d{1,3})\s*[.)]\s*(?:Đổi\s+thành\s*:\s*|=>\s*)(.*?)\s*$", re.I),
                re.compile(r"^\s*(\d{1,3})\s*=>\s*(.*?)\s*$"),
            ]
            for line_no, raw in enumerate(str(self.changes).splitlines(), 1):
                line = raw.strip()
                if not line:
                    continue
                match = next((p.match(line) for p in patterns if p.match(line)), None)
                if not match:
                    errors.append(f"Dòng {line_no}: định dạng không hợp lệ.")
                    continue
                index, name = int(match.group(1)), match.group(2).strip()
                if index < 1 or index > len(channels):
                    errors.append(f"Dòng {line_no}: số kênh {index} không tồn tại.")
                elif index in seen:
                    errors.append(f"Dòng {line_no}: số thứ tự {index} bị lặp.")
                elif not name or len(name) > 100:
                    errors.append(f"Dòng {line_no}: tên rỗng hoặc dài hơn 100 ký tự.")
                else:
                    seen.add(index)
                    parsed.append((channels[index - 1], name, index))
            if not parsed:
                await interaction.response.send_message(("Không có dòng hợp lệ.\n" + "\n".join(errors[:12]))[:1900], ephemeral=True)
                return
            preview = "\n".join(f"{i:02d}. #{channel.name} → #{name}" for channel, name, i in parsed)
            async def apply_names(confirm_interaction):
                ok, failed = [], []
                for channel, name, index in parsed:
                    try:
                        await channel.edit(name=name, reason=f"Bulk rename requested by {confirm_interaction.user}")
                        ok.append(f"{index:02d}. #{name}")
                    except discord.HTTPException as exc:
                        failed.append(f"{index:02d}. #{channel.name}: {exc}")
                report = [f"Đổi tên thành công {len(ok)}/{len(parsed)} kênh."]
                report += ok[:15]
                if failed:
                    report += ["Lỗi:"] + failed[:8]
                if errors:
                    report += ["Dòng bị bỏ qua:"] + errors[:8]
                return "\n".join(report)
            view = ConfirmActionView(interaction.user.id, interaction.guild_id, apply_names, preview)
            await interaction.response.send_message(
                f"**XEM TRƯỚC ĐỔI TÊN — CHƯA THAY ĐỔI SERVER**\n{preview[:1400]}\n\nXác nhận để đổi tên.",
                view=view, ephemeral=True,
            )

    @bot.tree.command(name="import", description="Nhập danh sách và đổi tên hàng loạt kênh")
    async def import_channels(interaction: discord.Interaction):
        if not interaction.guild or not can_manage_channels(interaction):
            await interaction.response.send_message("Bạn cần quyền Quản lý kênh.", ephemeral=True)
            return
        await interaction.response.send_modal(ImportChannelsModal())

    @bot.tree.command(name="scanner_roles", description="Quét role kèm ID và mention")
    async def scanner_roles(interaction: discord.Interaction):
        if not interaction.guild or not can_manage_roles(interaction):
            await interaction.response.send_message("Bạn cần quyền Quản lý vai trò.", ephemeral=True)
            return
        roles = sorted(interaction.guild.roles, key=lambda r: (r.position, r.id), reverse=True)
        lines = [f"{i:02d}. ID: {r.id} | Tên: {'@everyone' if r.is_default() else r.name} | Mention: <@&{r.id}>" for i, r in enumerate(roles, 1)]
        await send_chunks(interaction, lines, "DANH SÁCH ROLE ĐÃ QUÉT\nCó thể dùng tên, ID hoặc mention khi import.\n\n")

    @bot.tree.command(name="scanner_role_channel", description="Xuất TXT danh sách quyền role trên từng kênh")
    async def scanner_role_channel(interaction: discord.Interaction):
        if not interaction.guild or not can_manage_roles(interaction):
            await interaction.response.send_message("Bạn cần quyền Quản lý vai trò.", ephemeral=True)
            return
        guild = interaction.guild
        channels = ordered_channels(guild)
        lines = [
            "# ROLE-CHANNEL PERMISSIONS v1",
            "# Format: channel_id | channel_name | role_id | role_name | permission=allow/deny/inherit,...",
            "# ID la khoa; khong sua channel_id va role_id.",
            "# Them dong moi de them quy tac. @everyone khong duoc cap quyen chat.",
            "",
            "# ROLES",
        ]
        for role in sorted(guild.roles, key=lambda r: (r.position, r.id), reverse=True):
            lines.append(f"# ROLE | {role.id} | {role.name.replace('|', '¦')}")
        lines += ["", "# CHANNELS"]
        for channel in channels:
            lines.append(f"# CHANNEL | {channel.id} | {channel.name.replace('|', '¦')}")
        lines += ["", "# EXISTING ROLE OVERWRITES"]
        count = 0
        for channel in channels:
            for target, overwrite in channel.overwrites.items():
                if not isinstance(target, discord.Role):
                    continue
                settings = [f"{name}={'allow' if value is True else 'deny' if value is False else 'inherit'}" for name, value in overwrite if value is not None]
                if settings:
                    lines.append(f"{channel.id} | {channel.name} | {target.id} | {target.name} | " + ",".join(settings))
                    count += 1
        if not count:
            lines.append("# No role overwrites found.")
        payload = "\n".join(lines) + "\n"
        file = discord.File(io.BytesIO(payload.encode("utf-8")), filename="role-channel-permissions.txt")
        await interaction.response.send_message(
            f"Đã quét {len(channels)} kênh, {len(guild.roles)} role và {count} dòng quyền. Tải TXT, chỉnh sửa rồi dùng /import_role_channel.",
            file=file, ephemeral=True,
        )

    class ImportRoleChannelModal(discord.ui.Modal, title="Import quyền role - kênh"):
        changes = discord.ui.TextInput(
            label="Dán cấu hình quyền", style=discord.TextStyle.paragraph,
            placeholder="all: @everyone = view_channel: deny, send_messages: deny\nNgoại trừ: 01",
            required=True, max_length=4000,
        )

        async def on_submit(self, interaction):
            guild = interaction.guild
            if not guild or not can_manage_roles(interaction) or not bot_can_manage_roles(guild):
                await interaction.response.send_message("Bạn hoặc bot thiếu quyền Quản lý vai trò.", ephemeral=True)
                return
            channels = ordered_channels(guild)
            rules, errors, last_all = [], [], None
            for line_no, raw in enumerate(str(self.changes).splitlines(), 1):
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                exc = re.match(r"^ngoại\s*trừ\s*:\s*(.*)$", line, re.I)
                if exc:
                    if last_all is None:
                        errors.append(f"Dòng {line_no}: Ngoại trừ phải theo sau all:.")
                        continue
                    for token in re.split(r"[,;]", exc.group(1)):
                        token = token.strip()
                        if not token.isdigit() or not 1 <= int(token) <= len(channels):
                            errors.append(f"Dòng {line_no}: số kênh ngoại trừ '{token}' không hợp lệ.")
                        else:
                            last_all["excluded"].add(int(token))
                    continue
                m = re.match(r"^all\s*:\s*(.+?)\s*=\s*(.+)$", line, re.I)
                if m:
                    rule = {"line": line_no, "role": m.group(1), "raw": m.group(2), "indices": set(range(1, len(channels)+1)), "excluded": set()}
                    rules.append(rule)
                    last_all = rule
                    continue
                last_all = None
                m = re.match(r"^(\d{1,3})\s*[.)]\s*(.+?)\s*=\s*(.+)$", line)
                if not m:
                    errors.append(f"Dòng {line_no}: dùng all: @role = permission: allow hoặc 01. @role = ...")
                    continue
                index = int(m.group(1))
                if not 1 <= index <= len(channels):
                    errors.append(f"Dòng {line_no}: số kênh {index} không tồn tại.")
                    continue
                rules.append({"line": line_no, "role": m.group(2), "raw": m.group(3), "indices": {index}, "excluded": set()})
            operations = {}
            for rule in rules:
                role = resolve_role(guild, rule["role"])
                if role is None:
                    errors.append(f"Dòng {rule['line']}: không tìm thấy role '{rule['role']}' hoặc tên bị trùng; dùng ID/mention.")
                    continue
                try:
                    changes = parse_permissions(rule["raw"])
                except ValueError as exc:
                    errors.append(f"Dòng {rule['line']}: {exc}")
                    continue
                if role.is_default() and any(k in CHAT_BLOCKED_FOR_EVERYONE and v is True for k, v in changes.items()):
                    errors.append(f"Dòng {rule['line']}: chặn cấp quyền chat cho @everyone.")
                    continue
                for index in rule["indices"] - rule["excluded"]:
                    channel = channels[index - 1]
                    key = (channel.id, role.id)
                    if key not in operations:
                        operations[key] = [channel, role, {}]
                    operations[key][2].update(changes)
            if not operations:
                await interaction.response.send_message(("Không có cấu hình hợp lệ.\n" + "\n".join(errors[:10]))[:1900], ephemeral=True)
                return
            preview_lines = []
            for channel, role, changes in list(operations.values())[:22]:
                preview_lines.append(f"#{channel.name} / @{role.name}: " + ", ".join(f"{k}={'allow' if v is True else 'deny' if v is False else 'inherit'}" for k, v in changes.items()))
            preview = "\n".join(preview_lines)
            async def apply_permissions(confirm_interaction):
                success, failed = 0, []
                for channel, role, changes in operations.values():
                    try:
                        overwrite = channel.overwrites_for(role)
                        # Import defines a complete overwrite: unspecified permissions become inherit.
                        for permission in VALID_PERMISSIONS:
                            setattr(overwrite, permission, None)
                        for permission, value in changes.items():
                            setattr(overwrite, permission, value)
                        await channel.set_permissions(role, overwrite=None if overwrite.is_empty() else overwrite, reason=f"Role-channel import by {confirm_interaction.user}")
                        success += 1
                    except (discord.Forbidden, discord.HTTPException, TypeError, ValueError) as exc:
                        failed.append(f"#{channel.name}/{role.name}: {exc}")
                report = [f"Đã áp dụng {success}/{len(operations)} cấu hình kênh-role."]
                report.append("Quyền không ghi trong dòng import được đặt về inherit. Kênh Ngoại trừ được giữ nguyên.")
                if errors:
                    report += ["Dòng bị bỏ qua:"] + errors[:8]
                if failed:
                    report += ["Không áp dụng được:"] + failed[:8]
                return "\n".join(report)
            view = ConfirmActionView(interaction.user.id, interaction.guild_id, apply_permissions, preview)
            await interaction.response.send_message(
                f"**XEM TRƯỚC IMPORT QUYỀN — CHƯA THAY ĐỔI SERVER**\n{preview[:1300]}\n\nTổng cấu hình: {len(operations)}. Xác nhận để áp dụng.",
                view=view, ephemeral=True,
            )

    @bot.tree.command(name="import_role_channel", description="Import quyền role cho toàn bộ hoặc từng kênh")
    async def import_role_channel(interaction: discord.Interaction):
        if not interaction.guild or not can_manage_roles(interaction):
            await interaction.response.send_message("Bạn cần quyền Quản lý vai trò.", ephemeral=True)
            return
        await interaction.response.send_modal(ImportRoleChannelModal())

    class ResetRoleConfirm(discord.ui.View):
        def __init__(self, owner_id, guild_id):
            super().__init__(timeout=60)
            self.owner_id, self.guild_id = owner_id, guild_id

        async def interaction_check(self, interaction):
            if interaction.user.id != self.owner_id or interaction.guild_id != self.guild_id:
                await interaction.response.send_message("Chỉ người đã mở xác nhận được dùng nút này.", ephemeral=True)
                return False
            return True

        @discord.ui.button(label="Xác nhận reset quyền", style=discord.ButtonStyle.danger, emoji="🧹")
        async def confirm_reset(self, interaction, button):
            if not can_manage_roles(interaction) or not bot_can_manage_roles(interaction.guild):
                await interaction.response.send_message("Thiếu quyền Quản lý vai trò.", ephemeral=True)
                return
            await interaction.response.defer(ephemeral=True, thinking=True)
            removed, inherited, failed = 0, 0, []
            for channel in ordered_channels(interaction.guild):
                if not isinstance(channel, discord.CategoryChannel) and getattr(channel, "permissions_synced", False):
                    inherited += 1
                    continue
                for target in list(channel.overwrites.keys()):
                    if isinstance(target, discord.Role):
                        try:
                            await channel.set_permissions(target, overwrite=None, reason=f"Role overwrite reset by {interaction.user}")
                            removed += 1
                        except (discord.Forbidden, discord.HTTPException) as exc:
                            failed.append(f"#{channel.name}/{target.name}: {exc}")
            for child in self.children:
                child.disabled = True
            await interaction.edit_original_response(view=self)
            report = [f"Đã xóa {removed} ghi đè role. {inherited} kênh đồng bộ sẽ kế thừa quyền từ category."]
            report.append("Ghi đè quyền theo thành viên được giữ nguyên.")
            if failed:
                report += ["Lỗi:"] + failed[:10]
            await interaction.followup.send("\n".join(report)[:1900], ephemeral=True)

        @discord.ui.button(label="Hủy", style=discord.ButtonStyle.secondary)
        async def cancel_reset(self, interaction, button):
            for child in self.children:
                child.disabled = True
            await interaction.response.edit_message(content="Đã hủy. Không có quyền nào bị thay đổi.", view=self)

    @bot.tree.command(name="reset_role_channel", description="Xóa ghi đè quyền của tất cả role trên mọi kênh")
    async def reset_role_channel(interaction: discord.Interaction):
        if not interaction.guild or not can_manage_roles(interaction) or not bot_can_manage_roles(interaction.guild):
            await interaction.response.send_message("Bạn hoặc bot thiếu quyền Quản lý vai trò.", ephemeral=True)
            return
        await interaction.response.send_message(
            "⚠️ **Reset toàn bộ ghi đè quyền role?** Thao tác xóa overwrite của role (bao gồm @everyone) trên category/kênh. Quyền thành viên riêng lẻ được giữ nguyên. Đây là thao tác khó hoàn tác; hãy scanner_role_channel trước nếu cần sao lưu.",
            view=ResetRoleConfirm(interaction.user.id, interaction.guild_id), ephemeral=True,
        )
