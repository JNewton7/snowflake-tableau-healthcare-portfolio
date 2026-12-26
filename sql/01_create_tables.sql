-- Draft Snowflake DDL for the synthetic portfolio model.
-- Run after 00_setup.sql. Not yet executed against a live Snowflake account.

USE WAREHOUSE PORTFOLIO_WH;
USE DATABASE PORTFOLIO_DB;
USE SCHEMA HEALTH_ANALYTICS;

CREATE FILE FORMAT IF NOT EXISTS PORTFOLIO_DB.HEALTH_ANALYTICS.CSV_LOAD_FORMAT
    TYPE = CSV
    COMPRESSION = AUTO
    PARSE_HEADER = TRUE
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    EMPTY_FIELD_AS_NULL = TRUE
    ENCODING = 'UTF8';

CREATE STAGE IF NOT EXISTS PORTFOLIO_DB.HEALTH_ANALYTICS.CSV_STAGE
    FILE_FORMAT = PORTFOLIO_DB.HEALTH_ANALYTICS.CSV_LOAD_FORMAT;

CREATE TABLE IF NOT EXISTS PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_DATE (
    date_key               NUMBER(8,0)  NOT NULL,
    calendar_date          DATE         NOT NULL,
    year_number            NUMBER(4,0)  NOT NULL,
    quarter_number         NUMBER(1,0)  NOT NULL,
    month_number           NUMBER(2,0)  NOT NULL,
    month_name             VARCHAR(9)   NOT NULL,
    month_abbr             VARCHAR(3)   NOT NULL,
    day_of_week_number     NUMBER(1,0)  NOT NULL,
    day_name               VARCHAR(9)   NOT NULL,
    is_weekend             BOOLEAN      NOT NULL,
    is_synthetic           BOOLEAN      NOT NULL,
    CONSTRAINT PK_DIM_DATE PRIMARY KEY (date_key)
);

CREATE TABLE IF NOT EXISTS PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PAYER (
    payer_id               VARCHAR(16)  NOT NULL,
    payer_name             VARCHAR(100) NOT NULL,
    payer_type             VARCHAR(24)  NOT NULL,
    is_synthetic           BOOLEAN      NOT NULL,
    CONSTRAINT PK_DIM_PAYER PRIMARY KEY (payer_id)
);

CREATE TABLE IF NOT EXISTS PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PROVIDER (
    provider_id            VARCHAR(16)  NOT NULL,
    specialty              VARCHAR(50)  NOT NULL,
    practice_name          VARCHAR(100) NOT NULL,
    is_synthetic           BOOLEAN      NOT NULL,
    CONSTRAINT PK_DIM_PROVIDER PRIMARY KEY (provider_id)
);

CREATE TABLE IF NOT EXISTS PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PATIENT (
    patient_id             VARCHAR(16)  NOT NULL,
    birth_date             DATE         NOT NULL,
    sex_at_birth           VARCHAR(12)  NOT NULL,
    primary_payer_id       VARCHAR(16)  NOT NULL,
    is_synthetic           BOOLEAN      NOT NULL,
    CONSTRAINT PK_DIM_PATIENT PRIMARY KEY (patient_id)
);

CREATE TABLE IF NOT EXISTS PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER (
    encounter_id           VARCHAR(20)  NOT NULL,
    patient_id             VARCHAR(16)  NOT NULL,
    provider_id            VARCHAR(16)  NOT NULL,
    payer_id               VARCHAR(16)  NOT NULL,
    encounter_type         VARCHAR(20)  NOT NULL,
    encounter_start_date   DATE         NOT NULL,
    encounter_end_date     DATE         NOT NULL,
    length_of_stay_days    NUMBER(5,0)  NOT NULL,
    admission_source       VARCHAR(40),
    discharge_disposition  VARCHAR(40),
    is_synthetic           BOOLEAN      NOT NULL,
    CONSTRAINT PK_FACT_ENCOUNTER PRIMARY KEY (encounter_id)
);

CREATE TABLE IF NOT EXISTS PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM (
    claim_line_id          VARCHAR(20)  NOT NULL,
    encounter_id           VARCHAR(20)  NOT NULL,
    patient_id             VARCHAR(16)  NOT NULL,
    provider_id            VARCHAR(16)  NOT NULL,
    payer_id               VARCHAR(16)  NOT NULL,
    service_date           DATE         NOT NULL,
    submitted_date         DATE         NOT NULL,
    paid_date              DATE,
    claim_status           VARCHAR(12)  NOT NULL,
    service_category       VARCHAR(40)  NOT NULL,
    procedure_code         VARCHAR(24)  NOT NULL,
    billed_amount          NUMBER(14,2) NOT NULL,
    allowed_amount         NUMBER(14,2) NOT NULL,
    paid_amount            NUMBER(14,2) NOT NULL,
    patient_responsibility NUMBER(14,2) NOT NULL,
    outstanding_amount     NUMBER(14,2) NOT NULL,
    denial_flag            BOOLEAN      NOT NULL,
    denial_reason          VARCHAR(60),
    aging_days             NUMBER(5,0),
    is_synthetic           BOOLEAN      NOT NULL,
    CONSTRAINT PK_FACT_CLAIM PRIMARY KEY (claim_line_id)
);
