# Private Room Bot

Discord bot written in Python/discord.py. It creates private text channels for users and lets them select a room type before creation.

## Features

- Persistent `/setup` panel with room-type dropdown.
- Select a room type, then press **Tạo phòng**.
- Creates a private text channel visible to the creator and the configured Kotoba bot.
- Sends a room-specific guide automatically.
- `/close` closes the current managed room immediately.
- A persistent **Đóng phòng** button is included in every room.
- `/roominfo` shows basic room state to the owner.
- SQLite stores room owner/type/activity so state survives bot restarts.
- Auto-closes rooms after a configurable period without user activity.
- New room types can be added in `rooms.py`.

## Discord setup

1. Create an application in Discord Developer Portal and add a bot.
2. Enable **Message Content Intent** under Bot > Privileged Gateway Intents.
3. Invite the bot to your server with at least:
   - View Channels
   - Send Messages
   - Read Message History
   - Embed Links
   - Manage Channels
4. Create a Category, e.g. `PRIVATE ROOMS`.
5. Enable Developer Mode in Discord and copy that Category ID.
6. Make sure the existing Kotoba bot is also in the server.

## Environment variables

Required:

- `DISCORD_TOKEN`
- `PRIVATE_ROOM_CATEGORY_ID`
- `KOTOBA_BOT_ID`

Optional:

- `INACTIVITY_MINUTES` (default 30)
- `MAX_OPEN_ROOMS_PER_USER` (default 1)

See `.env.example`.

## Local Windows test

Open CMD in this folder:

```cmd
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
set DISCORD_TOKEN=YOUR_NEW_BOT_TOKEN
set PRIVATE_ROOM_CATEGORY_ID=YOUR_CATEGORY_ID
set KOTOBA_BOT_ID=251239170058616833
set INACTIVITY_MINUTES=30
set MAX_OPEN_ROOMS_PER_USER=1
py bot.py
```

Then in Discord use `/setup`.

## Quaxly

Upload the project files. Add the same environment variables as encrypted secrets/environment variables in the Quaxly dashboard. The start command, if requested, is:

```text
python bot.py
```

The SQLite database is created automatically at `data/rooms.db`.

## Adding another room type

Edit `rooms.py` and add another entry to `ROOM_TYPES`. The dropdown and confirmation flow will automatically include it.

Example:

```python
"study": {
    "label": "Study",
    "emoji": "📚",
    "description": "Phòng học riêng.",
    "channel_prefix": "study",
    "guide_title": "📚 Study — Hướng dẫn",
    "guide_description": "Phòng học riêng của bạn đã được tạo.",
    "commands": [
        ("📌 Help", "`!help`", None),
    ],
},
```

## Security

Never put a Discord bot token into source code. If a token has ever been exposed, reset it in Discord Developer Portal before deploying.
