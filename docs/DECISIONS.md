# DECISIONS.md — Every Ambiguity I Resolved

## SAP: Why IDoc flat file / CSV export, not OData or BAPI?

**Decision:** File upload (CSV/flat file from MIGO or ME2M transaction export)

**Why:**
In enterprise onboarding, clients don't hand you live SAP API access on day one. A sustainability manager exports from SAP transaction ME2M (list of purchase orders) or MIGO (goods receipt) and shares the file. That's the realistic flow.

OData/BAPI would require: a live SAP connection, VPN access, service account with RFC authorization, and often involvement of the client's SAP Basis team. That's a 2–6 week procurement process, not a 4-day prototype.

IDoc flat files are also the format that SAP-to-SAP integrations use natively, so they represent the most realistic "bulk export" scenario.

**What I handle:** Material documents (goods receipts) for fuel and procurement — specifically the subset where MATKL (material group) or MAKTX (material description) indicates a fuel type. I don't handle production orders, work center data, or asset accounting.

**What I'd ask the PM:** Which SAP transaction does the client's team actually use to export? What plant codes are in scope? Is the export always in one encoding, or do we see mixed encodings?

---

## SAP: Why German column headers?

Real SAP exports use German column names — MENGE (quantity), MEINS (unit of measure), BUDAT (posting date), WERKS (plant code), MATNR (material number). These are defined in SAP's ABAP data dictionary and appear regardless of the user's language setting in some export formats.

I handle both German and English headers in the parser with a COL_MAP lookup, so both variants work.

---

## Utility: Why Green Button / portal CSV, not PDF or API?

**Decision:** CSV export from utility portal (Green Button format)

**Why:**
- **Not PDF:** PDF bill parsing requires OCR (Tesseract/Textract), has a high error rate on non-standardized layouts, and would need layout-specific templates per utility. Not appropriate for a prototype, and probably not for a V1 product either.
- **Not API:** Most utility APIs (where they exist) require customer account credentials and OAuth consent flows. Some utilities (especially UK ones) don't offer data APIs at all. Green Button is the US standard; UK utilities use portal downloads.
- **CSV:** Every major utility supports CSV export from their self-service portal. It's what facilities teams actually download. It's structured and parseable without OCR.

**What I handle:** Monthly or billing-period electricity consumption in kWh. I prorate billing periods that cross month boundaries (see MODEL.md). I don't handle gas bills, water, or tiered tariff breakdowns.

**What I'd ask the PM:** Which utilities is this client using? UK or US? Do they have smart meter half-hourly data, or just monthly bills? If they have smart meter data, we could do much more granular analysis.

---

## Utility: How I handle billing period proration

A bill running Feb 15 to Mar 14 cannot be assigned to a single month without introducing error.

**My approach:** Prorate by days.
- Total billing period = 28 days
- Days in February (15th–28th) = 14 → Feb gets 14/28 = 50% of kWh
- Days in March (1st–14th) = 14 → Mar gets 14/28 = 50% of kWh

This produces two ActivityRow records from one source row, each tagged with the correct calendar period. Both point to the same IngestionRun for provenance.

---

## Travel: Why Concur SAE CSV, not Navan API or live Concur API?

**Decision:** Concur Standard Accounting Extract (SAE) CSV

**Why:**
Concur's API requires enterprise OAuth with client credentials — a setup that takes weeks with IT involvement. The SAE export is what corporate travel managers actually download for monthly reconciliation. It's the realistic file format that clients send.

Navan (formerly TripActions) is a strong alternative, but smaller market share than Concur in UK enterprise. I chose Concur as the primary, but the parser is format-agnostic enough to handle similar exports.

**What I handle:** Flights (AIR), hotels (HOTEL), car rentals (CAR). I do not handle rail, taxi, or MILEAGE (employee personal car reimbursement).

---

## Travel: How I compute missing flight distances

Many Concur exports don't include a DISTANCE column (it depends on how the travel desk configured the booking tool).

**My approach:** When DISTANCE is absent, I use the IATA airport codes (AIRPORT_FROM, AIRPORT_TO) and compute great-circle distance using the haversine formula. I maintain a lookup table of ~60 major airport lat/lon coordinates covering common corporate routes.

If neither distance nor IATA codes are available, the row is added to the error log and skipped — better to flag it for manual entry than to silently assign a wrong value.

---

## Emission factors: Why DEFRA 2023?

DEFRA (Department for Environment, Food and Rural Affairs) publishes the authoritative UK emission factors annually. They're the industry standard for UK-based reporting and are widely used globally for Scope 3. The 2023 edition is the most recent stable dataset.

For US electricity, I use EPA eGRID. For international grids, IEA 2023.

I store `emission_factor_source` on every ActivityRow so analysts and auditors can verify the factor used.

---

## Timezone handling

All timestamps are stored in UTC. Django is configured with `USE_TZ = True`. Date fields (period_start, period_end) are timezone-naive dates — they represent calendar dates, not moments in time, so timezone-awareness would be misleading.

---

## Why UUID primary keys?

UUIDs prevent enumeration attacks (an attacker can't guess `/api/rows/47` to find rows they shouldn't see). They're also safe to generate on the client side without a database roundtrip, which matters for bulk inserts.

---

## What I'd ask the PM if I could

1. What's the reporting year boundary — calendar year or fiscal year?
2. Do we need to handle multiple emission factor vintages (e.g. a client wants to compare 2022 vs 2023 factors)?
3. Is the grid emission factor location-based or market-based? (Market-based requires renewable energy certificate data.)
4. What happens after LOCKED — does the system generate a PDF report, or export to a GHG reporting platform?
5. Does the client have any renewable energy PPAs that would affect their Scope 2 calculation?
