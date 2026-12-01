-- CTP 4 - Exercise 2: ShopFast access policy (run as shopfast_admin after 00_setup_analytics.sql)
-- Apply:  Get-Content rbac.sql | docker exec -i shopfast-db psql -U shopfast_admin -d shopfast
-- Check:  python test_access.py   -> ALL TESTS PASS
-- The script is idempotent: it can be re-run after every change.

-- 1. Group roles = jobs, not people. People (ana, mkt, ds, sup_fr) only get a membership.
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'analyst')      THEN CREATE ROLE analyst NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'marketing')    THEN CREATE ROLE marketing NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'data_science') THEN CREATE ROLE data_science NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'support_fr')   THEN CREATE ROLE support_fr NOLOGIN; END IF;
END $$;
GRANT analyst TO ana; GRANT marketing TO mkt; GRANT data_science TO ds; GRANT support_fr TO sup_fr;

-- 2. Nobody but the admin reads raw; the 4 jobs may enter schema analytics (but no table by default).
REVOKE ALL ON SCHEMA raw FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA raw FROM PUBLIC;
REVOKE ALL ON SCHEMA analytics FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA analytics FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA analytics FROM analyst, marketing, data_science, support_fr;
GRANT USAGE ON SCHEMA analytics TO analyst, marketing, data_science, support_fr;
-- Tables created later by the admin are not readable by PUBLIC either (default already, made explicit).
ALTER DEFAULT PRIVILEGES IN SCHEMA analytics REVOKE ALL ON TABLES FROM PUBLIC;

-- 3. Analysts: masked customers (data minimisation + masking rules of the classification matrix).
CREATE OR REPLACE VIEW analytics.v_customers_masked AS
SELECT customer_id,
       left(first_name, 1) || '.'                      AS first_initial,
       regexp_replace(email, '^(.).*@', '\1***@')      AS email_masked,     -- camille.rousseau@orange.fr -> c***@orange.fr
       country_code,
       loyalty_tier,
       (birth_year / 10) * 10                          AS birth_decade,     -- 1987 -> 1980
       has_marketing_consent
FROM analytics.customers;
GRANT SELECT ON analytics.v_customers_masked TO analyst;
GRANT SELECT ON analytics.orders TO analyst;

-- 4. Marketing: only consented customers, only what an email campaign needs (purpose limitation).
CREATE OR REPLACE VIEW analytics.v_marketing_audience AS
SELECT customer_id, first_name, email, country_code, loyalty_tier
FROM analytics.customers
WHERE has_marketing_consent;
GRANT SELECT ON analytics.v_marketing_audience TO marketing;

-- 5. Data science: pseudonymised churn features. The salt is a secret kept by the admin
--    (in production: a key in a vault, rotated, never in Git - here a training value).
CREATE OR REPLACE VIEW analytics.v_ds_churn_features AS
SELECT encode(sha256(convert_to(c.customer_id::text || ':shopfast-ctp4-salt-7f3a9', 'UTF8')), 'hex') AS customer_pseudo_id,
       c.country_code,
       c.loyalty_tier,
       (c.birth_year / 10) * 10                                     AS birth_decade,
       c.has_marketing_consent,
       count(o.order_id)                                            AS n_orders,
       count(o.order_id) FILTER (WHERE o.status = 'cancelled')      AS n_cancelled,
       coalesce(sum(o.total_amount_eur), 0)                         AS total_spent_eur,
       max(o.order_date)                                            AS last_order_date,
       current_date - max(o.order_date)                             AS days_since_last_order
FROM analytics.customers c
LEFT JOIN analytics.orders o ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.country_code, c.loyalty_tier, c.birth_year, c.has_marketing_consent;
GRANT SELECT ON analytics.v_ds_churn_features TO data_science;

-- 6. Support France: 5 columns only (column-level GRANT) and French customers only (row-level security).
GRANT SELECT (customer_id, first_name, last_name, phone, country_code) ON analytics.customers TO support_fr;
ALTER TABLE analytics.customers ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS support_fr_only_french ON analytics.customers;
CREATE POLICY support_fr_only_french ON analytics.customers
    FOR SELECT TO support_fr
    USING (country_code = 'FR');
-- Note: the views above run with the rights of their owner (shopfast_admin, table owner), which is not
-- subject to RLS, so analysts/marketing/data science still see all countries through their views.

-- Quick audit of what each job can read
SELECT grantee, table_schema || '.' || table_name AS object, string_agg(DISTINCT privilege_type, ',') AS privileges
FROM information_schema.role_table_grants
WHERE grantee IN ('analyst', 'marketing', 'data_science', 'support_fr')
GROUP BY 1, 2 ORDER BY 1, 2;
SELECT grantee, table_name, string_agg(column_name, ', ' ORDER BY column_name) AS columns
FROM information_schema.column_privileges
WHERE grantee = 'support_fr' GROUP BY 1, 2;
