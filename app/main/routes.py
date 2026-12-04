"""Public routes: dashboard, history, and health check."""

from __future__ import annotations

from itertools import groupby

from flask import abort, current_app, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.main import bp
from app.models import AuditEvent, Slicer, SlicerStar, UplynkAccount, db
from app.player import channel_health
from app.slicers.failover import (
    all_groups,
    build_view,
    fmt_ago,
    now_ms,
    refresh_if_due,
    roles_for,
)
from app.slicers.service import user_can_control
from app.slicers.updates import syncable_accounts


@bp.route("/")
@login_required
def index() -> str:
    if current_user.is_admin:
        slicers = (
            db.session.query(Slicer)
            .filter_by(is_active=True)
            .join(UplynkAccount)
            .filter(UplynkAccount.is_paused.is_(False))
            .order_by(UplynkAccount.label, Slicer.slicer_id)
            .all()
        )
    else:
        slicers = sorted(
            (s for s in current_user.slicers if not s.uplynk_account.is_paused),
            key=lambda s: (s.uplynk_account.label, s.slicer_id),
        )

    starred = {
        slicer_id
        for (slicer_id,) in db.session.query(SlicerStar.slicer_id).filter_by(
            user_id=current_user.id
        )
    }
    # Starred slicers first within each workspace.
    slicers = sorted(
        slicers, key=lambda s: (s.uplynk_account.label, s.id not in starred, s.slicer_id)
    )
    groups = [
        (label, list(items))
        for label, items in groupby(slicers, key=lambda s: s.uplynk_account.label)
    ]
    return render_template(
        "main/index.html",
        groups=groups,
        sync_accounts=syncable_accounts() if current_user.is_admin else [],
        total=len(slicers),
        starred=starred,
        query=request.args.get("q", ""),
        player_health=channel_health(),
        failover=roles_for(slicers),
    )


@bp.route("/failover")
@login_required
def failover() -> str:
    """Failover groups (#89): every group, or for a user, those with their slicers."""
    accounts = (
        db.session.query(UplynkAccount)
        .filter(UplynkAccount.is_paused.is_(False))
        .order_by(UplynkAccount.label)
        .all()
    )
    if not current_user.is_admin:
        mine = {s.uplynk_account_id for s in current_user.slicers}
        accounts = [a for a in accounts if a.id in mine]
    for account in accounts:
        refresh_if_due(account)

    candidates = (
        db.session.query(Slicer)
        .filter_by(is_active=True)
        .join(UplynkAccount)
        .filter(UplynkAccount.is_paused.is_(False))
        .all()
    )
    at = now_ms()
    views = [build_view(g, candidates, at) for g in all_groups()]
    if not current_user.is_admin:
        views = [
            v
            for v in views
            if any(
                m.slicer is not None and user_can_control(current_user, m.slicer) for m in v.members
            )
        ]
    # One section per account: those polled here, plus any account whose
    # shared group includes one of this user's slicers.
    by_account: dict[int, list] = {a.id: [] for a in accounts}
    account_rows = {a.id: a for a in accounts}
    for v in views:
        account_rows.setdefault(v.group.uplynk_account_id, v.group.uplynk_account)
        by_account.setdefault(v.group.uplynk_account_id, []).append(v)
    sections = sorted(
        ((account_rows[aid], vs) for aid, vs in by_account.items()),
        key=lambda pair: pair[0].label,
    )
    # Header badges, so a collapsed section still shows trouble.
    summaries = {
        account.id: {
            "slate": sum(1 for v in vs if v.on_slate),
            "spof": sum(1 for v in vs if not v.on_slate and v.single_point_of_failure),
        }
        for account, vs in sections
    }
    return render_template(
        "main/failover.html",
        summaries=summaries,
        sections=sections,
        total=len(views),
        now_ms=at,
        ago=lambda ms: fmt_ago(ms, at),
        can_open=lambda s: s is not None and user_can_control(current_user, s),
        poll_interval=current_app.config["FAILOVER_POLL_INTERVAL"],
    )


@bp.route("/failover/accounts/<int:account_id>/refresh", methods=["POST"])
@login_required
def failover_refresh(account_id: int):
    """Fetch one account's failover groups now (the section's Refresh button)."""
    account = db.session.get(UplynkAccount, account_id)
    if account is None:
        abort(404)
    if not current_user.is_admin and not any(
        s.uplynk_account_id == account.id for s in current_user.slicers
    ):
        abort(403)
    refresh_if_due(account, force=True)
    return redirect(url_for("main.failover", _anchor=f"section-{account.label}"))


@bp.route("/history")
@login_required
def history() -> str:
    events = (
        db.session.query(AuditEvent)
        .filter_by(user_id=current_user.id)
        .order_by(AuditEvent.timestamp.desc())
        .limit(200)
        .all()
    )
    return render_template("main/history.html", events=events)


@bp.route("/health")
def health():
    return jsonify(status="ok")
