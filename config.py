import os

from dotenv import load_dotenv

load_dotenv()


def _need(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"المتغير {name} غير موجود في البيئة أو ملف .env")
    return value


BOT_TOKEN = _need("BOT_TOKEN")
DATABASE_URL = _need("DATABASE_URL")
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x}
FORCE_JOIN_CHANNEL = os.getenv("FORCE_JOIN_CHANNEL", "")
