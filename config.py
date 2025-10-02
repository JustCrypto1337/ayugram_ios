import os


TELEGRAM_API_ID = int(os.environ.get("TELEGRAM_API_ID", "0"))
TELEGRAM_API_HASH = os.environ.get("TELEGRAM_API_HASH", "")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
OWNER_TELEGRAM_ID = int(os.environ.get("OWNER_TELEGRAM_ID", "0"))
SESSION_NAME = os.environ.get("TELETHON_SESSION_NAME", "user")
DATABASE_PATH = os.environ.get("DATABASE_PATH", "data/messages.db")
MEDIA_ROOT = os.environ.get("MEDIA_ROOT", "data/media")
DASHBOARD_HOST = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
DASHBOARD_PORT = int(os.environ.get("DASHBOARD_PORT", "8080"))
DASHBOARD_TOKEN = os.environ.get("DASHBOARD_TOKEN", "")
GOOGLE_SERVICE_ACCOUNT_FILE = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "")
GOOGLE_DRIVE_FOLDER_ID = os.environ.get("GOOGLE_DRIVE_FOLDER_ID", "")
GOOGLE_UPLOAD_INTERVAL = int(os.environ.get("GOOGLE_UPLOAD_INTERVAL", "300"))
GOOGLE_AUTH_METHOD = os.environ.get("GOOGLE_AUTH_METHOD", "oauth")
GOOGLE_OAUTH_CLIENT_SECRETS = os.environ.get("GOOGLE_OAUTH_CLIENT_SECRETS", "")
GOOGLE_OAUTH_TOKEN_FILE = os.environ.get("GOOGLE_OAUTH_TOKEN_FILE", "data/google_token.json")


def validate_config() -> None:
    missing: list[str] = []
    if TELEGRAM_API_ID <= 0:
        missing.append("TELEGRAM_API_ID")
    if not TELEGRAM_API_HASH:
        missing.append("TELEGRAM_API_HASH")
    if not TELEGRAM_BOT_TOKEN:
        missing.append("TELEGRAM_BOT_TOKEN")
    if OWNER_TELEGRAM_ID == 0:
        missing.append("OWNER_TELEGRAM_ID")
    if not DASHBOARD_TOKEN:
        missing.append("DASHBOARD_TOKEN")
    if GOOGLE_AUTH_METHOD not in {"service_account", "oauth"}:
        raise RuntimeError("GOOGLE_AUTH_METHOD must be 'service_account' or 'oauth'")
    if GOOGLE_AUTH_METHOD == "service_account" and not GOOGLE_SERVICE_ACCOUNT_FILE:
        missing.append("GOOGLE_SERVICE_ACCOUNT_FILE")
    if GOOGLE_AUTH_METHOD == "oauth" and not GOOGLE_OAUTH_CLIENT_SECRETS:
        missing.append("GOOGLE_OAUTH_CLIENT_SECRETS")
    if missing:
        raise RuntimeError(f"Missing environment variables: {', '.join(missing)}")
