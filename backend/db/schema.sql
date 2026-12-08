-- Target schema for the event platform.
-- The running app today only creates `organizations` through SQLAlchemy.
-- Run this on a new empty database when you are ready to build the rest.
-- Do not run it against the current event.db: that file already has
-- `organizations` without the extra columns below.

PRAGMA foreign_keys = ON;

-- Module 1. One login account per organization.
CREATE TABLE organizations (
    id              INTEGER PRIMARY KEY,
    name            TEXT    NOT NULL,
    email           TEXT    NOT NULL UNIQUE,
    phone           TEXT    NOT NULL,
    password_hash   TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    logo_path       TEXT,
    is_active       INTEGER NOT NULL DEFAULT 1, -- 0 lets the admin deactivate the org
    created_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Module 10 (bonus). Separate login from organizations.
CREATE TABLE platform_admins (
    id              INTEGER PRIMARY KEY,
    name            TEXT NOT NULL,
    email           TEXT NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Modules 3 and 7. One event belongs to one organization.
CREATE TABLE events (
    id                      INTEGER PRIMARY KEY,
    organization_id         INTEGER NOT NULL REFERENCES organizations(id),
    name                    TEXT    NOT NULL,
    slug                    TEXT    NOT NULL UNIQUE,          -- public URL: /event/{slug}
    description             TEXT    NOT NULL DEFAULT '',
    category                TEXT    NOT NULL DEFAULT '',
    event_date              TEXT    NOT NULL,                 -- YYYY-MM-DD
    start_time              TEXT    NOT NULL,                 -- HH:MM
    end_time                TEXT    NOT NULL,
    is_online               INTEGER NOT NULL DEFAULT 0,
    venue                   TEXT    NOT NULL DEFAULT '',
    organizer_name          TEXT    NOT NULL DEFAULT '',
    contact_email           TEXT    NOT NULL DEFAULT '',
    contact_phone           TEXT    NOT NULL DEFAULT '',
    banner_path             TEXT,
    logo_path               TEXT,
    promo_video_url         TEXT,                             -- bonus
    status                  TEXT    NOT NULL DEFAULT 'draft'
                                CHECK (status IN ('draft', 'published', 'closed', 'cancelled', 'removed')),
    registration_starts_at  TEXT,                             -- empty means open as soon as published
    registration_ends_at    TEXT,
    max_registrations       INTEGER,                          -- event-wide cap, nullable
    created_at              TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_events_organization ON events(organization_id);
CREATE INDEX idx_events_status ON events(status);

-- Bonus media. Banner and logo stay on events; extra images live here.
CREATE TABLE event_images (
    id          INTEGER PRIMARY KEY,
    event_id    INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    image_path  TEXT    NOT NULL,
    sort_order  INTEGER NOT NULL DEFAULT 0
);

-- Module 4. One landing page per event. Colors and font are the theme.
CREATE TABLE landing_pages (
    id                INTEGER PRIMARY KEY,
    event_id          INTEGER NOT NULL UNIQUE REFERENCES events(id) ON DELETE CASCADE,
    template_key      TEXT    NOT NULL DEFAULT 'classic',
    primary_color     TEXT    NOT NULL DEFAULT '#0972d3',
    background_color  TEXT    NOT NULL DEFAULT '#ffffff',
    font_family       TEXT    NOT NULL DEFAULT 'sans-serif'
);

-- Module 4. Sections the organizer can add, remove, and reorder.
CREATE TABLE landing_sections (
    id               INTEGER PRIMARY KEY,
    landing_page_id  INTEGER NOT NULL REFERENCES landing_pages(id) ON DELETE CASCADE,
    section_type     TEXT    NOT NULL
                         CHECK (section_type IN (
                             'about', 'highlights', 'schedule', 'speakers',
                             'sponsors', 'venue', 'faq', 'contact'
                         )),
    heading          TEXT    NOT NULL DEFAULT '',
    body             TEXT    NOT NULL DEFAULT '',
    sort_order       INTEGER NOT NULL DEFAULT 0,
    is_visible       INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX idx_sections_page ON landing_sections(landing_page_id, sort_order);

-- Repeatable rows inside a section: a talk, a speaker, a sponsor, an FAQ.
CREATE TABLE section_items (
    id           INTEGER PRIMARY KEY,
    section_id   INTEGER NOT NULL REFERENCES landing_sections(id) ON DELETE CASCADE,
    title        TEXT    NOT NULL DEFAULT '',
    subtitle     TEXT    NOT NULL DEFAULT '',
    body         TEXT    NOT NULL DEFAULT '',
    image_path   TEXT,
    link_url     TEXT,
    sort_order   INTEGER NOT NULL DEFAULT 0
);

-- Module 5. One form per event. The public page renders these fields.
CREATE TABLE registration_forms (
    id        INTEGER PRIMARY KEY,
    event_id  INTEGER NOT NULL UNIQUE REFERENCES events(id) ON DELETE CASCADE
);

CREATE TABLE form_fields (
    id            INTEGER PRIMARY KEY,
    form_id       INTEGER NOT NULL REFERENCES registration_forms(id) ON DELETE CASCADE,
    label         TEXT    NOT NULL,
    field_key     TEXT    NOT NULL,   -- stable key, e.g. full_name, email
    field_type    TEXT    NOT NULL
                      CHECK (field_type IN (
                          'short_text', 'long_text', 'email', 'phone',
                          'number', 'dropdown', 'radio', 'checkbox', 'date', 'file'
                      )),
    is_required   INTEGER NOT NULL DEFAULT 0,
    sort_order    INTEGER NOT NULL DEFAULT 0,
    placeholder   TEXT    NOT NULL DEFAULT '',
    min_length    INTEGER,            -- bonus validation
    max_length    INTEGER,
    min_value     REAL,
    max_value     REAL,
    UNIQUE (form_id, field_key)
);

CREATE TABLE form_field_options (
    id          INTEGER PRIMARY KEY,
    field_id    INTEGER NOT NULL REFERENCES form_fields(id) ON DELETE CASCADE,
    label       TEXT    NOT NULL,
    value       TEXT    NOT NULL,
    sort_order  INTEGER NOT NULL DEFAULT 0
);

-- Module 6. Free categories. Quantity is the seat cap for that category.
CREATE TABLE ticket_categories (
    id           INTEGER PRIMARY KEY,
    event_id     INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    name         TEXT    NOT NULL,
    description  TEXT    NOT NULL DEFAULT '',
    quantity     INTEGER NOT NULL CHECK (quantity >= 0),
    sort_order   INTEGER NOT NULL DEFAULT 0,
    UNIQUE (event_id, name)
);

-- Module 8. One row per successful registration.
-- Name, email, and phone are copied here so the dashboard can search
-- without scanning every answer.
CREATE TABLE registrations (
    id                   INTEGER PRIMARY KEY,
    event_id             INTEGER NOT NULL REFERENCES events(id),
    ticket_category_id   INTEGER NOT NULL REFERENCES ticket_categories(id),
    registration_code    TEXT    NOT NULL UNIQUE,   -- shown on the confirmation page
    participant_name     TEXT    NOT NULL DEFAULT '',
    participant_email    TEXT    NOT NULL DEFAULT '',
    participant_phone    TEXT    NOT NULL DEFAULT '',
    created_at           TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_registrations_event ON registrations(event_id, created_at);
CREATE INDEX idx_registrations_category ON registrations(ticket_category_id);
CREATE INDEX idx_registrations_email ON registrations(participant_email);

-- Every submitted field, including custom ones.
CREATE TABLE registration_answers (
    id                INTEGER PRIMARY KEY,
    registration_id   INTEGER NOT NULL REFERENCES registrations(id) ON DELETE CASCADE,
    field_id          INTEGER NOT NULL REFERENCES form_fields(id),
    value             TEXT    NOT NULL DEFAULT '',
    UNIQUE (registration_id, field_id)
);

-- Seats left for one category. Do not store this number in a column;
-- count it when you need it so it cannot drift.
-- SELECT
--   t.id,
--   t.name,
--   t.quantity,
--   t.quantity - COUNT(r.id) AS seats_left
-- FROM ticket_categories t
-- LEFT JOIN registrations r ON r.ticket_category_id = t.id
-- WHERE t.event_id = :event_id
-- GROUP BY t.id;
