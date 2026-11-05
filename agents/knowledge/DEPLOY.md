# Deploy and launch runbook

## 1. Hosting: Frappe Cloud (default)
1. Create a Frappe Cloud account and connect GitHub (install the Frappe Cloud GitHub app on `Sjaypeter/sjayp_vet`).
2. Create a **private bench group** on Frappe version 16, region closest to Nigeria. Add apps: `frappe` and `sjayp_vet` (branch `main`). Deploy. The build runs `bench build`, which builds the portal from the root `package.json`.
3. Create a site on that bench with `sjayp_vet` installed. Add the custom domain (TLS is automatic).
4. Turn on automatic offsite backups. Download one backup and restore it to a scratch site once, to prove it works.

VPS alternative: Ubuntu 24.04, `bench init` on version-16, `bench get-app` from the private repo with a deploy key, `bench setup production`, `bench setup lets-encrypt`, daily `bench backup --with-files` copied off the server.

## 2. Site configuration
- System Settings: time zone Africa/Lagos, currency NGN, password strength on, limit consecutive login attempts, two-factor auth for System Users.
- `developer_mode` must be off on production.
- Outgoing email: set a default outgoing Email Account (or Frappe Cloud email). Every notification depends on it. Send a test.
- Users: one Platform Admin, one or more Vet Verifiers. Strong passwords + 2FA.
- Telemedicine Settings: review commission, fee bounds, hold, join window, grace, refund cut-offs, payout weekday and delay, strike limits.
- Partner Facilities: at least one per state you launch in (emergency banner).
- Vet Desk workspace (Clinical module): today's consults, Awaiting Notes, payouts.

## 3. Paystack (live)
1. KYC complete, **Transfers enabled**.
2. Paystack Settings: live secret and public keys, test mode off, enabled.
3. Paystack dashboard > Settings > API Keys & Webhooks: set the live webhook URL to the value shown in Paystack Settings (`.../api/method/sjayp_vet.api.webhooks.paystack`).
4. Turn off OTP for transfers (payouts now need Verifier approval first).
5. Keep enough balance for a week's payouts.

## 4. Google (Meet)
1. OAuth consent screen: app name, logo, `https://[domain]/privacy`, `https://[domain]/terms`, authorised domain.
2. Credentials: add the redirect URI shown in Google OAuth Settings.
3. Submit for verification of the `calendar.events` scope (demo video showing the vet connecting and a Meet link being created). Then set the app to **In Production**.

## 5. Termii (SMS)
Sender ID approved; Termii Settings: API key, sender ID, base URL from the Termii dashboard, channel `dnd` for transactional (if approved), enabled. Send one test reminder.

## 6. Go-live smoke test (real money, small amount)
Owner signs up, adds a pet, books a vet, pays with a real card -> confirmation email + SMS -> Meet link in both calendars -> both join -> vet completes with a prescription -> owner downloads the PDF -> set `completed_on` back 4 days in Desk -> create drafts -> Verifier approves -> transfer lands in the vet's bank. Then refund a second test booking by cancelling 6+ hours ahead.

## 7. Pilot (2 weeks, 3-5 vets, ~20 owners)
- Daily: Error Log, scheduler status, No-Show Review queue, Pending refunds, Email Queue errors.
- Weekly: payout approval, Vet Reliability and Platform Revenue reports.
- Collect feedback from every vet and owner (short form or call).
- Exit criteria: a real payment, consult, prescription and weekly payout completed in production with no manual data fixes.

## 8. Before public launch
- Lawyer review of privacy notice and terms; fill every [bracket].
- Confirm with the VCN that remote prescribing (non-controlled) is acceptable.
- Register with the NDPC if your data volume requires it.