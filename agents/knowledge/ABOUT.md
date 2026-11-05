# Sjayp Vet

Veterinary telemedicine platform for Nigeria. Pet owners book verified vets, pay upfront
through Paystack, and consult over Google Meet. Vets write SOAP notes, e-prescriptions and
referrals in Frappe Desk; owners use a frappe-ui portal at /vet. The platform keeps 15 %
and pays vets weekly through Paystack Transfers.

- App: sjayp_vet (Frappe v16) · Dev site: sjaypvet.localhost · Bench: ~/frappe-bench (shared with tently)
- Modules: Telemedicine (setup, booking), Clinical (records), Billing (payments, payouts)
- Roles: Platform Admin, Vet Verifier, Veterinarian, Vet Applicant, Pet Owner
- Domain model and phases: agents/plans/VET_TELEMEDICINE_PLAN.md