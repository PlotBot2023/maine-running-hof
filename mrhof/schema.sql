-- Maine Running Hall of Fame: database running, schema mrhof. Typed columns (the owner's decision, 2026-11-29).
-- CREATE IF NOT EXISTS only. Nothing here ever drops or truncates: loads are upserts, and every parsed row keeps its
-- source text (raw_line, sentence) beside the parsed fields.

CREATE SCHEMA IF NOT EXISTS mrhof;

-- the inductees: a person, a pair, a team or a race, as the Hall's site lists them
CREATE TABLE IF NOT EXISTS mrhof.inductee (
    inductee_id     INTEGER PRIMARY KEY,            -- the site's page id; 2026 announcements use 900000 + n
    name            TEXT NOT NULL,
    kind            TEXT NOT NULL CHECK (kind IN ('person', 'pair', 'team', 'race')),
    class_year      INTEGER NOT NULL,
    slug            TEXT,
    url             TEXT,
    page_date       DATE,
    page_modified   DATE,
    bio             TEXT,
    bio_chars       INTEGER,
    source          TEXT NOT NULL DEFAULT 'site page',
    fetched_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS mrhof.photo (
    photo_id        SERIAL PRIMARY KEY,
    inductee_id     INTEGER NOT NULL REFERENCES mrhof.inductee(inductee_id),
    url             TEXT NOT NULL,
    as_served       TEXT,
    alt             TEXT,
    caption         TEXT,
    local_file      TEXT,
    UNIQUE (inductee_id, url)
);

-- founder, chair, board, current board: from the site's About page; later rows from the bios (olympian, coach ...)
CREATE TABLE IF NOT EXISTS mrhof.role (
    role_id         SERIAL PRIMARY KEY,
    inductee_id     INTEGER REFERENCES mrhof.inductee(inductee_id),
    person_name     TEXT NOT NULL,                  -- as the About page writes it (board members who are not inductees too)
    role            TEXT NOT NULL,                  -- founder | chair | board | office | olympian | coach | race_director | official
    years           TEXT,
    office          TEXT,
    current         BOOLEAN NOT NULL DEFAULT false,
    source          TEXT NOT NULL,
    UNIQUE (person_name, role, years, source)
);

-- the archive on Digital Maine: every item of the six collections, with its PDF when downloaded
CREATE TABLE IF NOT EXISTS mrhof.archive_item (
    item_url        TEXT PRIMARY KEY,
    collection      TEXT NOT NULL,
    title           TEXT NOT NULL,
    year            INTEGER,
    pdf_url         TEXT,
    description     TEXT,
    creation_date   TEXT,
    author          TEXT,
    rights          TEXT,
    local_file      TEXT,
    size_bytes      BIGINT,
    sha256          TEXT,
    downloaded_at   TIMESTAMPTZ
);

-- a race as a results volume prints it: one title block, one or more pages of finishers
CREATE TABLE IF NOT EXISTS mrhof.race (
    race_id         SERIAL PRIMARY KEY,
    volume_year     INTEGER NOT NULL,
    race_index      INTEGER NOT NULL,               -- the race's order inside its volume
    name            TEXT NOT NULL,
    race_date       DATE,
    date_text       TEXT,
    distance_text   TEXT,
    distance_km     NUMERIC(8,3),
    location        TEXT,
    town            TEXT,
    state           TEXT,
    timer           TEXT,
    page_from       INTEGER,
    page_to         INTEGER,
    header          TEXT,
    columns         TEXT[],
    method          TEXT,
    n_rows          INTEGER NOT NULL DEFAULT 0,
    title_lines     TEXT[],
    parser_version  TEXT NOT NULL,
    loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (volume_year, race_index, parser_version)
);

-- one finisher line, with the line itself
CREATE TABLE IF NOT EXISTS mrhof.race_result (
    result_id       BIGSERIAL PRIMARY KEY,
    race_id         INTEGER NOT NULL REFERENCES mrhof.race(race_id),
    volume_year     INTEGER NOT NULL,
    page            INTEGER,
    section         TEXT,
    place           INTEGER,
    name            TEXT NOT NULL,
    name_key        TEXT NOT NULL,                  -- lower case letters only, first name then last, for matching
    age             INTEGER,
    sex             TEXT,
    city            TEXT,
    state           TEXT,
    gun_s           INTEGER,
    net_s           INTEGER,
    time_s          INTEGER,
    pace_s          INTEGER,
    divtot          TEXT,
    div             TEXT,
    bib             TEXT,
    team            TEXT,
    raw_line        TEXT NOT NULL,
    method          TEXT,
    dup_n           INTEGER NOT NULL DEFAULT 0,     -- a line printed twice on one page (a repeat in the source) keeps both copies
    UNIQUE (race_id, page, section, raw_line, dup_n)
);
-- the first cut keyed rows on (race_id, page, raw_line); a page that prints one line twice needs dup_n (2026-11-29, table empty then)
ALTER TABLE mrhof.race_result DROP CONSTRAINT IF EXISTS race_result_race_id_page_raw_line_key;
ALTER TABLE mrhof.race_result ADD COLUMN IF NOT EXISTS dup_n INTEGER NOT NULL DEFAULT 0;
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'race_result_line_key') THEN
        ALTER TABLE mrhof.race_result ADD CONSTRAINT race_result_line_key UNIQUE (race_id, page, section, raw_line, dup_n);
    END IF;
END $$;
CREATE INDEX IF NOT EXISTS race_result_name_key ON mrhof.race_result (name_key);
CREATE INDEX IF NOT EXISTS race_result_year ON mrhof.race_result (volume_year);
CREATE INDEX IF NOT EXISTS race_town ON mrhof.race (town, state);

-- a fact read out of a bio: where from, which school, a time, an award; two readers, both kept
CREATE TABLE IF NOT EXISTS mrhof.bio_fact (
    fact_id         SERIAL PRIMARY KEY,
    inductee_id     INTEGER NOT NULL REFERENCES mrhof.inductee(inductee_id),
    fact_type       TEXT NOT NULL,                  -- hometown | high_school | college | birth_year | pr | result | award | role | club
    value           TEXT NOT NULL,
    detail          JSONB,                          -- distance_km, time_s, year, place, event, award_type ...
    sentence        TEXT,                           -- the words it was read from
    reader          TEXT NOT NULL,                  -- rules | claude
    reader_version  TEXT NOT NULL,
    confidence      NUMERIC(4,3),
    verified        BOOLEAN,                        -- the adversarial pass, when run
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (inductee_id, fact_type, value, reader, reader_version)
);

-- the eras: a league era is a span of years; a career era is one inductee's ascent, peak or decline
CREATE TABLE IF NOT EXISTS mrhof.era (
    era_id          SERIAL PRIMARY KEY,
    scope           TEXT NOT NULL,                  -- league | career
    inductee_id     INTEGER REFERENCES mrhof.inductee(inductee_id),
    label           TEXT NOT NULL,
    year_from       INTEGER NOT NULL,
    year_to         INTEGER NOT NULL,
    method          TEXT NOT NULL,                  -- pelt | decade | career_phase
    series          TEXT,
    n               INTEGER,
    mean            NUMERIC,
    sd              NUMERIC,
    detail          JSONB,
    built_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (scope, inductee_id, label, method, series)
);

-- Maine's towns, for the pins map and the hometown gazetteer
CREATE TABLE IF NOT EXISTS mrhof.town (
    geoid           TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    full_name       TEXT,
    county_fp       TEXT,
    lat             NUMERIC(9,5),
    lon             NUMERIC(9,5),
    area_km2        NUMERIC(10,2)
);

-- a second biography of an inductee from another source (the Biographies through 2006 PDF), with its tagline
CREATE TABLE IF NOT EXISTS mrhof.bio_alt (
    bio_alt_id      SERIAL PRIMARY KEY,
    inductee_id     INTEGER NOT NULL REFERENCES mrhof.inductee(inductee_id),
    source          TEXT NOT NULL,
    name_in_source  TEXT,
    tagline         TEXT,
    text            TEXT NOT NULL,
    page_from       INTEGER,
    page_to         INTEGER,
    match_score     NUMERIC(5,2),
    UNIQUE (inductee_id, source)
);

CREATE TABLE IF NOT EXISTS mrhof.load_log (
    load_id         SERIAL PRIMARY KEY,
    step            TEXT NOT NULL,
    rows_in         INTEGER,
    rows_after      INTEGER,
    note            TEXT,
    code_commit     TEXT,
    loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
