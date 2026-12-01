import os
import logging
from datetime import datetime, timezone, timedelta
from typing import AsyncGenerator, List, Optional, Dict, Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Text,
    select,
    update,
    delete,
    func
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import (
    AsyncAttrs,
    AsyncSession,
    async_sessionmaker,
    create_async_engine
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "postgresql+asyncpg://postgres@localhost:5432/ad_exchange"

connect_args = {}
if "postgresql" in DATABASE_URL or "asyncpg" in DATABASE_URL:
    connect_args["server_settings"] = {
        "idle_in_transaction_session_timeout": "300000"
    }

async_engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_size=25,
    max_overflow=25,
    pool_timeout=30,
    pool_recycle=300,
    pool_pre_ping=True,
    connect_args=connect_args
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

from sqlalchemy.types import TypeDecorator
from cryptography.fernet import Fernet

SESSION_ENCRYPTION_KEY = os.getenv("SESSION_ENCRYPTION_KEY")
if not SESSION_ENCRYPTION_KEY:
    raise RuntimeError("SESSION_ENCRYPTION_KEY environment variable is required and cannot be empty.")
if len(SESSION_ENCRYPTION_KEY) < 32:
    raise RuntimeError("SESSION_ENCRYPTION_KEY environment variable must be at least 32 characters long.")
if SESSION_ENCRYPTION_KEY in ["DEFAULT_FERNET_KEY_GENERATE_YOUR_OWN_KEY_PLEASE", "SUPER_SECRET_SESSION_ENCRYPTION_KEY_2026"]:
    raise RuntimeError("SESSION_ENCRYPTION_KEY cannot be set to a known default testing key in production.")
try:
    cipher = Fernet(SESSION_ENCRYPTION_KEY.encode())
except Exception as fe:
    raise RuntimeError(f"SESSION_ENCRYPTION_KEY is not a valid Fernet key: {fe}")

def get_cipher():
    current_key = os.getenv("SESSION_ENCRYPTION_KEY")
    if current_key:
        try:
            return Fernet(current_key.encode())
        except Exception:
            pass
    return cipher

class EncryptedText(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        c = get_cipher()
        # Idempotent: Do not double-encrypt if already encrypted with current key
        if isinstance(value, str) and value.startswith("gAAAAA"):
            try:
                c.decrypt(value.encode('utf-8'))
                return value
            except Exception:
                pass
        # Encrypt the string
        encrypted_bytes = c.encrypt(value.encode('utf-8'))
        return encrypted_bytes.decode('utf-8')

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        c = get_cipher()
        # If value starts with Fernet signature, decryption failure MUST raise a hard error
        if isinstance(value, str) and value.startswith("gAAAAA"):
            try:
                decrypted_bytes = c.decrypt(value.encode('utf-8'))
                return decrypted_bytes.decode('utf-8')
            except Exception as e:
                logger.critical(f"FATAL: Decryption failed for EncryptedText token. Possible key mismatch or data corruption: {e}")
                raise ValueError(f"Decryption failed: corrupted ciphertext or invalid SESSION_ENCRYPTION_KEY ({e})") from e

        # Legacy unmigrated plaintext (does not start with gAAAAA)
        return value

class Base(AsyncAttrs, DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    totp_secret: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    totp_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    subscription_plan: Mapped[str] = mapped_column(String(50), default="trial", nullable=False)  # trial, weekly, monthly, half_year, yearly
    subscription_status: Mapped[str] = mapped_column(String(50), default="active", nullable=False)  # active, expired
    subscription_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    subscription_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc) + timedelta(days=2))
    credits: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    sub_alert_5d_sent: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    sub_alert_4d_sent: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    sub_alert_3d_sent: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    sub_alert_2d_sent: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    sub_alert_24h_sent: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    sub_alert_expired_sent: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    sub_shutdown_executed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    status_bot_chat_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    # SOCKS5 proxy details assigned to the user by the admin
    proxy_host: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    proxy_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    proxy_username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    proxy_password: Mapped[Optional[str]] = mapped_column(EncryptedText, nullable=True)

    # Security & Digital Footprint Tracking (IP, User-Agent, Device Fingerprint)
    last_login_ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    registration_ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_login_ua: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    device_fingerprint: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    telegram_accounts: Mapped[List["TelegramAccount"]] = relationship(
        "TelegramAccount", back_populates="user", cascade="all, delete-orphan"
    )

class ArchivedSubscriber(Base):
    __tablename__ = "archived_subscribers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    subscription_plan: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    subscription_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    archive_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # historical_deleted, security_blocked, trial_purged
    phones: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)
    ip_addresses: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)
    user_agents: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)
    dedicated_proxy: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    subscription_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    archived_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

class TelegramAccount(Base):
    __tablename__ = "telegram_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(50), nullable=False)
    api_id: Mapped[int] = mapped_column(Integer, nullable=False)
    api_hash: Mapped[str] = mapped_column(EncryptedText, nullable=False)
    string_session: Mapped[str] = mapped_column(EncryptedText, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="active", nullable=False)  # active, inactive, banned, error
    needs_reboot: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    sticker_file_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sticker_file_unique_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sticker_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    proxy_host: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    proxy_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    proxy_username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    proxy_password: Mapped[Optional[str]] = mapped_column(EncryptedText, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="telegram_accounts")
    active_ads: Mapped[List["ActiveAd"]] = relationship("ActiveAd", back_populates="account", cascade="all, delete-orphan")
    blacklist: Mapped[List["Blacklist"]] = relationship("Blacklist", back_populates="account", cascade="all, delete-orphan")
    settings: Mapped[List["Setting"]] = relationship("Setting", back_populates="account", cascade="all, delete-orphan")
    publish_logs: Mapped[List["PublishLog"]] = relationship("PublishLog", back_populates="account", cascade="all, delete-orphan")
    ad_templates: Mapped[List["AdTemplate"]] = relationship("AdTemplate", back_populates="account", cascade="all, delete-orphan")

class ActiveAd(Base):
    __tablename__ = "active_ads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=False)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    msg_id: Mapped[int] = mapped_column(Integer, nullable=False)
    sticker_msg_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    campaign_type: Mapped[str] = mapped_column(String(50), server_default="auto", nullable=False)
    account: Mapped["TelegramAccount"] = relationship("TelegramAccount", back_populates="active_ads")
    __table_args__ = (
        Index("idx_active_ads_expiry_account", "expires_at", "telegram_account_id"),
        Index("idx_active_ads_tenant_chat", "telegram_account_id", "chat_id"),
    )

class Blacklist(Base):
    __tablename__ = "blacklists"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=False)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    account: Mapped["TelegramAccount"] = relationship("TelegramAccount", back_populates="blacklist")
    __table_args__ = (UniqueConstraint("telegram_account_id", "chat_id", name="uq_account_chat_blacklist"),)

class Setting(Base):
    __tablename__ = "settings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=False)
    key: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    account: Mapped["TelegramAccount"] = relationship("TelegramAccount", back_populates="settings")
    __table_args__ = (UniqueConstraint("telegram_account_id", "key", name="uq_account_key_settings"),)

class AdTemplate(Base):
    __tablename__ = "ad_templates"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    channel_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, index=True)
    channel_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    template_text: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    marketing_angle: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    tone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    language: Mapped[Optional[str]] = mapped_column(String(16), nullable=True, default="ar", server_default="ar")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    account: Mapped["TelegramAccount"] = relationship("TelegramAccount", back_populates="ad_templates")


class AdPublicationHistory(Base):
    """Persistent per-tenant, per-publishing-channel history for anti-repetition and audit."""
    __tablename__ = "ad_publication_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    publishing_channel_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    destination_channel_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, index=True)
    campaign_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    template_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    marketing_angle: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    channel_category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    opening_phrase: Mapped[str] = mapped_column(String(255), nullable=False)
    rendered_body_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    rendered_body: Mapped[str] = mapped_column(Text, nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    __table_args__ = (
        Index("idx_ad_pub_hist_tenant_chan_time", "telegram_account_id", "publishing_channel_id", "published_at"),
        Index("idx_ad_pub_hist_tmpl", "telegram_account_id", "template_id"),
    )


class AdTemplatePerformance(Base):
    """Aggregated template performance metrics isolated per tenant and channel category."""
    __tablename__ = "ad_template_performance"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    template_id: Mapped[str] = mapped_column(String(100), nullable=False)
    marketing_angle: Mapped[str] = mapped_column(String(80), nullable=False)
    channel_category: Mapped[str] = mapped_column(String(80), nullable=False, default="general", server_default="general")
    usage_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    link_clicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    actual_joins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    conversion_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0.0")
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("telegram_account_id", "template_id", "channel_category", name="uq_ad_perf_tenant_tmpl_cat"),
        Index("idx_ad_perf_tenant_angle", "telegram_account_id", "marketing_angle"),
    )

class CryptoPayment(Base):
    __tablename__ = "crypto_payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_selected: Mapped[str] = mapped_column(String(50), nullable=False)
    txid: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)  # pending, approved, rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

class SubscriptionNotificationLog(Base):
    __tablename__ = "subscription_notification_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    notification_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 2_days_before, 24_hours_before, expired
    channel: Mapped[str] = mapped_column(String(50), nullable=False)  # Telegram, Dashboard, Email
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    message_content: Mapped[str] = mapped_column(Text, nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship("User")

class WebCampaignTask(Base):
    __tablename__ = "web_campaign_tasks"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    campaign_type: Mapped[str] = mapped_column(String(50), nullable=False)  # wave, single, bulk
    delay_start: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    delay_between_channels: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ad_lifespan: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    target_link: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    custom_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    destination_channel_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)  # pending, processing, completed, failed
    result_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    target_count: Mapped[Optional[int]] = mapped_column(Integer, default=0, nullable=True)
    completed_count: Mapped[Optional[int]] = mapped_column(Integer, default=0, nullable=True)
    failed_count: Mapped[Optional[int]] = mapped_column(Integer, default=0, nullable=True)
    duration_minutes: Mapped[Optional[int]] = mapped_column(Integer, default=0, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    account: Mapped["TelegramAccount"] = relationship("TelegramAccount")
    __table_args__ = (
        Index("idx_web_tasks_status_created", "status", "created_at"),
    )

class PublishLog(Base):
    __tablename__ = "publish_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=False)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    msg_id: Mapped[int] = mapped_column(Integer, nullable=False)
    sticker_msg_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    target_chat_ids: Mapped[list] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(50), server_default="active", nullable=False)
    account: Mapped["TelegramAccount"] = relationship("TelegramAccount", back_populates="publish_logs")
    __table_args__ = (
        Index("idx_pub_log_tenant_status_created", "telegram_account_id", "status", "created_at"),
        Index("idx_pub_log_chat_msg", "chat_id", "msg_id"),
    )

class SavedMessageLog(Base):
    __tablename__ = "saved_message_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=False)
    message_id: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    
    __table_args__ = (
        UniqueConstraint("telegram_account_id", "message_id", name="uq_account_message"),
        Index("idx_saved_msg_tenant_created", "telegram_account_id", "created_at"),
    )


class ExchangeRequest(Base):
    __tablename__ = "exchange_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    requester_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    request_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "exchange" or "campaign"
    
    # For Exchange requests:
    requester_channel_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    requester_channel_title: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requester_channel_username: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    requester_channel_link: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requester_host_channels: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # For Campaign requests (immutable snapshot of A's campaign URL):
    campaign_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Request explanatory message
    message: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Ad lifespan in minutes (default 30 mins)
    ad_lifespan: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    
    # Lifecycle: pending, accepted, rejected, expired, cancelled
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    requester: Mapped["User"] = relationship("User", foreign_keys=[requester_user_id])
    recipient: Mapped["User"] = relationship("User", foreign_keys=[recipient_user_id])
    agreement: Mapped[Optional["ExchangeAgreement"]] = relationship("ExchangeAgreement", back_populates="request", uselist=False, cascade="all, delete-orphan")
    executions: Mapped[List["ExchangeExecution"]] = relationship("ExchangeExecution", back_populates="request", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_exchange_req_recipient_status", "recipient_user_id", "status"),
        Index("idx_exchange_req_requester_status", "requester_user_id", "status"),
        Index("idx_exchange_req_expires", "expires_at", "status"),
    )


class ExchangeAgreement(Base):
    __tablename__ = "exchange_agreements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("exchange_requests.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    requester_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Channel A details:
    requester_channel_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    requester_channel_title: Mapped[str] = mapped_column(Text, nullable=False)
    requester_channel_link: Mapped[str] = mapped_column(Text, nullable=False)
    requester_host_channels: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Channel B details (selected by recipient B upon Accept):
    recipient_channel_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    recipient_channel_title: Mapped[str] = mapped_column(Text, nullable=False)
    recipient_channel_link: Mapped[str] = mapped_column(Text, nullable=False)
    recipient_host_channels: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Ad lifespan in minutes (agreed)
    ad_lifespan: Mapped[int] = mapped_column(Integer, default=30, nullable=False)

    # Status: accepted, scheduled, executing, completed, partial_failed, failed
    status: Mapped[str] = mapped_column(String(50), default="accepted", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    request: Mapped["ExchangeRequest"] = relationship("ExchangeRequest", back_populates="agreement")
    executions: Mapped[List["ExchangeExecution"]] = relationship("ExchangeExecution", back_populates="agreement", cascade="all, delete-orphan")


class ExchangeExecution(Base):
    __tablename__ = "exchange_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("exchange_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    agreement_id: Mapped[Optional[int]] = mapped_column(ForeignKey("exchange_agreements.id", ondelete="CASCADE"), nullable=True, index=True)
    
    # Type: exchange_requester_side, exchange_recipient_side, campaign_request
    execution_type: Mapped[str] = mapped_column(String(50), nullable=False)
    executor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    telegram_account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    target_link: Mapped[str] = mapped_column(String(500), nullable=False)
    
    web_task_id: Mapped[Optional[int]] = mapped_column(ForeignKey("web_campaign_tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    
    # Status: pending, executing, completed, failed
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    request: Mapped["ExchangeRequest"] = relationship("ExchangeRequest", back_populates="executions")
    agreement: Mapped[Optional["ExchangeAgreement"]] = relationship("ExchangeAgreement", back_populates="executions")
    web_task: Mapped[Optional["WebCampaignTask"]] = relationship("WebCampaignTask")


async def init_db() -> None:
    try:
        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            try:
                from sqlalchemy import text
                await conn.execute(text("SET lock_timeout = '2s';"))
                await conn.execute(text("ALTER TABLE account_notifications ADD COLUMN IF NOT EXISTS target_url VARCHAR(255);"))
                await conn.execute(text("ALTER TABLE account_notifications ALTER COLUMN telegram_account_id DROP NOT NULL;"))
                await conn.execute(text("ALTER TABLE web_campaign_tasks ADD COLUMN IF NOT EXISTS target_count INTEGER DEFAULT 0;"))
                await conn.execute(text("ALTER TABLE web_campaign_tasks ADD COLUMN IF NOT EXISTS completed_count INTEGER DEFAULT 0;"))
                await conn.execute(text("ALTER TABLE web_campaign_tasks ADD COLUMN IF NOT EXISTS failed_count INTEGER DEFAULT 0;"))
                await conn.execute(text("ALTER TABLE web_campaign_tasks ADD COLUMN IF NOT EXISTS completed_at TIMESTAMP WITH TIME ZONE;"))
                await conn.execute(text("ALTER TABLE web_campaign_tasks ADD COLUMN IF NOT EXISTS destination_channel_id BIGINT;"))
                await conn.execute(text("ALTER TABLE web_campaign_tasks ADD COLUMN IF NOT EXISTS duration_minutes INTEGER DEFAULT 0;"))
                await conn.execute(text("ALTER TABLE web_campaign_tasks ALTER COLUMN target_link TYPE TEXT;"))
                await conn.execute(text("ALTER TABLE exchange_requests ADD COLUMN IF NOT EXISTS ad_lifespan INTEGER DEFAULT 30;"))
                await conn.execute(text("ALTER TABLE exchange_requests ALTER COLUMN requester_channel_link TYPE TEXT;"))
                await conn.execute(text("ALTER TABLE exchange_requests ALTER COLUMN requester_channel_title TYPE TEXT;"))
                await conn.execute(text("ALTER TABLE exchange_requests ADD COLUMN IF NOT EXISTS requester_host_channels TEXT;"))
                await conn.execute(text("ALTER TABLE exchange_agreements ADD COLUMN IF NOT EXISTS ad_lifespan INTEGER DEFAULT 30;"))
                await conn.execute(text("ALTER TABLE exchange_agreements ALTER COLUMN requester_channel_link TYPE TEXT;"))
                await conn.execute(text("ALTER TABLE exchange_agreements ALTER COLUMN recipient_channel_link TYPE TEXT;"))
                await conn.execute(text("ALTER TABLE exchange_agreements ALTER COLUMN requester_channel_title TYPE TEXT;"))
                await conn.execute(text("ALTER TABLE exchange_agreements ALTER COLUMN recipient_channel_title TYPE TEXT;"))
                await conn.execute(text("ALTER TABLE exchange_agreements ALTER COLUMN requester_channel_id DROP NOT NULL;"))
                await conn.execute(text("ALTER TABLE exchange_agreements ALTER COLUMN recipient_channel_id DROP NOT NULL;"))
                await conn.execute(text("ALTER TABLE exchange_agreements ADD COLUMN IF NOT EXISTS requester_host_channels TEXT;"))
                await conn.execute(text("ALTER TABLE exchange_agreements ADD COLUMN IF NOT EXISTS recipient_host_channels TEXT;"))
                await conn.execute(text("ALTER TABLE ad_templates ADD COLUMN IF NOT EXISTS channel_id BIGINT;"))
                await conn.execute(text("ALTER TABLE ad_templates ADD COLUMN IF NOT EXISTS channel_title VARCHAR(255);"))
                await conn.execute(text("ALTER TABLE ad_templates ADD COLUMN IF NOT EXISTS category VARCHAR(80);"))
                await conn.execute(text("ALTER TABLE ad_templates ADD COLUMN IF NOT EXISTS marketing_angle VARCHAR(80);"))
                await conn.execute(text("ALTER TABLE ad_templates ADD COLUMN IF NOT EXISTS tone VARCHAR(50);"))
                await conn.execute(text("ALTER TABLE ad_templates ADD COLUMN IF NOT EXISTS language VARCHAR(16) DEFAULT 'ar';"))
                await conn.execute(text("ALTER TABLE telegram_accounts ALTER COLUMN api_hash TYPE TEXT;"))
            except Exception as me:
                logger.warning(f"Schema migration check notice: {me}")
        logger.info("Database initialized successfully.")
    except Exception as e:
        logger.critical(f"Failed to initialize database: {e}"); raise

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try: yield session
        except Exception: await session.rollback(); raise
        finally: await session.close()

async def add_ad_record(session: AsyncSession, telegram_account_id: int, chat_id: int, msg_id: int, expires_at: datetime, campaign_type: str = "auto", target_chat_ids: Optional[List[int]] = None, sticker_msg_id: Optional[int] = None) -> bool:
    if not msg_id or msg_id == 0: return False
    targets = target_chat_ids if target_chat_ids is not None else [chat_id]
    try:
        active_ad = ActiveAd(telegram_account_id=telegram_account_id, chat_id=chat_id, msg_id=msg_id, expires_at=expires_at, campaign_type=campaign_type, sticker_msg_id=sticker_msg_id)
        session.add(active_ad)
        log_entry = PublishLog(telegram_account_id=telegram_account_id, chat_id=chat_id, msg_id=msg_id, target_chat_ids=targets, expires_at=expires_at, status="active", sticker_msg_id=sticker_msg_id)
        session.add(log_entry)
        await session.commit()
        try:
            from cache_manager import publish_tenant_live_event
            await publish_tenant_live_event(telegram_account_id, {"type": "ads_updated", "action": "added", "chat_id": chat_id})
        except Exception:
            pass
        return True
    except Exception as e:
        await session.rollback(); logger.error(f"Error adding ad: {e}"); return False

async def get_expired_ads(session: AsyncSession) -> List[ActiveAd]:
    stmt = (
        select(ActiveAd)
        .join(TelegramAccount, ActiveAd.telegram_account_id == TelegramAccount.id)
        .where(
            ActiveAd.expires_at <= datetime.now(timezone.utc),
            TelegramAccount.status.notin_(["banned", "session_expired", "disabled"])
        )
    )
    return list((await session.execute(stmt)).scalars().all())

async def purge_stale_abandoned_ads(session: AsyncSession) -> int:
    """Purges ActiveAd records expired for >24h or belonging to inactive/banned accounts."""
    try:
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(hours=24)
        stale_stmt = select(ActiveAd).where(ActiveAd.expires_at <= cutoff)
        stale_ads = list((await session.execute(stale_stmt)).scalars().all())
        if stale_ads:
            for ad in stale_ads:
                await session.execute(
                    update(PublishLog)
                    .where(
                        PublishLog.telegram_account_id == ad.telegram_account_id,
                        PublishLog.chat_id == ad.chat_id,
                        PublishLog.msg_id == ad.msg_id,
                        PublishLog.status == "active"
                    )
                    .values(status="abandoned")
                )
                await session.delete(ad)
            await session.commit()
            logger.info(f"[DB Cleaner] Purged {len(stale_ads)} stale expired ads (>24h).")
            return len(stale_ads)
        return 0
    except Exception as e:
        await session.rollback()
        logger.error(f"Error in purge_stale_abandoned_ads: {e}")
        return 0

async def remove_ad_record(session: AsyncSession, active_ad_id: int, telegram_account_id: int) -> bool:
    try:
        stmt = select(ActiveAd).where(ActiveAd.id == active_ad_id, ActiveAd.telegram_account_id == telegram_account_id)
        ad = (await session.execute(stmt)).scalar_one_or_none()
        if not ad: return False
        await session.execute(update(PublishLog).where(PublishLog.telegram_account_id == telegram_account_id, PublishLog.chat_id == ad.chat_id, PublishLog.msg_id == ad.msg_id, PublishLog.status == "active").values(status="deleted"))
        await session.delete(ad)
        await session.commit()
        try:
            from cache_manager import publish_tenant_live_event
            await publish_tenant_live_event(telegram_account_id, {"type": "ads_updated", "action": "removed", "ad_id": active_ad_id})
        except Exception:
            pass
        return True
    except Exception as e:
        await session.rollback(); return False

async def get_setting(session: AsyncSession, telegram_account_id: int, key: str) -> Optional[str]:
    try:
        from cache_manager import redis_client
        cached_val = await redis_client.get(f"tenant:{telegram_account_id}:setting:{key}")
        if cached_val is not None:
            return None if cached_val == "__NONE__" else cached_val
    except Exception as e:
        logger.error(f"Redis get_setting error for tenant {telegram_account_id}, key {key}: {e}")

    stmt = select(Setting.value).where(Setting.telegram_account_id == telegram_account_id, Setting.key == key)
    val = (await session.execute(stmt)).scalar_one_or_none()

    try:
        from cache_manager import redis_client
        store_val = val if val is not None else "__NONE__"
        await redis_client.set(f"tenant:{telegram_account_id}:setting:{key}", store_val, ex=86400)
    except Exception as e:
        logger.error(f"Redis set_setting error for tenant {telegram_account_id}, key {key}: {e}")
    return val

async def set_setting(session: AsyncSession, telegram_account_id: int, key: str, value: str) -> None:
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    stmt = pg_insert(Setting).values(telegram_account_id=telegram_account_id, key=key, value=value)
    stmt = stmt.on_conflict_do_update(constraint="uq_account_key_settings", set_={"value": value})
    await session.execute(stmt)
    try:
        from cache_manager import redis_client
        await redis_client.set(f"tenant:{telegram_account_id}:setting:{key}", value, ex=86400)
    except Exception as e:
        logger.error(f"Failed to cache setting in Redis for tenant {telegram_account_id}, key {key}: {e}")


async def get_active_templates_for_tenant(session: AsyncSession, telegram_account_id: int) -> List[str]:
    stmt = select(AdTemplate.template_text).where(
        AdTemplate.telegram_account_id == telegram_account_id,
        AdTemplate.is_active == True,
        AdTemplate.channel_id.is_(None)
    )
    results = list((await session.execute(stmt)).scalars().all())
    if not results:
        # User-level fallback: check if any account of the same user has active templates
        user_id = (await session.execute(
            select(TelegramAccount.user_id).where(TelegramAccount.id == telegram_account_id)
        )).scalar_one_or_none()
        if user_id:
            user_stmt = select(AdTemplate.template_text).join(
                TelegramAccount, AdTemplate.telegram_account_id == TelegramAccount.id
            ).where(
                TelegramAccount.user_id == user_id,
                AdTemplate.is_active == True,
                AdTemplate.channel_id.is_(None)
            )
            results = list((await session.execute(user_stmt)).scalars().all())
    return results

async def get_channel_custom_templates(session: AsyncSession, telegram_account_id: int, channel_id: int) -> List[str]:
    """Retrieve custom templates dedicated to a specific channel."""
    stmt = select(AdTemplate.template_text).where(
        AdTemplate.telegram_account_id == telegram_account_id,
        AdTemplate.channel_id == channel_id,
        AdTemplate.is_active == True
    ).order_by(AdTemplate.created_at.asc())
    return list((await session.execute(stmt)).scalars().all())

async def get_all_channel_templates_for_tenant(session: AsyncSession, telegram_account_id: int) -> List[AdTemplate]:
    """Retrieve all channel-specific templates for a tenant."""
    stmt = select(AdTemplate).where(
        AdTemplate.telegram_account_id == telegram_account_id,
        AdTemplate.channel_id.is_not(None),
        AdTemplate.is_active == True
    ).order_by(AdTemplate.created_at.desc())
    return list((await session.execute(stmt)).scalars().all())


async def get_blacklist_for_tenant(session: AsyncSession, telegram_account_id: int) -> List[int]:
    stmt = select(Blacklist.chat_id).where(Blacklist.telegram_account_id == telegram_account_id)
    return list((await session.execute(stmt)).scalars().all())


_patches_applied = False

def apply_pyrogram_patches():
    """
    Apply monkey patches to Pyrogram to disable link previews globally
    and expand ID namespace limits for high-ID channels.
    """
    global _patches_applied
    if _patches_applied:
        return
    try:
        from pyrogram import Client
        from pyrogram.types import Message
        import pyrogram.utils

        # Patch ID limit constants for high-ID channels
        pyrogram.utils.MIN_CHANNEL_ID = -1009999999999999
        pyrogram.utils.MAX_USER_ID = 999999999999999

        # 1. Patch Client.send_message
        orig_send_message = Client.send_message
        async def patched_send_message(self, *args, **kwargs):
            if "disable_web_page_preview" not in kwargs:
                kwargs["disable_web_page_preview"] = True
            return await orig_send_message(self, *args, **kwargs)
        Client.send_message = patched_send_message

        # 2. Patch Client.edit_message_text
        orig_edit_message_text = Client.edit_message_text
        async def patched_edit_message_text(self, *args, **kwargs):
            if "disable_web_page_preview" not in kwargs:
                kwargs["disable_web_page_preview"] = True
            return await orig_edit_message_text(self, *args, **kwargs)
        Client.edit_message_text = patched_edit_message_text

        # 3. Patch Message.reply_text
        orig_reply_text = Message.reply_text
        async def patched_reply_text(self, *args, **kwargs):
            if "disable_web_page_preview" not in kwargs:
                kwargs["disable_web_page_preview"] = True
            return await orig_reply_text(self, *args, **kwargs)
        Message.reply_text = patched_reply_text

        # 4. Patch Message.reply
        orig_reply = Message.reply
        async def patched_reply(self, *args, **kwargs):
            if "disable_web_page_preview" not in kwargs:
                kwargs["disable_web_page_preview"] = True
            return await orig_reply(self, *args, **kwargs)
        Message.reply = patched_reply

        # 5. Patch Message.edit_text
        orig_edit_text = Message.edit_text
        async def patched_edit_text(self, *args, **kwargs):
            if "disable_web_page_preview" not in kwargs:
                kwargs["disable_web_page_preview"] = True
            return await orig_edit_text(self, *args, **kwargs)
        Message.edit_text = patched_edit_text

        # 6. Patch Message.edit
        orig_edit = Message.edit
        async def patched_edit(self, *args, **kwargs):
            if "disable_web_page_preview" not in kwargs:
                kwargs["disable_web_page_preview"] = True
            return await orig_edit(self, *args, **kwargs)
        Message.edit = patched_edit

        # 7. Global Hard Security Guard against Telegram Folder / Channel Mutations
        orig_invoke = Client.invoke
        FORBIDDEN_RAW_MUTATIONS = (
            "UpdateDialogFilter",
            "UpdateDialogFiltersOrder",
            "DeleteDialogFilter",
            "EditPeerFolders",
            "LeaveChatlist",
            "LeaveChannel",
            "DeleteChannel",
            "DeleteChat"
        )
        async def guarded_invoke(self, query, *args, **kwargs):
            query_type = type(query).__name__
            for forbidden in FORBIDDEN_RAW_MUTATIONS:
                if forbidden in query_type:
                    import traceback
                    tb_str = "".join(traceback.format_stack())
                    err_msg = (
                        f"🚨 [CRITICAL HARD GUARD BLOCKED] Attempted forbidden Telegram mutation: {query_type}\n"
                        f"Stack Trace:\n{tb_str}"
                    )
                    logger.critical(err_msg)
                    raise RuntimeError(f"FORBIDDEN_TELEGRAM_MUTATION_BLOCKED: {query_type} is prohibited by AutoTele Security Policy.")
            return await orig_invoke(self, query, *args, **kwargs)
        Client.invoke = guarded_invoke
        
        _patches_applied = True
        logger.info("Successfully applied Pyrogram monkey patches and Hard Security Guards.")
    except Exception as e:
        logger.error(f"Error applying Pyrogram monkey patches: {e}")



class AccountNotification(Base):
    __tablename__ = "account_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_account_id: Mapped[Optional[int]] = mapped_column(ForeignKey("telegram_accounts.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    notification_type: Mapped[str] = mapped_column(String(50), default="channel_demotion", nullable=False)  # channel_demotion, channel_kick, system_alert, campaign_done, billing
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    target_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    actor_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    actor_username: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    chat_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    chat_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now(), nullable=False)


class BroadcastCampaign(Base):
    __tablename__ = "broadcast_campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    admin_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    message_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    target_group: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    target_user_ids: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    media_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    media_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    total_targets: Mapped[int] = mapped_column(Integer, default=0)
    successful_deliveries: Mapped[int] = mapped_column(Integer, default=0)
    failed_deliveries: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(50), default="completed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    deliveries: Mapped[List["BroadcastDeliveryLog"]] = relationship("BroadcastDeliveryLog", back_populates="campaign", cascade="all, delete-orphan")


class BroadcastDeliveryLog(Base):
    __tablename__ = "broadcast_delivery_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("broadcast_campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False)  # delivered, partial, failed
    bot_delivered: Mapped[bool] = mapped_column(Boolean, default=False)
    saved_msgs_delivered: Mapped[bool] = mapped_column(Boolean, default=False)
    error_detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    campaign: Mapped["BroadcastCampaign"] = relationship("BroadcastCampaign", back_populates="deliveries")
