import os
from dataclasses import dataclass
from dotenv import load_dotenv
load_dotenv()
@dataclass(frozen=True)
class Config:
    discord_token: str = os.getenv("DISCORD_TOKEN", "")
    encryption_secret: str = os.getenv("GEMINI_KEY_ENCRYPTION_SECRET", "")
    dev_guild_ids: tuple = tuple(int(x.strip()) for x in os.getenv("DEV_GUILD_IDS", "").split(",") if x.strip())
    database_path: str = os.getenv("DATABASE_PATH", "data/builder.sqlite3")
config = Config()
if not config.discord_token:
    raise RuntimeError("Missing DISCORD_TOKEN. Configure .env first.")
