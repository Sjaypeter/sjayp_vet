# Plan: Sjayp Vet — Veterinary Telemedicine on Frappe

Status: v3, decisions locked · 2026-11-05 · Owner: Peter

Pet owners find a verified vet, book a time slot, pay upfront, and consult over Google Meet. The vet records SOAP notes, issues an e-prescription or a referral to a physical clinic or lab, and the two sides can keep chatting for 7 days afterwards.

---

## Part A — Locked decisions

| # | Topic | Decision | Why |
|---|---|---|---|
| A1 | Name | Product **Sjayp Vet**. Frappe app `sjayp_vet`, private GitHub repo `sjayp_vet`, dev site `sjaypvet.localhost`. Production domain: register `sjaypvet.com` (or `.ng`) after checking it's available. | Matches the project name. Google OAuth verification needs a domain you own, so register it early. |
| A2 | Stack | Frappe **v16** (Python 3.14, Node 24, MariaDB 11.8+, Redis 6+, `uv`) on the existing WSL2 Ubuntu. ERPNext is not used. | Current major version. Starting new on v16 avoids a migration later. |
| A3 | Commission | **15 % of the consult fee**, calculated by the app on each consult and stored there | Easy for vets to understand, and adjustable later in Settings |
| A4 | Paystack fees | **Platform pays them.** The owner pays exactly the listed price, and the vet gets exactly 85 %. | Clean pricing on both sides. Local fees are 1.5 % + ₦100 (₦100 waived under ₦2,500), capped at ₦2,000. On a ₦10,000 consult the platform keeps about ₦1,250. |
| A5 | Payout model | **Collect, then pay out weekly through Paystack Transfers.** Paystack subaccounts are **not** used. | Subaccounts settle the vet's share automatically (T+1). Refunding after that, as far as we know, comes out of the platform's balance (confirm with Paystack). Holding the vet's share until a consult is done and past the dispute window means refunds never cost the platform, and vet no-shows are simply not paid. |
| A6 | Who sets fees | **Vets set their own fee per Consultation Type**, within platform min/max bounds in Settings | Market pricing, with protection against prices that are too low or too high |
| A7 | Consultation Types | **General Consult** (30 min, pet required, ₦5,000–₦50,000). **Follow-up** (15 min, pet required, must link to an earlier consult with the same vet, ₦2,000–₦20,000). **General Advice** (15 min, **no pet**, no prescriptions, referrals allowed, ₦2,000–₦15,000). | Covers pre-adoption and farm/herd questions without forcing a pet record. The price bounds are starting values that can be edited. |
| A8 | Owner cancel / refund | **≥ 6 h before the slot:** full refund. **< 6 h but ≥ 1 h:** no refund, one free reschedule allowed. **< 1 h:** no refund, no reschedule. | Protects vets' time, with one easy rule |
| A9 | Owner no-show | Support confirms it from the join logs. **No refund; the vet is paid.** | The vet kept the slot |
| A10 | Vet cancel / no-show | **Full refund. The vet is not paid and gets a strike.** 3 strikes in 90 days automatically suspends the vet for review. | Keeps owners' trust |
| A11 | Meet failure | If there's no working link 10 min before the start, Support is alerted. If it's still not fixed at the start time, the owner gets a full refund. | Never charge for a call that couldn't happen |
| A12 | Follow-up chat | **Free for 7 days** after Completed (text + photos). After that, the owner books a Follow-up consult. | Encourages follow-up questions, and there's a paid path afterwards |
| A13 | Google accounts | **Vets connect any Google account (personal Gmail is fine) and are the meeting hosts.** There's no platform fallback organiser in the MVP. Owners need no Google account; anyone who isn't the invited signed-in user knocks, and the vet, who is in the call, admits them. | Most Nigerian vets use Gmail, and this avoids paying for a Workspace account |
| A14 | Google OAuth | The app uses **its own OAuth flow** with only the `calendar.events` scope, not Frappe's Google Calendar DocType (no syncing, no secondary calendar). **Start Google's brand and scope verification in Phase 6.** | Smallest sensitive scope. Unverified apps have tokens that expire after 7 days and a 100-user cap. |
| A15 | Messaging | At launch: **email + in-app + SMS (Termii)** for two events only: booking confirmed and the 30-min reminder. WhatsApp comes after launch. | Email alone gets missed. Two SMS per consult keeps the cost low. |
| A16 | Vet UI | Frappe Desk with its own Workspace. Owners use a frappe-ui SPA at `/vet`. | Desk gives vets SOAP, prescription and referral forms without extra UI work |

> **A5 reverses your earlier pick of split payouts.** It's still Paystack, and vets are still paid automatically (weekly). The difference is that the platform holds the vet's share until the consult can no longer be disputed.

---

## Part B — Domain model

### B1. Mapping from the D2B Odoo EMR

| EMR | Sjayp Vet |
|---|---|
| `emr.patient` | Pet |
| `emr.next.of.kin` | Pet Owner |
| `emr.encounter` + journey stage + stage log | Teleconsultation + Workflow + timestamps |
| `emr.clinic.note` | SOAP fields on Teleconsultation |
| `emr.vitals` | Reported Vitals (child, owner-reported) |
| `emr.patient.history` | Pet Medical History (child) |
| `emr.prescription` / `.line` | Vet Prescription / Vet Prescription Item |
| `emr.drug.generic` | Vet Drug (`controlled` flag) |
| `emr.lab.request`, `emr.external.practitioner` | Referral, Partner Facility |
| `emr.charge.line`, `emr.payment.method` | Consultation Payment, Consultation Refund |
| `emr.visit.analysis`, `emr.stage.analysis` | Script Reports |
| Beds, rooms, admission, branch, front desk, HMO | Dropped |

### B2. Roles

| Role | User type | Scope |
|---|---|---|
| Platform Admin | System User | Everything |
| Vet Verifier | System User | Vet applications, review moderation, no-show decisions, refunds, payout approval |
| Vet Applicant | Website User | Their own application, through the portal only |
| Veterinarian | System User (granted on approval) | Own profile, availability, consults, clinical documents, chat |
| Pet Owner | Website User | Own pets, bookings, payments, chat, documents, reviews |

**Access rules**
1. **Portal users write only through the API.** Pet Owner and Vet Applicant get role read access only on consult-related DocTypes. Every write goes through a `@frappe.whitelist` endpoint that checks ownership and state, sets only the allowed fields, and saves with `ignore_permissions=True`. The server sets the price, vet, sender and state.
2. **Row scoping:** `permission_query_conditions` for lists, and `has_permission` returning an explicit `False` to deny (the hook can't grant access).
3. **Vet privacy:** owners and Guests get no read access on Veterinarian. Public profiles come only from `api.vets.list_vets` / `get_vet`. Licence, bank and Google fields are at permlevel 1.

### B3. DocTypes (module → DocType)

**Telemedicine (setup)**
- `Telemedicine Settings` (Single):
  - commission % (15)
  - fee bounds per Consultation Type
  - hold minutes (15), minimum minutes left on a hold to start checkout (5), max active holds per owner (2)
  - join window (10 min), no-show grace (15 min)
  - refund cut-off (6 h), reschedule cut-off (1 h)
  - chat window (7 days)
  - payout day (Monday), payout delay after completion (72 h)
  - strike limit (3 / 90 days)
- `Paystack Settings` (Single): public key, secret key (Password), test mode, webhook URL (read only)
- `Google OAuth Settings` (Single): client id, client secret (Password), redirect URI (read only)
- `SMS Settings` (Single): Termii API key (Password), sender id, enabled
- `Species`, `Breed`, `Vet Specialty`, `Consultation Type` (duration, `requires_pet`, `allows_prescription`, `requires_parent_consult`)

**Parties**
- `Pet Owner`: user (unique), full name, phone, state, LGA, address, NDPA consent timestamp
- `Pet`: owner, name, species, breed, sex, neutered, DOB / approx age, weight kg, microchip, photo, `Pet Medical History` (child)
- `Veterinarian`:
  - Public: user, name, bio, photo, specialties, species treated, years of experience, `Vet Fee` (child: consult type, fee), `verification_status`, `rating_avg`, `rating_count`, `is_accepting_bookings`
  - Permlevel 1: VCN registration no., licence expiry, licence file (private), bank code, account number, resolved account name, `paystack_recipient_code`, `bank_details_changed`, Google connection status
  - `Vet Weekly Availability` (child)
- `Vet Time Off`
- `Vet Google Connection`: vet, Google email, refresh token (Password), scope, status (Connected / Expired / Revoked), last error
- `Vet Strike`: vet, consult, reason, date

**Clinical**
- `Teleconsultation` (`TC-.YYYY.-.#####`, `track_changes`):
  - Parties and type: owner, pet (optional only for General Advice), vet, consultation type, `parent_consult` (for Follow-up)
  - Schedule: `scheduled_start`, `scheduled_end`, `hold_expires_at`, `reschedule_count`
  - Money: fee, platform fee, vet share, payment status, `payout_status` (Not Due / Due / Paid / Withheld)
  - Video: `meet_url`, `calendar_event_id`, `meet_status`
  - Attendance and reminders: `owner_joined_at`, `vet_joined_at`, `reminder_24h_sent`, `reminder_30m_sent`
  - Intake: complaint, symptom duration, Reported Vitals (child), intake photos
  - SOAP (permlevel 1): subjective, objective, assessment, plan, differentials (child), outcome
  - Lifecycle: `follow_up_until`, timestamps, cancel reason, `cancelled_by`
- `Vet Drug`, `Partner Facility`
- `Vet Prescription` + `Vet Prescription Item` (submittable, with Print Format)
- `Referral` (submittable, with Print Format)
- `Consultation Message`: consult, sender (set on the server), sender role, body, attachment, `read_at`
- `Vet Review`: consult (unique), vet, owner, rating, comment, `is_published`

**Billing**
- `Consultation Payment`: consult, `reference` (unique index), amount in kobo (Int), Paystack fee, status (Initialized / Success / Failed / Refunded / Orphaned), channel, raw payload (Admin only), verified on
- `Consultation Refund`: payment, amount, reason, Paystack refund id, status (Pending / Processed / Failed)
- `Vet Payout` (submittable): vet, period, total, Paystack transfer code and reference, status (Draft / Queued / Paid / Failed / Reversed), plus child `Vet Payout Item` (consult, vet share)

### B4. Teleconsultation lifecycle

```
Pending Payment ──webhook──▶ Confirmed ──vet Start──▶ In Progress ──vet End──▶ Awaiting Notes ──notes+outcome──▶ Completed ──7 days──▶ Closed
     │ hold expires              │ cancel / reschedule (A8, A10)
     ▼                           ▼
  Expired ─late payment─▶ re-confirm if slot free, else auto-refund
                             Confirmed ──grace passed, no Start──▶ No-Show Review ──Support──▶ Owner No-Show | Vet No-Show | Completed
```

- Use a Frappe **Workflow** for the transitions people trigger (Start, End, Complete, Cancel). System transitions use controller code under a row lock.
- `can_join` is calculated from the current time on every request. There's no stored "Ready" state.
- `Completed` requires an assessment and an outcome. An outcome of "Prescription issued" or "Referred" requires the matching submitted document.
- Payouts:
  - `payout_status` becomes **Due** 72 h after Completed if there's no open dispute.
  - Owner No-Show also makes it **Due**.
  - Vet No-Show or vet cancellation sets it to **Withheld**.

### B5. Money flow

```
Owner pays fee ──▶ Paystack ──settles to──▶ Platform balance
                                              │ weekly (Monday): sum of vet_share for Due consults
                                              └─▶ Paystack Transfer ──▶ Vet bank account (recipient RCP_…)
Refunds (A8/A10/A11) are paid from Platform balance before the vet share is ever paid out.
```

---

## Part C — Delivery phases

Every phase works the same way:
- Branch `phase-N-<slug>` off `main`, then PR into `main`. CI must pass and the "Done when" checks must be ticked.
- Code changes go in with tests.
- Fixtures (Roles, Workflow, Custom Fields, Print Formats, seed masters) are exported with `bench --site sjaypvet.localhost export-fixtures`.
- Effort estimates are rough working days for one developer.

### Phase 0 — Accounts, private repo, bench, CI (≈2 days)

**0.1 Accounts to start now (they take time to approve)**
- **Paystack business account.** Complete KYC and **ask Paystack to enable Transfers.** Payouts in A5 depend on it.
- **Google Cloud project** for Sjayp Vet. Enable the Calendar API and create an OAuth consent screen (External, Testing) with `calendar.events`.
- **Domain**: register it, and plan pages for `/privacy` and `/terms`. Google verification needs both.
- **Termii account** for SMS, with a sender ID registration (approval is slow).

**0.2 WSL2 prerequisites (Frappe v16)**
```bash
sudo apt update && sudo apt install -y git python3-dev python3-venv redis-server \
  libmysqlclient-dev pkg-config xvfb libfontconfig wkhtmltopdf curl
# MariaDB 11.8+ (Ubuntu's default apt package is older): add the official MariaDB repo first
curl -LsS https://r.mariadb.com/downloads/mariadb_repo_setup | sudo bash -s -- --mariadb-server-version="mariadb-11.8"
sudo apt install -y mariadb-server mariadb-client
sudo mariadb-secure-installation
# Node 24 + yarn
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash && source ~/.bashrc
nvm install 24 && npm i -g yarn
# uv + Python 3.14 + bench
curl -LsSf https://astral.sh/uv/install.sh | sh && source ~/.bashrc
uv python install 3.14 --default
uv tool install frappe-bench
```
Set MariaDB to `utf8mb4` / `utf8mb4_unicode_ci` in `/etc/mysql/my.cnf`, as for your other benches.

**0.3 Bench, app and site**
```bash
cd ~ && bench init --frappe-branch version-16 sjayp-bench && cd sjayp-bench
bench new-app sjayp_vet          # title "Sjayp Vet"; answer YES to "Create GitHub Workflow action for unittests"
bench new-site sjaypvet.localhost
bench --site sjaypvet.localhost install-app sjayp_vet
bench --site sjaypvet.localhost set-config developer_mode 1
bench use sjaypvet.localhost && bench start
```

**0.4 Private GitHub repo**
```bash
cd ~/sjayp-bench/apps/sjayp_vet
gh auth login                                  # once
gh repo create sjayp_vet --private --source=. --remote=origin --push
```
Without `gh`: create a **private** repo named `sjayp_vet` on github.com with no README, then run `git remote add origin git@github.com:<you>/sjayp_vet.git && git push -u origin main`.

**0.5 Repo hygiene**
- Keep the pre-commit config that `new-app` generates (ruff, eslint, prettier), and run `pre-commit install`.
- Add `AGENTS.md` (copy the EMR rules and change the Odoo-specific lines to Frappe), `agents/plans/VET_TELEMEDICINE_PLAN.md` (this file), and `agents/knowledge/ABOUT.md`.
- Turn on GitHub branch protection for `main`: require a PR and the CI check, and block force-push.
- Add a `.env.example` documenting the site-config keys. Store secrets only in Single DocTypes or `site_config.json`, never in git.

**Done when:** a fresh clone, `bench get-app` and `install-app` work. CI is green on an empty test. The repo is private, and `main` is protected.

### Phase 1 — Foundations: modules, roles, settings, masters (≈3 days)
- Create modules Telemedicine, Clinical and Billing.
- Fixtures for the 5 roles.
- Settings Singles from B3, with A3–A15 defaults set in `after_install`.
- Masters: Species, Breed, Vet Specialty, Consultation Type (3 types, A7), Vet Drug (seed ~50 common drugs with `controlled` set), Partner Facility.
- Seed data under `sjayp_vet/setup/` (species and breeds common in Nigeria: dog, cat, poultry, goat, sheep, cattle, rabbit, pig).

**Done when:** `install-app` on a new site leaves all settings, roles and masters populated, and tests check the seed data.

### Phase 2 — Parties and permissions (≈4 days)
- Pet Owner, Pet (+ history), Veterinarian (permlevels, child tables), Vet Time Off.
- `permissions.py` with query conditions and deny-only `has_permission` for every DocType in B3.
- Owner portal signup endpoint `api.auth.signup_owner` (creates a User with the Pet Owner role and records consent) and `api.pets.*` (CRUD for the owner's own pets).

**Done when:** tests prove that owner A can't list or get owner B's pets, `PUT /api/resource/Pet` as an owner is rejected, and Guests can't read Veterinarian.

### Phase 3 — Vet onboarding and verification (≈4 days)
- `api.auth.signup_vet` creates a Website User with the Vet Applicant role. `api.vets.application` handles get, save and submit.
- Veterinarian workflow: Draft → Submitted → Under Review → Approved / Rejected / Suspended.
- `integrations/paystack.py`: `resolve_account()`, `create_recipient()` (`POST /transferrecipient`, NUBAN, NGN). This is idempotent: it returns the stored `RCP_…` if one exists.
- Approval requires a recipient code. On approval the user is switched to System User with the Veterinarian role, a restricted Workspace and a welcome email.
- Changing bank fields sets `bank_details_changed`, pauses bookings and requires re-approval, which creates a new recipient.
- `Vet Strike` and the auto-suspend rule (A10).

**Done when:** a test vet goes from application to Approved with one recipient (even if the step runs twice), and a bank change pauses them.

### Phase 4 — Availability and booking (≈4 days)
- Vet availability UI in Desk: weekly table plus time off.
- `api.vets.list_vets` (filters: species, specialty, fee, rating, next free slot), `get_vet`, `get_slots`.
- `api.booking.create_hold`:
  - Locks the vet row and checks for overlap (`start < new_end AND end > new_start`) with consults and time off. It checks the owner's other bookings the same way.
  - Enforces the hold cap and the fee bounds.
  - Enforces the pet and parent-consult rules (A7).
- `api.booking.reschedule` and `api.booking.cancel` follow A8 and A10.
- Cron job `*/5 * * * *` expires holds.

**Done when:** the committed-fixture race test (2 threads, each calling `frappe.connect()`) produces exactly 1 hold. Overlaps of different durations are rejected. The A8 rules are tested at their boundaries.

### Phase 5 — Payments and refunds (≈5 days)
- `api.booking.init_payment`:
  - Locks the consult and reuses an existing Initialized payment.
  - Amount in kobo: `int(round(flt(fee) * 100))`, currency NGN, `metadata.consult`.
  - No subaccount and no split. Callback URL goes to the status page.
- `api/webhooks.paystack` (`allow_guest`):
  - HMAC-SHA512 over the raw body, compared with `compare_digest`.
  - `charge.success` → verify the transaction, then check status, amount, currency and consult.
  - Lock the consult row, then confirm the consult, re-confirm a late payment, or mark it Orphaned and auto-refund.
  - Enqueue the Meet creation and notifications after commit.
  - `refund.processed` / `refund.failed` update the refund status. The transfer webhooks come in Phase 11.
- `refund(consult, reason)` → `POST /refund`, creating a Consultation Refund record.
- Daily reconciliation against `GET /transaction`.

**Done when:**
- An end-to-end test-mode payment works.
- A replayed webhook does nothing.
- A wrong amount is rejected.
- A payment after the hold expired is re-confirmed or refunded.
- A refund webhook updates the status.

### Phase 6 — Google Meet (≈4 days, plus Google review time)
- `Vet Google Connection` plus an OAuth flow (`/api/method/sjayp_vet.api.google.authorize` → callback). It requests the `calendar.events` scope with offline access, and stores the refresh token encrypted.
- `integrations/google_meet.py`:
  - `events.insert` on `primary`, with `conferenceDataVersion=1`, `sendUpdates="all"`, and the owner and vet as attendees.
  - The event `id` and `requestId` are derived from the consult name, so retries don't create duplicates.
  - If the conference is `pending`, poll until `hangoutLink` appears.
  - Patch or delete the event on reschedule or cancel.
- Retry with backoff from the 5-minute job. A11 escalation and refund. A failed token sets Expired, pauses bookings and shows the vet a "Reconnect Google" banner.
- `api.consult.join` records `*_joined_at` and returns `meet_url` only inside the join window.
- **Submit the app for Google OAuth verification** (domain, privacy and terms pages, demo video).

**Done when:** a paid test consult gets one working Meet link in the vet's and owner's calendars, killing the job mid-way and retrying still gives one event, and verification has been submitted.

### Phase 7 — Clinical (≈4 days)
- SOAP section and the vet-only Workflow actions (Start, End, Complete). The outcome rules from B4.
- Vet Prescription: blocks `controlled` drugs and drugs on General Advice consults. Vet Prescription and Referral both get branded Print Formats (PDF).
- `api.consult.documents` lets the owner download PDFs for their own consults.
- Vet Workspace "My Day": today's consults, number cards, quick actions.

**Done when:** a vet completes a consult with a prescription, the owner downloads the PDF, and trying to prescribe a controlled drug fails.

### Phase 8 — Owner portal SPA (≈8 days)
- `frontend/` scaffolded from the frappe-ui starter, built into `sjayp_vet/public/frontend`, served at `/vet` (`www/vet.py` + `website_route_rules`).
- Pages: sign up / log in, My Pets, Find a Vet, Vet Profile + slot picker, Book (intake + Paystack inline), Payment status, My Consults (Join, cancel, reschedule), Consult detail (documents), Become a Vet (applicant form).
- Emergency banner (go to a physical clinic), linked to Partner Facilities by state.

**Done when:** the full owner journey works at 375 px width against the Paystack test environment.

### Phase 9 — Async chat (≈3 days)
- `api.chat.send/list/mark_read`: the server sets the sender, attachments are private, and messages are allowed only from Confirmed up to `follow_up_until`.
- `frappe.publish_realtime` to the 2 participants' users only.
- Chat panel in the SPA and a Desk sidebar on Teleconsultation.

**Done when:** messages arrive live in both UIs, and sending after the 7-day window is rejected.

### Phase 10 — Reviews, reminders, SMS, no-shows (≈4 days)
- Vet Review via `api.reviews.submit`, once per Completed consult. Updates the rating average. The Verifier moderates.
- Reminders from `tasks.py`: 24-hour email and 30-minute email + SMS, using the flags. Booking-confirmed email + SMS.
- `integrations/sms.py` (Termii) behind `send_sms()`.
- No-Show Review queue for the Verifier. Their decision applies A9 or A10, the strike rule and `payout_status`.

**Done when:** a time-shifted test sends each reminder exactly once, and both no-show paths update the refund and payout correctly.

### Phase 11 — Vet payouts and reports (≈4 days)
- Weekly job (Monday): build a draft `Vet Payout` for each vet from consults marked Due. The Verifier approves it, and approval sends the transfers (`POST /transfer`, one per vet, reference = payout name).
- Webhooks `transfer.success`, `transfer.failed`, `transfer.reversed`. Failed payouts return to Due.
- Disable transfer OTP for API use (Paystack dashboard) only after the Verifier approval step is in place.
- Script Reports: consult volume, revenue and commission, vet earnings (also in the vet's Workspace), no-shows and strikes, refund rate.

**Done when:** a test-mode payout pays Due consults once, a failed transfer re-queues, and the reports match the payment records.

### Phase 12 — Hardening, deploy, pilot (≈5 days)
- Rate limits on signup, holds, `init_payment`, chat and join.
- NDPA: consent capture, data export, and a deletion request procedure.
- Production on Frappe Cloud (or a VPS with `bench setup production`). TLS on the domain, backups (daily, off-site), switch to live Paystack keys and register the webhook URL, Termii sender ID live.
- Google verification approved, and OAuth app set to In Production.
- Pilot with 3–5 vets and 20 owners for 2 weeks, then fix what comes up.

**Done when:** a real ₦ payment, consult, prescription and weekly payout all complete in production.

**Total:** about 54 working days for one developer.

**Parallel work:** Phases 2–3 alongside the static pages of Phase 8. Phases 5 and 6 can run in parallel after Phase 4. Phase 7 after Phase 4.

---

## Part D — Cross-cutting rules

- **Testing:** use `FrappeTestCase` for logic and permissions. Race tests use committed fixtures and separate connections. Paystack runs in test mode with replayed webhook payloads. Google is mocked in tests, with one manual end-to-end run per release.
- **Scheduler** (`hooks.py`):
  ```python
  scheduler_events = {
      "cron": {"*/5 * * * *": ["sjayp_vet.tasks.every_five_minutes"],
               "0 6 * * 1":   ["sjayp_vet.tasks.weekly_payouts"]},
      "hourly": ["sjayp_vet.tasks.hourly"],
      "daily":  ["sjayp_vet.tasks.daily"],
  }
  ```
  Every job locks the rows it changes, selects with `<= now` windows, and sets flags, so a missed or overlapping run is safe.
- **Compliance:** before launch, confirm with the VCN or a lawyer whether prescribing without a physical exam is allowed. Until then, `controlled` drugs are blocked and an outcome of "Needs physical exam" pushes a referral.
- **Secrets:** stored only in Password fields or `site_config.json`. Raw payment payloads are Admin-only.

## Part E — Things to confirm with providers (they don't change the plan)

1. Paystack: that Transfers are enabled on the business account, and the current per-transfer fees.
2. Google: how long verification takes for the `calendar.events` scope.
3. Termii: sender ID approval time and per-SMS cost.