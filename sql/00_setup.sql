-- Portfolio warehouse bootstrap (run with an appropriately privileged role).
-- Creates one isolated database/schema and a cost-controlled X-Small warehouse.
-- Executed successfully against the portfolio Snowflake account on 2026-12-26.

CREATE DATABASE IF NOT EXISTS PORTFOLIO_DB;
CREATE SCHEMA IF NOT EXISTS PORTFOLIO_DB.HEALTH_ANALYTICS;

CREATE WAREHOUSE IF NOT EXISTS PORTFOLIO_WH
    WAREHOUSE_SIZE = XSMALL
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE;

USE WAREHOUSE PORTFOLIO_WH;
USE DATABASE PORTFOLIO_DB;
USE SCHEMA HEALTH_ANALYTICS;
