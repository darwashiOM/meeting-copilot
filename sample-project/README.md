# Atlas — Billing API

A billing API written in Go. Current focus before the EU launch:

- Added the `POST /invoices/retry` endpoint — idempotent, keyed on `invoice_id`.
- Migrating Stripe webhook handling onto a new `events` table.
- Postgres 15.
