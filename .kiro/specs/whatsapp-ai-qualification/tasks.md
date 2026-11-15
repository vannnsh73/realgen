# Phase 3: WhatsApp & AI Qualification — Implementation Tasks

## Task Dependency Graph

```
Task 1: Update Lead & Interaction Models
    ↓
Task 2: Update Workspace Model for WhatsApp Config
    ↓
Task 3: Implement WhatsApp Webhook Ingestion
    ├─ depends on → Task 1, Task 2
    ↓
Task 4: Build AI Qualification Service
    ├─ depends on → Task 1
    ↓
Task 5: Implement Message Sending (Outbound)
    ├─ depends on → Task 2, Task 3
    ↓
Task 6: Create Celery Tasks (Async Processing)
    ├─ depends on → Task 4, Task 5
    ↓
Task 7: Implement Property Matching Service
    ├─ depends on → Task 1
    ↓
Task 8: Build Consent Registry Service
    ├─ depends on → Task 1, Task 2
    ↓
Task 9: Implement Handoff Logic
    ├─ depends on → Task 4, Task 6
    ↓
Task 10: Update Lead Scoring for AI Engagement
    ├─ depends on → Task 1
    ↓
Task 11: Build API Endpoints (Inbox, Timeline, Matching)
    ├─ depends on → Task 3, Task 5, Task 7, Task 8
    ↓
Task 12: Create Inbox Frontend Page
    ├─ depends on → Task 11
    ↓
Task 13: Update Lead Detail Page (Timeline Tab)
    ├─ depends on → Task 11
    ↓
Task 14: Add WhatsApp Configuration UI (Workspace Settings)
    ├─ depends on → Task 11
    ↓
Task 15: Update Opt-Out Detection & Lead Scoring UI
    ├─ depends on → Task 13
    ↓
Task 16: Implement Rate Limiting (Redis)
    ├─ depends on → Task 5, Task 6
    ↓
Task 17: Audit Logging for WhatsApp Operations
    ├─ depends on → Task 3, Task 5
    ↓
Task 18: End-to-End Testing & Integration Tests
    ├─ depends on → Task 11, Task 12, Task 13, Task 14
    ↓
Task 19: Webhook Testing with Twilio Sandbox
    ├─ depends on → Task 18
    ↓
Task 20: Documentation & Deployment Guide
    ├─ depends on → Task 19
```

---

## Tasks

### Task 1: Update Lead & Interaction Models for Phase 3

**Description:**
Update the Lead and Interaction Beanie models to support AI qualification state, WhatsApp message tracking, and expanded interaction types.

**Acceptance Criteria:**
- [x] Lead model includes: qualification_data (budget_min/max, locality, bhk, timeline, purpose, loan_needed), fields_asked, fields_missing, last_question, matched_properties, ai_enabled
- [x] Interaction model has expanded types: whatsapp_in, whatsapp_out, status_change, opt_out, handoff, call_log, note
- [x] Interaction includes: whatsapp_message_id (for idempotency), template_name, sender enum (ai, agent, buyer)
- [x] QualificationData is a separate Beanie model (nested document)
- [x] All fields have proper types, defaults, and validation
- [x] Indexes defined: lead (workspace_id, phone) unique, interaction (lead_id, created_at)
- [x] Tests pass: Create lead with qualification_data, create interactions with various types, query by fields_missing

**Sub-tasks:**
1. Create QualificationData nested document
2. Update Lead model schema
3. Update Interaction model schema
4. Add validation for enum fields (types, senders, intents)
5. Add database indexes
6. Update tests: test_leads.py

**Files to create/modify:**
- `apps/api/app/models/lead.py` (update)
- `apps/api/app/models/interaction.py` (update)
- `apps/api/tests/test_leads.py` (update)

---

### Task 2: Update Workspace Model for WhatsApp Configuration

**Description:**
Add WhatsApp connection configuration to the Workspace model, including phone number, provider, access token, and connection status.

**Acceptance Criteria:**
- [x] Workspace has whatsapp_config (optional): phone_number, provider (meta/twilio), access_token, webhook_key, connected_at, status, error_message
- [x] Access token is stored securely (encrypted in DB or via environment reference)
- [x] Status field tracks: pending, active, error
- [x] Validation: phone number in E.164 format, provider is valid enum
- [x] Workspace can exist without WhatsApp config (optional field)
- [x] Tests pass: Create workspace with WhatsApp config, validate phone format, query by status

**Sub-tasks:**
1. Create WhatsAppConfig nested document
2. Update Workspace model schema
3. Add validation for E.164 phone format
4. Update tests: test_workspaces.py or create test_whatsapp_config.py

**Files to create/modify:**
- `apps/api/app/models/workspace.py` (update)
- `apps/api/tests/test_workspaces.py` or new file (update)

---

### Task 3: Implement WhatsApp Webhook Ingestion

**Description:**
Build the webhook endpoint to receive inbound messages from Meta Cloud API, verify signatures, extract lead data, and create Interaction records idempotently.

**Acceptance Criteria:**
- [x] Endpoint POST `/api/v1/webhooks/whatsapp` receives Meta Cloud API payload
- [x] Signature verification: X-Hub-Signature header validated using workspace webhook_key
- [x] Invalid signature returns 403 Forbidden, logs security event
- [x] Payload parsed: extract sender_phone, text, timestamp, message_id
- [x] Idempotency check: same message_id never processed twice (whatsapp_message_id in Interaction)
- [x] Lead lookup: find by workspace_id + normalized phone (E.164)
- [x] Unmatched phone: return 400 silently (no lead creation)
- [x] New message: create Interaction (type: whatsapp_in), queue AI qualification task
- [x] Return 200 OK immediately to prevent webhook retries
- [x] Tests pass: Valid/invalid signatures, new messages, duplicate detection, unmatched phones

**Sub-tasks:**
1. Create WhatsApp adapter interface (if not done in Phase 1)
2. Implement signature verification function
3. Build webhook endpoint
4. Implement idempotency check
5. Create Interaction record
6. Queue Celery task for AI processing
7. Write tests: test_webhooks.py

**Files to create/modify:**
- `apps/api/app/routers/webhooks.py` (add /whatsapp endpoint)
- `apps/api/app/services/messaging/adapter.py` (ensure interface exists)
- `apps/api/tests/test_webhooks.py` (update or create)

---

### Task 4: Build AI Qualification Service

**Description:**
Implement the core AI qualification engine that processes buyer messages, extracts qualification fields, detects intent (interested, visit_request, human_request, opt_out), checks confidence, and determines if handoff is needed.

**Acceptance Criteria:**
- [x] AIQualificationService class with process_buyer_message(lead, message_text) method
- [x] Builds system prompt with guardrails: no price negotiation, no inventing data, no legal advice, < 60 words, one question at a time
- [x] Calls Claude API with structured JSON output request
- [x] Parses response: reply_text, extracted_fields, missing_fields, intent, handoff_needed, confidence
- [x] Handles JSON parse errors gracefully (fallback response, trigger handoff)
- [x] Confidence < 0.7 automatically sets handoff_needed = true
- [x] Returns AIResponse DTO with all fields
- [x] System prompt includes current lead data and available properties
- [x] Properties list is limited to avoid token overflow
- [x] Tests pass: Normal responses, low confidence, JSON errors, handoff triggers

**Sub-tasks:**
1. Create AIResponse DTO schema
2. Implement QualificationState state machine
3. Build system prompt builder
4. Implement Claude API client integration
5. Add response parser with error handling
6. Add guardrails validation
7. Write unit tests: test_ai_qualification.py

**Files to create/modify:**
- `apps/api/app/services/ai/service.py` (update/create)
- `apps/api/app/schemas/ai.py` (create)
- `apps/api/tests/test_ai_qualification.py` (create)

---

### Task 5: Implement Message Sending (Outbound)

**Description:**
Build the endpoint and service to send outbound messages to buyers via WhatsApp, supporting both AI-generated and agent-typed messages, with proper validation and Interaction logging.

**Acceptance Criteria:**
- [x] Endpoint POST `/api/v1/messages/send` accepts: lead_id, message_text, message_type (template/free_form), sender (ai/agent)
- [ ] Validation: lead exists, workspace has WhatsApp config, lead not opted out, workspace isolated
- [ ] Message sent via WhatsApp adapter (Meta or Twilio)
- [ ] On success: create Interaction (type: whatsapp_out), update lead.last_contacted_at
- [ ] On failure: create Interaction with error details, mark as failed, visible in UI
- [ ] Idempotency: same AI response not sent twice within 60 seconds
- [ ] Returns response: success boolean, message_id, timestamp
- [ ] Tests pass: Valid send, validation failures, adapter errors, idempotency

**Sub-tasks:**
1. Create MessageSendRequest DTO
2. Build message sending endpoint
3. Implement WhatsApp adapter send_message call
4. Add error handling and retry logic
5. Create Interaction record on send
6. Implement idempotency check
7. Write tests: test_messages.py

**Files to create/modify:**
- `apps/api/app/routers/operations.py` or new `messages.py` (add /messages/send endpoint)
- `apps/api/app/schemas/ai.py` (add MessageSendRequest)
- `apps/api/tests/test_messages.py` (create)

---

### Task 6: Create Celery Tasks (Async Processing)

**Description:**
Implement async Celery tasks for AI message processing, message sending, handoff notifications, and lead scoring updates with proper retry logic and error handling.

**Acceptance Criteria:**
- [ ] Task: process_buyer_message(lead_id, message_text) - AI qualification with retries
- [ ] Task: send_message(phone, text, template_name, sender) - WhatsApp send with retries
- [ ] Task: handle_handoff(lead_id) - Disable AI, notify agent
- [ ] Task: recalculate_lead_score(lead_id) - Update score based on qualification
- [ ] All tasks have max_retries = 3, exponential backoff (60s, 300s, 900s)
- [ ] Error handling: log exceptions, create audit entries, trigger fallback actions
- [ ] Tasks are idempotent: same task with same params produces same result
- [ ] Tests pass: Task execution, retries, error handling

**Sub-tasks:**
1. Create or update celery_app configuration
2. Implement process_buyer_message task
3. Implement send_message task with rate limiting
4. Implement handle_handoff task
5. Implement recalculate_lead_score task
6. Add error handlers
7. Write tests: test_celery_tasks.py

**Files to create/modify:**
- `apps/api/app/workers/tasks.py` (update/create)
- `apps/api/tests/test_celery_tasks.py` (create)

---

### Task 7: Implement Property Matching Service

**Description:**
Build the service to match buyer preferences (budget, locality, BHK) to available workspace properties and return matching results sorted by relevance.

**Acceptance Criteria:**
- [ ] PropertyMatchingService with match_properties(lead, workspace_id) method
- [ ] Match criteria: budget_min <= property.price <= budget_max, locality == property.locality, bhk == property.bhk, status == "available"
- [ ] Returns sorted list of matching properties (up to top 10)
- [ ] Returns empty list with graceful fallback message if no matches
- [ ] Update lead.matched_properties after each match
- [ ] Properties include: id, title, price, bhk, locality, link
- [ ] Handles missing qualification data (e.g., budget not yet asked)
- [ ] Tests pass: Various budget/locality combinations, no matches, partial data

**Sub-tasks:**
1. Create PropertyMatchingService class
2. Implement matching algorithm
3. Add sorting/relevance logic
4. Update lead.matched_properties
5. Write tests: test_property_matching.py

**Files to create/modify:**
- `apps/api/app/services/lead_service.py` or new `property_matching_service.py` (update/create)
- `apps/api/tests/test_property_matching.py` (create)

---

### Task 8: Build Consent Registry Service

**Description:**
Implement the service to log consent and opt-out events for regulatory compliance, ensuring every lead has a consent record and opt-out is immediately honored.

**Acceptance Criteria:**
- [ ] ConsentService with create_consent(lead_id, channel, wording, source) method
- [ ] Consent created on first outbound message: timestamp, wording, source, lead_id
- [ ] Opt-out record created when opt-out keyword detected: revoked_at set
- [ ] Consent immutable: no updates after creation
- [ ] Opt-out immediately sets lead.opted_out = true and ai_enabled = false
- [ ] Endpoint GET `/api/v1/leads/{id}/consents` returns consent history
- [ ] Audit log entry for every consent/opt-out action
- [ ] Tests pass: Consent creation, opt-out handling, immutability

**Sub-tasks:**
1. Ensure Consent model exists (Phase 2 or update)
2. Create ConsentService class
3. Implement opt-out keyword detection
4. Build consent registry endpoint
5. Add audit logging
6. Write tests: test_consent.py

**Files to create/modify:**
- `apps/api/app/services/consent_service.py` (create)
- `apps/api/app/routers/leads.py` (add consent endpoint)
- `apps/api/tests/test_consent.py` (create)

---

### Task 9: Implement Handoff Logic

**Description:**
Build the handoff detection and handling system to pause AI, notify agents, and flag leads for immediate attention when buyer requests human assistance or AI confidence is low.

**Acceptance Criteria:**
- [ ] Handoff triggers detected in AI response: handoff_needed = true
- [ ] Handoff triggers: buyer says "talk to agent", low confidence (< 0.7), frustration detected, price negotiation
- [ ] On handoff: set lead.ai_enabled = false, create Interaction (type: handoff)
- [ ] Agent notification: in-app alert or email to assigned agent
- [ ] Handoff note visible on lead detail (interaction timeline)
- [ ] Lead appears in agent's inbox as high priority
- [ ] Agent can manually re-enable AI after resolving issue
- [ ] Tests pass: Handoff triggers, state changes, agent notifications

**Sub-tasks:**
1. Implement handoff_trigger detection in AI service
2. Create handle_handoff Celery task
3. Implement agent notification system
4. Update lead state on handoff
5. Add handoff interaction record
6. Update UI to show handoff state
7. Write tests: test_handoff.py

**Files to create/modify:**
- `apps/api/app/workers/tasks.py` (update with handle_handoff)
- `apps/api/app/services/lead_service.py` (update)
- `apps/api/tests/test_handoff.py` (create)

---

### Task 10: Update Lead Scoring for AI Engagement

**Description:**
Enhance the lead scoring algorithm to incorporate AI qualification progress and buyer engagement, ensuring hot leads bubble up in agent views.

**Acceptance Criteria:**
- [ ] Lead score recalculated after each message:
  - Hot: All 6 qualification fields filled, or 5+ fields + replied within 60s
  - Warm: 4-5 fields filled, engaged with messages
  - Cold: < 4 fields, passive responses
- [ ] Score updated in Celery task after AI processing
- [ ] Score displayed on Kanban board, lead list, inbox
- [ ] Leads sorted by score in agent views (hot first)
- [ ] Score visible on lead detail card
- [ ] Tests pass: Various qualification states, engagement triggers

**Sub-tasks:**
1. Update Lead model with score_reason field (for transparency)
2. Update LeadScoringService (from Phase 2)
3. Add AI engagement factors to scoring algorithm
4. Implement score recalculation task
5. Update UI components to display and sort by score
6. Write tests: test_lead_scoring.py

**Files to create/modify:**
- `apps/api/app/models/lead.py` (update score_reason field)
- `apps/api/app/services/lead_service.py` (update scoring)
- `apps/api/tests/test_lead_scoring.py` (create)

---

### Task 11: Build API Endpoints (Inbox, Timeline, Matching, Config)

**Description:**
Implement REST API endpoints for inbox message retrieval, conversation timeline, property matching, and WhatsApp configuration management.

**Acceptance Criteria:**
- [ ] GET `/api/v1/messages/inbox` - List unread/all messages for agent, pagination, sorting
- [ ] GET `/api/v1/leads/{id}/interactions` - Get timeline sorted by created_at
- [ ] POST `/api/v1/leads/{id}/interactions` - Add note to lead
- [ ] GET `/api/v1/properties/match?lead_id={id}` - Get matched properties
- [ ] PUT `/api/v1/workspaces/{id}/whatsapp` - Configure WhatsApp connection
- [ ] GET `/api/v1/workspaces/{id}/whatsapp` - Get WhatsApp status
- [ ] GET `/api/v1/leads/{id}/consents` - Get consent history
- [ ] All endpoints: workspace isolation, role-based access (agents see own leads only), proper error codes
- [ ] Tests pass: Valid requests, auth failures, workspace isolation, role-based access

**Sub-tasks:**
1. Create inbox endpoint
2. Create interactions/timeline endpoint
3. Create property matching endpoint
4. Create WhatsApp config endpoints
5. Create consent registry endpoint
6. Add auth and role-based access checks
7. Add workspace isolation
8. Write tests: test_api_endpoints.py

**Files to create/modify:**
- `apps/api/app/routers/operations.py` or split into `inbox.py`, `interactions.py` (create/update)
- `apps/api/app/routers/workspaces.py` (update with WhatsApp config)
- `apps/api/tests/test_api_endpoints.py` (create)

---

### Task 12: Create Inbox Frontend Page

**Description:**
Build the React/Next.js inbox page where agents can view unread messages, manage conversations, and toggle AI on/off per lead.

**Acceptance Criteria:**
- [ ] Inbox page layout: left sidebar with message list, right side with conversation thread
- [ ] New Messages tab: unread count badge, sorted by timestamp (newest first)
- [ ] All Conversations tab: all leads with recent messages
- [ ] Search box: filter by lead name, phone, or message text
- [ ] Message card shows: lead avatar, name, last message preview, timestamp, unread badge
- [ ] Click message opens full conversation thread
- [ ] Thread shows: all interactions (sorted by timestamp), sender info, type icon
- [ ] Reply box: free-form text input, send button
- [ ] Quick reply buttons: "Yes, let me check", "What's your timeline?", etc.
- [ ] AI toggle button per lead: shows AI ON/OFF state
- [ ] Clicking AI toggle updates lead state via API
- [ ] Real-time updates: new messages appear without page refresh (WebSocket optional)
- [ ] Mobile responsive: usable on phone screen
- [ ] Tests pass: Page renders, interactions, reply sending, AI toggle

**Sub-tasks:**
1. Create inbox page layout
2. Implement message list fetching
3. Create conversation thread component
4. Build message bubble component
5. Implement reply functionality
6. Add AI toggle UI
7. Implement search/filter
8. Add pagination
9. Mobile responsiveness
10. Write tests: test_inbox_page.tsx

**Files to create/modify:**
- `apps/web/src/app/(dashboard)/inbox/page.tsx` (create/update)
- `apps/web/src/components/ConversationThread.tsx` (create)
- `apps/web/src/components/MessageCard.tsx` (create)
- `apps/web/src/components/MessageBubble.tsx` (create)
- `apps/web/src/__tests__/inbox.test.tsx` (create)

---

### Task 13: Update Lead Detail Page (Timeline Tab)

**Description:**
Add a Timeline tab to the lead detail page showing all interactions (messages, status changes, handoffs, opt-outs, notes) in chronological order with clear visual hierarchy.

**Acceptance Criteria:**
- [ ] Lead detail page has 3 tabs: Overview, Timeline, Matched Properties
- [ ] Timeline tab shows all interactions sorted by created_at (newest first)
- [ ] Each interaction displays: timestamp, sender icon (buyer/agent/ai), message type icon, body text
- [ ] Color-coded interactions: buyer (blue), agent (green), ai (purple), system (gray)
- [ ] Status change entries shown as system messages (e.g., "Status changed: New → Contacted")
- [ ] Handoff events highlighted with special styling
- [ ] Qualification field updates shown (e.g., "Budget extracted: Rs. 30-50L")
- [ ] Opt-out entries shown with warning styling
- [ ] Qualification progress bar shows: 4/6 fields filled
- [ ] Consent info displayed (opt-in date, channel)
- [ ] Mobile responsive: scrollable timeline on phone
- [ ] Tests pass: Timeline renders, interactions display correctly

**Sub-tasks:**
1. Update lead detail page layout (add tabs)
2. Create Timeline tab component
3. Create InteractionCard component
4. Add color/icon mapping for interaction types
5. Add qualification progress bar
6. Add consent display section
7. Implement filtering (optional: by type or sender)
8. Mobile responsiveness
9. Write tests: test_lead_detail_timeline.tsx

**Files to create/modify:**
- `apps/web/src/app/(dashboard)/leads/[id]/page.tsx` (update)
- `apps/web/src/components/TimelineTab.tsx` (create)
- `apps/web/src/components/InteractionCard.tsx` (create)
- `apps/web/src/components/QualificationProgress.tsx` (create)
- `apps/web/src/__tests__/lead_detail_timeline.test.tsx` (create)

---

### Task 14: Add WhatsApp Configuration UI (Workspace Settings)

**Description:**
Build the workspace settings page UI for owners/admins to configure WhatsApp Business connection, verify credentials, and monitor connection status.

**Acceptance Criteria:**
- [ ] Workspace settings page has WhatsApp section
- [ ] Form fields: phone number (E.164 format), provider (dropdown: Meta/Twilio), access token (password field)
- [ ] Input validation: phone number format, provider selection
- [ ] Save button: validates, calls API, shows success/error toast
- [ ] Connection status display: active (green), pending (yellow), error (red)
- [ ] "Test Webhook" button: sends test message, confirms delivery
- [ ] Webhook URL displayed (for user to configure in Meta dashboard)
- [ ] Disconnect button: clear WhatsApp config, confirm before deleting
- [ ] Error message display if connection fails
- [ ] Mobile responsive
- [ ] Tests pass: Form validation, API calls, status display, error handling

**Sub-tasks:**
1. Create WhatsApp configuration form component
2. Implement form validation
3. Add connection status display
4. Create webhook test function
5. Add disconnect functionality
6. Implement error handling and toasts
7. Mobile responsiveness
8. Write tests: test_whatsapp_settings.tsx

**Files to create/modify:**
- `apps/web/src/app/(dashboard)/team/page.tsx` or new `settings/page.tsx` (update/create)
- `apps/web/src/components/WhatsAppConfig.tsx` (create)
- `apps/web/src/__tests__/whatsapp_config.test.tsx` (create)

---

### Task 15: Update Opt-Out Detection & Lead Scoring UI

**Description:**
Update UI to display opt-out status prominently, show lead score reason in tooltips, and update visual scoring indicators across the app.

**Acceptance Criteria:**
- [ ] Lead card shows opt-out badge (red, "OPTED OUT") if opted_out = true
- [ ] Lead detail page shows opt-out date in consent section
- [ ] Lead score shows with reason tooltip: "Hot (5/6 fields + engaged)"
- [ ] Kanban board leads sorted by score (hot → warm → cold)
- [ ] Score badge color: hot (gold), warm (blue), cold (gray)
- [ ] Inbox shows opt-out leads with warning icon (disabled for reply)
- [ ] Lead scoring filters in list view: "Hot leads only", "Warm leads only"
- [ ] Tests pass: Opt-out display, score tooltips, filtering

**Sub-tasks:**
1. Update lead card component to show opt-out badge
2. Update lead detail consent section with opt-out display
3. Add score reason tooltip to lead score display
4. Update Kanban board sorting
5. Update lead list filters
6. Add score color styling
7. Update inbox to show opt-out status
8. Write tests: test_lead_ui_updates.tsx

**Files to create/modify:**
- `apps/web/src/components/LeadCard.tsx` (update)
- `apps/web/src/components/ScoreBadge.tsx` (create or update)
- `apps/web/src/components/KanbanBoard.tsx` (update)
- `apps/web/src/app/(dashboard)/leads/page.tsx` (update with filters)
- `apps/web/src/__tests__/lead_ui_updates.test.tsx` (create)

---

### Task 16: Implement Rate Limiting (Redis)

**Description:**
Add rate limiting for WhatsApp message sending (max 60 messages/minute per workspace) to prevent API throttling and ensure compliance with Meta limits.

**Acceptance Criteria:**
- [ ] RateLimiter service using Redis
- [ ] Rate limit: 60 messages/minute per workspace
- [ ] Check before sending: return error if limit exceeded
- [ ] Failed sends don't count against limit (retry later)
- [ ] Successful sends increment counter with 60-second TTL
- [ ] Logging: track rate limit hits per workspace
- [ ] Tests pass: Limit checks, TTL behavior, workspace isolation

**Sub-tasks:**
1. Create RateLimiter service
2. Implement Redis connection
3. Implement rate limit check logic
4. Add rate limit headers to responses
5. Add rate limit logging
6. Write tests: test_rate_limiting.py

**Files to create/modify:**
- `apps/api/app/services/rate_limiter.py` (create)
- `apps/api/app/core/redis.py` (create or update)
- `apps/api/tests/test_rate_limiting.py` (create)

---

### Task 17: Audit Logging for WhatsApp Operations

**Description:**
Implement comprehensive audit logging for all WhatsApp operations (message send/receive, opt-out, handoff, config changes) to meet compliance requirements and enable debugging.

**Acceptance Criteria:**
- [ ] Audit log created for: inbound message receive, outbound message send, AI response generated, handoff triggered, opt-out detected, WhatsApp config changed
- [ ] Each log entry includes: timestamp, workspace_id, lead_id (if applicable), user_id (if applicable), action, details, result
- [ ] Sensitive data masked: phone numbers show only last 4 digits in logs
- [ ] Audit logs queryable: GET `/api/v1/audit-logs?workspace_id={id}&action={action}`
- [ ] Logs stored in MongoDB audit_logs collection
- [ ] Tests pass: Log creation, data masking, querying

**Sub-tasks:**
1. Create AuditLog model (if not done in Phase 1)
2. Implement AuditLogger service
3. Add logging calls in webhook handler
4. Add logging calls in message sending
5. Add logging calls in AI response
6. Add logging calls in config changes
7. Create audit log query endpoint
8. Write tests: test_audit_logging.py

**Files to create/modify:**
- `apps/api/app/models/audit_log.py` (ensure exists)
- `apps/api/app/services/audit_logger.py` (create)
- `apps/api/app/routers/operations.py` (add audit log endpoint)
- `apps/api/tests/test_audit_logging.py` (create)

---

### Task 18: End-to-End Testing & Integration Tests

**Description:**
Write comprehensive integration tests simulating the full Phase 3 workflow: inbound message → AI qualification → outbound response → inbox display → agent reply.

**Acceptance Criteria:**
- [ ] Integration test: New lead webhook → AI qualification → matched properties suggested → agent sees in inbox
- [ ] Integration test: Opt-out keyword detected → lead opted_out = true, AI disabled, agent notified
- [ ] Integration test: Low AI confidence → handoff triggered → agent inbox shows priority
- [ ] Integration test: Agent toggles AI off → no more automated responses
- [ ] Integration test: Agent replies in inbox → interaction created, buyer sees message
- [ ] All tests use Twilio sandbox or mock adapter
- [ ] Tests verify: data consistency, state changes, notifications, UI updates
- [ ] Performance test: Inbound message to AI response < 10 seconds
- [ ] All tests pass, coverage > 80%

**Sub-tasks:**
1. Create integration test suite
2. Write webhook → AI → outbound flow test
3. Write opt-out detection test
4. Write handoff trigger test
5. Write agent reply test
6. Add performance tests
7. Add data consistency checks
8. Set up test fixtures and factories

**Files to create/modify:**
- `apps/api/tests/test_integration_phase3.py` (create)
- `apps/api/tests/conftest.py` (update with Phase 3 fixtures)
- `apps/api/tests/factories.py` (create if needed)

---

### Task 19: Webhook Testing with Twilio Sandbox

**Description:**
Set up and test webhook integration with Twilio WhatsApp sandbox (or Meta sandbox) to verify end-to-end message flow in a pre-production environment.

**Acceptance Criteria:**
- [ ] Twilio/Meta sandbox account configured
- [ ] Webhook URL registered in sandbox
- [ ] Test message sent from sandbox number → received in app → AI processes → response sent back
- [ ] Signature verification working
- [ ] Rate limiting verified
- [ ] Opt-out keyword tested
- [ ] Handoff scenario tested
- [ ] Agent inbox receives messages
- [ ] Agent can reply
- [ ] All messages logged in audit trail
- [ ] Performance: < 10 seconds message-to-response

**Sub-tasks:**
1. Set up Twilio/Meta sandbox account
2. Configure webhook URL in sandbox
3. Test basic message flow
4. Test signature verification
5. Test rate limiting
6. Test opt-out scenario
7. Test handoff scenario
8. Test agent reply
9. Document results

**Files to create/modify:**
- `docs/TWILIO_SANDBOX_SETUP.md` (create)
- `docs/WEBHOOK_TESTING_GUIDE.md` (create)

---

### Task 20: Documentation & Deployment Guide

**Description:**
Create comprehensive documentation for Phase 3 deployment, including setup instructions, API docs, architecture diagrams, and troubleshooting guides.

**Acceptance Criteria:**
- [ ] API documentation: all Phase 3 endpoints, request/response examples
- [ ] Architecture diagram: Phase 3 components and data flow
- [ ] Setup guide: WhatsApp Business account, Twilio sandbox, environment variables
- [ ] Deployment checklist: pre-deployment verification, production readiness
- [ ] Troubleshooting guide: common issues and solutions
- [ ] Compliance checklist: DPDP, TRAI, consent/opt-out requirements
- [ ] Database migration guide (if needed)
- [ ] Rollback procedure documented
- [ ] README updated with Phase 3 features

**Sub-tasks:**
1. Update API documentation (Swagger/OpenAPI)
2. Create architecture diagrams
3. Write setup guide
4. Write deployment checklist
5. Write troubleshooting guide
6. Write compliance guide
7. Write rollback procedure
8. Update README
9. Create video demo script

**Files to create/modify:**
- `docs/PHASE3_DEPLOYMENT.md` (create)
- `docs/PHASE3_API.md` (create)
- `docs/COMPLIANCE_CHECKLIST.md` (create)
- `README.md` (update)
- API docs in code (update with new endpoints)

---

## Execution Notes

### Phase 3 will be executed in parallel waves:

**Wave 1 (Data Layer):** Tasks 1, 2
- Update models, add fields, run migrations

**Wave 2 (Service Layer):** Tasks 3, 4, 5, 6, 7, 8, 9, 10
- Implement core business logic, AI, messaging, async processing

**Wave 3 (API Layer):** Task 11
- Expose services via REST endpoints

**Wave 4 (Frontend Layer):** Tasks 12, 13, 14, 15
- Build UI for agents and workspace config

**Wave 5 (Quality & Deployment):** Tasks 16, 17, 18, 19, 20
- Add rate limiting, audit logging, testing, documentation

### Success Criteria for Phase 3

- [ ] All 20 tasks completed
- [ ] First response to inbound message < 60 seconds
- [ ] AI confidence > 0.75 for successful handoffs
- [ ] Opt-out handling: < 1 second to disable AI after keyword detected
- [ ] Inbox loads < 2 seconds (1000+ messages)
- [ ] Message idempotency: 0% duplicates
- [ ] Test coverage: > 80%
- [ ] All integration tests passing
- [ ] Webhook testing complete with Twilio sandbox
- [ ] Production deployment guide finalized

