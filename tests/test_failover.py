"""Failover group monitoring (#89)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import zlib
from unittest.mock import MagicMock, patch

import pytest

from app.crypto import encrypt
from app.models import AdminEvent, FailoverGroup, Slicer, UplynkAccount, User, db
from app.slicers import failover as fo
from app.uplynk import failover as api


def _group(**over):
    g = {
        "@id": "/api/v4/failover-groups/g1",
        "@type": "FailoverGroup",
        "id": "g1",
        "owner": "ws",
        "name": "Main pair",
        "hot_warm": 0,
        "mode": "prioritized",
        "auto_failback": True,
        "failover_time": 1764756000000,
        "active": None,
        "active_slicer_id": "s1",
        "channels": [{"id": "c1", "desc": "Channel One"}],
        "slicers": [
            {
                "id": "s1",
                "blacklist_until": 0,
                "order": 1,
                "status": {"state": 0, "thumb_url": "http://t/1.jpg"},
                "hostname": "s1.slicer.uplynk.net",
                "enabled": True,
            },
            {
                "id": "s2",
                "blacklist_until": 0,
                "order": 2,
                "status": {"state": 0},
                "hostname": "s2.slicer.uplynk.net",
                "enabled": True,
            },
            {
                "id": "ext9",
                "blacklist_until": 0,
                "order": 3,
                "status": {"state": -1},
                "hostname": "ext9.slicer.uplynk.net",
                "enabled": False,
            },
        ],
    }
    g.update(over)
    return g


def _response(body, status=200):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = body
    r.text = json.dumps(body)
    return r


# ---------------------------------------------------------------------------
# API client


def test_sign_classic_round_trips():
    params = api.sign_classic("owner1", "secret", timestamp=1700000000)
    decoded = json.loads(zlib.decompress(base64.b64decode(params["msg"])))
    assert decoded == {"_owner": "owner1", "_timestamp": 1700000000}
    expected = hmac.new(b"secret", params["msg"].encode(), hashlib.sha256).hexdigest()
    assert params["sig"] == expected


def test_list_parses_and_sends_signed_get():
    session = MagicMock()
    # total_items is documented as a string; accept either.
    session.get.return_value = _response(
        {"@type": "Collection", "items": [_group()], "total_items": "1"}
    )
    groups = api.list_failover_groups("https://services.example/", "ws", "k", session=session)
    url = session.get.call_args.args[0]
    assert url == "https://services.example/api/v4/failover-groups"
    assert set(session.get.call_args.kwargs["params"]) == {"msg", "sig"}

    (g,) = groups
    assert g.group_id == "g1" and g.name == "Main pair" and g.mode == "prioritized"
    assert g.active_slicer_id == "s1" and g.failover_time_ms == 1764756000000
    assert g.channels == [{"id": "c1", "desc": "Channel One"}]
    assert [m.slicer_id for m in g.members] == ["s1", "s2", "ext9"]
    assert g.members[2].enabled is False and g.members[2].state_label == "Inactive"


def test_parse_is_defensive():
    g = api.FailoverGroupData.from_api(
        {
            "id": 42,
            "hot_warm": "3",
            "failover_time": 0,
            "auto_failback": "yes",
            "slicers": [{"id": "a", "order": "2", "blacklist_until": None}, {"no": "id"}, "junk"],
            "channels": None,
        }
    )
    assert g.group_id == "42" and g.name == "42"
    assert g.hot_warm == 3 and g.failover_time_ms is None and g.auto_failback is None
    assert len(g.members) == 1 and g.members[0].order == 2
    assert g.members[0].blacklist_until_ms == 0 and g.members[0].enabled is True


@pytest.mark.parametrize(
    "status,body,match",
    [
        (401, {"error": 1, "msg": "Not entitled"}, "refused"),
        (500, {"oops": 1}, "HTTP 500"),
        (200, {"error": 1, "msg": "bad sig"}, "bad sig"),
        (200, {"total_items": 0}, "no items"),
    ],
)
def test_list_errors(status, body, match):
    session = MagicMock()
    session.get.return_value = _response(body, status)
    with pytest.raises(api.FailoverAPIError, match=match):
        api.list_failover_groups("https://x", "ws", "k", session=session)


# ---------------------------------------------------------------------------
# Roles


def _row(**over):
    data = api.FailoverGroupData.from_api(_group(**over))
    return FailoverGroup(
        group_id=data.group_id,
        name=data.name,
        active_slicer_id=data.active_slicer_id,
        failover_time_ms=data.failover_time_ms,
        hot_warm=data.hot_warm,
        channels_json=json.dumps(data.channels),
        members_json=json.dumps([m.to_dict() for m in data.members]),
    )


def _slicer(name, url=None, pk=None):
    return Slicer(id=pk, slicer_id=name, slicer_api_url=url or f"https://ingest/{name}")


def test_roles():
    s1, s2 = _slicer("s1", pk=1), _slicer("s2", pk=2)
    view = fo.build_view(_row(), [s1, s2], at_ms=0)
    roles = {m.member.slicer_id: m.role for m in view.members}
    assert roles == {"s1": "active", "s2": "standby", "ext9": "disabled"}
    assert view.active.slicer is s1
    assert next(m for m in view.members if m.member.slicer_id == "ext9").slicer is None
    assert not view.on_slate and not view.single_point_of_failure
    assert view.hot_warm_label == "Hot-Hot"


def test_unhealthy_until_expiry_and_single_point_of_failure():
    slicers = _group()["slicers"]
    slicers[1]["blacklist_until"] = 5000
    view = fo.build_view(_row(slicers=slicers), [], at_ms=4000)
    assert [m.role for m in view.members] == ["active", "unhealthy", "disabled"]
    assert view.single_point_of_failure
    later = fo.build_view(_row(slicers=slicers), [], at_ms=6000)
    assert later.members[1].role == "standby"


def test_slate():
    view = fo.build_view(_row(active_slicer_id="no_slicer"), [], at_ms=0)
    assert view.on_slate and view.active is None
    assert {m.role for m in view.members} == {"slate"}


def test_matches_by_hostname_when_ids_differ():
    s = _slicer("cloud-123", url="https://s2.slicer.uplynk.net/api", pk=7)
    view = fo.build_view(_row(), [s], at_ms=0)
    assert next(m for m in view.members if m.member.slicer_id == "s2").slicer is s


def test_hot_warm_labels_and_ago():
    assert [fo.hot_warm_label(v) for v in (None, 0, 1, 3)] == [
        "—",
        "Hot-Hot",
        "Hot-Warm",
        "Flexible Hot-Warm (3 encoding)",
    ]
    assert fo.fmt_ago(None, 0) == ""
    assert fo.fmt_ago(0 + 1, 45_001) == "45 s ago"
    assert fo.fmt_ago(1, 3 * 86400_000 + 3600_000 + 1) == "3 d 1 h ago"


# ---------------------------------------------------------------------------
# Refresh, throttling and audit


@pytest.fixture
def account(app):
    acct = UplynkAccount(label="Acct", workspace_id="ws", legacy_api_key_encrypted=encrypt("k"))
    db.session.add(acct)
    db.session.flush()
    for name in ("s1", "s2"):
        db.session.add(
            Slicer(
                uplynk_account_id=acct.id,
                slicer_id=name,
                slicer_api_url=f"https://ingest.example.com/{name}",
                is_active=True,
            )
        )
    db.session.commit()
    return acct


def _fetch_returns(*groups):
    return patch(
        "app.slicers.failover.list_failover_groups",
        return_value=[api.FailoverGroupData.from_api(g) for g in groups],
    )


def test_refresh_stores_and_throttles(app, account):
    with _fetch_returns(_group()) as fetch:
        assert fo.refresh_if_due(account)
        assert not fo.refresh_if_due(account)  # within the interval
        assert fetch.call_count == 1
        assert fetch.call_args.args[1:] == ("ws", "k")
    (row,) = account.failover_groups
    assert row.name == "Main pair" and row.active_slicer_id == "s1"
    assert account.failover_error is None
    # First sight of a group isn't a failover.
    assert db.session.query(AdminEvent).count() == 0


def test_refresh_off_and_paused(app, account):
    app.config["FAILOVER_POLL_INTERVAL"] = 0
    with _fetch_returns(_group()) as fetch:
        assert not fo.refresh_if_due(account)
        assert fo.refresh_if_due(account, force=True)
        account.is_paused = True
        assert not fo.refresh_if_due(account, force=True)
    assert fetch.call_count == 1


def _expire(account):
    account.failover_checked_at = None
    db.session.commit()


def test_failover_slate_and_missed_failover_are_audited(app, account):
    with _fetch_returns(_group()):
        fo.refresh_if_due(account)
    _expire(account)
    with _fetch_returns(_group(active_slicer_id="s2", failover_time=1764757000000)):
        fo.refresh_if_due(account)
    _expire(account)
    with _fetch_returns(_group(active_slicer_id="no_slicer", failover_time=1764758000000)):
        fo.refresh_if_due(account)
    _expire(account)
    with _fetch_returns(_group(active_slicer_id="no_slicer", failover_time=1764759000000)):
        fo.refresh_if_due(account)
    _expire(account)
    with _fetch_returns(_group(active_slicer_id="no_slicer", failover_time=1764759000000)):
        fo.refresh_if_due(account)  # unchanged: no event

    events = db.session.query(AdminEvent).order_by(AdminEvent.id).all()
    assert [(e.category, e.action, e.actor_id) for e in events] == [
        ("failover", "failover", None),
        ("failover", "slate", None),
        ("failover", "failover", None),
    ]
    assert "active s1 → s2" in events[0].summary
    assert "active s2 → slate" in events[1].summary
    assert "failed over and back to slate" in events[2].summary
    assert events[0].target == "Main pair"


def test_vanished_groups_are_removed(app, account):
    with _fetch_returns(_group(), _group(id="g2", name="Other")):
        fo.refresh_if_due(account)
    assert len(account.failover_groups) == 2
    _expire(account)
    with _fetch_returns(_group()):
        fo.refresh_if_due(account)
    assert [g.group_id for g in account.failover_groups] == ["g1"]


def test_error_keeps_last_copy(app, account):
    with _fetch_returns(_group()):
        fo.refresh_if_due(account)
    _expire(account)
    with patch(
        "app.slicers.failover.list_failover_groups",
        side_effect=api.FailoverAPIError("HTTP 401: refused"),
    ):
        assert fo.refresh_if_due(account)
    assert account.failover_error == "HTTP 401: refused"
    assert len(account.failover_groups) == 1


def test_claim_lets_only_one_refresh_through(app, account):
    account.failover_checked_at = None
    db.session.commit()
    assert fo._claim(account, 30)
    assert not fo._claim(account, 30)
    assert account.failover_checked_at is not None


# ---------------------------------------------------------------------------
# Pages


def _login(client, email="test@example.com", password="test-password-123"):
    client.post(
        "/auth/login",
        data={"email": email, "password": password, "submit": "Sign in"},
        follow_redirects=True,
    )


def _ids(name):
    return db.session.query(Slicer).filter_by(slicer_id=name).one().id


def test_dashboard_chips_and_poll(app, client, account):
    with _fetch_returns(_group()):
        fo.refresh_if_due(account)
    s1, s2 = _ids("s1"), _ids("s2")
    _login(client)
    page = client.get("/").get_data(as_text=True)
    assert f'id="failover-{s1}"' in page
    chip1 = page.split(f'id="failover-{s1}"')[1].split("</span>")[0]
    chip2 = page.split(f'id="failover-{s2}"')[1].split("</span>")[0]
    assert "badge--failover--active" in chip1 and "⇄ Active" in chip1
    assert "⇄ Standby #2" in chip2

    _expire(account)
    with (
        patch("app.slicers.routes.poll_account_slicer_states") as poll,
        _fetch_returns(_group(active_slicer_id="no_slicer")),
    ):
        poll.return_value = db.session.query(Slicer).all()
        body = client.get(f"/slicers/accounts/{account.id}/slicer-states").get_data(as_text=True)
    assert f'id="failover-{s1}" class="slicer-card__failover" hx-swap-oob="true"' in body
    assert body.count("⛔ On slate") == 2


def test_failover_page_admin(app, client, account):
    with _fetch_returns(_group()):
        fo.refresh_if_due(account)
    _login(client)
    page = client.get("/failover").get_data(as_text=True)
    assert "Main pair" in page and "Channel One" in page
    assert "Hot-Hot" in page and "prioritized" in page
    assert "external" in page  # ext9 isn't in the console
    assert f'href="/#slicer-{_ids("s1")}"' in page


def test_failover_page_shows_error(app, client, account):
    with patch(
        "app.slicers.failover.list_failover_groups",
        side_effect=api.FailoverAPIError("HTTP 403: nope"),
    ):
        _login(client)
        page = client.get("/failover").get_data(as_text=True)
    assert "fetch failover groups: HTTP 403: nope" in page


def test_failover_page_user_sees_only_their_groups(app, client, account):
    from app.auth.passwords import hash_password

    user = User(email="op@example.com", password_hash=hash_password("op-password-123"))
    user.slicers.append(db.session.query(Slicer).filter_by(slicer_id="s2").one())
    db.session.add(user)
    db.session.commit()
    with _fetch_returns(_group(), _group(id="g2", name="Not mine", slicers=[{"id": "zz"}])):
        fo.refresh_if_due(account)
    _login(client, "op@example.com", "op-password-123")
    page = client.get("/failover").get_data(as_text=True)
    assert "Main pair" in page and "Not mine" not in page
    # s1 isn't theirs: listed, but not linked to a card.
    assert f'href="/#slicer-{_ids("s1")}"' not in page
    assert f'href="/#slicer-{_ids("s2")}"' in page


def test_audit_log_shows_uplynk_actor(app, client, account):
    db.session.add(
        AdminEvent(actor_id=None, category="failover", action="failover", summary="x → y")
    )
    db.session.commit()
    _login(client)
    page = client.get("/admin/audit?tab=admin").get_data(as_text=True)
    assert "(Uplynk)" in page


def test_failover_page_has_workspace_nav_and_badges(app, client, account):
    with _fetch_returns(_group(), _group(id="g2", name="Slated", active_slicer_id="no_slicer")):
        fo.refresh_if_due(account)
    _login(client)
    page = client.get("/failover").get_data(as_text=True)
    assert 'class="workspace-nav__chip"' in page and 'data-target="section-Acct"' in page
    assert 'id="section-Acct"' in page and "account-section__chevron" in page
    assert 'id="collapse-all-btn"' in page and 'id="expand-all-btn"' in page
    assert "⛔ 1 on slate" in page
    assert "csl-console:collapsed-failover-sections" in page


def test_refresh_button_forces_a_fetch_with_a_floor(app, client, account):
    _login(client)
    with _fetch_returns(_group()) as fetch:
        r = client.post(f"/failover/accounts/{account.id}/refresh")
        assert r.status_code == 302 and r.headers["Location"].endswith("/failover#section-Acct")
        client.post(f"/failover/accounts/{account.id}/refresh")  # within 5 s: skipped
    assert fetch.call_count == 1
    assert client.post("/failover/accounts/999/refresh").status_code == 404


def test_refresh_button_needs_a_slicer_on_the_account(app, client, account):
    from app.auth.passwords import hash_password

    db.session.add(User(email="op@example.com", password_hash=hash_password("op-password-123")))
    db.session.commit()
    _login(client, "op@example.com", "op-password-123")
    assert client.post(f"/failover/accounts/{account.id}/refresh").status_code == 403
