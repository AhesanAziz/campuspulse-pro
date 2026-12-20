-- Runs once, as the Postgres superuser, when the database volume is created.
-- The app connects as a NON-superuser role, because superusers always bypass
-- row-level security and tenant isolation would silently stop working.
CREATE ROLE campuspulse LOGIN PASSWORD 'campuspulse';
CREATE DATABASE campuspulse OWNER campuspulse;
\connect campuspulse
CREATE EXTENSION IF NOT EXISTS vector;

-- Separate database for the automated test suite.
\connect postgres
CREATE DATABASE campuspulse_test OWNER campuspulse;
\connect campuspulse_test
CREATE EXTENSION IF NOT EXISTS vector;
