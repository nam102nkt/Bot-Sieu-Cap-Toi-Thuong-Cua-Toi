import discord

from rooms import ROOM_TYPES, build_confirm_embed, build_panel_embed


class RoomPanelView(discord.ui.View):
    """Persistent main panel. The dropdown is reset after every selection."""

    def __init__(self, manager):
        super().__init__(timeout=None)
        self.manager = manager
        self.add_item(RoomTypeSelect(manager))


class RoomTypeSelect(discord.ui.Select):
    def __init__(self, manager):
        self.manager = manager
        options = [
            discord.SelectOption(
                label=config["label"],
                value=key,
                emoji=config["emoji"],
                description=config["description"][:100],
            )
            for key, config in ROOM_TYPES.items()
        ]
        super().__init__(
            placeholder="Chọn loại phòng muốn tạo...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="private_room:type_select",
        )

    async def callback(self, interaction: discord.Interaction):
        room_type = self.values[0]

        # Dùng chính response của interaction để sửa message gốc.
        # Đây là cách đáng tin cậy nhất để Discord nhận được component mới
        # và bỏ trạng thái lựa chọn hiện tại khỏi dropdown.
        try:
            await interaction.response.edit_message(
                embed=build_panel_embed(),
                view=RoomPanelView(self.manager),
            )
        except discord.HTTPException as error:
            print(f"[ERROR] Could not reset room panel: {error}")
            return

        # Sau khi menu chính đã reset, gửi phần xác nhận riêng cho người chọn.
        try:
            await interaction.followup.send(
                embed=build_confirm_embed(room_type),
                view=CreateRoomView(self.manager, room_type),
                ephemeral=True,
            )
        except discord.HTTPException as error:
            print(f"[ERROR] Could not send room confirmation: {error}")


class CreateRoomView(discord.ui.View):
    def __init__(self, manager, room_type: str):
        super().__init__(timeout=300)
        self.manager = manager
        self.room_type = room_type

    @discord.ui.button(
        label="Tạo phòng",
        emoji="💬",
        style=discord.ButtonStyle.success,
    )
    async def create_room(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        button.disabled = True
        await interaction.response.edit_message(view=self)
        await self.manager.create_room(interaction, self.room_type)


class CloseRoomView(discord.ui.View):
    """Persistent close button. Owner is looked up from SQLite by channel ID."""

    def __init__(self, manager):
        super().__init__(timeout=None)
        self.manager = manager

    @discord.ui.button(
        label="Đóng phòng",
        emoji="🗑️",
        style=discord.ButtonStyle.danger,
        custom_id="private_room:close",
    )
    async def close_room(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await self.manager.close_room_from_interaction(interaction)
