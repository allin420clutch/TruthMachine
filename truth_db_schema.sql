CREATE DATABASE IF NOT EXISTS truth_machine;

CREATE TABLE truth_machine.court_filings (
    case_id String,
    official_name String,
    court_location String,
    jurisdiction String,
    judges Array(String),
    prosecutors Array(String),
    defense_attorneys Array(String),
    cps_agents Array(String),
    social_workers Array(String),
    witnesses Array(String),
    other_parties Array(String),
    ruling_outcome String,
    recommendations String,
    actions_taken Array(String),
    ruling_date Date,
    document_created_at DateTime,
    uploaded_at DateTime DEFAULT now(),
    submitted_by String,
    source_url String,
    document_hash String,
    raw_text String,
    text_vector Array(Float32)
) ENGINE = MergeTree()
ORDER BY (ruling_date, court_location, case_id);
