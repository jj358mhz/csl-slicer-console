"""Failover group monitoring (#89): refresh from Uplynk and work out roles.

The account poll calls `refresh_if_due`, which fetches an account's groups
at most once per FAILOVER_POLL_INTERVAL seconds no matter how many viewers or
workers are polling, and records a change of active slicer in the admin
audit log. Rendering reads only the stored copy.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from flask import current_app
from sqlalchemy import or_, update

from app.crypto import decrypt
from app.models import AdminEvent, FailoverGroup, Slicer, UplynkAccount, db
from app.uplynk.failover import (
    NO_SLICER,
    FailoverAPIError,
    FailoverGroupData,
    FailoverMember,
    host_of,
    list_failover_groups,
)

#: Hot-Hot, Hot-Warm, or Flexible Hot-Warm with N encoders.
HOT_WARM_LABELS = {0: "Hot-Hot", 1: "Hot-Warm"}

AUDIT_CATEGORY = "failover"

#: Seconds between forced refreshes of one account.
FORCE_MIN_INTERVAL = 5

# Roles, most urgent first.
ROLE_SLATE = "slate"
ROLE_ACTIVE = "active"
ROLE_UNHEALTHY = "unhealthy"
ROLE_DISABLED = "disabled"
ROLE_STANDBY = "standby"


def now_ms() -> int:
    return int(time.time() * 1000)


def hot_warm_label(value: int | None) -> str:
    if value is None:
        return "—"
    if value in HOT_WARM_LABELS:
        return HOT_WARM_LABELS[value]
    return f"Flexible Hot-Warm ({value} encoding)"


def fmt_failover_time(ms: int | None) -> str:
    """Unix ms as a UTC timestamp; "never" for 0/None. Template filter."""
    if not ms:
        return "never"
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


def fmt_ago(ms: int | None, at_ms: int) -> str:
    """How long before `at_ms` a Unix-ms time was: 45 s, 12 m, 3 h 5 m, 2 d 4 h."""
    if not ms:
        return ""
    s = max(0, (at_ms - ms) // 1000)
    if s < 120:
        return f"{s} s ago"
    if s < 7200:
        return f"{s // 60} m ago"
    if s < 172800:
        return f"{s // 3600} h {s % 3600 // 60} m ago"
    return f"{s // 86400} d {s % 86400 // 3600} h ago"


# ---------------------------------------------------------------------------
# Refresh


def _claim(account: UplynkAccount, min_age: int) -> bool:
    """Atomically mark the account as being refreshed, if it's due.

    The conditional UPDATE means only one worker/viewer wins each interval,
    so Uplynk sees one request per account and a change is audited once.
    """
    now = datetime.now(UTC)
    cutoff = now - timedelta(seconds=min_age)
    result = db.session.execute(
        update(UplynkAccount)
        .where(UplynkAccount.id == account.id)
        .where(
            or_(
                UplynkAccount.failover_checked_at.is_(None),
                UplynkAccount.failover_checked_at < cutoff,
            )
        )
        .values(failover_checked_at=now)
        .execution_options(synchronize_session=False)
    )
    db.session.commit()
    if result.rowcount != 1:
        return False
    db.session.refresh(account)
    return True


def refresh_if_due(account: UplynkAccount, *, force: bool = False) -> bool:
    """Fetch and store the account's failover groups if the interval has passed.

    Never raises: a failure is stored on the account (`failover_error`) and
    the previous copy is kept. Returns True if a fetch was attempted.
    """
    interval = current_app.config["FAILOVER_POLL_INTERVAL"]
    if account.is_paused or (interval <= 0 and not force):
        return False
    # A forced refresh (the page's Refresh button) still waits a few seconds
    # between fetches, so repeated clicks don't hammer Uplynk.
    # A few seconds' slack so a 30 s dashboard poll isn't skipped by jitter.
    if not _claim(account, FORCE_MIN_INTERVAL if force else max(interval - 5, 1)):
        return False

    try:
        api_key = decrypt(account.legacy_api_key_encrypted)
        fresh = list_failover_groups(
            current_app.config["UPLYNK_API_BASE"], account.workspace_id, api_key, timeout=5
        )
    except FailoverAPIError as e:
        account.failover_error = str(e)
        db.session.commit()
        current_app.logger.warning("Failover groups for %s: %s", account.label, e)
        return True
    except Exception as e:  # decrypt failure, etc. — never break the poll
        account.failover_error = f"Couldn't fetch failover groups: {e}"
        db.session.commit()
        current_app.logger.exception("Failover groups for %s", account.label)
        return True

    store_groups(account, fresh)
    return True


def store_groups(account: UplynkAccount, fresh: list[FailoverGroupData]) -> None:
    """Upsert the fetched groups, drop vanished ones and audit failovers."""
    existing = {g.group_id: g for g in account.failover_groups}
    now = datetime.now(UTC)
    seen: set[str] = set()

    for data in fresh:
        seen.add(data.group_id)
        row = existing.get(data.group_id)
        if row is None:
            row = FailoverGroup(uplynk_account_id=account.id, group_id=data.group_id)
            account.failover_groups.append(row)
        else:
            _audit_change(account, row, data)
        row.name = data.name[:255]
        row.mode = data.mode
        row.auto_failback = data.auto_failback
        row.hot_warm = data.hot_warm
        row.active_slicer_id = data.active_slicer_id
        row.failover_time_ms = data.failover_time_ms
        row.channels_json = json.dumps(data.channels)
        row.members_json = json.dumps([m.to_dict() for m in data.members])
        row.fetched_at = now

    for group_id, row in existing.items():
        if group_id not in seen:
            db.session.delete(row)

    account.failover_error = None
    db.session.commit()


def _audit_change(account: UplynkAccount, row: FailoverGroup, data: FailoverGroupData) -> None:
    """Record a change of active slicer, or a failover we missed between polls."""
    old, new = row.active_slicer_id, data.active_slicer_id
    time_changed = (data.failover_time_ms or 0) != (row.failover_time_ms or 0)
    if old == new and not time_changed:
        return

    def name(slicer_id: str | None) -> str:
        if slicer_id == NO_SLICER:
            return "slate"
        return slicer_id or "none"

    if old != new:
        action = "slate" if new == NO_SLICER else "failover"
        what = f"active {name(old)} → {name(new)}"
    else:
        action = "failover"
        what = f"failed over and back to {name(new)} between polls"
    summary = f"{account.label} · {data.name}: {what} (last failover {fmt_failover_time(data.failover_time_ms)})"
    db.session.add(
        AdminEvent(
            actor_id=None,
            category=AUDIT_CATEGORY,
            action=action,
            summary=summary,
            target=data.name[:255],
        )
    )


# ---------------------------------------------------------------------------
# Rendering


@dataclass(frozen=True)
class MemberView:
    """A group member with its role, and the console slicer it matched."""

    member: FailoverMember
    role: str
    slicer: Slicer | None

    @property
    def blocked_until_ms(self) -> int:
        return self.member.blacklist_until_ms


@dataclass(frozen=True)
class GroupView:
    group: FailoverGroup
    channels: list[dict[str, str]]
    members: list[MemberView]

    @property
    def on_slate(self) -> bool:
        return self.group.active_slicer_id == NO_SLICER

    @property
    def active(self) -> MemberView | None:
        return next((m for m in self.members if m.role == ROLE_ACTIVE), None)

    @property
    def hot_warm_label(self) -> str:
        return hot_warm_label(self.group.hot_warm)

    @property
    def single_point_of_failure(self) -> bool:
        """At most one member could take the feed right now."""
        usable = [m for m in self.members if m.role in (ROLE_ACTIVE, ROLE_STANDBY)]
        return len(usable) <= 1

    def role_of(self, slicer: Slicer) -> MemberView | None:
        return next((m for m in self.members if m.slicer is slicer), None)


def member_role(group: FailoverGroup, member: FailoverMember, at_ms: int) -> str:
    if group.active_slicer_id == NO_SLICER:
        return ROLE_SLATE
    if member.slicer_id == group.active_slicer_id:
        return ROLE_ACTIVE
    if member.is_blocked(at_ms):
        return ROLE_UNHEALTHY
    if not member.enabled:
        return ROLE_DISABLED
    return ROLE_STANDBY


def _matches(member: FailoverMember, slicer: Slicer) -> bool:
    """Match on slicer id; fall back to the API host (to be confirmed, #89)."""
    if member.slicer_id == slicer.slicer_id:
        return True
    host = host_of(slicer.slicer_api_url)
    return bool(host and member.hostname and member.hostname.lower() == host)


def build_view(group: FailoverGroup, slicers: Iterable[Slicer], at_ms: int) -> GroupView:
    candidates = list(slicers)
    members = []
    for d in json.loads(group.members_json or "[]"):
        member = FailoverMember.from_dict(d)
        match = next((s for s in candidates if _matches(member, s)), None)
        members.append(MemberView(member, member_role(group, member, at_ms), match))
    members.sort(key=lambda m: (m.role != ROLE_ACTIVE, m.member.order or 999, m.member.slicer_id))
    return GroupView(group, json.loads(group.channels_json or "[]"), members)


def all_groups() -> list[FailoverGroup]:
    """Stored groups on every unpaused account."""
    return (
        db.session.query(FailoverGroup)
        .join(UplynkAccount)
        .filter(UplynkAccount.is_paused.is_(False))
        .order_by(FailoverGroup.name)
        .all()
    )


def roles_for(slicers: Iterable[Slicer]) -> dict[int, list[tuple[GroupView, MemberView]]]:
    """For each slicer (by row id) the groups it's in and its role in each.

    Groups from every unpaused account are considered, since a group can
    include slicers shared from another owner.
    """
    slicers = list(slicers)
    if not slicers:
        return {}
    at = now_ms()
    out: dict[int, list[tuple[GroupView, MemberView]]] = {}
    seen_groups: set[str] = set()
    for group in all_groups():
        if group.group_id in seen_groups:  # the same group shared to two accounts
            continue
        seen_groups.add(group.group_id)
        view = build_view(group, slicers, at)
        for m in view.members:
            if m.slicer is not None:
                out.setdefault(m.slicer.id, []).append((view, m))
    return out
