import sqlite3
import time
from pathlib import Path
from typing import Optional


class RoomDatabase:
    def __init__(self, path: str = "data/rooms.db"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self._create_tables()

    def _create_tables(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rooms (
                channel_id INTEGER PRIMARY KEY,
                guild_id INTEGER NOT NULL,
                owner_id INTEGER NOT NULL,
                room_type TEXT NOT NULL,
                created_at REAL NOT NULL,
                last_activity REAL NOT NULL
            )
            """
        )
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_rooms_owner ON rooms(owner_id)")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_rooms_activity ON rooms(last_activity)")
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS panels (
                guild_id INTEGER PRIMARY KEY,
                channel_id INTEGER NOT NULL,
                message_id INTEGER NOT NULL
            )
            """
        )
        self.conn.commit()

    def add_room(self, channel_id: int, guild_id: int, owner_id: int, room_type: str) -> None:
        now = time.time()
        self.conn.execute(
            """
            INSERT OR REPLACE INTO rooms
            (channel_id, guild_id, owner_id, room_type, created_at, last_activity)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (channel_id, guild_id, owner_id, room_type, now, now),
        )
        self.conn.commit()

    def get_room(self, channel_id: int) -> Optional[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM rooms WHERE channel_id = ?", (channel_id,)
        ).fetchone()

    def get_rooms_for_owner(self, guild_id: int, owner_id: int):
        return self.conn.execute(
            "SELECT * FROM rooms WHERE guild_id = ? AND owner_id = ? ORDER BY created_at DESC",
            (guild_id, owner_id),
        ).fetchall()

    def get_all_rooms(self):
        return self.conn.execute("SELECT * FROM rooms ORDER BY created_at ASC").fetchall()

    def update_activity(self, channel_id: int) -> None:
        self.conn.execute(
            "UPDATE rooms SET last_activity = ? WHERE channel_id = ?",
            (time.time(), channel_id),
        )
        self.conn.commit()

    def remove_room(self, channel_id: int) -> None:
        self.conn.execute("DELETE FROM rooms WHERE channel_id = ?", (channel_id,))
        self.conn.commit()

    def get_panel(self, guild_id: int) -> Optional[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM panels WHERE guild_id = ?", (guild_id,)
        ).fetchone()

    def set_panel(self, guild_id: int, channel_id: int, message_id: int) -> None:
        self.conn.execute(
            """
            INSERT OR REPLACE INTO panels (guild_id, channel_id, message_id)
            VALUES (?, ?, ?)
            """,
            (guild_id, channel_id, message_id),
        )
        self.conn.commit()

    def remove_panel(self, guild_id: int) -> None:
        self.conn.execute("DELETE FROM panels WHERE guild_id = ?", (guild_id,))
        self.conn.commit()

    def get_all_panels(self):
        return self.conn.execute("SELECT * FROM panels ORDER BY guild_id ASC").fetchall()

    def close(self) -> None:
        self.conn.close()
