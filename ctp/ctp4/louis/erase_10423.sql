-- CTP 4 - Exercise 4: erasure request DSAR-2026-014 (GDPR art. 17), customer 10423 + duplicate account 11233.
-- Run as shopfast_admin, in ONE transaction:
--   Get-Content erase_10423.sql | docker exec -i shopfast-db psql -U shopfast_admin -d shopfast -v ON_ERROR_STOP=1
-- Every action is logged in governance.erasure_log with the request id, table, action and row count ONLY:
-- no name, email, phone or customer id in the log. The link request -> accounts lives in the runbook (DPO file).
-- Re-running the script is safe (it then logs 0 rows) - it is also what we re-run after restoring a backup.

BEGIN;

CREATE SCHEMA IF NOT EXISTS governance;
REVOKE ALL ON SCHEMA governance FROM PUBLIC;

CREATE TABLE IF NOT EXISTS governance.erasure_log (
    log_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id    text        NOT NULL,             -- DSAR-2026-014, never the person's name
    table_name    text        NOT NULL,
    action        text        NOT NULL CHECK (action IN ('DELETE', 'ANONYMISE', 'KEEP', 'SUPPRESS')),
    rows_affected integer     NOT NULL,
    legal_reason  text,
    executed_by   text        NOT NULL DEFAULT current_user,
    executed_at   timestamptz NOT NULL DEFAULT now()
);

-- Opposition list (art. 21): marketing must never re-import this person. Only a salted hash is stored.
CREATE TABLE IF NOT EXISTS governance.marketing_suppression (
    email_hash text PRIMARY KEY,
    request_id text NOT NULL,
    added_at   timestamptz NOT NULL DEFAULT now()
);

-- The two accounts found in step 1 of the runbook (same email, phone and birth date).
CREATE TEMP TABLE erase_ids (customer_id text PRIMARY KEY) ON COMMIT DROP;
INSERT INTO erase_ids VALUES ('10423'), ('11233');

-- 1. Marketing: add to the suppression list, then delete from the campaign export.
WITH x AS (
    INSERT INTO governance.marketing_suppression (email_hash, request_id)
    SELECT DISTINCT encode(sha256(convert_to(lower(trim(email)) || ':shopfast-ctp4-salt-7f3a9', 'UTF8')), 'hex'), 'DSAR-2026-014'
    FROM raw.customers WHERE trim(customer_id) IN (SELECT customer_id FROM erase_ids) AND email IS NOT NULL
    ON CONFLICT DO NOTHING RETURNING 1)
INSERT INTO governance.erasure_log (request_id, table_name, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'governance.marketing_suppression', 'SUPPRESS', count(*),
       'Art. 21 objection: hashed email kept so the person is never contacted again' FROM x;

WITH x AS (DELETE FROM raw.marketing_campaign_export
           WHERE trim(customer_id) IN (SELECT customer_id FROM erase_ids)
              OR lower(trim(email)) IN (SELECT lower(trim(email)) FROM raw.customers
                                        WHERE trim(customer_id) IN (SELECT customer_id FROM erase_ids))
           RETURNING 1)
INSERT INTO governance.erasure_log (request_id, table_name, action, rows_affected)
SELECT 'DSAR-2026-014', 'raw.marketing_campaign_export', 'DELETE', count(*) FROM x;

-- 2. Support tickets: her messages and the agent notes about her are deleted (no legal reason to keep them;
--    the erasure request itself is kept in the DPO's DSAR file, not in the support tool).
WITH x AS (DELETE FROM raw.support_tickets WHERE trim(customer_id) IN (SELECT customer_id FROM erase_ids) RETURNING 1)
INSERT INTO governance.erasure_log (request_id, table_name, action, rows_affected)
SELECT 'DSAR-2026-014', 'raw.support_tickets', 'DELETE', count(*) FROM x;

-- 3. Payments: amounts, dates and method are accounting records (kept 10 years); the partial card number is not
--    needed for accounting (disputes go through the payment provider reference) -> removed.
WITH x AS (UPDATE raw.payments SET card_last4 = NULL
           WHERE order_id IN (SELECT order_id FROM raw.orders WHERE trim(customer_id) IN (SELECT customer_id FROM erase_ids))
           RETURNING 1)
INSERT INTO governance.erasure_log (request_id, table_name, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'raw.payments', 'ANONYMISE', count(*),
       'Amounts/dates kept: accounting records, 10 years (Code de commerce L123-22); card_last4 removed' FROM x;

-- 4. Orders and order lines: kept unchanged (accounting, 10 years). They now point to an anonymised account.
INSERT INTO governance.erasure_log (request_id, table_name, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'raw.orders', 'KEEP', count(*), 'Accounting records, 10 years (Code de commerce L123-22)'
FROM raw.orders WHERE trim(customer_id) IN (SELECT customer_id FROM erase_ids);
INSERT INTO governance.erasure_log (request_id, table_name, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'raw.order_items', 'KEEP', count(*), 'Accounting records, 10 years (Code de commerce L123-22)'
FROM raw.order_items WHERE order_id IN (SELECT order_id FROM raw.orders WHERE trim(customer_id) IN (SELECT customer_id FROM erase_ids));

-- 5. Customer accounts: anonymised, not deleted, so that the kept orders still reference an (empty) account.
--    Every identifying or quasi-identifying column is emptied; consent withdrawn.
WITH x AS (UPDATE raw.customers
           SET first_name = NULL, last_name = NULL, email = NULL, phone = NULL, birth_date = NULL,
               address = NULL, city = NULL, postal_code = NULL, signup_date = NULL,
               marketing_consent = 'false', loyalty_tier = NULL
           WHERE trim(customer_id) IN (SELECT customer_id FROM erase_ids) RETURNING 1)
INSERT INTO governance.erasure_log (request_id, table_name, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'raw.customers', 'ANONYMISE', count(*),
       'Row kept empty as the target of orders kept for accounting' FROM x;

-- 6. Derived layer: same treatment in analytics (it would also be fixed by re-running 00_setup_analytics.sql).
WITH x AS (UPDATE analytics.customers
           SET first_name = NULL, last_name = NULL, email = NULL, phone = NULL, birth_year = NULL,
               city = NULL, postal_code = NULL, has_marketing_consent = false, loyalty_tier = NULL
           WHERE customer_id::text IN (SELECT customer_id FROM erase_ids) RETURNING 1)
INSERT INTO governance.erasure_log (request_id, table_name, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'analytics.customers', 'ANONYMISE', count(*),
       'Row kept empty as the target of orders kept for accounting' FROM x;

INSERT INTO governance.erasure_log (request_id, table_name, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'analytics.orders', 'KEEP', count(*), 'Accounting records, 10 years (Code de commerce L123-22)'
FROM analytics.orders WHERE customer_id::text IN (SELECT customer_id FROM erase_ids);

COMMIT;

-- ---------- Verification (must all return 0) ----------
SELECT 'customers still identifiable' AS check, count(*) FROM raw.customers
 WHERE lower(email) LIKE '%camille.rousseau%' OR (lower(first_name) = 'camille' AND lower(last_name) = 'rousseau')
    OR regexp_replace(phone, '\D', '', 'g') LIKE '%612489327' OR (birth_date = '1991-03-08' AND postal_code = '69003')
UNION ALL SELECT 'analytics.customers identifiable', count(*) FROM analytics.customers
 WHERE email LIKE '%camille.rousseau%' OR (first_name = 'Camille' AND last_name = 'Rousseau')
UNION ALL SELECT 'marketing export rows', count(*) FROM raw.marketing_campaign_export WHERE lower(email) LIKE '%camille.rousseau%' OR trim(customer_id) IN ('10423', '11233')
UNION ALL SELECT 'support tickets (id or text)', count(*) FROM raw.support_tickets
 WHERE trim(customer_id) IN ('10423', '11233') OR message ~* 'camille rousseau|camille\.rousseau|12 48 93 27|paul bert'
UNION ALL SELECT 'card numbers left', count(*) FROM raw.payments
 WHERE card_last4 IS NOT NULL AND order_id IN (SELECT order_id FROM raw.orders WHERE trim(customer_id) IN ('10423', '11233'))
UNION ALL SELECT 'PII in erasure_log', count(*) FROM governance.erasure_log l
 WHERE (l::text) ~* 'camille|rousseau|orange\.fr|10423|11233|48 93 27';

SELECT request_id, table_name, action, rows_affected, executed_by, executed_at::timestamp(0) AS executed_at
FROM governance.erasure_log WHERE request_id = 'DSAR-2026-014' ORDER BY log_id;
