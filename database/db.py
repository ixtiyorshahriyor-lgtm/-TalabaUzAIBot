import logging
import aiosqlite

logger = logging.getLogger(__name__)
DB_PATH = "talabaai.db"


class Database:
    def __init__(self):
        self._conn: aiosqlite.Connection | None = None

    async def connect(self):
        self._conn = await aiosqlite.connect(DB_PATH)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA foreign_keys = ON")
        await self._conn.execute("PRAGMA journal_mode = WAL")
        await self.migrate()
        logger.info("Database connected: %s", DB_PATH)

    async def close(self):
        if self._conn:
            await self._conn.close()

    # ── low-level helpers ──────────────────────────────────────────────────────

    async def execute(self, sql: str, params: tuple = ()) -> aiosqlite.Cursor:
        cur = await self._conn.execute(sql, params)
        await self._conn.commit()
        return cur

    async def executemany(self, sql: str, data: list[tuple]):
        await self._conn.executemany(sql, data)
        await self._conn.commit()

    async def fetchone(self, sql: str, params: tuple = ()) -> aiosqlite.Row | None:
        cur = await self._conn.execute(sql, params)
        return await cur.fetchone()

    async def fetchall(self, sql: str, params: tuple = ()) -> list[aiosqlite.Row]:
        cur = await self._conn.execute(sql, params)
        return await cur.fetchall()

    # ── migrations ─────────────────────────────────────────────────────────────

    async def migrate(self):
        await self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id     INTEGER UNIQUE NOT NULL,
                username        TEXT,
                full_name       TEXT,
                referral_code   TEXT UNIQUE,
                referred_by     INTEGER,
                total_referrals INTEGER DEFAULT 0,
                is_banned       INTEGER DEFAULT 0,
                registered_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS services (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                service_key  TEXT UNIQUE NOT NULL,
                service_name TEXT NOT NULL,
                price        INTEGER NOT NULL DEFAULT 0,
                is_active    INTEGER DEFAULT 1,
                updated_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS orders (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id        INTEGER NOT NULL,
                telegram_id    INTEGER NOT NULL,
                username       TEXT,
                full_name      TEXT,
                service_key    TEXT NOT NULL,
                service_name   TEXT NOT NULL,
                order_price    INTEGER NOT NULL DEFAULT 0,
                status         TEXT NOT NULL DEFAULT 'new',
                payment_status TEXT NOT NULL DEFAULT 'unpaid',
                description    TEXT,
                admin_note     TEXT,
                created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at   TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS order_files (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id    INTEGER NOT NULL,
                file_id     TEXT NOT NULL,
                local_path  TEXT,
                file_name   TEXT,
                uploaded_by TEXT DEFAULT 'admin',
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (order_id) REFERENCES orders(id)
            );

            CREATE TABLE IF NOT EXISTS order_messages (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id    INTEGER NOT NULL,
                sender_role TEXT NOT NULL,
                sender_id   INTEGER NOT NULL,
                message     TEXT NOT NULL,
                sent_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (order_id) REFERENCES orders(id)
            );

            CREATE TABLE IF NOT EXISTS payments (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id        INTEGER NOT NULL,
                screenshot_file_id TEXT,
                amount          INTEGER,
                confirmed       INTEGER DEFAULT 0,
                confirmed_by    INTEGER,
                created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (order_id) REFERENCES orders(id)
            );
        """)
        await self._conn.commit()
        await self._seed_services()

    async def _seed_services(self):
        """Insert default services if table is empty."""
        row = await self.fetchone("SELECT COUNT(*) as cnt FROM services")
        if row and row["cnt"] == 0:
            defaults = [
                ("cv",           "📄 CV / Rezyume",    30000),
                ("ppt",          "📊 PPT Taqdimot",    25000),
                ("referat",      "📚 Referat",          35000),
                ("mustaqil_ish", "✍️ Mustaqil ish",    30000),
                ("word",         "📝 Word hujjat",      15000),
                ("pdf_word",     "🔄 PDF ↔ Word",       15000),
                ("photo_3x4",    "🖼️ 3x4 Rasm",        15000),
                ("excel",        "📈 Excel jadval",     25000),
                ("other",        "❓ Boshqa xizmat",    50000),
            ]
            await self.executemany(
                "INSERT INTO services (service_key, service_name, price) VALUES (?,?,?)",
                defaults,
            )
            logger.info("Default services seeded.")


db = Database()
