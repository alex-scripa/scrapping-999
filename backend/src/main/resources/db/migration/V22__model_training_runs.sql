-- P-02 model operations: retraining settings, a job queue served by the Python trainer, and worker heartbeats.

CREATE TABLE model_training_settings (
    id                      smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    auto_retrain            boolean      NOT NULL DEFAULT false,
    new_listings_threshold  integer      NOT NULL DEFAULT 3000 CHECK (new_listings_threshold BETWEEN 200 AND 200000),
    max_mae_regression_pct  numeric(5,2) NOT NULL DEFAULT 3.00 CHECK (max_mae_regression_pct BETWEEN 0 AND 50),
    min_interval_coverage_pct numeric(5,2) NOT NULL DEFAULT 85.00 CHECK (min_interval_coverage_pct BETWEEN 50 AND 99),
    updated_at              timestamptz  NOT NULL DEFAULT now()
);

INSERT INTO model_training_settings DEFAULT VALUES;

CREATE TABLE model_training_run (
    id                  bigserial PRIMARY KEY,
    model_key           text        NOT NULL DEFAULT 'P02_APARTMENT_SALE',
    kind                text        NOT NULL CHECK (kind IN ('TRAIN', 'EVALUATE', 'IMPORT')),
    status              text        NOT NULL CHECK (status IN ('QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLED')),
    trigger             text        NOT NULL CHECK (trigger IN ('MANUAL', 'THRESHOLD', 'BOOTSTRAP')),
    requested_at        timestamptz NOT NULL DEFAULT now(),
    started_at          timestamptz,
    heartbeat_at        timestamptz,
    finished_at         timestamptz,
    worker              text,
    new_listings_at_request integer,
    -- latest first_seen_at in the training dataset: listings after it are "new" for this model
    data_cutoff         timestamptz,
    dataset_rows        integer,
    -- the champion this run was compared with (TRAIN) or evaluated (EVALUATE)
    champion_run_id     bigint REFERENCES model_training_run (id),
    metrics             jsonb,
    decision            text CHECK (decision IN ('PROMOTED', 'KEPT_CHAMPION', 'MANUAL_PROMOTION', 'NOT_APPLICABLE')),
    decision_reason     text,
    promoted            boolean     NOT NULL DEFAULT false,
    promoted_at         timestamptz,
    artifact_path       text,
    error               text,
    log_tail            text
);

-- At most one queued or running job and one active (promoted) model per model key.
CREATE UNIQUE INDEX model_training_run_one_active_job ON model_training_run (model_key)
    WHERE status IN ('QUEUED', 'RUNNING');
CREATE UNIQUE INDEX model_training_run_one_champion ON model_training_run (model_key) WHERE promoted;
CREATE INDEX model_training_run_requested ON model_training_run (model_key, requested_at DESC);

CREATE TABLE model_worker_heartbeat (
    worker      text PRIMARY KEY,
    state       text        NOT NULL,
    seen_at     timestamptz NOT NULL DEFAULT now(),
    version     text
);
