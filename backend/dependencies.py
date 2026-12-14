"""Shared dependencies: auth, role checking, helpers, constants."""

import os
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from courtyard_helpers import countdown_days, years_since
from group_wording import group_label_for_community
from db import (
    communities_collection,
    notification_events_collection,
    notification_preferences_collection,
    user_sessions_collection,
    users_collection,
)
from security import create_access_token, decode_token
from pricing import (
    REUNION_PASS,
    REUNION_PASS_MAX_MEMBERS,
    REUNION_PASS_PLAN_ID,
    STRIPE_PRICE_IDS,
    SUBSCRIPTION_TIERS,
    TIER_ORDER,
    is_reunion_pass,
)
from subscription_lifecycle import PAID_ACCESS_STATUSES, subscription_has_paid_access

bearer_scheme = HTTPBearer(auto_error=False)
ROLE_ORDER = {"member": 1, "organizer": 2, "host": 3}

CONTRIBUTION_PACKAGES = {
    "community-dues": {
        "id": "community-dues",
        "label": "Community Dues",
        "amount": 25.00,
        "description": "Support day-to-day coordination, reminders, and planning.",
    },
    "reunion-fund": {
        "id": "reunion-fund",
        "label": "Reunion Fund",
        "amount": 50.00,
        "description": "Help cover venue, food, keepsakes, and travel support.",
    },
    "legacy-circle": {
        "id": "legacy-circle",
        "label": "Legacy Circle",
        "amount": 100.00,
        "description": "Strengthen archives, oral histories, and scholarship pools.",
    },
}


def get_community_tier(subscription: dict | None) -> dict:
    """Return the tier config for a subscription, defaulting to seedling."""
    if not subscription_has_paid_access(subscription):
        return SUBSCRIPTION_TIERS["seedling"]
    if is_reunion_pass(subscription):
        return reunion_pass_tier()
    return SUBSCRIPTION_TIERS.get(
        subscription.get("plan_id", "seedling"), SUBSCRIPTION_TIERS["seedling"]
    )


def reunion_pass_tier() -> dict:
    """The capability set a Reunion Pass confers.

    The pass is not in SUBSCRIPTION_TIERS (see pricing.REUNION_PASS), so it is
    resolved here: the capabilities of `grants_tier` with the member cap
    lifted. Returned as a copy — callers must never mutate the catalog.
    """
    tier = deepcopy(SUBSCRIPTION_TIERS[REUNION_PASS["grants_tier"]])
    tier["id"] = REUNION_PASS_PLAN_ID
    tier["name"] = REUNION_PASS["name"]
    tier["tagline"] = REUNION_PASS["tagline"]
    if REUNION_PASS["unlimited_members"]:
        tier["max_members"] = REUNION_PASS_MAX_MEMBERS
    return tier


# ---------------------------------------------------------------------------
# Tier enforcement helpers
# ---------------------------------------------------------------------------


async def _get_active_subscription(community_id: str) -> dict | None:
    """Fetch the active subscription for a community."""
    from db import subscriptions_collection

    return await subscriptions_collection.find_one(
        {"community_id": community_id, "status": {"$in": list(PAID_ACCESS_STATUSES)}},
        {"_id": 0},
    )


async def get_tier_for_community(community_id: str) -> dict:
    """Look up the active subscription and return the tier config."""
    sub = await _get_active_subscription(community_id)
    return get_community_tier(sub)


def require_tier_feature(tier: dict, feature_key: str) -> None:
    """Raise 403 if the tier does not include the requested feature."""
    limits = tier.get("limits", {})
    if not limits.get(feature_key, False):
        tier_name = tier.get("name", "your current plan")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"{feature_key.replace('_', ' ').title()} is not available on the {tier_name} plan. Please upgrade to access this feature.",
        )


async def require_feature(current_user: dict[str, Any], feature_key: str) -> dict:
    """Convenience: look up tier and enforce a boolean feature gate. Returns the tier."""
    tier = await get_tier_for_community(current_user["community_id"])
    require_tier_feature(tier, feature_key)
    return tier


async def enforce_member_limit(community_id: str) -> None:
    """Raise 403 if the community has reached its member cap for the tier."""
    tier = await get_tier_for_community(community_id)
    member_count = await users_collection.count_documents(
        {"community_id": community_id}
    )
    max_members = tier.get("max_members", 10)
    if member_count >= max_members:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            # The person who hits this is joining, not the host, so point them at the host.
            detail=f"This family has reached its {tier['name']} plan limit of {max_members} members. The family host can upgrade the plan to make room.",
        )


async def enforce_subyard_limit(community_id: str) -> None:
    """Raise 403 if the community has reached its subyard cap for the tier."""
    from db import subyards_collection

    tier = await get_tier_for_community(community_id)
    subyard_count = await subyards_collection.count_documents(
        {"community_id": community_id}
    )
    max_subyards = tier.get("limits", {}).get("max_subyards", 1)
    if subyard_count >= max_subyards:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your {tier['name']} plan supports up to {max_subyards} subyard(s). Please upgrade for more.",
        )


GATHERING_TEMPLATES = [
    {
        "id": "reunion",
        "label": "Reunion",
        "description": "{Noun}-wide gathering with roll call, shared meals, and memory capture.",
        "roles": ["organizer", "historian", "treasurer", "communications lead"],
    },
    {
        "id": "holiday_meal",
        "label": "Holiday meal",
        "description": "A private meal draft with an editable schedule, dishes, supplies, and shared setup.",
        "roles": ["organizer", "contributor", "historian"],
        "defaults": {
            "agenda": [
                {"title": "Welcome or arrival", "visibility": "draft"},
                {"title": "Meal time", "visibility": "draft"},
                {"title": "Cleanup", "visibility": "draft"},
            ],
            "potluck_items": [
                "Main dish",
                "Side dish",
                "Dessert",
                "Drinks or supplies",
            ],
            "volunteer_slots": [
                {"title": "Setup", "needed_count": 1},
                {"title": "Cleanup", "needed_count": 1},
            ],
            "recipe_prompt": "Optionally preserve a {noun} recipe or food tradition.",
        },
    },
    {
        "id": "birthday",
        "label": "Birthday",
        "description": "Celebration-focused planning with tributes, food, and guest coordination.",
        "roles": ["organizer", "historian", "contributor"],
    },
    {
        "id": "wedding",
        "label": "Wedding",
        "description": "Vendor, seating, travel, and budget planning for milestone moments.",
        "roles": ["organizer", "treasurer", "communications lead"],
    },
    {
        "id": "holiday",
        "label": "Holiday",
        "description": "Seasonal coordination for meals, travel, and attendance reminders.",
        "roles": ["organizer", "historian", "contributor"],
    },
    {
        "id": "custom",
        "label": "Custom",
        "description": "Start from a blank canvas and shape the gathering around your people.",
        "roles": ["organizer", "historian", "contributor"],
    },
]


def gathering_templates_for(words: Any) -> list[dict[str, Any]]:
    """GATHERING_TEMPLATES with the community's group word filled in (K3)."""

    def fill(value: Any) -> Any:
        if isinstance(value, str):
            return value.replace("{Noun}", words.Noun).replace("{noun}", words.noun)
        if isinstance(value, list):
            return [fill(item) for item in value]
        if isinstance(value, dict):
            return {key: fill(item) for key, item in value.items()}
        return value

    return fill(deepcopy(GATHERING_TEMPLATES))


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_email(email: str) -> str:
    return email.strip().lower()


def normalize_community_type(value: str) -> str:
    return value.strip().lower() if value else "community"


def sanitize_doc(document: dict[str, Any] | None) -> dict[str, Any] | None:
    if not document:
        return None
    return {key: value for key, value in document.items() if key != "_id"}


def is_platform_admin_user(user: dict[str, Any]) -> bool:
    """Derive platform-admin authority server-side from PLATFORM_ADMIN_EMAIL.

    Always re-derived from the environment against the user's email — never read
    from a stored or client-supplied ``is_platform_admin`` flag — so a persisted
    or payload field can never grant admin. Use this at every admin gate;
    ``get_current_user`` returns the raw user document without this field.
    """
    platform_admin_email = normalize_email(os.environ.get("PLATFORM_ADMIN_EMAIL", ""))
    return bool(
        platform_admin_email
        and normalize_email(user.get("email", "")) == platform_admin_email
    )


def build_auth_response(
    user_doc: dict[str, Any], community_doc: dict[str, Any]
) -> dict[str, Any]:
    user_safe = sanitize_doc(user_doc) or {}
    user_safe.pop("password_hash", None)
    # Device push tokens are private routing identifiers, never client-facing.
    # Not every build_auth_response caller declares response_model=AuthResponse
    # (which would drop them), so strip them centrally.
    user_safe.pop("push_tokens", None)
    user_safe.pop("push_devices", None)
    user_safe["is_platform_admin"] = is_platform_admin_user(user_safe)
    token = create_access_token(
        user_safe["id"],
        {"community_id": user_safe["community_id"], "role": user_safe["role"]},
    )
    community_safe = sanitize_doc(community_doc)
    if community_safe:
        lifecycle = community_safe.get("lifecycle_state")
        community_safe["lifecycle_state"] = (
            lifecycle if lifecycle in {"provisional", "active"} else "legacy_unchanged"
        )
        community_safe["lifecycle_revision"] = max(
            0, int(community_safe.get("lifecycle_revision", 0) or 0)
        )
        community_safe["group_label"] = group_label_for_community(community_safe)
    return {"token": token, "user": user_safe, "community": community_safe}


def apply_session_cookie(response, session_token: str):
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
    )


def ensure_minimum_role(
    user: dict[str, Any], minimum_role: Literal["member", "organizer", "host"]
):
    if ROLE_ORDER.get(user["role"], 0) < ROLE_ORDER[minimum_role]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to perform this action.",
        )


def parse_datetime_safe(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        # Legacy gatherings stored local-looking values without an offset.
        # Give those a deterministic UTC interpretation so reminder and
        # dashboard arithmetic never mixes naive and aware datetimes.
        return (
            parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)
        )
    except Exception:
        return None


async def get_user_from_session_token(session_token: str) -> dict[str, Any] | None:
    session_doc = await user_sessions_collection.find_one(
        {"session_token": session_token}, {"_id": 0}
    )
    if not session_doc:
        return None
    user_doc = await users_collection.find_one(
        {"id": session_doc["user_id"]}, {"_id": 0}
    )
    return user_doc


# Email verification gate. Password signups (hosts, guest conversions) start
# with email_verified=False and can only reach these paths until they click
# the link we send them. Older accounts (no field), invited relatives and
# Google/Apple sign-ins pass.
EMAIL_VERIFICATION_EXEMPT_PATHS = {
    "/api/auth/me",
    "/api/auth/verify/resend",
}
EMAIL_UNVERIFIED_DETAIL = (
    "Please verify your email to continue. Check your inbox for the link we sent, "
    "or request a new one."
)


def _require_verified_email(request: Request, user: dict[str, Any]) -> dict[str, Any]:
    if user.get("email_verified") is False and request.url.path not in EMAIL_VERIFICATION_EXEMPT_PATHS:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=EMAIL_UNVERIFIED_DETAIL)
    return user


async def get_current_user(request: Request) -> dict[str, Any]:
    # Try bearer token first
    credentials: HTTPAuthorizationCredentials | None = await bearer_scheme(request)
    if credentials:
        try:
            payload = decode_token(credentials.credentials)
        except ValueError:
            # Token parsing failures are an authentication outcome, not an
            # application error. Never leak decoder details or let malformed
            # bearer input become an HTTP 500 response.
            payload = None
        if payload:
            user = await users_collection.find_one({"id": payload["sub"]}, {"_id": 0})
            if user:
                user.pop("password_hash", None)
                return _require_verified_email(request, user)
    # Try session cookie
    session_token = request.cookies.get("session_token")
    if session_token:
        user = await get_user_from_session_token(session_token)
        if user:
            user.pop("password_hash", None)
            return _require_verified_email(request, user)
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required."
    )


async def get_community_for_user(user: dict[str, Any]) -> dict[str, Any]:
    community = await communities_collection.find_one(
        {"id": user["community_id"]}, {"_id": 0}
    )
    if not community:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Community not found."
        )
    return community


async def get_notification_preferences_for_user(user: dict[str, Any]) -> dict[str, Any]:
    prefs = await notification_preferences_collection.find_one(
        {"user_id": user["id"]}, {"_id": 0}
    )
    if prefs:
        return prefs
    return {
        "user_id": user["id"],
        "reminder_notifications": True,
        "announcement_notifications": True,
        "chat_notifications": True,
        "invite_notifications": True,
        "rsvp_notifications": True,
        "muted_room_ids": [],
        "muted_announcement_scopes": [],
    }


async def log_notification_event(
    *,
    community_id: str,
    actor_name: str,
    event_type: str,
    title: str,
    description: str,
    related_id: str = "",
    audience_scope: str = "community",
    recipient_user_ids: list[str] | None = None,
):
    event_doc = {
        "id": str(uuid.uuid4()),
        "community_id": community_id,
        "actor_name": actor_name,
        "event_type": event_type,
        "title": title,
        "description": description,
        "related_id": related_id,
        "audience_scope": audience_scope,
        "read_by_user_ids": [],
        "created_at": now_iso(),
    }
    if recipient_user_ids is not None:
        event_doc["recipient_user_ids"] = list(recipient_user_ids)
    await notification_events_collection.insert_one(event_doc.copy())


SENSITIVE_NAMED_RSVP_EVENT_TYPES = {
    "event-rsvp",
    "rsvp-update",
    "family-access-request",
}


def visible_event_query_for_user(
    user: dict[str, Any],
    **extra_filters: Any,
) -> dict[str, Any]:
    """Scope an event query to records the authenticated user may know exist."""
    query = {
        "community_id": user["community_id"],
        "hidden_from_user_ids": {"$ne": user["id"]},
        **extra_filters,
    }
    if user.get("role") not in {"host", "organizer"}:
        query["publication_state"] = {"$ne": "organizer_draft"}
    return query


async def hidden_event_ids_for_user(user: dict[str, Any], *, session=None) -> list[str]:
    """Return event ids concealed from this user in their current community."""
    from db import events_collection

    concealed_conditions: list[dict[str, Any]] = [{"hidden_from_user_ids": user["id"]}]
    if user.get("role") not in {"host", "organizer"}:
        concealed_conditions.append({"publication_state": "organizer_draft"})
    events = await events_collection.find(
        {
            "community_id": user["community_id"],
            "$or": concealed_conditions,
        },
        {"_id": 0, "id": 1},
        session=session,
    ).to_list(length=None)
    return [event["id"] for event in events if event.get("id")]


async def event_derived_query_for_user(
    user: dict[str, Any],
    **extra_filters: Any,
) -> dict[str, Any]:
    """Scope records carrying event_id to events visible to this user."""
    base_query: dict[str, Any] = {
        "community_id": user["community_id"],
        **extra_filters,
    }
    hidden_ids = await hidden_event_ids_for_user(user)
    if not hidden_ids:
        return base_query
    return {
        "$and": [
            base_query,
            {"event_id": {"$nin": hidden_ids}},
        ]
    }


async def notification_query_for_user(
    user: dict[str, Any],
    *,
    session=None,
    **extra_filters: Any,
) -> dict[str, Any]:
    """Scope notification reads and mutations by audience and event visibility."""
    base_query: dict[str, Any] = {
        "community_id": user["community_id"],
        **extra_filters,
    }
    conditions: list[dict[str, Any]] = [base_query]
    conditions.append(
        {
            "$or": [
                {"audience_scope": {"$ne": "user"}},
                {"recipient_user_ids": user["id"]},
            ]
        }
    )
    if user.get("role") not in {"host", "organizer"}:
        # Historical named RSVP rows used rsvp-update + audience_scope=event.
        # Newer rows use an organizer audience and may use event-rsvp. Enforce
        # both semantics so old rows cannot reappear or be marked read.
        conditions.extend(
            [
                {"audience_scope": {"$ne": "organizer"}},
                {"event_type": {"$nin": sorted(SENSITIVE_NAMED_RSVP_EVENT_TYPES)}},
            ]
        )
    # Event concealment applies to every role. A platform or organizer flag is
    # never a side door into a reunion that explicitly excludes this account.
    hidden_ids = await hidden_event_ids_for_user(user, session=session)
    if hidden_ids:
        conditions.append({"related_id": {"$nin": hidden_ids}})
    return conditions[0] if len(conditions) == 1 else {"$and": conditions}


def build_notifications(
    kinships: list[dict[str, Any]],
    pending_invites: list[dict[str, Any]],
    upcoming_events: list[dict[str, Any]],
    budgets: list[dict[str, Any]],
    announcements: list[dict[str, Any]] | None = None,
    invite_reminders: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    notifications: list[dict[str, Any]] = []

    for kinship in kinships:
        years = years_since(kinship.get("last_seen_at"))
        if years and years >= 3:
            notifications.append(
                {
                    "id": str(uuid.uuid4()),
                    "type": "relationship",
                    "title": f"You haven't seen {kinship['person_name']} in {years} years",
                    "description": f"Consider inviting them through the {kinship['relationship_type']} circle.",
                }
            )

    if pending_invites:
        notifications.append(
            {
                "id": str(uuid.uuid4()),
                "type": "membership",
                "title": f"{len(pending_invites)} invitation(s) still pending",
                "description": "Follow up with organizers, cousins, or ministry leads before the next gathering.",
            }
        )

    for budget in budgets:
        if budget.get("target_amount", 0) > 0 and budget.get(
            "current_amount", 0
        ) < budget.get("target_amount", 0):
            notifications.append(
                {
                    "id": str(uuid.uuid4()),
                    "type": "funding",
                    "title": f"{budget['title']} is below target",
                    "description": "Prompt contributors or open a contribution package to close the gap.",
                }
            )

    if upcoming_events:
        next_event = upcoming_events[0]
        notifications.append(
            {
                "id": str(uuid.uuid4()),
                "type": "timeline",
                "title": f"Next gathering: {next_event['title']}",
                "description": "Refresh travel coordination, checklist items, and memory capture assignments.",
            }
        )

    if announcements:
        latest = announcements[0]
        notifications.append(
            {
                "id": str(uuid.uuid4()),
                "type": "announcement",
                "title": latest["title"],
                "description": latest["body"],
            }
        )

    if invite_reminders:
        notifications.extend(invite_reminders[:3])

    return notifications[:6]


def build_invite_reminders_for_user(
    user: dict[str, Any], events: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    reminders: list[dict[str, Any]] = []
    now = datetime.now(timezone.utc)
    for event in events:
        if event.get("recurrence_frequency") == "none":
            continue
        start_at = parse_datetime_safe(event.get("start_at"))
        if not start_at:
            continue
        days_until = (start_at - now).days
        if days_until < 0 or days_until > 14:
            continue

        invites = event.get("event_invites", [])
        pending_invites = [
            invite
            for invite in invites
            if invite.get("rsvp_status", "pending") == "pending"
        ]
        if user.get("role") in {"host", "organizer"} and pending_invites:
            reminders.append(
                {
                    "id": str(uuid.uuid4()),
                    "type": "invite-reminder",
                    "title": f"Recurring reminder: {event['title']}",
                    "description": f"{len(pending_invites)} invitee(s) still have not RSVPed for the next {event.get('recurrence_frequency')} gathering.",
                    "event_id": event["id"],
                }
            )
            continue

        if any(
            normalize_email(invite.get("email", ""))
            == normalize_email(user.get("email", ""))
            and invite.get("rsvp_status", "pending") == "pending"
            for invite in invites
        ):
            reminders.append(
                {
                    "id": str(uuid.uuid4()),
                    "type": "invite-reminder",
                    "title": f"RSVP reminder for {event['title']}",
                    "description": f"You're invited to this upcoming recurring {event.get('recurrence_frequency')} gathering. Please RSVP soon.",
                    "event_id": event["id"],
                }
            )

    return reminders[:6]


async def ensure_chat_rooms_for_community(
    community_id: str,
    community_name: str,
    subyards: list[dict[str, Any]],
):
    from db import chat_rooms_collection

    existing_rooms = await chat_rooms_collection.find(
        {"community_id": community_id}, {"_id": 0}
    ).to_list(200)
    existing_subyard_ids = {room.get("subyard_id", "") for room in existing_rooms}

    if not any(room.get("room_type") == "courtyard" for room in existing_rooms):
        courtyard_room = {
            "id": str(uuid.uuid4()),
            "community_id": community_id,
            "room_type": "courtyard",
            "subyard_id": "",
            "name": f"{community_name} – Main Chat",
            "created_at": now_iso(),
        }
        await chat_rooms_collection.insert_one(courtyard_room.copy())

    for subyard in subyards:
        if subyard["id"] not in existing_subyard_ids:
            subyard_room = {
                "id": str(uuid.uuid4()),
                "community_id": community_id,
                "room_type": "subyard",
                "subyard_id": subyard["id"],
                "name": f"{subyard['name']} Chat",
                "created_at": now_iso(),
            }
            await chat_rooms_collection.insert_one(subyard_room.copy())


async def get_chat_room_for_user(room_id: str, user: dict[str, Any]) -> dict[str, Any]:
    from db import chat_rooms_collection

    room_doc = await chat_rooms_collection.find_one(
        {"id": room_id, "community_id": user["community_id"]}, {"_id": 0}
    )
    if not room_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Chat room not found."
        )
    return room_doc


async def get_event_for_user(event_id: str, user: dict[str, Any]) -> dict[str, Any]:
    from db import events_collection

    event_doc = await events_collection.find_one(
        {"id": event_id, "community_id": user["community_id"]}, {"_id": 0}
    )
    if not event_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found."
        )
    # Surprise gatherings: invisible to the guest(s) of honor on every single-event path.
    if user["id"] in (event_doc.get("hidden_from_user_ids") or []):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found."
        )
    if event_doc.get("publication_state") == "organizer_draft" and user.get(
        "role"
    ) not in {"host", "organizer"}:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found."
        )
    return event_doc


async def get_memory_for_user(memory_id: str, user: dict[str, Any]) -> dict[str, Any]:
    from db import memories_collection

    memory_doc = await memories_collection.find_one(
        {
            "$and": [
                await event_derived_query_for_user(user, id=memory_id),
                {
                    "$or": [
                        {"capsule_status": {"$ne": "draft"}},
                        {"created_by": user["id"]},
                    ]
                },
            ]
        },
        {"_id": 0},
    )
    if not memory_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found."
        )
    return memory_doc


async def get_thread_for_user(thread_id: str, user: dict[str, Any]) -> dict[str, Any]:
    from db import threads_collection

    thread_doc = await threads_collection.find_one(
        {"id": thread_id, "community_id": user["community_id"]}, {"_id": 0}
    )
    if not thread_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Legacy thread not found."
        )
    return thread_doc


async def get_subyard_for_user(subyard_id: str, user: dict[str, Any]) -> dict[str, Any]:
    from db import subyards_collection

    subyard_doc = await subyards_collection.find_one(
        {"id": subyard_id, "community_id": user["community_id"]}, {"_id": 0}
    )
    if not subyard_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Subyard not found."
        )
    return subyard_doc
