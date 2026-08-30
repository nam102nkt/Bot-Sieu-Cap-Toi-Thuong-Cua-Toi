import os


def env_int(name: str, default: int = 0) -> int:
    value = os.getenv(name, "").strip()
    if not value:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise RuntimeError(f"Environment variable {name} must be an integer.") from exc


DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
PRIVATE_ROOM_CATEGORY_ID = env_int("PRIVATE_ROOM_CATEGORY_ID")
KOTOBA_BOT_ID = env_int("KOTOBA_BOT_ID")
INACTIVITY_MINUTES = max(1, env_int("INACTIVITY_MINUTES", 30))
MAX_OPEN_ROOMS_PER_USER = max(1, env_int("MAX_OPEN_ROOMS_PER_USER", 1))

# Tên hiển thị cho phòng; có thể đổi mà không cần sửa logic bot.
ROOM_PREFIX = "kotoba"

if not DISCORD_TOKEN:
    raise RuntimeError("Missing DISCORD_TOKEN environment variable.")

if not PRIVATE_ROOM_CATEGORY_ID:
    raise RuntimeError("Missing or invalid PRIVATE_ROOM_CATEGORY_ID environment variable.")

if not KOTOBA_BOT_ID:
    raise RuntimeError("Missing or invalid KOTOBA_BOT_ID environment variable.")
