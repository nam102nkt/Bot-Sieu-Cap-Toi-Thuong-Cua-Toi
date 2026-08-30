import asyncio
import time

import discord
from discord import app_commands
from discord.ext import commands, tasks

from config import (
    DISCORD_TOKEN,
    INACTIVITY_MINUTES,
    KOTOBA_BOT_ID,
    MAX_OPEN_ROOMS_PER_USER,
    PRIVATE_ROOM_CATEGORY_ID,
)
from database import RoomDatabase
from rooms import (
    ROOM_TYPES,
    build_guide_embed,
    build_panel_embed,
    make_channel_name,
)
from views import CloseRoomView, RoomPanelView


REQUIRED_PERMISSIONS = {
    "view_channel": "View Channels",
    "send_messages": "Send Messages",
    "read_message_history": "Read Message History",
    "embed_links": "Embed Links",
    "manage_channels": "Manage Channels",
}


class PrivateRoomBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)
        self.db = RoomDatabase()

    async def setup_hook(self):
        await self.tree.sync()
        self.add_view(RoomPanelView(self))
        self.add_view(CloseRoomView(self))
        self.inactivity_loop.start()
        print("[BOT] Slash commands synced and persistent views registered.")

    async def on_error(self, event_method, *args, **kwargs):
        print(f"[ERROR] Unhandled event error in {event_method}")

    async def find_kotoba(self, guild: discord.Guild):
        member = guild.get_member(KOTOBA_BOT_ID)
        if member:
            return member
        try:
            return await guild.fetch_member(KOTOBA_BOT_ID)
        except (discord.NotFound, discord.HTTPException):
            return None

    def missing_permissions(self, guild: discord.Guild):
        me = guild.me
        if me is None:
            return list(REQUIRED_PERMISSIONS.values())
        return [
            display
            for attr, display in REQUIRED_PERMISSIONS.items()
            if not getattr(me.guild_permissions, attr, False)
        ]

    async def create_room(self, interaction: discord.Interaction, room_type: str):
        guild = interaction.guild
        member = interaction.user
        if guild is None or not isinstance(member, discord.Member):
            await interaction.followup.send("❌ Chức năng này chỉ dùng trong server.", ephemeral=True)
            return

        config = ROOM_TYPES.get(room_type)
        if config is None:
            await interaction.followup.send("❌ Loại phòng không tồn tại.", ephemeral=True)
            return

        missing = self.missing_permissions(guild)
        if missing:
            await interaction.followup.send(
                "❌ Bot đang thiếu quyền: **" + ", ".join(missing) + "**.",
                ephemeral=True,
            )
            return

        existing = []
        for row in self.db.get_rooms_for_owner(guild.id, member.id):
            channel = guild.get_channel(row["channel_id"])
            if channel is not None:
                existing.append(channel)
            else:
                self.db.remove_room(row["channel_id"])

        if len(existing) >= MAX_OPEN_ROOMS_PER_USER:
            links = " ".join(ch.mention for ch in existing)
            await interaction.followup.send(
                f"⚠️ Bạn đã đạt giới hạn **{MAX_OPEN_ROOMS_PER_USER}** phòng đang mở.\n{links}",
                ephemeral=True,
            )
            return

        kotoba = await self.find_kotoba(guild)
        if kotoba is None:
            await interaction.followup.send(
                f"❌ Không tìm thấy bot Kotoba (ID `{KOTOBA_BOT_ID}`) trong server.",
                ephemeral=True,
            )
            return

        category = guild.get_channel(PRIVATE_ROOM_CATEGORY_ID)
        if not isinstance(category, discord.CategoryChannel):
            await interaction.followup.send(
                "❌ PRIVATE_ROOM_CATEGORY_ID không trỏ tới một Category hợp lệ.",
                ephemeral=True,
            )
            return

        channel_name = make_channel_name(room_type, member)
        existing_names = {c.name for c in guild.text_channels}
        base = channel_name
        counter = 2
        while channel_name in existing_names:
            suffix = f"-{counter}"
            channel_name = f"{base[:100-len(suffix)]}{suffix}"
            counter += 1

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            member: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
                embed_links=True,
            ),
            kotoba: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
                embed_links=True,
            ),
        }

        try:
            channel = await guild.create_text_channel(
                name=channel_name,
                category=category,
                overwrites=overwrites,
                reason=f"Private {room_type} room for {member} ({member.id})",
            )
        except discord.Forbidden:
            await interaction.followup.send(
                "❌ Discord từ chối tạo phòng. Hãy kiểm tra `Manage Channels` và quyền của bot trong Category.",
                ephemeral=True,
            )
            return
        except discord.HTTPException as error:
            print(f"[ERROR] create_text_channel: {error}")
            await interaction.followup.send("❌ Không thể tạo phòng lúc này. Vui lòng thử lại.", ephemeral=True)
            return

        self.db.add_room(channel.id, guild.id, member.id, room_type)

        try:
            guide = build_guide_embed(
                room_type,
                member,
                INACTIVITY_MINUTES,
                kotoba,
            )
            await channel.send(content=member.mention, embed=guide, view=CloseRoomView(self))
        except discord.HTTPException as error:
            print(f"[ERROR] Could not send guide: {error}")
            self.db.remove_room(channel.id)
            try:
                await channel.delete(reason="Cleanup after guide message failure")
            except discord.HTTPException:
                pass
            await interaction.followup.send("❌ Phòng đã được dọn dẹp vì không thể gửi hướng dẫn.", ephemeral=True)
            return

        await interaction.followup.send(
            f"✅ Đã tạo phòng **{channel.mention}**.",
            ephemeral=True,
        )
        print(f"[ROOM] Created #{channel.name} owner={member.id} type={room_type}")

    async def close_room(self, channel: discord.TextChannel, reason: str):
        self.db.remove_room(channel.id)
        try:
            await channel.delete(reason=reason)
            print(f"[ROOM] Deleted #{channel.name}: {reason}")
        except discord.NotFound:
            pass
        except discord.Forbidden as error:
            print(f"[ERROR] Cannot delete #{channel.name}: {error}")
        except discord.HTTPException as error:
            print(f"[ERROR] Delete #{channel.name}: {error}")

    async def close_room_from_interaction(self, interaction: discord.Interaction):
        channel = interaction.channel
        if not isinstance(channel, discord.TextChannel):
            await interaction.response.send_message("❌ Đây không phải phòng riêng.", ephemeral=True)
            return

        row = self.db.get_room(channel.id)
        if row is None:
            await interaction.response.send_message("❌ Đây không phải phòng do bot quản lý.", ephemeral=True)
            return

        if interaction.user.id != row["owner_id"]:
            await interaction.response.send_message("❌ Chỉ người tạo phòng mới có thể đóng phòng.", ephemeral=True)
            return

        await interaction.response.send_message("🗑️ Đang đóng phòng...", ephemeral=True)
        await self.close_room(channel, f"Closed by owner {interaction.user} ({interaction.user.id})")

    @tasks.loop(seconds=30)
    async def inactivity_loop(self):
        now = time.time()
        timeout = INACTIVITY_MINUTES * 60
        for row in self.db.get_all_rooms():
            if now - row["last_activity"] < timeout:
                continue
            channel = self.get_channel(row["channel_id"])
            if isinstance(channel, discord.TextChannel):
                await self.close_room(
                    channel,
                    f"Auto-closed after {INACTIVITY_MINUTES} minutes of inactivity",
                )
            else:
                self.db.remove_room(row["channel_id"])

    @inactivity_loop.before_loop
    async def before_inactivity_loop(self):
        await self.wait_until_ready()

    async def restore_panels(self):
        """Restore the saved panel message after a bot restart/reconnect."""
        for row in self.db.get_all_panels():
            guild = self.get_guild(row["guild_id"])
            if guild is None:
                continue

            try:
                channel = await self.fetch_channel(row["channel_id"])
                if not isinstance(channel, discord.TextChannel):
                    self.db.remove_panel(guild.id)
                    continue

                try:
                    message = await channel.fetch_message(row["message_id"])
                    await message.edit(
                        embed=build_panel_embed(),
                        view=RoomPanelView(self),
                    )
                except discord.NotFound:
                    message = await channel.send(
                        embed=build_panel_embed(),
                        view=RoomPanelView(self),
                    )
                    self.db.set_panel(guild.id, channel.id, message.id)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException) as error:
                print(f"[PANEL] Could not restore panel for guild {guild.id}: {error}")

    async def close(self):
        if not self.inactivity_loop.is_done():
            self.inactivity_loop.cancel()
        self.db.close()
        await super().close()


bot = PrivateRoomBot()


@bot.event
async def on_ready():
    print(f"[BOT] Logged in as {bot.user} (ID: {bot.user.id})")
    print(f"[BOT] Servers: {len(bot.guilds)}")
    print(f"[BOT] Inactivity timeout: {INACTIVITY_MINUTES} minutes")
    await bot.restore_panels()


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    if isinstance(message.channel, discord.TextChannel):
        row = bot.db.get_room(message.channel.id)
        if row is not None:
            bot.db.update_activity(message.channel.id)

    await bot.process_commands(message)


@bot.event
async def on_guild_channel_delete(channel: discord.abc.GuildChannel):
    bot.db.remove_room(channel.id)


@bot.tree.command(name="setup", description="Đăng hoặc cập nhật bảng chọn phòng riêng")
@app_commands.checks.has_permissions(manage_guild=True)
async def setup_command(interaction: discord.Interaction):
    if not isinstance(interaction.channel, discord.TextChannel):
        await interaction.response.send_message(
            "❌ Hãy dùng /setup trong một text channel.", ephemeral=True
        )
        return

    existing = bot.db.get_panel(interaction.guild_id) if interaction.guild_id else None

    if existing is not None:
        try:
            channel = await bot.fetch_channel(existing["channel_id"])
            if isinstance(channel, discord.TextChannel):
                try:
                    message = await channel.fetch_message(existing["message_id"])
                    await message.edit(
                        embed=build_panel_embed(),
                        view=RoomPanelView(bot),
                    )
                    await interaction.response.send_message(
                        f"✅ Đã cập nhật menu tại {channel.mention}.", ephemeral=True
                    )
                    return
                except discord.NotFound:
                    pass
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            pass

    message = await interaction.channel.send(
        embed=build_panel_embed(),
        view=RoomPanelView(bot),
    )
    bot.db.set_panel(interaction.guild_id, interaction.channel.id, message.id)

    await interaction.response.send_message(
        "✅ Đã tạo menu phòng riêng. Menu này sẽ được giữ lại và tự khôi phục sau khi bot restart.",
        ephemeral=True,
    )


@bot.tree.command(name="close", description="Đóng phòng riêng hiện tại")
async def close_command(interaction: discord.Interaction):
    await bot.close_room_from_interaction(interaction)


@bot.tree.command(name="roominfo", description="Xem thông tin phòng riêng hiện tại")
async def roominfo_command(interaction: discord.Interaction):
    channel = interaction.channel
    if not isinstance(channel, discord.TextChannel):
        await interaction.response.send_message("❌ Đây không phải text channel.", ephemeral=True)
        return

    row = bot.db.get_room(channel.id)
    if row is None:
        await interaction.response.send_message("❌ Đây không phải phòng do bot quản lý.", ephemeral=True)
        return

    age_minutes = int((time.time() - row["created_at"]) / 60)
    inactive_minutes = int((time.time() - row["last_activity"]) / 60)
    await interaction.response.send_message(
        f"**Loại phòng:** `{row['room_type']}`\n"
        f"**Chủ phòng:** <@{row['owner_id']}>\n"
        f"**Đã mở:** {age_minutes} phút\n"
        f"**Không hoạt động:** {inactive_minutes} phút",
        ephemeral=True,
    )


@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    print(f"[ERROR] App command: {error}")
    if isinstance(error, app_commands.MissingPermissions):
        message = "❌ Bạn cần quyền **Manage Server** để dùng lệnh này."
    else:
        message = "❌ Có lỗi xảy ra. Hãy kiểm tra console của bot."

    try:
        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)
    except discord.HTTPException:
        pass


if __name__ == "__main__":
    try:
        bot.run(DISCORD_TOKEN)
    except discord.LoginFailure:
        print("[FATAL] DISCORD_TOKEN không hợp lệ.")
    except discord.PrivilegedIntentsRequired as error:
        print(f"[FATAL] Cần bật Message Content Intent trong Developer Portal: {error}")
    except discord.HTTPException as error:
        print(f"[FATAL] Discord HTTP error: {error}")
