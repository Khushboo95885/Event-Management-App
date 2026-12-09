# PostgreSQL Database Design

This is the target relational design for the Event Management & Registration Platform assignment. It reflects the stack and product decisions found in the earlier ChatGPT chats: React/Vite, FastAPI, PostgreSQL, organization accounts create events, and attendees register on public pages without creating accounts. The assignment says ticket categories are free.

`schema.sql` is a readable PostgreSQL reference, not the live migration source. The running application currently models organization authentication only. Add each new area through SQLAlchemy models and reviewed Alembic revisions; do not execute this reference over an existing database.

## Design decisions

- **Organizations are current login principals.** Their profile and login credentials live in `organizations`; event records refer to them by foreign key. Organization contact details that can differ per event are stored on that event. The assignment does not require several employees to share an organization, so a separate identity and membership system is not added silently. If staff accounts are required, introduce `users` plus `organization_memberships` and role grants before adding more organizer auth features.
- **Attendees are registration snapshots, not accounts.** There is no participant login requirement. Each event registration stores the attendee's contact snapshot, ticket choice, confirmation code, and form answers. The same email may register for multiple events or more than once for one event; the API can apply an event-specific duplicate policy if the organizer asks for one.
- **Student status is event-specific.** It belongs in a form answer or ticket eligibility rule, not in a global `students` table. A self-selected answer is not proof; strict eligibility requires a review or verification workflow.
- **Event time is an instant plus a display zone.** `starts_at`, `ends_at`, and registration windows use `TIMESTAMPTZ`. `event_timezone` stores an IANA zone such as `Asia/Kolkata` so local event times render correctly across daylight-saving changes and viewer locations.
- **Forms are versioned.** A registration points at the exact form version it answered. Published versions are immutable; edits create a new version. Historical answers therefore remain interpretable after an organizer changes a field.
- **Tickets are free and seats are derived.** The assignment has no payment flow, so there are no speculative payment states. Availability is `quantity - count(confirmed registrations)`. Event-wide capacity is also checked. The application must lock rows inside one transaction; a `CHECK` constraint cannot safely count rows in another table.
- **Public tokens are opaque.** Registration codes are unguessable and unique. QR bearer tokens are stored as hashes (`qr_token_hash`), not in plaintext. Upload bytes live in private file/object storage; the database stores an opaque key and metadata.
- **Cancellation and moderation preserve history.** Cancel registrations and close, cancel, or remove events with status changes. Foreign keys restrict deletion where history or attendee records must survive.

## Entity relationship diagram

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ EVENTS : owns
    EVENTS ||--o{ EVENT_IMAGES : has
    EVENTS ||--o| LANDING_PAGES : publishes
    LANDING_PAGES ||--o{ LANDING_SECTIONS : contains
    LANDING_SECTIONS ||--o{ SECTION_ITEMS : contains
    EVENTS ||--o| REGISTRATION_FORMS : defines
    REGISTRATION_FORMS ||--o{ FORM_VERSIONS : versions
    FORM_VERSIONS ||--o{ FORM_FIELDS : defines
    FORM_FIELDS ||--o{ FORM_FIELD_OPTIONS : offers
    EVENTS ||--o{ TICKET_CATEGORIES : offers
    EVENTS ||--o{ REGISTRATIONS : receives
    TICKET_CATEGORIES ||--o{ REGISTRATIONS : selected_for
    FORM_VERSIONS ||--o{ REGISTRATIONS : answered_version
    REGISTRATIONS ||--o{ REGISTRATION_ANSWERS : contains
    FORM_FIELDS ||--o{ REGISTRATION_ANSWERS : answered_by
    REGISTRATION_ANSWERS ||--o{ REGISTRATION_ANSWER_FILES : attaches
    REGISTRATIONS ||--o| REGISTRATION_CHECK_INS : checks_in
    REGISTRATIONS ||--o{ NOTIFICATION_OUTBOX : notifies
    PLATFORM_ADMINS ||--o{ EVENT_MODERATION_ACTIONS : performs
    EVENTS ||--o{ EVENT_MODERATION_ACTIONS : records
```

## Tables by feature

| Feature | Tables | Main integrity rules |
|---|---|---|
| Organizer and platform access | `organizations`, `platform_admins` | Case-normalized email uniqueness; separate admin identity; active flag |
| Events and publishing | `events`, `event_images` | Event belongs to one organization; globally unique public slug; valid event and registration windows |
| Landing page builder | `landing_pages`, `landing_sections`, `section_items` | One page per event; ordered sections/items; composite foreign keys keep child content on the same event |
| Registration form builder | `registration_forms`, `form_versions`, `form_fields`, `form_field_options` | One form per event; stable field key per version; only one current version; options tied to a field |
| Capacity and attendees | `ticket_categories`, `registrations` | Category and form version must belong to the same event; positive event cap or nonnegative category quantity; cancellation state retained |
| Answers and uploads | `registration_answers`, `registration_answer_files` | One answer per registration/field; answer and field must reference the same form version; file metadata has a bounded size and digest |
| Confirmation and check-in | `notification_outbox`, `registration_check_ins` | Retryable outbox with unique idempotency key; one check-in per registration; QR secret stored as hash |
| Bonus moderation | `event_moderation_actions` | Separate admin account; immutable action history with reason |

## Safety rules enforced by the database and service

1. **Tenant isolation:** the JWT supplies the organization ID. Every organizer query filters by `events.organization_id`; APIs never trust a tenant ID from the request body. Composite foreign keys protect internal event-child links, but authorization still belongs in FastAPI. PostgreSQL row-level security can be added later as defense in depth, after connection-pool-safe tenant context is designed.
2. **No cross-event ticket/form references:** registrations use `(event_id, ticket_category_id)` and `(event_id, form_version_id)` foreign keys. Answers use `(registration_id, form_version_id)` and `(field_id, form_version_id)` foreign keys. These constraints reject mismatched IDs even if application validation regresses.
3. **No overbooking:** begin a transaction; lock the event row and selected category row `FOR UPDATE`; verify published state, current time window, category ownership/active status, event cap, and category cap; insert registration, answers, and outbox row; commit. Locking the event serializes requests that compete for the event-wide cap. Count only confirmed rows. Cancellation changes the count because it changes status, not because a stored counter is decremented.
4. **Idempotent registration:** require an idempotency key for registration submissions and enforce its uniqueness per event with `request_idempotency_key`. A retry returns the original registration rather than consuming another seat.
5. **Form evolution:** never mutate a published version with existing submissions. Clone it into a new draft version, validate, and atomically make it current when published. Retain old fields while registrations reference them.
6. **Safe deletion:** use `RESTRICT` for events with registrations and ticket categories referenced by registrations. Prefer status transitions. Cascade only owned, disposable content such as gallery images and landing-page sections.
7. **Query performance:** indexes cover organization/event/date dashboards, event registration timelines, ticket counts, form order, and attendee name/email/phone searches. Add indexes only for observed query patterns; PostgreSQL does not automatically index foreign-key columns.

## Migration and rollout plan

1. Keep the current `organizations` migration as the live baseline and adopt an existing pre-Alembic table without dropping data.
2. Add SQLAlchemy models and an Alembic revision for events and dashboard indexes.
3. Add landing-page tables, then immutable registration-form versions and ticket categories.
4. Add registrations, answers, outbox, files, and check-in with the composite constraints described above.
5. Add moderation only when the bonus admin feature is implemented.
6. Before each production migration, back up PostgreSQL, review generated SQL, run it against a copy of the database, and verify both upgrade and rollback behavior.

The baseline migration's downgrade intentionally retains the organization table and data because it may have adopted a pre-existing database. Do not expect `alembic downgrade base` to erase that table; dropping it requires an explicit backup and operator action.

The design covers the assignment and common failure modes, but no schema can guarantee behavior for every future feature. Changes such as paid tickets, multiple staff accounts, attendee accounts, recurring events, or event-specific duplicate-registration policy should be modeled as explicit product requirements before adding tables or constraints.
