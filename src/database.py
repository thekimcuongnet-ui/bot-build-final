import os, sqlite3, hashlib, base64
from cryptography.fernet import Fernet, InvalidToken
from .config import config
def cipher():
    raw = config.encryption_secret or config.discord_token
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(raw.encode()).digest()))
class Database:
    def __init__(self):
        os.makedirs(os.path.dirname(config.database_path) or ".", exist_ok=True)
        self.conn = sqlite3.connect(config.database_path)
        self.conn.execute("CREATE TABLE IF NOT EXISTS keys(user_id INTEGER,guild_id INTEGER,secret BLOB NOT NULL,updated_at TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(user_id,guild_id))")
        self.conn.execute("CREATE TABLE IF NOT EXISTS guild_keys(guild_id INTEGER PRIMARY KEY,secret BLOB NOT NULL,updated_at TEXT DEFAULT CURRENT_TIMESTAMP)")
        self.conn.commit()
    def set(self,u,g,k):
        self.conn.execute("INSERT INTO keys(user_id,guild_id,secret,updated_at) VALUES(?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(user_id,guild_id) DO UPDATE SET secret=excluded.secret,updated_at=CURRENT_TIMESTAMP",(u,g,cipher().encrypt(k.encode())))
        self.conn.commit()
    def get(self,u,g):
        row=self.conn.execute("SELECT secret FROM keys WHERE user_id=? AND guild_id=?",(u,g)).fetchone()
        if not row: return None
        try: return cipher().decrypt(row[0]).decode()
        except (InvalidToken,ValueError): return None
    def remove(self,u,g):
        self.conn.execute("DELETE FROM keys WHERE user_id=? AND guild_id=?",(u,g)); self.conn.commit()
    def has(self,u,g): return self.conn.execute("SELECT 1 FROM keys WHERE user_id=? AND guild_id=?",(u,g)).fetchone() is not None
    def set_guild(self,g,k):
        self.conn.execute("INSERT INTO guild_keys(guild_id,secret,updated_at) VALUES(?,?,CURRENT_TIMESTAMP) ON CONFLICT(guild_id) DO UPDATE SET secret=excluded.secret,updated_at=CURRENT_TIMESTAMP",(g,cipher().encrypt(k.encode())))
        self.conn.commit()
    def get_guild(self,g):
        row=self.conn.execute("SELECT secret FROM guild_keys WHERE guild_id=?",(g,)).fetchone()
        if not row: return None
        try: return cipher().decrypt(row[0]).decode()
        except (InvalidToken,ValueError): return None
    def remove_guild(self,g):
        self.conn.execute("DELETE FROM guild_keys WHERE guild_id=?",(g,)); self.conn.commit()
    def has_guild(self,g):
        return self.conn.execute("SELECT 1 FROM guild_keys WHERE guild_id=?",(g,)).fetchone() is not None
db=Database()
