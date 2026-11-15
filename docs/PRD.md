# RealGen MVP — Product Requirements Document (PRD)

## 1.1 Context & Problem
Brokers lose deals because of slow, manual handling, not weak selling: leads are scattered across portals, Meta forms and calls; replies arrive hours late; follow-ups are forgotten; nobody has a record of what was promised to whom. Large CRMs such as Sell.Do and LeadSquared solve this for developers but are priced and configured for big teams.

## 1.3 Target Users
- **Primary**: Independent broker or small agency (1 to 10 agents) selling or renting residential property, starting in Jaipur and similar tier-2 cities.
- **Roles**:
  - `Owner`: sees everything, manages team.
  - `Admin`: manages workspace and team.
  - `Agent`: sees own leads only.
- **Buyer (End Customer)**: never logs in; interacts only through WhatsApp.

## 1.4 Goals and Non-Goals
### Goals (MVP)
- Reply to every new lead within 60 seconds, 24/7.
- Qualify leads automatically on budget, locality, BHK, timeline, purpose and loan need.
- Give agents one pipeline view with reminders.
- Record consent for every contact.

### Non-Goals (MVP)
- Voice calling.
- Paid portal API integrations.
- Payments and e-sign.
- Native mobile apps.
- Languages beyond English and Hinglish.
- Channel partner payouts.

## 1.5 Success Metrics
- Median time to first response under 60 seconds.
- At least 70 percent of leads reach full qualification or human handoff.
- At least 15 percent lead-to-site-visit rate in the pilot.
- 5 pilot brokers using it weekly by the end of month 2.

## 1.6 MVP Functional Requirements

### Auth and Workspaces
- **FR-1**: Email and password signup and login; JWT access and refresh tokens in httpOnly cookies.
- **FR-2**: One workspace per agency; roles Owner, Admin, Agent; invite agents by email link.
- **FR-3**: Agents see only assigned leads; owners and admins see all.

### Lead Capture
- **FR-4**: Public webhook per workspace for website forms and Meta lead ads (JSON in, lead out).
- **FR-5**: Embeddable lead form snippet and a hosted landing form.
- **FR-6**: Manual lead entry and CSV import with column mapping.
- **FR-7**: Duplicate detection by normalised phone number; merge instead of creating a second lead.
- **FR-8**: Every lead stores source, campaign and UTM fields.

### Lead Management
- **FR-9**: Kanban pipeline: New, Contacted, Qualified, Site Visit, Negotiation, Won, Lost.
- **FR-10**: Lead detail page with a timeline of messages, notes, status changes and visits.
- **FR-11**: Auto-assignment by round-robin, with manual reassign.
- **FR-12**: Tags, notes and lost-reason capture.
- **FR-13**: Lead score (hot, warm, cold) from qualification answers and engagement; rule-based and explainable in the MVP.

### WhatsApp and AI Qualification
- **FR-14**: Connect one WhatsApp Business number per workspace through Meta Cloud API (Twilio sandbox for demos).
- **FR-15**: On a new lead with consent, send an approved template greeting within 60 seconds.
- **FR-16**: AI conversation collects budget, locality, BHK, timeline, purpose (self use or investment) and loan need, one question at a time, in English or Hinglish matching the buyer.
- **FR-17**: AI writes answers into structured lead fields and a short summary the agent sees on the lead.
- **FR-18**: AI suggests matching properties from the workspace inventory only; it never invents price or availability.
- **FR-19**: Handoff to a human when the buyer asks for a person, shows frustration or negotiates price; the agent is notified instantly.
- **FR-20**: Shared inbox where agents read and reply, with an AI on/off toggle per lead.
- **FR-21**: Respect opt-out words such as STOP: halt automation and mark the lead opted out.

### Properties
- **FR-22**: CRUD for properties: title, type, locality, price, BHK, area, status (available, hold, sold), photos, brochure PDF.
- **FR-23**: Property match list on each lead based on budget, locality and BHK.
- **FR-24**: Share a property card or brochure to the buyer over WhatsApp in one click.

### Site Visits and Tasks
- **FR-25**: Book a site visit from the lead page or via AI: property, date, time.
- **FR-26**: Automatic reminders to the buyer (day before and two hours before) and to the agent.
- **FR-27**: Post-visit follow-up task and no-show follow-up.
- **FR-28**: Task list with due dates, overdue highlighting and a daily digest to agents.

### Consent and Compliance
- **FR-29**: Consent registry: when, how, wording shown and source for every lead.
- **FR-30**: Opt-out registry and unsubscribe handling.
- **FR-31**: Audit log of who viewed or edited lead data.
- **FR-32**: Export and delete data per lead on request.

### Dashboard
- **FR-33**: Today view: new leads, unanswered leads, visits today, overdue tasks.
- **FR-34**: Basic reports: leads by source, funnel conversion, average response time, agent activity.

## 1.7 Later Versions
- **V2**: AI voice agent, property portal imports, Meta Ads sync, drip sequences, cost sheet generator, broker and partner logins.
- **V3**: documents and e-sign, payment schedules, commission tracking, forecasting, multi-tenant billing, PWA or mobile app.

## 1.8 Key User Flows
1. **New lead to visit**: lead arrives via webhook, deduplicate, assign agent, send greeting, AI qualifies, score is set, matching properties are suggested, buyer picks a slot, visit is booked, reminders go out, agent is notified.
2. **Human takeover**: buyer asks for a person, automation pauses, agent gets an alert, replies from the inbox and can resume the AI.
3. **Daily agent routine**: open Today view, clear overdue tasks, work hot leads first, log outcomes.

## 1.9 Data Model (MongoDB Collections)
- `workspaces`: name, plan, whatsapp config, settings
- `users`: workspace_id, name, email, password_hash, role, active
- `leads`: workspace_id, name, phone (E.164), email, source, campaign, utm, status, score, qualification (budget_min, budget_max, locality, bhk, timeline, purpose, loan_needed), assigned_to, tags, ai_enabled, opted_out, last_contacted_at, created_at
- `interactions`: lead_id, type (whatsapp_in, whatsapp_out, note, status_change, call_log), body, sender (ai, agent, buyer), template_name, created_at
- `properties`: workspace_id, title, type, locality, price, bhk, area_sqft, status, photos, brochure_url
- `site_visits`: lead_id, property_id, agent_id, scheduled_at, status (scheduled, done, no_show, cancelled), feedback
- `tasks`: lead_id, assignee, due_at, title, done
- `consents`: lead_id, channel, granted_at, wording, source, revoked_at
- `audit_logs`: workspace_id, user_id, action, entity, entity_id, at

**Indexes**:
- `leads` by `(workspace_id, phone)` unique
- `leads` by `(workspace_id, status)`
- `interactions` by `(lead_id, created_at)`

## 1.10 Architecture
- **Frontend**: Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, dnd-kit for the Kanban board.
- **Backend**: FastAPI, Pydantic v2, Beanie ODM on MongoDB, JWT auth.
- **Jobs**: Celery with Redis for reminders, scheduled messages and retries.
- **AI**: provider-agnostic LLM service; default Claude API; model name and key from environment variables; structured JSON output.
- **Messaging**: WhatsApp Cloud API behind an adapter interface so Twilio or others can be swapped in.
- **Storage**: S3-compatible bucket or Cloudinary for photos and PDFs.
- **Local**: Docker Compose (api, worker, redis, mongo, web). Later deploy: Vercel for web, Render or Railway for api and worker.

## 1.11 API Surface (REST, /api/v1)
- `/auth`: signup, login, refresh, logout, invite, accept-invite
- `/leads`: list with filters, create, get, update, delete, import, assign, merge, export
- `/leads/{id}/interactions`: list, add note
- `/webhooks/leads/{workspace_key}: public lead intake
- `/webhooks/whatsapp`: Meta verification and inbound messages
- `/messages/send`: template or free text (inside the 24-hour window)
- `/properties`: CRUD, upload, match by lead
- `/visits`: CRUD, reschedule, mark outcome
- `/tasks`: CRUD, my tasks
- `/reports`: funnel, sources, response time
- `/consents` and `/optouts`: list and manage

## 1.12 AI Design
- Conversation state per lead: fields asked, fields missing, last question. Each inbound message goes to the LLM with the lead's known data, a summary of available properties and the rules below.
- The LLM returns JSON only: `reply_text`, `extracted_fields`, `missing_fields`, `intent` (info, interested, visit_request, human_request, opt_out, other), `handoff_needed`, `confidence`.
- Guardrails: prices and availability only from the database; no legal, loan or investment advice; replies under 60 words; one question per message; no promised discounts; hand off on low confidence.
- WhatsApp allows free-form replies only within 24 hours of the buyer's last message; outside that window use approved templates.
- Evaluation: keep 30 sample conversations (English, Hinglish, rude, off-topic, opt-out) and rerun them after every prompt change.

## 1.13 Non-Functional Requirements
- **Performance**: pages load in under 2 seconds; inbound message to AI reply in under 10 seconds.
- **Reliability**: idempotent webhooks, retries with backoff, failed sends visible in the UI.
- **Security**: argon2 or bcrypt hashing, workspace isolation on every query, rate limiting, secrets only in environment variables, input validation, no personal data in logs.
- **Privacy**: explicit WhatsApp opt-in, consent registry, opt-out handling, audit log; review DPDP Act and TRAI rules before launch.
- **UX**: responsive, usable on a phone, keyboard friendly.

## 1.14 Milestones (5 Weeks)
- Week 1: repo, Docker Compose, auth, workspaces, base UI
- Week 2: leads, webhook intake, CSV import, pipeline board, lead detail
- Week 3: WhatsApp integration, inbox, AI qualification, consent and opt-out
- Week 4: properties, matching, site visits, reminders, tasks
- Week 5: dashboard, reports, audit log, hardening, pilot with 3 to 5 brokers

## 1.15 Risks
- WhatsApp Business approval and template review can take days: start early and use the Twilio sandbox meanwhile.
- AI giving wrong information: restrict it to database facts and add handoff.
- Regulatory misstep on messaging: consent first, honour opt-outs, get legal review.
- Scope creep: freeze the MVP list and log new ideas for V2.
- Pilot adoption: offer a 10-minute setup and import existing leads from Excel.

## 1.16 Open Questions
- Meta Cloud API directly or Twilio sandbox first for the pilot?
- Pricing: per agent per month or per workspace?
- Any language beyond Hinglish needed in the pilot?
