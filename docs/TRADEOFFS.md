# TRADEOFFS.md — Three Things I Deliberately Did Not Build

## 1. Real-time API pull from SAP OData

**What it would be:** Instead of file upload, the system would connect directly to SAP's OData service, authenticate with a service account, and pull material documents on a schedule.

**Why I didn't build it:** Live SAP connectivity requires VPN access, a service account with RFC authorization, firewall exceptions, and sign-off from the client's SAP Basis team. This is a weeks-long procurement process, not something that happens during onboarding. File upload covers 90%+ of realistic onboarding scenarios. Even large enterprise clients typically start with file export.

**What you'd need to add for production:** SAP OData v2/v4 client, credential vault, retry logic with exponential backoff, delta-pull via `$filter=CreatedAt gt datetime'...'`, and a scheduler (Celery + Redis).

---

## 2. PDF bill parsing (OCR)

**What it would be:** Accept PDF utility bills directly, extract meter readings and consumption figures using OCR (AWS Textract or Tesseract).

**Why I didn't build it:** PDF parsing is fragile. Each utility has a different bill layout; a template that works for PG&E breaks on National Grid. OCR error rates on numbers (the most critical field) are unacceptably high without extensive post-processing and validation. The failure mode is silent — a misread "8" as "0" would produce a wildly wrong emission figure that might pass analyst review.

The fix is to use portal CSV export, which is structured, always machine-readable, and supported by every major utility. I'd add PDF parsing only after CSV adoption plateaus and clients explicitly request it.

**What you'd need to add for production:** AWS Textract integration, per-utility layout templates, confidence score thresholds, mandatory analyst review for all OCR-parsed rows, and a feedback loop to retrain on corrections.

---

## 3. Full RBAC (Role-Based Access Control)

**What it would be:** Separate permissions for Admin (configure sources, manage users), Analyst (review and approve rows), and Auditor (read-only, download reports). Admins can't approve their own uploads. Auditors see locked rows only.

**Why I didn't build it:** Adding proper RBAC adds at least 2 days of complexity — permission decorators on every view, UI role-gating, the concept of "approval chains" (can an analyst approve rows from their own upload?), and user management screens. For a 4-day prototype evaluating the core ingestion and review workflow, this is scope creep.

The data model already has a `role` field on TenantUser (ADMIN / ANALYST / AUDITOR), so the architecture supports it — I just haven't wired up the enforcement.

**What you'd need to add for production:** Django permission classes per role, view-level guards (`@permission_required`), UI conditional rendering based on role, and potentially a separate auditor login with read-only API tokens.
