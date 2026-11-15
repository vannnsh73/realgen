# Phase 3: WhatsApp & AI Qualification — Technical Design

## Architecture Overview

### High-Level Components

```
┌─────────────────────────────────────────────────────────────────────┐
│                         External Systems                             │
├─────────────────────────────────────────────────────────────────────┤
│  Meta Cloud API / Twilio  │  Claude LLM API  │  MongoDB  │  Redis   │
└─────────────────────────────────────────────────────────────────────┘
                                    ▲
                                    │
┌─────────────────────────────────────────────────────────────────────┐
│                    RealGen Backend (FastAPI)                        │
├─────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │            API Layer (/api/v1)                               │   │
│  │  • Webhook Ingestion (whatsapp)                             │   │
│  │  • Message Sending (messages/send)                          │   │
│  │  • Inbox Retrieval (messages/inbox)                         │   │
│  │  • Property Matching (properties/match)                     │   │
│  │  • Workspace Config (workspaces/{id}/whatsapp)             │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                    ▲                                 │
│                                    │                                 │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │            Service Layer                                    │   │
│  │  • WhatsApp Adapter (messaging)                            │   │
│  │  • AI Qualification Service                                │   │
│  │  • Lead Service (with AI state management)                 │   │
│  │  • Property Matching Service                               │   │
│  │  • Consent Service                                         │   │
│  │  • Lead Scoring Service                                    │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                    ▲                                 │
│                                    │                                 │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │            Data Layer (Beanie/MongoDB)                      │   │
│  │  • Lead (with qualification_data)                          │   │
│  │  • Interaction (expanded types)                            │   │
│  │  • Workspace (with whatsapp_config)                        │   │
│  │  • Property                                                │   │
│  │  • Consent                                                 │   │
│  │  • Audit Log                                               │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                       │
└─────────────────────────────────────────────────────────────────────┘
                                    ▲
                                    │
┌─────────────────────────────────────────────────────────────────────┐
│                    Worker Layer (Celery + Redis)                     │
├─────────────────────────────────────────────────────────────────────┤
│  • Async message sending (rate limiting)                            │
│  • Reminder scheduling (day before, 2h before site visit)           │
│  • Qualification field sync                                         │
│  • Lead scoring recalculation                                       │
└─────────────────────────────────────────────────────────────────────┘
```

### Frontend Components (React/Next.js)

```
┌─────────────────────────────────────────────────────────────────────┐
│                    Dashboard / Workspace                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                        Inbox Page                           │   │
│  │  • New Messages Tab                                        │   │
│  │  • All Conversations Tab                                   │   │
│  │  • Message Card (lead, preview, timestamp)                │   │
│  │  • Conversation Thread Modal                              │   │
│  │  • AI Toggle per Lead                                      │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                       │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                   Lead Detail Page (Updated)               │   │
│  │  • Timeline Tab (interactions, status changes, handoffs)   │   │
│  │  • Qualification Progress (visual progress bar)            │   │
│  │  • Matched Properties (from property matching)             │   │
│  │  • Consent Info (registry display)                         │   │
│  │  • AI Status Toggle                                        │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                       │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │              Workspace Settings Page (Updated)             │   │
│  │  • WhatsApp Configuration                                  │   │
│  │  • Connection Status Display                               │   │
│  │  • Webhook Test Button                                     │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                       │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Detailed Design

### 1. WhatsApp Integration Architecture

#### Messaging Adapter Pattern (Already Implemented - Extended)

```python
# apps/api/app/services/messaging/adapter.py (updated)

class MessagingAdapter(ABC):
    """Abstract adapter for messaging providers"""
    
    @abstractmethod
    async def send_message(self, phone: str, text: str, template_name: str = None) -> MessageResponse:
        """Send message to buyer"""
        pass
    
    @abstractmethod
    async def verify_webhook(self, signature: str, body: str) -> bool:
        """Verify incoming webhook is legitimate"""
        pass
    
    @abstractmethod
    async def get_message_status(self, message_id: str) -> str:
        """Get delivery status: pending, sent, delivered, read, failed"""
        pass

# Concrete implementations:
# - WhatsAppCloudAdapter: Uses Meta Cloud API
# - TwilioAdapter: Uses Twilio Sandbox
```

#### Webhook Verification

```python
# apps/api/app/routers/webhooks.py (new endpoint)

@router.post("/whatsapp")
async def whatsapp_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Receive inbound messages from Meta Cloud API
    
    Signature: X-Hub-Signature header = SHA256 hash
    Body: JSON with messages array
    """
    body = await request.body()
    signature = request.headers.get("X-Hub-Signature")
    
    # 1. Extract workspace_id from request (via phone number or webhook_key)
    # 2. Get workspace config and webhook key
    # 3. Verify signature: hmac_sha256(body, webhook_key)
    # 4. Parse JSON body
    # 5. For each message in array:
    #    - Extract: sender_phone, text, timestamp, message_id
    #    - Find lead by workspace_id + normalized phone
    #    - Check idempotency: Interaction.whatsapp_message_id == message_id
    #    - If new: create Interaction, trigger AI qualification
    # 6. Return 200 OK immediately
```

### 2. AI Qualification Engine

#### Conversation State Machine

```python
# apps/api/app/services/ai/qualification.py (new)

class QualificationState:
    """Manages what questions to ask based on current lead data"""
    
    QUESTION_ORDER = [
        "budget",      # "What's your budget range?"
        "locality",    # "Which locality are you interested in?"
        "bhk",         # "How many bedrooms?"
        "timeline",    # "What's your timeline?"
        "purpose",     # "Is this for self-use or investment?"
        "loan_needed"  # "Do you need a loan?"
    ]
    
    def __init__(self, lead: Lead):
        self.lead = lead
    
    def get_next_question(self) -> str:
        """Return next question to ask based on missing fields"""
        missing = self.lead.fields_missing
        if not missing:
            return "Thank you! I've qualified your interest. Let me connect you with an agent."
        
        next_field = missing[0]
        questions = {
            "budget": "What's your budget range? (e.g., 30-50 lakhs)",
            "locality": "Which locality interests you?",
            "bhk": "How many bedrooms do you prefer?",
            "timeline": "When are you planning to buy/rent?",
            "purpose": "Is this for self-use or investment?",
            "loan_needed": "Will you need a home loan?"
        }
        return questions[next_field]
    
    def update_from_extraction(self, extracted: dict) -> None:
        """Update lead qualification data and state after AI extraction"""
        for field, value in extracted.items():
            if field in self.QUESTION_ORDER:
                setattr(self.lead.qualification_data, field, value)
                if field in self.lead.fields_missing:
                    self.lead.fields_missing.remove(field)
                if field not in self.lead.fields_asked:
                    self.lead.fields_asked.append(field)
```

#### AI Service Integration

```python
# apps/api/app/services/ai/service.py (updated)

class AIQualificationService:
    """Orchestrates AI responses for lead qualification"""
    
    def __init__(self, llm_client, property_service, lead_service):
        self.llm_client = llm_client  # Claude API
        self.property_service = property_service
        self.lead_service = lead_service
    
    async def process_buyer_message(
        self,
        lead: Lead,
        buyer_message: str,
        workspace_id: str
    ) -> AIResponse:
        """
        Main entry point: process inbound message and return AI response
        
        Flow:
        1. Build context: lead data + properties
        2. Send to Claude with guardrails
        3. Parse JSON response
        4. Extract qualification fields
        5. Check for handoff triggers
        6. Return structured response
        """
        
        # Build system prompt with guardrails
        system_prompt = self._build_system_prompt(lead, workspace_id)
        
        # Get available properties for context
        properties = await self.property_service.get_workspace_properties(workspace_id)
        property_summary = self._format_properties(properties)
        
        # Build user message
        user_message = f"""
        Buyer message: "{buyer_message}"
        
        Current lead data:
        {self._format_lead_data(lead)}
        
        Available properties:
        {property_summary}
        """
        
        # Call Claude API
        response = await self.llm_client.create_message(
            system=system_prompt,
            user=user_message,
            max_tokens=500,
            json_mode=True
        )
        
        # Parse response
        ai_response = self._parse_ai_response(response)
        
        # Check confidence and set handoff if needed
        if ai_response.confidence < 0.7:
            ai_response.handoff_needed = True
        
        return ai_response
    
    def _build_system_prompt(self, lead: Lead, workspace_id: str) -> str:
        """Build system prompt with guardrails"""
        return f"""
        You are a professional real estate qualification assistant for {lead.workspace_id}.
        
        Your role: Ask one qualification question at a time to understand the buyer's needs.
        Current questions asked: {lead.fields_asked}
        Still needed: {lead.fields_missing}
        
        Guardrails:
        1. Only suggest properties from the database; never invent price or availability
        2. Never offer discounts or negotiate
        3. Never give legal, tax, or investment advice
        4. Keep responses under 60 words
        5. Ask only one question per message
        6. Be friendly and professional
        7. Detect frustration, price negotiation, or requests for a human agent
        
        Response format (JSON only):
        {{
            "reply_text": "Your response to the buyer",
            "extracted_fields": {{"field_name": value}},
            "missing_fields": ["field1", "field2"],
            "intent": "info|interested|visit_request|human_request|opt_out|other",
            "handoff_needed": false,
            "confidence": 0.85,
            "reasoning": "Brief explanation of extraction and intent"
        }}
        """
    
    def _format_lead_data(self, lead: Lead) -> str:
        """Format lead data for LLM context"""
        return f"""
        Name: {lead.name}
        Phone: {lead.phone}
        Budget: Rs. {lead.qualification_data.budget_min or '?'} - {lead.qualification_data.budget_max or '?'}
        Locality: {lead.qualification_data.locality or 'Not specified'}
        BHK: {lead.qualification_data.bhk or 'Not specified'}
        Timeline: {lead.qualification_data.timeline or 'Not specified'}
        Purpose: {lead.qualification_data.purpose or 'Not specified'}
        Loan needed: {lead.qualification_data.loan_needed or 'Not specified'}
        """
    
    def _format_properties(self, properties: list) -> str:
        """Format properties for LLM context"""
        if not properties:
            return "No properties available"
        return "\n".join([
            f"- {p.title}: Rs. {p.price}L, {p.bhk}BHK, {p.locality}"
            for p in properties[:10]  # Limit to top 10 to avoid token overflow
        ])
    
    def _parse_ai_response(self, response: str) -> AIResponse:
        """Parse and validate AI JSON response"""
        try:
            data = json.loads(response)
            return AIResponse(
                reply_text=data["reply_text"],
                extracted_fields=data["extracted_fields"],
                missing_fields=data["missing_fields"],
                intent=data["intent"],
                handoff_needed=data["handoff_needed"],
                confidence=data["confidence"]
            )
        except (json.JSONDecodeError, KeyError) as e:
            # Fallback: return error response and trigger handoff
            return AIResponse(
                reply_text="Let me connect you with an agent who can help better.",
                extracted_fields={},
                missing_fields=[],
                intent="human_request",
                handoff_needed=True,
                confidence=0.0
            )
```

#### Response DTO

```python
# apps/api/app/schemas/ai.py (new)

class AIResponse(BaseModel):
    reply_text: str
    extracted_fields: dict
    missing_fields: list[str]
    intent: str
    handoff_needed: bool
    confidence: float

class MessageSendRequest(BaseModel):
    lead_id: str
    message_text: str
    message_type: str  # "template" or "free_form"
    sender: str  # "ai" or "agent"

class InboxMessage(BaseModel):
    lead_id: str
    lead_name: str
    lead_phone: str
    last_message: str
    timestamp: datetime
    unread: bool
    ai_enabled: bool
```

### 3. Message Flow Diagrams

#### Inbound Message Flow

```
Meta Cloud API Webhook
           │
           ▼
POST /api/v1/webhooks/whatsapp
           │
      ┌────┴────┐
      │ Verify  │
      │Signature│
      └────┬────┘
           │ OK
           ▼
    Parse message
           │
      ┌────┴────────────────┐
      │ Check idempotency   │
      │ (message_id exists) │
      └────┬────────────────┘
           │ New message
           ▼
    Find lead by phone
           │
      ┌────┴──────────────────────────┐
      │ Create/Update Interaction     │
      │ (type: whatsapp_in)           │
      └────┬──────────────────────────┘
           │
           ▼
    Queue AI Qualification Task (Celery)
           │
      ┌────┴─────────────────────────────┐
      │ AI Process Buyer Message        │
      │ • Extract fields                │
      │ • Check intent                  │
      │ • Detect handoff triggers       │
      └────┬─────────────────────────────┘
           │
      ┌────┴───────────────────┐
      │ Handoff needed?        │
      ├────────────────────────┤
      │   YES           NO     │
      ▼                 ▼      
  Notify Agent      Send AI Reply
  Set ai_enabled=false  Update lead fields
           │              │
           └──────┬───────┘
                  ▼
          Return 200 OK to Meta
```

#### Outbound Message Flow

```
Agent or AI sends message
           │
           ▼
POST /api/v1/messages/send
           │
      ┌────┴─────────────────────┐
      │ Validation               │
      │ • Lead exists            │
      │ • Workspace configured   │
      │ • Lead not opted out     │
      └────┬─────────────────────┘
           │ Valid
           ▼
  Queue Message Send Task (Celery)
           │
      ┌────┴──────────────────────┐
      │ Rate limit check          │
      │ (60 msg/min per workspace)│
      └────┬──────────────────────┘
           │ OK
           ▼
  Send via WhatsApp Adapter
           │
      ┌────┴──────────────────────┐
      │ Success?                  │
      ├──────────────────────────┬┘
      │ YES              NO       
      ▼                  ▼        
  Create              Create       
  Interaction         Interaction  
  (type: whatsapp_out)  (with error)
  Update              Mark failure
  last_contacted_at   in UI
```

### 4. Data Model Changes (Beanie)

```python
# apps/api/app/models/lead.py (updated)

class QualificationData(BaseModel):
    budget_min: Optional[int] = None
    budget_max: Optional[int] = None
    locality: Optional[str] = None
    bhk: Optional[int] = None
    timeline: Optional[str] = None
    purpose: Optional[str] = None  # "self_use", "investment"
    loan_needed: Optional[bool] = None

class Lead(Document):
    # ... existing fields ...
    qualification_data: QualificationData = Field(default_factory=QualificationData)
    fields_asked: List[str] = Field(default_factory=list)  # ["budget", "locality", ...]
    fields_missing: List[str] = Field(default_factory=list)  # ["timeline", ...]
    last_question: Optional[str] = None
    matched_properties: List[PydanticObjectId] = Field(default_factory=list)
    ai_enabled: bool = True
    
    class Settings:
        collection = "leads"

# apps/api/app/models/interaction.py (updated)

class Interaction(Document):
    lead_id: PydanticObjectId
    type: str  # Enum: "whatsapp_in", "whatsapp_out", "note", "status_change", "opt_out", "handoff", "call_log"
    body: str
    sender: str  # "ai", "agent", "buyer"
    template_name: Optional[str] = None  # For template messages
    whatsapp_message_id: Optional[str] = None  # For idempotency
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        collection = "interactions"

# apps/api/app/models/workspace.py (updated)

class WhatsAppConfig(BaseModel):
    phone_number: str  # E.164 format: +919876543210
    provider: str  # "meta" or "twilio"
    access_token: str  # Encrypted in DB
    webhook_key: str  # For signature verification
    connected_at: Optional[datetime] = None
    status: str = "pending"  # "active", "pending", "error"
    error_message: Optional[str] = None

class Workspace(Document):
    # ... existing fields ...
    whatsapp_config: Optional[WhatsAppConfig] = None
    
    class Settings:
        collection = "workspaces"

# apps/api/app/models/consent.py (existing model, ensure it captures WhatsApp consent)

class Consent(Document):
    lead_id: PydanticObjectId
    channel: str  # "whatsapp"
    granted_at: datetime
    wording: str  # "Buyer has opted to receive messages via WhatsApp"
    source: str  # "webhook", "manual_entry", "csv_import"
    revoked_at: Optional[datetime] = None
    
    class Settings:
        collection = "consents"
```

### 5. Celery Tasks

```python
# apps/api/app/workers/tasks.py (updated)

@celery_app.task(bind=True, max_retries=3)
async def process_buyer_message(self, lead_id: str, message_text: str):
    """
    Process buyer message through AI qualification
    Retries with exponential backoff on failure
    """
    try:
        lead = await Lead.get(lead_id)
        if not lead or lead.opted_out or not lead.ai_enabled:
            return
        
        ai_response = await ai_service.process_buyer_message(lead, message_text)
        
        # Update lead state
        qual_state = QualificationState(lead)
        qual_state.update_from_extraction(ai_response.extracted_fields)
        lead.last_question = qual_state.get_next_question()
        await lead.save()
        
        # Handle handoff
        if ai_response.handoff_needed:
            await handle_handoff(lead)
        else:
            # Send AI reply
            await send_message(
                lead.phone,
                ai_response.reply_text,
                template_name=None,
                sender="ai"
            )
    except Exception as exc:
        self.retry(exc=exc, countdown=60)

@celery_app.task
async def send_message(phone: str, text: str, template_name: str = None, sender: str = "ai"):
    """Send message via WhatsApp with rate limiting"""
    # Rate limit check
    await rate_limiter.check_limit(workspace_id, "messages", limit=60, window=60)
    
    # Send via adapter
    response = await messaging_adapter.send_message(phone, text, template_name)
    
    # Create Interaction record
    await Interaction.create(
        lead_id=lead.id,
        type="whatsapp_out",
        body=text,
        sender=sender,
        template_name=template_name
    )

@celery_app.task
async def handle_handoff(lead_id: str):
    """Handle handoff: disable AI, notify agent"""
    lead = await Lead.get(lead_id)
    lead.ai_enabled = False
    await lead.save()
    
    await Interaction.create(
        lead_id=lead_id,
        type="handoff",
        body="Conversation handed off to human agent",
        sender="ai"
    )
    
    # Send notification to assigned agent
    await notify_agent(lead.assigned_to, f"Lead {lead.name} needs your attention")
```

### 6. Frontend Components

#### Inbox Page (React)

```typescript
// apps/web/src/app/(dashboard)/inbox/page.tsx

export default function InboxPage() {
  const [tab, setTab] = useState<"new" | "all">("new");
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [selectedConversation, setSelectedConversation] = useState<Conversation | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  
  useEffect(() => {
    fetchConversations();
  }, [tab]);
  
  const fetchConversations = async () => {
    const url = tab === "new" 
      ? "/api/v1/messages/inbox?unread=true"
      : "/api/v1/messages/inbox";
    const data = await fetch(url).then(r => r.json());
    setConversations(data);
  };
  
  return (
    <div className="grid grid-cols-[300px_1fr] gap-4 p-6">
      <div className="border rounded-lg">
        <div className="flex gap-2 p-4 border-b">
          <button
            className={`flex-1 py-2 rounded ${tab === "new" ? "bg-blue-500 text-white" : "bg-gray-100"}`}
            onClick={() => setTab("new")}
          >
            New ({conversations.filter(c => c.unread).length})
          </button>
          <button
            className={`flex-1 py-2 rounded ${tab === "all" ? "bg-blue-500 text-white" : "bg-gray-100"}`}
            onClick={() => setTab("all")}
          >
            All
          </button>
        </div>
        
        <input
          type="text"
          placeholder="Search messages..."
          className="w-full p-3 border-b"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
        
        <div className="overflow-y-auto h-[calc(100vh-300px)]">
          {conversations
            .filter(c => c.lead_name.includes(searchQuery) || c.lead_phone.includes(searchQuery))
            .map(conv => (
              <ConversationCard
                key={conv.lead_id}
                conversation={conv}
                selected={selectedConversation?.lead_id === conv.lead_id}
                onClick={() => setSelectedConversation(conv)}
              />
            ))}
        </div>
      </div>
      
      {selectedConversation && (
        <ConversationThread
          conversation={selectedConversation}
          onReply={handleReply}
          onToggleAI={handleToggleAI}
        />
      )}
    </div>
  );
}
```

#### Conversation Thread Component

```typescript
// apps/web/src/components/ConversationThread.tsx

export function ConversationThread({ conversation, onReply, onToggleAI }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [replyText, setReplyText] = useState("");
  const [aiEnabled, setAiEnabled] = useState(conversation.ai_enabled);
  const scrollRef = useRef<HTMLDivElement>(null);
  
  useEffect(() => {
    fetchMessages();
  }, [conversation]);
  
  const fetchMessages = async () => {
    const data = await fetch(`/api/v1/leads/${conversation.lead_id}/interactions`).then(r => r.json());
    setMessages(data);
  };
  
  const handleSendReply = async () => {
    if (!replyText.trim()) return;
    
    await fetch("/api/v1/messages/send", {
      method: "POST",
      body: JSON.stringify({
        lead_id: conversation.lead_id,
        message_text: replyText,
        message_type: "free_form",
        sender: "agent"
      })
    });
    
    setReplyText("");
    fetchMessages();
  };
  
  const handleToggleAI = async () => {
    await fetch(`/api/v1/leads/${conversation.lead_id}`, {
      method: "PATCH",
      body: JSON.stringify({ ai_enabled: !aiEnabled })
    });
    setAiEnabled(!aiEnabled);
  };
  
  return (
    <div className="flex flex-col h-full border rounded-lg">
      <div className="p-4 border-b flex justify-between items-center">
        <div>
          <h2 className="font-bold">{conversation.lead_name}</h2>
          <p className="text-sm text-gray-600">{conversation.lead_phone}</p>
        </div>
        <button
          className={`px-4 py-2 rounded ${aiEnabled ? "bg-blue-500 text-white" : "bg-gray-300"}`}
          onClick={handleToggleAI}
        >
          AI: {aiEnabled ? "ON" : "OFF"}
        </button>
      </div>
      
      <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.map(msg => (
          <MessageBubble key={msg.id} message={msg} />
        ))}
      </div>
      
      <div className="p-4 border-t">
        <textarea
          className="w-full p-3 border rounded resize-none"
          rows={3}
          placeholder="Type your reply..."
          value={replyText}
          onChange={(e) => setReplyText(e.target.value)}
        />
        <div className="flex gap-2 mt-2">
          <button
            className="flex-1 bg-blue-500 text-white py-2 rounded"
            onClick={handleSendReply}
          >
            Send Reply
          </button>
          <button className="px-4 py-2 bg-gray-200 rounded">
            Quick: "Yes, let me check"
          </button>
        </div>
      </div>
    </div>
  );
}
```

#### Lead Detail Page - Timeline Tab (Updated)

```typescript
// apps/web/src/app/(dashboard)/leads/[id]/page.tsx (Timeline Tab)

export function TimelineTab({ leadId }) {
  const [interactions, setInteractions] = useState<Interaction[]>([]);
  
  useEffect(() => {
    fetch(`/api/v1/leads/${leadId}/interactions`)
      .then(r => r.json())
      .then(data => setInteractions(data.sort((a, b) => b.created_at - a.created_at)));
  }, [leadId]);
  
  return (
    <div className="space-y-4 p-6">
      {interactions.map(interaction => (
        <InteractionCard key={interaction.id} interaction={interaction} />
      ))}
    </div>
  );
}

// apps/web/src/components/InteractionCard.tsx

export function InteractionCard({ interaction }) {
  const typeIcons = {
    whatsapp_in: "↓",
    whatsapp_out: "↑",
    status_change: "→",
    handoff: "🔄",
    opt_out: "❌",
    note: "📝"
  };
  
  const senderColors = {
    buyer: "bg-blue-50 border-blue-200",
    agent: "bg-green-50 border-green-200",
    ai: "bg-purple-50 border-purple-200"
  };
  
  return (
    <div className={`border-l-4 p-4 rounded ${senderColors[interaction.sender] || "bg-gray-50"}`}>
      <div className="flex justify-between items-start">
        <div className="flex gap-2">
          <span className="text-lg">{typeIcons[interaction.type]}</span>
          <div>
            <p className="text-xs text-gray-600 uppercase">{interaction.sender} • {interaction.type}</p>
            <p className="text-sm mt-1">{interaction.body}</p>
          </div>
        </div>
        <p className="text-xs text-gray-500">{new Date(interaction.created_at).toLocaleString()}</p>
      </div>
    </div>
  );
}
```

---

## Error Handling Strategy

### Webhook Errors
- Signature verification failed → Return 403, log security event
- Invalid message format → Return 400, ignore message
- Unmatched phone number → Return 400, don't create lead
- Duplicate message (idempotency) → Return 200 silently

### AI Processing Errors
- LLM timeout → Trigger handoff, notify agent
- JSON parse error → Fallback response, trigger handoff
- No matching properties → Acknowledge, ask for clarification
- Rate limit exceeded → Queue for retry with backoff

### Message Sending Errors
- WhatsApp API unavailable → Queue for retry (Celery backoff)
- Invalid phone format → Log error, mark as failed
- Workspace not configured → Reject with 400

### Data Integrity
- All operations wrapped in database transactions
- Idempotency keys: `whatsapp_message_id` for incoming, `{lead_id}_{timestamp}` for outgoing
- Audit log captures: who did what, when, result

---

## Testing Strategy

### Unit Tests
- AI extraction: mock responses, verify field parsing
- State machine: verify question ordering
- Signature verification: correct and incorrect signatures
- Property matching: various budget/locality combinations

### Integration Tests
- Full webhook flow: inbound → qualify → outbound
- Handoff trigger: confidence < 0.7, frustration detected
- Opt-out handling: STOP keyword recognized, ai_enabled set to false
- Inbox retrieval: unread message count accurate

### E2E Tests (Manual)
- Simulate buyer message via Twilio sandbox
- Verify AI response in inbox
- Verify timeline shows interaction
- Test handoff scenario

---

## Deployment Checklist

- [ ] Claude API key in `.env` (or alternative LLM)
- [ ] WhatsApp Business Account created and webhook configured
- [ ] Meta Cloud API credentials in `.env`
- [ ] Redis running (for rate limiting and Celery)
- [ ] Celery workers configured (`celery -A app.workers.celery_app worker`)
- [ ] Swagger/OpenAPI docs updated with new endpoints
- [ ] Database migrations applied (Beanie auto-creates indexes)
- [ ] DPDP/TRAI compliance review completed
- [ ] 30-sample conversation evaluation completed
- [ ] Inbox and timeline UI tested on mobile

