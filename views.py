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

        # Bước 1: Sửa lại CHÍNH message chứa dropdown, gắn vào đó 1 view/select
        # HOÀN TOÀN MỚI (không option nào có default=True). Đây là cách đáng
        # tin cậy nhất để Discord vẽ lại dropdown về đúng placeholder ban đầu
        # ("Chọn loại phòng muốn tạo...") ngay sau khi có người chọn — tức là
        # trạng thái mặc định được khôi phục ngay lập tức, không cần đợi tạo
        # phòng xong.
        #
        # Log rõ ràng thành công/thất bại ở đây để có thể kiểm tra trong log
        # Railway xem edit_message() có thật sự chạy được hay không mỗi khi
        # có người chọn dropdown (KHÔNG phải log lúc tạo phòng xong).
        reset_ok = True
        try:
            await interaction.response.edit_message(
                embed=build_panel_embed(),
                view=RoomPanelView(self.manager),
            )
            print(f"[PANEL] Reset OK sau khi {interaction.user} chọn '{room_type}'.")
        except discord.HTTPException as error:
            reset_ok = False
            print(f"[ERROR] Could not reset room panel (user={interaction.user}, room_type={room_type}): {error}")

        # Bước 2: Gửi khung xác nhận riêng (ephemeral) cho đúng người vừa chọn.
        # Nếu bước 1 thất bại thì interaction CHƯA từng được phản hồi lần nào,
        # nên phải dùng response.send_message() thay vì followup.send() —
        # nếu không Discord sẽ báo lỗi và người dùng sẽ thấy tương tác bị
        # "treo" (Interaction failed) mà không rõ vì sao.
        try:
            if reset_ok:
                await interaction.followup.send(
                    embed=build_confirm_embed(room_type),
                    view=CreateRoomView(self.manager, room_type),
                    ephemeral=True,
                )
            else:
                await interaction.response.send_message(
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
