import re
import unicodedata
from typing import Optional

import discord


ROOM_TYPES = {
    "kotoba": {
        "label": "Kotoba",
        "emoji": "🇯🇵",
        "description": "Phòng riêng để sử dụng bot Kotoba.",
        "channel_prefix": "kotoba",
        "guide_title": "🇯🇵 Kotoba — Hướng dẫn sử dụng",
        "guide_description": (
            "Phòng Kotoba riêng của bạn đã được tạo.\n\n"
            "Bot này chỉ tạo và quản lý phòng; các lệnh `k!...` sẽ do bot Kotoba xử lý."
        ),
        "commands": [
            ("📖 Jisho", "`k!jisho <từ>`", "`k!jisho 猫`"),
            ("🔠 Kanji", "`k!kanji <kanji>`", "`k!kanji 水`"),
            ("🖌️ Stroke Order", "`k!strokeorder <kanji>`", "`k!strokeorder 水`"),
            ("📝 Examples", "`k!examples <từ>`", "`k!examples 食べる`"),
            ("🔤 Furigana", "`k!furigana <văn bản>`", "`k!furigana 日本語を勉強しています`"),
            ("🌐 Translate", "`k!translate <văn bản>`", "`k!translate こんにちは`"),
            ("🎴 Random", "`k!random`", None),
            ("🔤 Shiritori", "`k!shiritori`", None),
        ],
    },
}


def get_room_type(room_type: str) -> Optional[dict]:
    return ROOM_TYPES.get(room_type)


def slugify(text: str, max_length: int = 32) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    ascii_text = ascii_text.lower()
    ascii_text = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    return ascii_text[:max_length]


def make_channel_name(room_type: str, member: discord.Member) -> str:
    config = ROOM_TYPES[room_type]
    user_part = slugify(member.display_name) or slugify(member.name) or f"user-{member.id}"
    return f"{config['channel_prefix']}-{user_part}"[:100]


def build_panel_embed() -> discord.Embed:
    embed = discord.Embed(
        title="🎫 Tạo phòng riêng",
        description=(
            "Chọn loại phòng bạn muốn tạo ở danh sách bên dưới.\n\n"
            "Sau khi chọn, bot sẽ hiện nút **Tạo phòng** để bạn xác nhận."
        ),
        color=discord.Color.blurple(),
    )
    for config in ROOM_TYPES.values():
        embed.add_field(
            name=f"{config['emoji']} {config['label']}",
            value=config["description"],
            inline=False,
        )
    embed.set_footer(text="Mỗi người chỉ có thể có số phòng đang mở theo cấu hình của bot.")
    return embed


def build_confirm_embed(room_type: str) -> discord.Embed:
    config = ROOM_TYPES[room_type]
    return discord.Embed(
        title="📋 Xác nhận tạo phòng",
        description=(
            f"Bạn đã chọn **{config['emoji']} {config['label']}**.\n\n"
            f"{config['description']}\n\n"
            "Nhấn **💬 Tạo phòng** để tạo phòng riêng."
        ),
        color=discord.Color.green(),
    )


def build_guide_embed(
    room_type: str,
    owner: discord.Member,
    inactivity_minutes: int,
    kotoba_member: discord.Member,
) -> discord.Embed:
    config = ROOM_TYPES[room_type]
    embed = discord.Embed(
        title=config["guide_title"],
        description=(
            f"Xin chào {owner.mention}!\n\n"
            f"{config['guide_description']}"
        ),
        color=discord.Color.green(),
    )

    for name, command, example in config["commands"]:
        value = command
        if example:
            value += f"\nVí dụ: {example}"
        embed.add_field(name=name, value=value, inline=False)

    embed.add_field(
        name="🗑️ Đóng phòng",
        value=(
            "Dùng `/close` để đóng ngay.\n"
            f"Phòng cũng tự đóng sau **{inactivity_minutes} phút** không có hoạt động."
        ),
        inline=False,
    )
    embed.add_field(
        name="🤖 Bot Kotoba",
        value=f"{kotoba_member.mention} được cấp quyền xem và xử lý lệnh trong phòng này.",
        inline=False,
    )
    embed.set_footer(text="Kotoba Room Manager")
    return embed
