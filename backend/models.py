import re
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from .command_safety import CommandNotAllowed, ensure_command_allowed

REMINDER_DATE_RE = re.compile(r"^\d{2}-\d{2}-\d{2}$")
REMINDER_TIME_RE = re.compile(r"^\d{2}:\d{2}$")
TELEGRAM_CHAT_ID_RE = re.compile(r"^-?\d{1,64}$")
TELEGRAM_USERNAME_RE = re.compile(r"^@?[A-Za-z][A-Za-z0-9_]{0,63}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PIN_RE = re.compile(r"^\d{4,8}$")

ALLOWED_ICONS = {
    "folder",
    "brain",
    "send",
    "layout-grid",
    "server",
    "globe",
    "database",
    "cloud",
    "shield",
    "terminal",
    "camera",
    "music",
    "video",
    "mail",
    "home",
    "box",
    "cpu",
    "hard-drive",
    "wifi",
    "lock",
    "user",
    "users",
    "book-open",
    "newspaper",
    "pen-line",
    "file-text",
    "link",
    "external-link",
    "image",
    "palette",
    "briefcase",
    "graduation-cap",
    "map-pin",
    "heart",
    "star",
    "code",
    "rss",
    "share-2",
    "message-circle",
    "phone",
    "calendar",
    "shopping-bag",
    "gamepad-2",
}


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class DashboardUserPayload(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    username: str = Field(min_length=1, max_length=80)
    pin: Optional[str] = Field(default=None, max_length=8)
    note: Optional[str] = Field(default=None, max_length=500)
    description: Optional[str] = Field(default=None, max_length=500)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        email = value.strip().lower()
        if not EMAIL_RE.fullmatch(email):
            raise ValueError("Enter a valid email address.")
        return email

    @field_validator("username")
    @classmethod
    def strip_username(cls, value: str) -> str:
        username = value.strip()
        if not username:
            raise ValueError("Username is required.")
        return username

    @field_validator("pin")
    @classmethod
    def validate_pin(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        pin = value.strip()
        if not pin:
            return None
        if not PIN_RE.fullmatch(pin):
            raise ValueError("PIN must be 4 to 8 digits.")
        return pin


class DashboardUserLoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    pin: str = Field(min_length=1, max_length=8)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("pin")
    @classmethod
    def strip_pin(cls, value: str) -> str:
        pin = value.strip()
        if not PIN_RE.fullmatch(pin):
            raise ValueError("PIN must be 4 to 8 digits.")
        return pin


class AppPayload(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=240)
    url: str = Field(min_length=1, max_length=500)
    icon: str = Field(default="layout-grid", max_length=40)
    health_url: str = Field(default="", max_length=500)
    health_method: str = Field(default="http", max_length=10)
    health_port: Optional[int] = Field(default=None, ge=1, le=65535)
    monitoring_enabled: bool = True
    visible: bool = True
    display_order: int = Field(default=0, ge=0, le=10000)
    kind: str = Field(default="application", max_length=20)

    @field_validator("name", "description", "url", "icon", "health_url", "health_method", "kind")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("icon")
    @classmethod
    def validate_icon(cls, value: str) -> str:
        icon = value.lower()
        if icon.startswith("custom:"):
            token = icon.split(":", 1)[1]
            if not token or not all(part.isalnum() or part in {".", "-", "_"} for part in token) or ".." in token:
                raise ValueError("Invalid custom icon identifier.")
            return icon
        if icon not in ALLOWED_ICONS:
            raise ValueError("Unsupported icon.")
        return icon

    @field_validator("health_method")
    @classmethod
    def validate_method(cls, value: str) -> str:
        method = value.lower()
        if method not in {"http", "https", "tcp"}:
            raise ValueError("Health-check method must be http, https, or tcp.")
        return method

    @field_validator("kind")
    @classmethod
    def validate_kind(cls, value: str) -> str:
        kind = value.lower()
        if kind not in {"application", "website"}:
            raise ValueError("Kind must be application or website.")
        return kind


class RunCommandPayload(BaseModel):
    command_id: int = Field(ge=1)


class RunCommandEntryPayload(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    command: str = Field(min_length=1, max_length=1000)

    @field_validator("name", "command", mode="before")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value

    @field_validator("command")
    @classmethod
    def validate_command(cls, value: str) -> str:
        try:
            return ensure_command_allowed(value)
        except CommandNotAllowed as exc:
            raise ValueError(str(exc)) from exc


class ReorderPayload(BaseModel):
    ids: list[int]


class ReminderPayload(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    target_date: str = Field(min_length=8, max_length=8)
    target_time: str = Field(min_length=5, max_length=5)
    recipient: str = Field(default="", max_length=64)
    recurring: bool = False
    active: bool = True

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        message = value.strip()
        if not message:
            raise ValueError("Message is required.")
        return message

    @field_validator("target_date")
    @classmethod
    def validate_target_date(cls, value: str) -> str:
        text = value.strip()
        if not REMINDER_DATE_RE.fullmatch(text):
            raise ValueError("Target date must use DD-MM-YY.")
        try:
            datetime.strptime(text, "%d-%m-%y")
        except ValueError as exc:
            raise ValueError("Target date must be a valid DD-MM-YY date.") from exc
        return text

    @field_validator("target_time")
    @classmethod
    def validate_target_time(cls, value: str) -> str:
        text = value.strip()
        if not REMINDER_TIME_RE.fullmatch(text):
            raise ValueError("Target time must use HH:MM (24-hour).")
        try:
            datetime.strptime(text, "%H:%M")
        except ValueError as exc:
            raise ValueError("Target time must be a valid HH:MM time.") from exc
        return text

    @field_validator("recipient")
    @classmethod
    def validate_recipient(cls, value: str) -> str:
        text = value.strip()
        if not text:
            return ""
        if TELEGRAM_CHAT_ID_RE.fullmatch(text):
            return text
        if TELEGRAM_USERNAME_RE.fullmatch(text):
            return text if text.startswith("@") else f"@{text}"
        raise ValueError("Recipient must be an @username or a numeric chat ID.")


class TelegramRecipientPayload(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    chat_id: str = Field(min_length=1, max_length=64)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        text = value.strip()
        if not TELEGRAM_USERNAME_RE.fullmatch(text):
            raise ValueError("Username must look like @name.")
        return text.lstrip("@")

    @field_validator("chat_id")
    @classmethod
    def validate_chat_id(cls, value: str) -> str:
        text = value.strip()
        if not TELEGRAM_CHAT_ID_RE.fullmatch(text):
            raise ValueError("Chat ID must be numeric.")
        return text


class ReminderTogglePayload(BaseModel):
    active: Optional[bool] = None


class VisibilityPayload(BaseModel):
    visible: bool


class HealthHistoryPurgePayload(BaseModel):
    mode: str = Field(default="older_than_days", max_length=32)
    days: Optional[int] = Field(default=None, ge=1, le=3650)
    vacuum: bool = True

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, value: str) -> str:
        mode = value.strip().lower()
        if mode not in {"all", "older_than_days"}:
            raise ValueError("Mode must be 'all' or 'older_than_days'.")
        return mode


class HostPayload(BaseModel):
    host: str = Field(min_length=1, max_length=253)
    previous: Optional[str] = Field(default=None, max_length=253)

    @field_validator("host")
    @classmethod
    def strip_host(cls, value: str) -> str:
        return value.strip()

    @field_validator("previous")
    @classmethod
    def strip_previous(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class AlertSettingsPayload(BaseModel):
    alert_enabled: bool = False
    telegram_bot_token: Optional[str] = Field(default=None, max_length=200)
    telegram_chat_id: str = Field(default="", max_length=64)
    webhook_url: str = Field(default="", max_length=500)
    fail_threshold: int = Field(default=2, ge=1, le=10)
    quiet_start: str = Field(default="", max_length=5)
    quiet_end: str = Field(default="", max_length=5)
    timezone: str = Field(default="UTC", max_length=64)

    @field_validator("telegram_chat_id", "webhook_url", "quiet_start", "quiet_end", "timezone")
    @classmethod
    def strip_alert_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("telegram_bot_token")
    @classmethod
    def strip_token(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip()


class UnmountPayload(BaseModel):
    device: str = Field(min_length=1, max_length=64)
    mountpoint: str = Field(min_length=1, max_length=256)

    @field_validator("device", "mountpoint")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class BluetoothPowerPayload(BaseModel):
    enabled: bool


class WiFiPowerPayload(BaseModel):
    enabled: bool


class TailscaleTogglePayload(BaseModel):
    state: str
    password: Optional[str] = Field(default=None, max_length=128)

    @field_validator("state")
    @classmethod
    def validate_state(cls, value: str) -> str:
        state = value.strip().lower()
        if state not in {"on", "off"}:
            raise ValueError("State must be 'on' or 'off'.")
        return state


class WiFiConnectPayload(BaseModel):
    ssid: str = Field(min_length=1, max_length=64)
    password: Optional[str] = Field(default=None, max_length=128)

    @field_validator("ssid")
    @classmethod
    def strip_ssid(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("SSID is required.")
        if stripped.startswith("-"):
            raise ValueError("SSID must not start with '-'.")
        return stripped
