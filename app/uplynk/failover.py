"""Client for Uplynk Live Slicer failover groups (#89), read-only.

GET /api/v4/failover-groups lists every group on the account with its member
slicers, so one call per account covers every slicer the console shows.
See https://docs.uplynk.com/reference/live-slicer-failover.

The failover docs only show Uplynk's classic v4 auth, not scoped keys: a
`msg` query param (base64 of zlib-compressed JSON carrying `_owner` and
`_timestamp`) and `sig`, its HMAC-SHA256 keyed with the account's API key.
The console already stores both: `workspace_id` is the owner ID and the
legacy API key is the secret.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import zlib
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

import requests

LIST_ENDPOINT = "/api/v4/failover-groups"

#: `active_slicer_id` when the group's feed is switched to slate.
NO_SLICER = "no_slicer"

#: Member `status.state` codes.
MEMBER_STATES = {
    -1: "Inactive",
    0: "Slicing",
    1: "Ad Break",
    2: "Replacing Content",
    3: "Blackout",
}


class FailoverAPIError(RuntimeError):
    """Raised when the failover-groups call fails or returns something unusable."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def sign_classic(owner: str, api_key: str, timestamp: int | None = None) -> dict[str, str]:
    """Build the classic v4 `msg` and `sig` query params."""
    msg_json = json.dumps(
        {"_owner": owner, "_timestamp": int(time.time()) if timestamp is None else timestamp}
    )
    msg = base64.b64encode(zlib.compress(msg_json.encode(), 9)).decode()
    sig = hmac.new(api_key.encode(), msg.encode(), hashlib.sha256).hexdigest()
    return {"msg": msg, "sig": sig}


def _int(value: Any) -> int | None:
    """An int from an int or numeric string; None for anything else."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return None
    if isinstance(value, float):
        return int(value)
    return None


@dataclass(frozen=True)
class FailoverMember:
    """One slicer in a failover group."""

    slicer_id: str
    hostname: str | None
    enabled: bool
    order: int | None
    blacklist_until_ms: int  # 0 = not blocked for health
    state: int | None
    thumb_url: str | None

    @classmethod
    def from_api(cls, item: dict[str, Any]) -> FailoverMember:
        status = item.get("status") if isinstance(item.get("status"), dict) else {}
        enabled = item.get("enabled")
        return cls(
            slicer_id=str(item.get("id") or ""),
            hostname=item.get("hostname") or None,
            # Missing means eligible: Uplynk only documents false as "disabled".
            enabled=enabled is not False,
            order=_int(item.get("order")),
            blacklist_until_ms=_int(item.get("blacklist_until")) or 0,
            state=_int(status.get("state")),
            thumb_url=status.get("thumb_url") or None,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "slicer_id": self.slicer_id,
            "hostname": self.hostname,
            "enabled": self.enabled,
            "order": self.order,
            "blacklist_until_ms": self.blacklist_until_ms,
            "state": self.state,
            "thumb_url": self.thumb_url,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> FailoverMember:
        return cls(**{k: d.get(k) for k in cls.__dataclass_fields__})

    @property
    def state_label(self) -> str:
        if self.state is None:
            return "—"
        return MEMBER_STATES.get(self.state, f"state {self.state}")

    def is_blocked(self, now_ms: int) -> bool:
        return self.blacklist_until_ms > now_ms


@dataclass(frozen=True)
class FailoverGroupData:
    """A failover group as returned by the API."""

    group_id: str
    name: str
    mode: str | None
    auto_failback: bool | None
    hot_warm: int | None
    active_slicer_id: str | None
    failover_time_ms: int | None
    channels: list[dict[str, str]] = field(default_factory=list)
    members: list[FailoverMember] = field(default_factory=list)

    @classmethod
    def from_api(cls, item: dict[str, Any]) -> FailoverGroupData:
        channels = [
            {"id": str(c.get("id") or ""), "desc": str(c.get("desc") or "")}
            for c in item.get("channels") or []
            if isinstance(c, dict)
        ]
        members = [
            FailoverMember.from_api(s)
            for s in item.get("slicers") or []
            if isinstance(s, dict) and s.get("id")
        ]
        auto_failback = item.get("auto_failback")
        return cls(
            group_id=str(item["id"]),
            name=str(item.get("name") or item["id"]),
            mode=item.get("mode") or None,
            auto_failback=auto_failback if isinstance(auto_failback, bool) else None,
            hot_warm=_int(item.get("hot_warm")),
            active_slicer_id=item.get("active_slicer_id") or None,
            # 0 means it has never failed over.
            failover_time_ms=_int(item.get("failover_time")) or None,
            channels=channels,
            members=members,
        )


def list_failover_groups(
    api_base: str,
    owner: str,
    api_key: str,
    *,
    timeout: int = 10,
    session: requests.Session | None = None,
) -> list[FailoverGroupData]:
    """GET /api/v4/failover-groups for one account.

    - owner: the account's workspace (owner) ID
    - api_key: the legacy API key, already decrypted
    """
    url = api_base.rstrip("/") + LIST_ENDPOINT
    http = session or requests.Session()
    try:
        response = http.get(
            url,
            params=sign_classic(owner, api_key),
            headers={"Accept": "application/json"},
            timeout=timeout,
        )
    except requests.RequestException as e:
        raise FailoverAPIError(f"Failover groups request failed: {e}") from e

    if response.status_code in (401, 403):
        raise FailoverAPIError(
            f"HTTP {response.status_code}: Uplynk refused the account's workspace ID and "
            f"legacy API key for failover groups — {response.text[:200]}",
            status_code=response.status_code,
        )
    if not 200 <= response.status_code < 300:
        raise FailoverAPIError(
            f"HTTP {response.status_code}: {response.text[:200]}",
            status_code=response.status_code,
        )

    try:
        body = response.json()
    except ValueError as e:
        raise FailoverAPIError(f"Failover groups response wasn't JSON: {e}") from e
    if not isinstance(body, dict):
        raise FailoverAPIError("Failover groups response wasn't a JSON object")
    # Classic v4 errors can arrive as HTTP 200 with an error field.
    if body.get("error") and "items" not in body:
        raise FailoverAPIError(f"Uplynk error: {body.get('msg') or body.get('error')}")

    items = body.get("items")
    if not isinstance(items, list):
        raise FailoverAPIError("Failover groups response has no items list")
    return [FailoverGroupData.from_api(i) for i in items if isinstance(i, dict) and i.get("id")]


def host_of(url: str | None) -> str | None:
    """Lowercased hostname of a URL, or None."""
    if not url:
        return None
    try:
        return (urlparse(url).hostname or "").lower() or None
    except ValueError:
        return None
