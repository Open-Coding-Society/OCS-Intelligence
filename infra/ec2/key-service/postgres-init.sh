#!/bin/bash
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<'SQL'
\getenv ocs_password OCS_DB_PASSWORD
CREATE ROLE ocs_litellm LOGIN PASSWORD :'ocs_password';
CREATE DATABASE ocs_litellm OWNER ocs_litellm;
\unset ocs_password
SQL
