# MODEL.md — Data Model Documentation

## Overview

The data model is built around one central question: *how do you take three structurally different data sources, normalize them into a common representation, and give analysts enough context to trust and sign off on the result?*

The answer is to separate **what came in** (raw_data) from **what was computed** (co2e_kg), and build a clear state machine for analyst workflow on top.

---

## Core Tables

### `Tenant`
The top-level isolation unit. Every table that contains client data has a foreign key to Tenant. No query for Tenant A can return data from Tenant B.

| Column | Type | Notes |
|--------|------|-------|
| id | UUID | Primary key |
| name | VARCHAR | Company name |
| slug | SLUG | URL-safe identifier, unique |
| industry | VARCHAR | e.e. "Manufacturing" |
| created_at | TIMESTAMPTZ | UTC always |

### `TenantUser`
Links a Django User to a Tenant and assigns a role. An analyst can only see rows for their own tenant.

| Column | Type | Notes |
|--------|------|-------|
| user | FK → User | One-to-one |
| tenant | FK → Tenant | The company they belong to |
| role | ENUM | ADMIN / ANALYST / AUDITOR |

### `DataSource`
A configured pipeline. One record per "Acme Corp's SAP export" or "Acme Corp's PG&E meter data". Stores configuration JSON (e.g. plant_code, utility country) that informs parsing.

| Column | Type | Notes |
|--------|------|-------|
| id | UUID | |
| tenant | FK → Tenant | |
| source_type | ENUM | SAP / UTILITY / TRAVEL |
| name | VARCHAR | Human name (e.g. "Berlin Plant SAP") |
| config | JSONB | Source-specific config |
| last_ingested | TIMESTAMPTZ | Updated on each successful upload |

### `IngestionRun`
One upload event. Immutable after completion — we never edit a run, we create a new one. Tracks how many rows succeeded and failed, and stores the error log.

| Column | Type | Notes |
|--------|------|-------|
| id | UUID | |
| data_source | FK → DataSource | |
| started_at | TIMESTAMPTZ | |
| finished_at | TIMESTAMPTZ | Null until complete |
| status | ENUM | RUNNING / COMPLETED / FAILED / PARTIAL |
| original_filename | VARCHAR | The file as uploaded |
| row_count | INT | Successfully ingested rows |
| error_count | INT | Failed rows |
| error_log | JSONB | List of {row, error} objects |

### `ActivityRow` ← the heart of the model

Each record is one emission-producing activity. The design decisions here are the most important in the system:

| Column | Type | Notes |
|--------|------|-------|
| id | UUID | |
| **tenant** | FK → Tenant | Row-level multi-tenancy isolation |
| ingestion_run | FK → IngestionRun | Which upload produced this |
| source_type | ENUM | SAP / UTILITY / TRAVEL |
| **scope** | INT | 1 / 2 / 3 (GHG Protocol scope) |
| category | ENUM | fuel_combustion / purchased_electricity / business_travel_air / etc |
| **activity_value** | DECIMAL(14,4) | The measurement (500 litres, 1200 kWh, 340 km) |
| activity_unit | ENUM | L / m3 / kg / kWh / km / miles |
| **co2e_kg** | DECIMAL(14,4) | Computed: activity_value × emission_factor |
| emission_factor | DECIMAL(10,6) | The factor used |
| emission_factor_source | ENUM | DEFRA_2023 / DEFRA_2024 / GHG_PROTOCOL / IEA_2023 |
| **period_start** | DATE | Start of the activity period |
| **period_end** | DATE | End of the activity period — not always the same day |
| **raw_data** | JSONB | The original source row, verbatim |
| **source_row_id** | VARCHAR | Original identifier — idempotency key |
| **status** | ENUM | PENDING / FLAGGED / APPROVED / LOCKED |
| flagged_reason | TEXT | What the analyst said when flagging |
| analyst_note | TEXT | Freeform note visible to auditors |
| approved_by | FK → User | Who approved |
| approved_at | TIMESTAMPTZ | When approved |
| is_edited | BOOL | True if analyst changed co2e_kg |
| original_co2e_kg | DECIMAL | Saved when analyst edits the computed value |
| description | VARCHAR | Human-readable description of the activity |
| location | VARCHAR | Facility / plant / city |

### `AuditLog`
Append-only. We never update or delete entries. Every analyst action (approve, flag, edit, note) creates one row.

| Column | Type | Notes |
|--------|------|-------|
| id | UUID | |
| activity_row | FK → ActivityRow | |
| user | FK → User | Who acted |
| action | ENUM | APPROVED / FLAGGED / EDITED / LOCKED / NOTE_ADDED |
| timestamp | TIMESTAMPTZ | UTC |
| before_state | JSONB | Values before the action |
| after_state | JSONB | Values after the action |
| note | TEXT | Analyst's comment |

---

## Key Design Decisions

### 1. Why `period_start` + `period_end` instead of a single date?

Utility bills don't align to calendar months. A bill might run Feb 15 to Mar 14. If we stored a single date, we couldn't correctly attribute emissions to reporting periods. With both dates, our parser prorates energy across the months the period spans (proportionally by days).

### 2. Why `raw_data` (JSONB)?

Source-of-truth preservation. If our normalization logic has a bug (wrong emission factor, incorrect unit conversion), we can reprocess from the original row without asking the client to re-upload. The raw row is the ground truth; our computed columns are derived from it.

### 3. Why `source_row_id` and a unique constraint?

Idempotency. Re-uploading the same SAP export twice shouldn't double-count emissions. The source_row_id (e.g. SAP document number, meter account + period) is used as a deduplication key. The unique constraint on `(tenant, source_type, source_row_id)` enforces this at the database level.

### 4. The status state machine

```
PENDING → APPROVED → LOCKED
       → FLAGGED  → PENDING (after analyst resolves)
```

LOCKED rows cannot be edited — they represent data submitted to an auditor. The constraint is enforced at the API layer.

### 5. Why `is_edited` + `original_co2e_kg`?

When an analyst corrects a computed CO₂e value, we need to show both the original (what the system computed) and the corrected value, and flag it visually. We never silently overwrite — we preserve the original alongside the correction.

---

## Multi-Tenancy

All data queries are filtered by `tenant`. The middleware (in production) would enforce this automatically. In the prototype, each API view extracts the tenant from `request.user.tenant_profile.tenant` and filters every queryset by it.

## Scope Classification

| Source | Scope | Category |
|--------|-------|----------|
| SAP fuel | 1 | fuel_combustion |
| Utility electricity | 2 | purchased_electricity |
| Concur flights | 3 | business_travel_air |
| Concur hotels | 3 | business_travel_hotel |
| Concur car rental | 3 | business_travel_car |

## Indexes

```sql
CREATE INDEX ON activity_row (tenant_id, status);
CREATE INDEX ON activity_row (tenant_id, scope);
CREATE INDEX ON activity_row (tenant_id, period_start, period_end);
```

These cover the three most common filter patterns in the analyst dashboard.
