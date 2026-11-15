# Phase 3: WhatsApp & AI Qualification — Requirements

## Overview
Phase 3 implements real-time WhatsApp messaging integration with AI-powered lead qualification. This phase transforms RealGen from a lead management tool into an autonomous qualification system that responds to leads 24/7 within 60 seconds, collects structured qualification data, and hands off to humans when needed.

## Functional Requirements

### WhatsApp Integration (FR-14, FR-15, FR-21)

#### Requirement 1: WhatsApp Business Connection
**User Story:** As a workspace owner, I want to connect my WhatsApp Business number to RealGen so that the system can send and receive messages on my behalf.

**Acceptance Criteria:**
1. Workspace model stores WhatsApp configuration: business phone number, API provider (Meta or Twilio), access token
2. Owner can configure WhatsApp connection in workspace settings UI
3. System validates WhatsApp access token and phone number before saving
4. Connection status is displayed in workspace settings (connected, disconnected, pending approval)
5. Multiple workspaces can use different WhatsApp numbers without conflicts

#### Requirement 2: Webhook Ingestion for Inbound Messages
**User Story:** As a system, I want to receive inbound WhatsApp messages through a webhook so that customer replies are captured in real-time.

**Acceptance Criteria:**
1. Public webhook endpoint `/api/v1/webhooks/whatsapp` accepts POST requests from Meta Cloud API
2. Webhook verifies the request signature using the workspace's WhatsApp token (security)
3. Inbound message is parsed: sender phone, message text, timestamp, message ID
4. System creates an Interaction record (type: `whatsapp_in`) linked to the lead by phone number
5. Webhook returns 200 OK immediately to prevent retries
6. Message processing is idempotent: same message_id is not processed twice
7. Invalid or unmatched sender phone returns 400 without creating a lead

#### Requirement 3: Opt-Out Handling (FR-21)
**User Story:** As a system, I want to respect customer opt-out requests so that we comply with messaging regulations and customer preferences.

**Acceptance Criteria:**
1. System recognizes opt-out keywords: "STOP", "UNSUBSCRIBE", "STOP ALL", "QUIT", "REMOVE ME" (case-insensitive)
2. When an opt-out keyword is detected in an inbound message:
   - Lead.opted_out is set to true
   - Interaction is created (type: `opt_out`)
   - AI is disabled for this lead (ai_enabled = false)
   - Agent is notified via inbox
3. System does not send automated messages to opted-out leads
4. Opt-out reason is logged in Interaction body for audit trail

### AI Qualification System (FR-16, FR-17, FR-18, FR-19, FR-20)

#### Requirement 4: Structured AI Qualification State
**User Story:** As an AI system, I want to track what questions have been asked and what answers are missing so that I can ask the next relevant qualification question.

**Acceptance Criteria:**
1. Lead model stores qualification state:
   - `fields_asked` (array): ["budget", "locality", "bhk", ...] — what's been asked
   - `fields_missing` (array): ["timeline", "purpose", ...] — what's still needed
   - `last_question` (string): the last question sent to the buyer
   - `qualification_data` (object): budget_min, budget_max, locality, bhk, timeline, purpose, loan_needed
2. Qualification questions are asked one at a time, in a fixed order: budget → locality → BHK → timeline → purpose → loan_needed
3. Qualification is complete when all 6 fields are filled
4. State is updated after each AI response

#### Requirement 5: AI Conversation Engine
**User Story:** As an AI system, I want to process buyer messages and extract qualification data so that leads are automatically qualified without agent intervention.

**Acceptance Criteria:**
1. AI service receives: current lead data, last buyer message, list of available properties in the workspace
2. AI service returns structured JSON output:
   - `reply_text` (string, max 60 words): the response to send to the buyer
   - `extracted_fields` (object): newly extracted qualification data (e.g., {budget_min: 30, budget_max: 50})
   - `missing_fields` (array): fields still needed
   - `intent` (string): one of [info, interested, visit_request, human_request, opt_out, other]
   - `handoff_needed` (boolean): true if buyer shows frustration, negotiates price, or asks for a human
   - `confidence` (number 0-1): confidence in the extraction and intent
3. If confidence < 0.7, handoff_needed is automatically set to true
4. Prices and availability come only from workspace properties database; AI never invents data
5. AI never offers discounts, legal advice, or investment advice
6. AI response is sent to buyer within 10 seconds of inbound message

#### Requirement 6: Sending Outbound Messages (FR-15, FR-20)
**User Story:** As an agent, I want to send replies to buyers and as the system I want to send templates so that all communication flows through WhatsApp and is logged.

**Acceptance Criteria:**
1. Two message types:
   - **Template messages** (within 24-hour window): use Meta-approved templates (greeting, follow-up, reminder)
   - **Free-form messages** (outside 24-hour window): sent only in response to buyer message or by agent within shared inbox
2. Outbound message endpoint `/api/v1/messages/send` accepts: lead_id, message_text, message_type, sender (ai or agent)
3. System checks: lead exists, workspace is configured for WhatsApp, lead is not opted out
4. Message is sent via WhatsApp Cloud API
5. On success, Interaction record is created (type: `whatsapp_out`) with template name if applicable
6. Failed sends are stored in Interaction with error details; agent sees failure in UI
7. Messages are idempotent: same AI response is not sent twice to the same lead

#### Requirement 7: Shared Inbox for Agent Replies
**User Story:** As an agent, I want to read and reply to buyer messages in a shared inbox so that I can take over conversations and manually respond.

**Acceptance Criteria:**
1. Shared inbox shows: lead name, phone, last message, time, and AI status toggle
2. Agents can click a message to open conversation thread (all interactions sorted by timestamp)
3. Agents can reply with free-form text or predefined quick replies
4. Reply goes through `/api/v1/messages/send` endpoint with sender = "agent"
5. AI toggle on/off per lead: when off, no automated messages are sent for this lead
6. Leads assigned to other agents show read-only; only assigned agent can reply
7. Unread message count badge for agents

#### Requirement 8: Handoff to Human (FR-19)
**User Story:** As an AI system, I want to detect when a buyer needs human assistance so that the agent is alerted and can take over the conversation.

**Acceptance Criteria:**
1. Handoff triggers when:
   - Buyer says: "talk to agent", "speak to person", "human", "manager", "owner", etc.
   - AI confidence < 0.7 (uncertain response)
   - Buyer shows frustration: "this is ridiculous", "useless", "why can't you", "just call me"
   - Buyer negotiates price or requests discount
2. On handoff:
   - Lead.ai_enabled is set to false
   - Interaction is created (type: `handoff`)
   - Agent assigned to lead receives in-app notification
   - Lead appears in agent's shared inbox as priority
3. Agent can manually re-enable AI after resolving issue

#### Requirement 9: Message Timeline on Lead Detail
**User Story:** As an agent, I want to see all communication with a lead on the lead detail page so that I understand the conversation history and qualification progress.

**Acceptance Criteria:**
1. Lead detail page shows "Timeline" tab with all interactions sorted by created_at (newest first)
2. Each interaction shows: timestamp, sender (buyer/ai/agent), message text, interaction type
3. Status changes are shown as separate entries (e.g., "Status changed: New → Contacted")
4. Handoff events are highlighted as system messages
5. Qualification field updates are shown (e.g., "Budget: Rs. 30-50L extracted")

### Properties and Matching (FR-18, FR-23)

#### Requirement 10: Property Matching Algorithm
**User Story:** As an AI system, I want to match buyer preferences to workspace properties so that I can suggest relevant options without inventing data.

**Acceptance Criteria:**
1. Match rules: property must have:
   - Budget in range: property.price >= buyer.budget_min AND property.price <= buyer.budget_max
   - Locality matches: property.locality == buyer.locality (exact or substring match)
   - BHK matches: property.bhk == buyer.bhk
   - Status is "available" (not hold or sold)
2. Matching is performed after each qualification update
3. Matched properties are stored in lead.matched_properties (array of property_ids)
4. AI suggests top 3 matching properties with: title, price, BHK, locality, link to property detail
5. If no matches found, AI tells buyer: "I don't have any properties matching that criteria right now. Let me connect you with an agent."

### Consent and Compliance (FR-29, FR-30)

#### Requirement 11: Consent Registry for WhatsApp
**User Story:** As a system, I want to log every consent decision so that we meet regulatory requirements and can audit opt-in/opt-out history.

**Acceptance Criteria:**
1. Consent record created on first outbound message:
   - lead_id, channel (whatsapp), granted_at (timestamp), wording ("Buyer has opted to receive messages via WhatsApp")
   - source (webhook, manual_entry, csv_import)
2. Consent is retrieved and displayed on lead detail page
3. Opt-out record created when opt-out keyword is received
4. Consent registry is immutable (no edits after creation)

### Dashboard and Notifications

#### Requirement 12: Inbox Page for Agents
**User Story:** As an agent, I want to see new messages and manage conversations so that I can prioritize hot leads and respond quickly.

**Acceptance Criteria:**
1. Inbox page shows:
   - "New Messages" tab: unread buyer messages, sorted by timestamp (newest first)
   - "All Conversations" tab: all leads with recent messages
   - Search box: filter by lead name, phone, or message text
2. Each message card shows: lead avatar/name, last message preview, timestamp, unread badge
3. Click on message opens full conversation thread
4. Quick reply buttons: "Yes, let me connect you", "What's your timeline?", "Let me check availability"
5. Agent can toggle AI on/off per lead from inbox

### Lead Scoring Updates (FR-13)

#### Requirement 13: AI-Based Engagement Scoring
**User Story:** As an agent, I want leads to be automatically scored based on qualification progress and engagement so that I can prioritize hot leads.

**Acceptance Criteria:**
1. Lead score recalculated after each message:
   - Fully qualified (all 6 fields) = "hot"
   - 4-5 fields filled + replied within 60s = "warm"
   - Less than 4 fields + passive replies = "cold"
2. Score is displayed on Kanban board, lead list, and inbox
3. Leads sorted by score (hot first) in agent views

## Non-Functional Requirements

### Performance
- Inbound message to AI response: < 10 seconds
- Outbound message delivery: < 5 seconds
- Inbox page load: < 2 seconds

### Reliability
- Webhook retries with exponential backoff (Meta will retry up to 5 times)
- Idempotent message processing (same message_id never processed twice)
- Failed sends visible in UI with retry option

### Security
- Webhook signature verification (Meta includes X-Hub-Signature header)
- WhatsApp token stored securely (environment variable, never in code)
- Workspace isolation: only access workspace's own WhatsApp config
- Rate limiting on message sending (max 60 messages/minute per workspace)

### Compliance
- Opt-out is honored immediately (no messages sent within 1 second)
- Audit log records all message sends and receives with timestamps
- Consent timestamp logged for regulatory evidence
- No buyer PII in logs (phone numbers masked as last 4 digits)

## Data Structures

### Lead Model Updates
```
qualification_data: {
  budget_min: integer (optional),
  budget_max: integer (optional),
  locality: string (optional),
  bhk: integer (optional),
  timeline: string (optional),
  purpose: string (optional), // "self_use" or "investment"
  loan_needed: boolean (optional)
}
fields_asked: [string] // ["budget", "locality", ...]
fields_missing: [string] // remaining fields to ask
last_question: string // the last question AI asked
matched_properties: [ObjectId] // property IDs matching buyer criteria
ai_enabled: boolean // default true; false if opted out or handed off
```

### Interaction Model Updates
```
type: enum ["whatsapp_in", "whatsapp_out", "note", "status_change", "opt_out", "handoff", "call_log"]
sender: enum ["ai", "agent", "buyer"]
template_name: string (optional) // e.g., "greeting", "follow_up"
```

### Workspace Model Updates
```
whatsapp_config: {
  phone_number: string, // E.164 format
  provider: string, // "meta" or "twilio"
  access_token: string, // encrypted in DB
  webhook_key: string // for signature verification
  connected_at: datetime (optional)
  status: string // "active", "pending", "error"
}
```

## API Endpoints (Phase 3)

### WhatsApp
- `POST /api/v1/webhooks/whatsapp` — Inbound message webhook (public, no auth)
- `POST /api/v1/messages/send` — Send message to buyer (agent or AI)
- `GET /api/v1/messages/inbox` — Get agent's unread messages

### Qualification
- `GET /api/v1/leads/{id}/interactions` — Get conversation timeline
- `POST /api/v1/leads/{id}/interactions` — Add note

### Properties
- `GET /api/v1/properties/match?lead_id={id}` — Get matched properties for a lead

### Workspace
- `PUT /api/v1/workspaces/{id}/whatsapp` — Configure WhatsApp connection
- `GET /api/v1/workspaces/{id}/whatsapp` — Get WhatsApp status

## Dependencies
- Phase 1 (Auth, workspaces) ✅
- Phase 2 (Lead management, properties) ✅
- Redis (for rate limiting, message queue)
- Celery (for async message sending and reminders)
- Claude API or alternative LLM (for AI qualification)
- Meta Cloud API or Twilio SDK (for WhatsApp integration)

## Success Criteria
- First response to new lead within 60 seconds
- At least 70% of leads reach full qualification
- AI confidence > 0.75 for successful handoffs
- < 0.1% message loss (idempotency verified)
- Inbox loads in < 2 seconds for 1000+ messages

## Risks & Mitigations
- **Risk**: WhatsApp API approval delays → **Mitigation**: Use Twilio sandbox for demo
- **Risk**: AI hallucination (inventing properties) → **Mitigation**: Strict guardrails, database-only prices
- **Risk**: Regulatory issues (DPDP, TRAI) → **Mitigation**: Explicit opt-in, immediate opt-out, consent logs
- **Risk**: Message delivery failures → **Mitigation**: Idempotent processing, visible failures in UI

