"""Pydantic models for request / response validation."""

from typing import Any, Literal
from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field


class CommunityBootstrapRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1)
    community_name: str = Field(min_length=1)
    community_type: str = "family"
    location: str = ""
    description: str = ""
    motto: str = ""
    creation_mode: Literal["standard", "reunion_first"] = "standard"
    # Browser `_ga` cookie, forwarded so this event joins the GA4 session
    # (and campaign) that produced it.
    ga_client_id: str = ""


class InviteRegistrationRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1)
    invite_code: str
    # Browser `_ga` cookie, forwarded so this event joins the GA4 session
    # (and campaign) that produced it.
    ga_client_id: str = ""


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class SSOExchangeRequest(BaseModel):
    email: str
    secret: str
    name: str = ""


class SSOCodeRequest(SSOExchangeRequest):
    audience: str = Field(min_length=1, max_length=40)
    origin: str = Field(min_length=1, max_length=200)


class SSORedeemRequest(BaseModel):
    code: str
    audience: str = "kindred"
    origin: str = "https://www.heykindred.org"


class GatheringPlanRequest(BaseModel):
    prompt: str = ""


class CareSlotInput(BaseModel):
    label: str = ""
    item: str = ""


class CareCircleCreateRequest(BaseModel):
    kind: Literal["meal-train", "check-in", "milestone", "support"] = "support"
    title: str = Field(min_length=1)
    note: str = ""
    for_member_id: str = ""
    for_name: str = ""
    milestone_type: str = ""
    slots: list[CareSlotInput] = Field(default_factory=list)


class CareSlotAddRequest(BaseModel):
    label: str = ""
    item: str = Field(min_length=1)


class CareClaimRequest(BaseModel):
    slot_id: str


class ModulesUpdateRequest(BaseModel):
    modules: list[str] = Field(default_factory=list)


class GoogleSessionRequest(BaseModel):
    credential: str
    family_access_intent: bool = False


class AppleSessionRequest(BaseModel):
    id_token: str
    full_name: str = ""
    email: str = ""
    family_access_intent: bool = False


class PasswordRecoveryRequest(BaseModel):
    email: EmailStr


class PasswordRecoveryVerifyRequest(BaseModel):
    email: EmailStr
    code: str
    new_password: str = Field(min_length=8)


class AccountDeleteRequest(BaseModel):
    password: str = ""


class OwnershipTransferRequest(BaseModel):
    new_owner_user_id: str


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=1)
    nickname: str = ""
    phone_number: str = ""
    profile_image_url: str = ""


class GoogleOnboardingRequest(BaseModel):
    full_name: str = ""
    nickname: str = ""
    phone_number: str = ""
    profile_image_url: str = ""
    community_name: str = ""
    community_type: str = "family"
    location: str = ""
    description: str = ""
    motto: str = ""
    first_subyard_name: str = ""
    first_subyard_description: str = ""
    first_gathering_title: str = ""
    first_gathering_template: str = "reunion"
    first_gathering_start_at: str | None = None
    first_gathering_location: str = ""
    invite_emails: list[str] = []
    creation_mode: Literal["standard", "reunion_first"] = "standard"


class FamilySpaceActivationRequest(BaseModel):
    family_space_name: str
    expected_revision: int
    idempotency_key: str


class CommunityPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    community_type: str = "family"
    location: str = ""
    description: str = ""
    motto: str = ""
    owner_user_id: str = ""
    member_count: int = 0
    created_at: str = ""
    lifecycle_state: Literal["provisional", "active", "legacy_unchanged"] = (
        "legacy_unchanged"
    )
    lifecycle_revision: int = 0
    # K3: organizer-chosen group wording, always resolved (default "family").
    group_label: dict[str, str] = Field(
        default_factory=lambda: {
            "preset": "family",
            "singular": "family",
            "plural": "families",
        }
    )


class GroupLabelUpdateRequest(BaseModel):
    preset: str = Field(min_length=1, max_length=32)
    singular: str = Field(default="", max_length=64)
    plural: str = Field(default="", max_length=64)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str = ""
    full_name: str = ""
    nickname: str = ""
    phone_number: str = ""
    community_id: str = ""
    role: str = "member"
    profile_image_url: str = ""
    google_picture: str = ""
    auth_provider: str = "email"
    onboarding_completed: bool = False
    is_platform_admin: bool = False
    # False only for password signups that haven't confirmed their email;
    # None (older accounts, invited relatives, SSO) counts as verified.
    email_verified: bool | None = None
    created_at: str = ""


class AuthResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    token: str
    user: UserPublic
    community: CommunityPublic | None = None


class InviteCreateRequest(BaseModel):
    email: EmailStr
    role: str = "member"
    subyard_id: str = ""


class InvitePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    community_id: str
    email: str
    role: str
    status: str
    code: str
    subyard_id: str = ""
    invited_by_name: str = ""
    created_at: str = ""


class AgendaItemRequest(BaseModel):
    time_label: str = ""
    title: str = Field(min_length=1)
    description: str = ""
    start_at: str = ""
    end_at: str = ""
    timezone: str = ""
    venue_name: str = ""
    venue_address: str = ""
    venue_detail: str = ""
    map_url: str = ""
    virtual_link: str = ""
    location_tba: bool = False
    capacity: int | None = None
    rsvp_deadline: str = ""
    # Organizer-defined attendance options, e.g. ["In person", "Remote"].
    response_choices: list[str] = Field(default_factory=list, max_length=20)
    attendance_requested: bool = True
    notes: str = ""
    # K6. None (older clients) keeps the saved supply list on update.
    supply_list: str | None = Field(default=None, max_length=4000)
    visibility: Literal["draft", "published"] = "draft"
    featured: bool = False


class ActivityMaterialUploadRequest(BaseModel):
    name: str = Field(default="", max_length=255)
    # A data URL or bare base64; the cap is checked again after decoding.
    data_url: str = Field(min_length=1, max_length=7_000_100)


class ActivityRSVPRequest(BaseModel):
    activity_id: str = Field(min_length=1)
    status: Literal["coming", "not-coming", "maybe"]
    party_size: int = Field(default=1, ge=1, le=51)
    # One of the activity's response_choices; ignored for "not-coming".
    # Omitted (None) keeps the previously saved choice, so older clients that
    # do not know about choices never erase one.
    choice: str | None = Field(default=None, max_length=120)


class VolunteerSlotRequest(BaseModel):
    title: str = Field(min_length=1)
    needed_count: int = 5


class VolunteerSignupRequest(BaseModel):
    slot_id: str
    idempotency_key: str = Field(default="", max_length=128)


class PotluckItemRequest(BaseModel):
    item_name: str = Field(min_length=1)


class PotluckClaimRequest(BaseModel):
    item_id: str
    idempotency_key: str = Field(default="", max_length=128)


class AttendeeMemoryRequest(BaseModel):
    story: str = Field(min_length=1, max_length=4000)


class ReunionMemoryContributionRequest(BaseModel):
    story: str = Field(min_length=1, max_length=4000)
    status: Literal["draft", "published"] = "published"
    idempotency_key: str = Field(min_length=16, max_length=128)


class ReunionMemoryOperationRequest(BaseModel):
    idempotency_key: str = Field(min_length=16, max_length=128)


class RSVPRequest(BaseModel):
    status: Literal["going", "some", "maybe", "not-going"]
    user_email: str = ""
    user_name: str = ""
    guests: int = Field(default=0, ge=0, le=50)


class EventCreateRequest(BaseModel):
    title: str = Field(min_length=1)
    description: str = ""
    start_at: str = Field(min_length=1)
    end_at: str = ""
    rsvp_deadline: str = ""
    timezone: str = "UTC"
    location: str = ""
    event_template: str = "custom"
    gathering_format: str = "in-person"
    max_attendees: int = 50
    recurrence_frequency: Literal["none", "daily", "weekly", "monthly", "yearly"] = (
        "none"
    )
    recurrence_count: int = 4
    subyard_id: str = ""
    assigned_roles: list[str] = Field(default_factory=list)
    map_url: str = ""
    special_focus: str = ""
    travel_coordination_notes: str = ""
    suggested_contribution: float = 0.0
    zoom_link: str = ""
    hidden_from_member_ids: list[str] = Field(default_factory=list)
    agenda: list[dict] = Field(default_factory=list)
    volunteer_slots: list[dict] = Field(default_factory=list)
    potluck_items: list[str] = Field(default_factory=list)
    client_request_id: str = Field(default="", max_length=100)


class ChecklistItemRequest(BaseModel):
    category: str = ""
    title: str = Field(min_length=1)


class ChecklistToggleRequest(BaseModel):
    item_id: str


class EventInviteCreateRequest(BaseModel):
    member_ids: list[str] = Field(default_factory=list)
    guest_emails: list[str] = Field(default_factory=list)
    note: str = ""


class EventRoleAssignmentRequest(BaseModel):
    role_name: str = ""
    assignees: list[str] = Field(default_factory=list)


class EventMeetingLinkRequest(BaseModel):
    meeting_link: str = ""


class PlanningTeamInvitationRequest(BaseModel):
    email: EmailStr
    idempotency_key: str = Field(min_length=16, max_length=128)


class PlanningTeamAssignmentRequest(BaseModel):
    member_id: str = Field(min_length=1, max_length=100)
    idempotency_key: str = Field(min_length=16, max_length=128)


class ReminderPreflightRequest(BaseModel):
    idempotency_key: str = Field(min_length=16, max_length=128)


class EventPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    community_id: str
    title: str
    description: str = ""
    start_at: str
    end_at: str = ""
    rsvp_deadline: str = ""
    timezone: str = "UTC"
    location: str = ""
    event_template: str = "custom"
    gathering_format: str = "in-person"
    max_attendees: int | None = 50
    created_by_name: str = ""
    created_by_id: str = ""
    created_by: str = ""
    countdown_label: str = ""
    attendees: list[dict[str, Any]] = Field(default_factory=list)
    role_assignments: list[dict[str, Any]] = Field(default_factory=list)
    checklist: list[dict[str, Any]] = Field(default_factory=list)
    agenda: list[dict[str, Any]] = Field(default_factory=list)
    activity_rsvp_summaries: dict[str, dict[str, int]] = Field(default_factory=dict)
    rsvp_summary: dict[str, int] = Field(default_factory=dict)
    my_rsvp_status: str = ""
    my_rsvp_guests: int = 0
    my_activity_responses: dict[str, str] = Field(default_factory=dict)
    my_activity_choices: dict[str, str] = Field(default_factory=dict)
    activity_choice_summaries: dict[str, dict[str, Any]] = Field(default_factory=dict)
    volunteer_slots: list[dict[str, Any]] = Field(default_factory=list)
    potluck_items: list[dict[str, Any]] = Field(default_factory=list)
    meeting_link: str = ""
    zoom_link: str = ""
    event_invites: list[dict[str, Any]] = Field(default_factory=list)
    event_role_assignments: list[dict[str, Any]] = Field(default_factory=list)
    rsvp_records: list[dict[str, Any]] = Field(default_factory=list)
    planning_checklist: list[dict[str, Any]] = Field(default_factory=list)
    recurrence_frequency: str = "none"
    recurrence_count: int = 0
    recurrence_parent_id: str = ""
    recurrence_index: int = 0
    series_id: str = ""
    is_recurring_instance: bool = False
    parent_event_id: str = ""
    subyard_id: str = ""
    subyard_name: str = ""
    map_url: str = ""
    special_focus: str = ""
    assigned_roles: list[str] = Field(default_factory=list)
    travel_coordination_notes: str = ""
    suggested_contribution: float = 0.0
    created_at: str = ""
    publication_state: str = "published"
    holiday_pilot_readiness: dict[str, Any] = Field(default_factory=dict)


class MemoryCreateRequest(BaseModel):
    title: str = Field(min_length=1)
    description: str = ""
    memory_type: str = "photo"
    file_data: str = ""
    file_name: str = ""
    tags: list[str] = Field(default_factory=list)
    event_id: str = ""
    category: str = "photo"
    image_data_url: str = ""
    voice_note_data_url: str = ""


class CommentRequest(BaseModel):
    text: str = Field(min_length=1)
    author_name: str = ""


class MemoryPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    community_id: str
    title: str
    description: str = ""
    memory_type: str = "photo"
    file_url: str = ""
    tags: list[str] = Field(default_factory=list)
    ai_summary: str = ""
    sentiment: str = "neutral"
    mood: str = "warm"
    event_id: str = ""
    event_title: str = ""
    category: str = ""
    image_data_url: str = ""
    voice_note_data_url: str = ""
    created_by: str = ""
    created_by_name: str = ""
    created_by_id: str = ""
    comments: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str = ""


class ThreadCreateRequest(BaseModel):
    title: str = Field(min_length=1)
    body: str = ""
    category: str = "oral-history"
    elder_name: str = ""
    voice_note_data_url: str = ""
    tags: list[str] = Field(default_factory=list)


class ThreadPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    community_id: str
    title: str
    body: str = ""
    category: str = "oral-history"
    elder_name: str = ""
    voice_note_data_url: str = ""
    author_name: str = ""
    tags: list[str] = Field(default_factory=list)
    created_by_name: str = ""
    created_by_id: str = ""
    comments: list[dict[str, Any]] = Field(default_factory=list)
    transcript: str = ""
    translations: dict[str, str] = Field(default_factory=dict)
    legacy_table_transfer_state: str = ""
    revision: int = 0
    created_at: str = ""


class PaymentCheckoutRequest(BaseModel):
    package_id: str
    origin_url: str
    # Browser `_ga` cookie, forwarded so this event joins the GA4 session
    # (and campaign) that produced it.
    ga_client_id: str = ""


class DashboardOverview(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    community: dict[str, Any] = Field(default_factory=dict)
    user: dict[str, Any] = Field(default_factory=dict)
    members: list[dict[str, Any]] = Field(default_factory=list)
    subyards: list[dict[str, Any]] = Field(default_factory=list)
    kinship_entries: list[dict[str, Any]] = Field(default_factory=list)
    upcoming_events: list[dict[str, Any]] = Field(default_factory=list)
    notifications: list[dict[str, Any]] = Field(default_factory=list)
    stats: dict[str, Any] = Field(default_factory=dict)


class SubyardCreateRequest(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""
    icon: str = ""
    privacy: str = "open"
    inherited_roles: bool = True
    role_focus: list[str] = Field(default_factory=list)
    visibility: str = "shared"
    custom_roles: list[str] = Field(default_factory=list)
    members: list[str] = Field(default_factory=list)


class KinshipCreateRequest(BaseModel):
    person_name: str = Field(min_length=1)
    relationship_type: str = "cousin"
    related_to_name: str = ""
    relationship_scope: str = ""
    linked_user_id: str = ""
    person_user_id: str = ""
    related_to_user_id: str = ""
    birth_date: str = ""
    anniversary_date: str = ""
    last_seen_at: str = ""
    notes: str = ""


class TravelPlanCreateRequest(BaseModel):
    event_id: str = ""
    title: str = ""
    travel_type: str = "driving"
    details: str = ""
    coordinator_name: str = ""
    amount_estimate: float = 0.0
    payment_status: Literal["pending", "partially-funded", "funded"] = "pending"
    seats_available: int = 4
    traveler_name: str = ""
    mode: str = "driving"
    origin: str = ""
    departure_at: str = ""
    arrival_at: str = ""
    notes: str = ""
    estimated_cost: float = 0.0


class BudgetCreateRequest(BaseModel):
    title: str = Field(min_length=1)
    target_amount: float = 0.0
    current_amount: float = 0.0
    suggested_contribution: float = 0.0
    budget_type: str = "event"
    event_id: str = ""
    notes: str = ""
    line_items: list[dict[str, Any]] = Field(default_factory=list)


class LegacyTableConfigRequest(BaseModel):
    enabled: bool = False


class LegacyTableRecipePreviewRequest(BaseModel):
    thread_id: str = Field(min_length=1, max_length=100)


class LegacyTableTransferStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thread_id: str = Field(min_length=1, max_length=100)
    consent_confirmed: Literal[True]


class LegacyTableTransferAcknowledgement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: str = Field(
        min_length=16, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]+$"
    )
    source_revision_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    status: Literal[
        "accepted", "already_accepted", "deleted", "conflict", "unavailable"
    ]
    receipt_reference: str | None = Field(
        default=None,
        min_length=16,
        max_length=128,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]+$",
    )
    error_code: str | None = Field(
        default=None,
        max_length=80,
        pattern=r"^[a-z][a-z0-9_]+$",
    )


class FileAttachmentPayload(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    data_url: str = Field(
        default="",
        validation_alias=AliasChoices("data_url", "file_data"),
    )
    name: str = Field(
        default="",
        validation_alias=AliasChoices("name", "file_name"),
    )
    mime_type: str = ""


class AnnouncementCreateRequest(BaseModel):
    title: str = Field(min_length=1)
    body: str = ""
    scope: str = "courtyard"
    subyard_id: str = ""
    attachments: list[FileAttachmentPayload] = Field(default_factory=list)
    # K5 targeting. Without event_id this stays a community announcement.
    event_id: str = ""
    audience: Literal["everyone", "day", "activity"] = "everyone"
    day: str = Field(default="", max_length=10)
    activity_id: str = ""
    # In-app is always on. Older clients send nothing and get in-app only.
    channels: list[Literal["email", "push"]] = Field(default_factory=list, max_length=2)


class EventMessagingSettingsRequest(BaseModel):
    sender_name: str = Field(default="", max_length=120)
    reply_to_user_id: str = ""
    reminders_enabled: bool = True
    default_reminder_offsets_minutes: list[int] = Field(
        default_factory=lambda: [1440, 60], max_length=4
    )
    # Per-activity override; an empty list turns that activity's reminders off.
    activity_reminder_offsets_minutes: dict[str, list[int]] = Field(default_factory=dict)


class AnnouncementAudienceRequest(BaseModel):
    audience: Literal["everyone", "day", "activity"] = "everyone"
    day: str = Field(default="", max_length=10)
    activity_id: str = ""


class ChatMessageCreateRequest(BaseModel):
    text: str = ""
    attachments: list[FileAttachmentPayload] = Field(default_factory=list)


class CommunicationUnreadSummary(BaseModel):
    announcements_unread: int
    chat_unread: int
    total_unread: int


class NotificationPreferencesUpdateRequest(BaseModel):
    reminder_notifications: bool = True
    announcement_notifications: bool = True
    chat_notifications: bool = True
    invite_notifications: bool = True
    rsvp_notifications: bool = True
    muted_room_ids: list[str] = Field(default_factory=list)
    muted_announcement_scopes: list[str] = Field(default_factory=list)


class PollOptionRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200)


class PollCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    options: list[PollOptionRequest] = Field(min_length=2, max_length=10)
    allow_multiple: bool = False
    closes_at: str = ""


class PollVoteRequest(BaseModel):
    option_ids: list[str] = Field(min_length=1)


class EventUpdateRequest(BaseModel):
    title: str = ""
    description: str = ""
    start_at: str = ""
    end_at: str = ""
    rsvp_deadline: str = ""
    timezone: str = ""
    location: str = ""
    gathering_format: str = ""
    max_attendees: int | None = None
    zoom_link: str = ""
    special_focus: str = ""
    map_url: str = ""


class HolidayPilotChecklistRequest(BaseModel):
    code: Literal[
        "guest_plan_reviewed",
        "invitations_shared",
        "organizer_previewed",
        "privacy_reviewed",
        "reminder_plan_reviewed",
    ]
    checked: bool


class InvitationActivationSignalRequest(BaseModel):
    """Content-free organizer signal that an invitation left the app.

    The body carries only an allowlisted categorical code — never a recipient,
    channel, message, or link. Each signal maps to a monotonic first-write-wins
    timestamp on the invitation record.
    """

    signal: Literal["shared", "link_copied"]


class InvitationSendRequest(BaseModel):
    """Optional invite-id selection for the disabled-by-default first-send path.

    An empty list means "every eligible, not-yet-delivered invitation". No
    recipient, channel, or message content is ever accepted here.
    """

    invite_ids: list[str] = Field(default_factory=list)


class PilotCohortActionRequest(BaseModel):
    """A platform-admin action on a community's pilot enrollment.

    Content-free: only a categorical action, an optional short cohort label, and
    an explicit consent confirmation. No customer content is accepted.
    """

    action: Literal["enroll", "record_consent", "activate", "complete", "withdraw"]
    cohort_label: str = Field(default="", max_length=64)
    consent_confirmed: bool = False


class MemoryUpdateRequest(BaseModel):
    title: str = ""
    description: str = ""


class SubscriptionCheckoutRequest(BaseModel):
    plan_id: str
    billing_cycle: Literal["monthly", "annual"]
    origin_url: str


class GuestAccountRegistrationRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=200)
    # Browser `_ga` cookie, forwarded so this event joins the GA4 session
    # (and campaign) that produced it.
    ga_client_id: str = ""
