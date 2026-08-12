CREATE DATABASE IF NOT EXISTS truth_machine;

CREATE TABLE IF NOT EXISTS truth_machine.court_filings (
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

CREATE TABLE IF NOT EXISTS truth_machine.public_employees (
    record_id String,
    name String,
    agency String,
    sub_agency String,
    job_title String,
    pay_plan String,
    grade String,
    salary Float64,
    fiscal_year UInt16,
    location String,
    source String,
    ingested_at DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (agency, name, fiscal_year);

CREATE TABLE IF NOT EXISTS truth_machine.campaign_finance (
    transaction_id String,
    contributor_name String,
    contributor_city String,
    contributor_state String,
    contributor_employer String,
    contributor_occupation String,
    recipient_name String,
    recipient_committee String,
    candidate_name String,
    amount Float64,
    transaction_date Date,
    election_cycle UInt16,
    fec_record_url String,
    ingested_at DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (election_cycle, recipient_name, transaction_date);

CREATE TABLE IF NOT EXISTS truth_machine.nonprofit_orgs (
    ein String,
    org_name String,
    city String,
    state String,
    tax_status String,
    tax_year UInt16,
    total_revenue Float64,
    total_expenses Float64,
    executive_names Array(String),
    executive_salaries Array(Float64),
    executive_titles Array(String),
    form_990_pdf_url String,
    ingested_at DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (state, org_name, tax_year);

CREATE TABLE IF NOT EXISTS truth_machine.federal_spending (
    award_id String,
    recipient_name String,
    recipient_duns String,
    awarding_agency String,
    funding_agency String,
    award_amount Float64,
    award_type String,
    description String,
    start_date Date,
    end_date Date,
    pop_state String,
    pop_city String,
    ingested_at DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (awarding_agency, recipient_name, start_date);

CREATE TABLE IF NOT EXISTS truth_machine.entity_index (
    entity_id String,
    canonical_name String,
    entity_type String, -- 'individual' or 'organization'
    linked_source String, -- 'public_employees', 'campaign_finance', 'nonprofit_orgs', 'federal_spending', 'court_filings'
    linked_id String,
    details String,
    indexed_at DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (canonical_name, entity_type, linked_source);

