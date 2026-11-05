# CRITICAL RULES - MUST FOLLOW

## RESPONSES
- Keep responses concise and to the point - unless the user asks otherwise

## PLANNING MODE
- Always ask clarifying questions
- Never assume design, tech stack or features
- Use deep-dive sub-agents to assist with research and to review plans before presenting them
- Plans are written to ./agents/plans/PLAN_NAME.md
- The master plan is ./agents/plans/VET_TELEMEDICINE_PLAN.md. Its Part A decisions are locked unless the user changes them

## CHANGE / EDIT MODE
- One phase at a time, on branch `phase-N-<slug>`, merged to `main` by PR
- Identify changes that can be implemented in parallel and use sub-agents for them, acting as coordinator
- Every change ships with tests: `bench --site sjaypvet.localhost run-tests --app sjayp_vet`

## KNOWLEDGE TRANSFER
- To get the context of the project, read ./agents/knowledge/ABOUT.md

## FRAPPE RULES
- Frappe v16. Create DocTypes in developer mode and commit the generated JSON; never alter tables by hand
- Portal users (Pet Owner, Vet Applicant) never write through /api/resource, only through @frappe.whitelist endpoints in sjayp_vet/api/
- has_permission hooks return an explicit False to deny
- Paystack amounts are integer kobo; secrets live only in Password fields or site_config.json
- This bench also hosts tently_backend: always pass --site sjaypvet.localhost and never run a bare `bench update`