-- Runs once, as the Postgres superuser, when the database volume is created.
-- The app connects as a NON-superuser role, because superusers always bypass
-- row-level security and tenant isolation would silently stop working.
CREATE ROLE campuspulse LOGIN PASSWORD 'campuspulse';
CREATE DATABASE campuspulse OWNER campuspulse;
\connect campuspulse
CREATE EXTENSION IF NOT EXISTS vector;
