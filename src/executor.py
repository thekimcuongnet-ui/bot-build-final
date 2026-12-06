import discord
def snapshot(g):
    return {"guild_id":g.id,"name":g.name,"channels":[{"id":c.id,"name":c.name,"type":str(c.type),"category":c.category.name if c.category else None} for c in sorted(g.channels,key=lambda x:(x.position,x.id))],"roles":[{"id":r.id,"name":r.name,"position":r.position,"managed":r.managed} for r in g.roles]}
def validate(ops,g,allow_delete):
    if not isinstance(ops,list) or not 1<=len(ops)<=80: raise ValueError("Số thao tác phải từ 1 đến 80.")
    valid={"create_category","create_channel","rename_channel","edit_channel","create_role","rename_role","set_permissions","delete_channel","delete_role"}
    cids={c.id for c in g.channels}; rids={r.id for r in g.roles}
    for o in ops:
        if not isinstance(o,dict) or o.get("type") not in valid: raise ValueError("Có thao tác không hỗ trợ.")
        t=o["type"]
        if t.startswith("delete_") and not allow_delete: raise ValueError("AI đề xuất xóa nhưng yêu cầu gốc không yêu cầu xóa. Đã chặn.")
        if t in {"rename_channel","edit_channel","delete_channel"} and int(o.get("channel_id",0)) not in cids: raise ValueError("Channel ID không tồn tại.")
        if t in {"rename_role","delete_role"} and int(o.get("role_id",0)) not in rids: raise ValueError("Role ID không tồn tại.")
        if t in {"create_category","create_channel","create_role","rename_channel","rename_role"}:
            n=str(o.get("name","")).strip()
            if not n or len(n)>100: raise ValueError("Tên không hợp lệ (1–100 ký tự).")
        if t=="create_channel" and o.get("kind") not in {"text","voice","announcement","forum","stage"}: raise ValueError("Loại channel không hợp lệ.")
        if t=="set_permissions":
            if any(v not in {"allow","deny","inherit"} for v in o.get("permissions",{}).values()): raise ValueError("Permission phải là allow/deny/inherit.")
            target=o.get("target","")
            if target.lower() not in {"@everyone","everyone"} and not discord.utils.get(g.roles,name=target): raise ValueError("Không tìm thấy role "+target)
    return ops
def describe(ops):
    names={"create_category":"Tạo category","create_channel":"Tạo channel","rename_channel":"Đổi tên channel","edit_channel":"Sửa channel","create_role":"Tạo role","rename_role":"Đổi tên role","set_permissions":"Thiết lập quyền","delete_channel":"XÓA channel","delete_role":"XÓA role"}
    return "\n".join(f"{i}. {names[o['type']]} — {o.get('name') or o.get('channel') or o.get('target') or o.get('channel_id') or o.get('role_id','')}" for i,o in enumerate(ops,1))[:3800]
async def apply(g,ops,reason):
    out=[]
    for o in ops:
        t=o["type"]
        try:
            if t=="create_category":
                if discord.utils.get(g.categories,name=o["name"]): out.append("Bỏ qua category đã tồn tại: "+o["name"]); continue
                await g.create_category(o["name"],reason=reason)
            elif t=="create_channel":
                cat=discord.utils.get(g.categories,name=o.get("category")) if o.get("category") else None
                if any(c.name==o["name"] and c.category==cat for c in g.channels): out.append("Bỏ qua channel đã tồn tại: "+o["name"]); continue
                k=o["kind"]
                if k=="text": await g.create_text_channel(o["name"],category=cat,topic=o.get("topic") or None,reason=reason)
                elif k=="voice": await g.create_voice_channel(o["name"],category=cat,reason=reason)
                elif k=="announcement": await g.create_text_channel(o["name"],category=cat,news=True,topic=o.get("topic") or None,reason=reason)
                elif k=="forum": await g.create_forum(o["name"],category=cat,topic=o.get("topic") or None,reason=reason)
                else: await g.create_stage_channel(o["name"],category=cat,reason=reason)
            elif t=="rename_channel": await g.get_channel(int(o["channel_id"])).edit(name=o["name"],reason=reason)
            elif t=="edit_channel": await g.get_channel(int(o["channel_id"])).edit(topic=o.get("topic"),reason=reason)
            elif t=="create_role":
                if discord.utils.get(g.roles,name=o["name"]): out.append("Bỏ qua role đã tồn tại: "+o["name"]); continue
                color=discord.Color(int(o.get("color","#000000").lstrip("#"),16))
                await g.create_role(name=o["name"],colour=color,hoist=bool(o.get("hoist",False)),mentionable=bool(o.get("mentionable",False)),reason=reason)
            elif t=="rename_role": await g.get_role(int(o["role_id"])).edit(name=o["name"],reason=reason)
            elif t=="set_permissions":
                target=o["target"]; role=g.default_role if target.lower() in {"@everyone","everyone"} else discord.utils.get(g.roles,name=target)
                ch=discord.utils.get(g.channels,name=o["channel"]) or discord.utils.get(g.categories,name=o["channel"])
                if ch is None: raise ValueError("Không tìm thấy channel/category "+o["channel"])
                ow=ch.overwrites_for(role)
                for p,v in o["permissions"].items():
                    if p not in discord.Permissions.VALID_FLAGS: raise ValueError("Permission không hợp lệ: "+p)
                    setattr(ow,p,{"allow":True,"deny":False,"inherit":None}[v])
                await ch.set_permissions(role,overwrite=None if ow.is_empty() else ow,reason=reason)
            elif t=="delete_channel": await g.get_channel(int(o["channel_id"])).delete(reason=reason)
            elif t=="delete_role":
                role=g.get_role(int(o["role_id"]))
                if role.is_default() or role.managed: raise ValueError("Không thể xóa role mặc định/tích hợp.")
                await role.delete(reason=reason)
            out.append("Thành công: "+t)
        except discord.Forbidden: out.append("Bị từ chối: thiếu quyền hoặc role hierarchy.")
        except Exception as e: out.append("Lỗi "+t+": "+str(e)[:120])
    return out
