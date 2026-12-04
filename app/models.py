"""SQLAlchemy models."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.uplynk.states import is_running_state


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    # Flask-Login interface
    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    def get_id(self) -> str:
        return str(self.id)

    slicers: Mapped[list[Slicer]] = relationship(secondary="user_slicers", back_populates="users")
    audit_events: Mapped[list[AuditEvent]] = relationship(back_populates="user")

    def __repr__(self) -> str:
        return f"<User {self.email}>"


class UplynkAccount(Base):
    __tablename__ = "uplynk_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    workspace_id: Mapped[str] = mapped_column(String(100), nullable=False)

    # Legacy api_key used for CSL slicer control SHA1 signing
    legacy_api_key_encrypted: Mapped[str] = mapped_column(Text, nullable=False)

    # Scoped API Key (XAuth/JWT) — used for v4 API discovery.
    # All four fields come from the .env file downloaded from the Uplynk CMS.
    # Marked optional: an admin can skip this and just use manual slicer entry.
    scoped_kid: Mapped[str | None] = mapped_column(String(100), nullable=True)
    scoped_sub: Mapped[str | None] = mapped_column(String(100), nullable=True)
    scoped_private_b64_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    scoped_scp: Mapped[str | None] = mapped_column(Text, nullable=True)

    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # A paused account isn't synced or polled, and its slicers are left out of lists.
    is_paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Failover groups (#89): when they were last fetched (also the claim that
    # throttles refreshes across workers) and the last fetch error, if any.
    failover_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    failover_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    slicers: Mapped[list[Slicer]] = relationship(
        back_populates="uplynk_account", cascade="all, delete-orphan"
    )
    failover_groups: Mapped[list[FailoverGroup]] = relationship(
        back_populates="uplynk_account",
        cascade="all, delete-orphan",
        order_by="FailoverGroup.name",
    )

    @property
    def has_scoped_key(self) -> bool:
        """True if all four scoped-key fields are populated."""
        return all(
            [
                self.scoped_kid,
                self.scoped_sub,
                self.scoped_private_b64_encrypted,
                self.scoped_scp,
            ]
        )

    def __repr__(self) -> str:
        return f"<UplynkAccount {self.label}>"


CONFIG_SOURCE_START = "start"
CONFIG_SOURCE_REFRESH = "refresh"
CONFIG_SOURCE_REFRESH_STOPPED = "refresh_stopped"
CONFIG_SOURCE_UPDATE = "update"


class Slicer(Base):
    __tablename__ = "slicers"

    id: Mapped[int] = mapped_column(primary_key=True)
    uplynk_account_id: Mapped[int] = mapped_column(
        ForeignKey("uplynk_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # slicer id as returned by the Uplynk v4 API (e.g. "slicer30158")
    slicer_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    slicer_api_url: Mapped[str] = mapped_column(String(500), nullable=False)
    region: Mapped[str | None] = mapped_column(String(50), nullable=True)
    protocol: Mapped[str | None] = mapped_column(String(50), nullable=True)
    plugin_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    plugin_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # "push" | "pull" | None — meaningful for SRT, absent for other protocols.
    connection_mode: Mapped[str | None] = mapped_column(String(10), nullable=True)
    last_state: Mapped[str | None] = mapped_column(String(50), nullable=True)
    thumb_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_manual: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Configuration captured once per run (see #49): SlicerConfig JSON,
    # Fernet-encrypted because it carries the SRT/RIST passphrase.
    config_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_captured_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Set by a console Start so the next running poll re-captures even if it
    # never sees the slicer stopped; cleared once a capture succeeds.
    config_capture_pending: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), nullable=False
    )
    # Last capture failure, shown in the panel; cleared on success.
    config_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Where the stored capture came from (#59): CONFIG_SOURCE_START (the
    # automatic capture on start / re-initialize; also NULL, for captures
    # older than this column), CONFIG_SOURCE_REFRESH (the Refresh button
    # during a run), CONFIG_SOURCE_REFRESH_STOPPED (Refresh while stopped) or
    # CONFIG_SOURCE_UPDATE (a Slicer Updates change, #71).
    config_source: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (UniqueConstraint("uplynk_account_id", "slicer_id", name="uq_account_slicer"),)

    uplynk_account: Mapped[UplynkAccount] = relationship(back_populates="slicers")
    users: Mapped[list[User]] = relationship(secondary="user_slicers", back_populates="slicers")
    audit_events: Mapped[list[AuditEvent]] = relationship(back_populates="slicer")

    @property
    def thumb_version(self) -> str | None:
        """Cache-busting token for the thumbnail proxy's <img src>.

        Derived from the full thumb_url rather than assuming its filename is
        unique per frame — Uplynk's real URLs happen to end in an
        incrementing filename, but that's an upstream implementation detail
        we shouldn't rely on for correctness.
        """
        if not self.thumb_url:
            return None
        return hashlib.md5(self.thumb_url.encode()).hexdigest()[:10]

    @property
    def is_running(self) -> bool:
        """True from Initializing until Stopping — i.e. within a run."""
        return is_running_state(self.last_state)

    @property
    def config_captured_iso(self) -> str | None:
        """config_captured_at as a UTC ISO-8601 string with a Z suffix.

        SQLite hands back naive datetimes; they were written as UTC.
        """
        ts = self.config_captured_at
        if ts is None:
            return None
        ts = ts.replace(tzinfo=UTC) if ts.tzinfo is None else ts.astimezone(UTC)
        return ts.strftime("%Y-%m-%dT%H:%M:%SZ")

    @property
    def config_caption(self) -> str:
        """The config panel header's words before the capture time (#59)."""
        source = self.config_source or CONFIG_SOURCE_START
        if source == CONFIG_SOURCE_UPDATE:
            return "Updated from the console ·"
        if self.is_running:
            return "Captured at start ·" if source == CONFIG_SOURCE_START else "Refreshed ·"
        if source == CONFIG_SOURCE_START:
            return "From last run · captured"
        if source == CONFIG_SOURCE_REFRESH:
            return "From last run · refreshed"
        return "Not running · refreshed"

    @property
    def config_version(self) -> str:
        """Changes whenever the config panel would render differently.

        Rides on the polled badge so an open panel knows to reload.
        """
        captured = self.config_captured_iso or ""
        error = hashlib.md5(self.config_error.encode()).hexdigest()[:6] if self.config_error else ""
        return f"{captured}|{int(self.is_running)}|{error}"

    def __repr__(self) -> str:
        return f"<Slicer {self.slicer_id}>"


class UserSlicer(Base):
    """Association table: which users can control which slicers."""

    __tablename__ = "user_slicers"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    slicer_id: Mapped[int] = mapped_column(
        ForeignKey("slicers.id", ondelete="CASCADE"), primary_key=True
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class SlicerStar(Base):
    """A user's starred slicer: listed first in its workspace on the dashboard.

    Per user, so one person's stars don't reorder anyone else's dashboard.
    """

    __tablename__ = "slicer_stars"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    slicer_id: Mapped[int] = mapped_column(
        ForeignKey("slicers.id", ondelete="CASCADE"), primary_key=True
    )
    starred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class FailoverGroup(Base):
    """A Live Slicer failover group as last fetched from Uplynk (#89).

    Read-only mirror of GET /api/v4/failover-groups, refreshed by the
    account poll. Members are matched to console slicers when rendering.
    """

    __tablename__ = "failover_groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    uplynk_account_id: Mapped[int] = mapped_column(
        ForeignKey("uplynk_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    group_id: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    mode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    auto_failback: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    hot_warm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # A member's slicer id, "no_slicer" when on slate, or None.
    active_slicer_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Unix ms of the last failover, as Uplynk reports it.
    failover_time_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # JSON lists: [{id, desc}] and FailoverMember.to_dict() items.
    channels_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    members_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("uplynk_account_id", "group_id", name="uq_account_failover_group"),
    )

    uplynk_account: Mapped[UplynkAccount] = relationship(back_populates="failover_groups")

    def __repr__(self) -> str:
        return f"<FailoverGroup {self.name}>"


class AuditEvent(Base):
    """Record of every slicer control action attempted."""

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Nullable so we keep the record if a user/slicer is later deleted.
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    slicer_id: Mapped[int | None] = mapped_column(
        ForeignKey("slicers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    method: Mapped[str] = mapped_column(String(50), nullable=False)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    dry_run: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    user: Mapped[User | None] = relationship(back_populates="audit_events")
    slicer: Mapped[Slicer | None] = relationship(back_populates="audit_events")

    def __repr__(self) -> str:
        return f"<AuditEvent {self.method} status={self.status_code}>"


class AdminEvent(Base):
    """Record of administrative actions — user CRUD, account CRUD, slicer CRUD, sync."""

    __tablename__ = "admin_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Broad category — helps filtering in the UI. Examples:
    # 'user', 'uplynk_account', 'slicer', 'sync', 'auth'
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # Specific action — 'create', 'update', 'delete', 'assign_slicers', 'sync', etc.
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    # Free-form summary of what happened, human-readable.
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    # Optional pointer to the target object (email for user, label for account, etc.)
    target: Mapped[str | None] = mapped_column(String(255), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    actor: Mapped[User | None] = relationship()

    def __repr__(self) -> str:
        return f"<AdminEvent {self.category}.{self.action} by {self.actor_id}>"
