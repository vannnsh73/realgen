import json
import re
from abc import ABC, abstractmethod
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import settings


class AIQualificationResult(BaseModel):
    """DTO for AI qualification response"""
    reply_text: str
    extracted_fields: dict[str, Any]
    missing_fields: list[str]
    intent: str  # info, interested, visit_request, human_request, opt_out, other
    handoff_needed: bool
    confidence: float


class AIResponse(AIQualificationResult):
    """Alias for compatibility with API layer"""
    pass


class LLMService(ABC):
    @abstractmethod
    async def qualify_lead(
        self,
        lead_data: dict[str, Any],
        incoming_message: str,
        available_properties: list[dict[str, Any]],
    ) -> AIQualificationResult:
        """Return a validated response for one buyer message."""


class AIQualificationService:
    """
    Core AI qualification engine that processes buyer messages, extracts qualification fields,
    detects intent, checks confidence, and determines if handoff is needed.
    
    Validates: Requirements FR-5 (AI Conversation Engine)
    """
    
    QUESTION_ORDER = [
        "budget",      # What's your budget range?
        "locality",    # Which locality are you interested in?
        "bhk",         # How many bedrooms?
        "timeline",    # What's your timeline?
        "purpose",     # Is this for self-use or investment?
        "loan_needed"  # Do you need a loan?
    ]
    
    def __init__(self, llm_service: LLMService):
        """Initialize with LLM service (Claude or Fake)"""
        self.llm_service = llm_service
    
    async def process_buyer_message(
        self,
        lead: dict[str, Any],
        message_text: str,
        available_properties: list[dict[str, Any]] | None = None,
    ) -> "AIResponse":
        """
        Main entry point: process inbound message and return AI response.
        
        Args:
            lead: Lead object with qualification_data, fields_asked, fields_missing
            message_text: Incoming buyer message
            available_properties: List of workspace properties (limited to avoid token overflow)
        
        Returns:
            AIResponse with reply_text, extracted_fields, intent, handoff_needed, confidence
            
        Acceptance Criteria:
        - Builds system prompt with guardrails
        - Calls Claude API with structured JSON output
        - Parses response gracefully (fallback on JSON error)
        - Confidence < 0.7 auto-triggers handoff
        - Returns full AIResponse DTO
        """
        if available_properties is None:
            available_properties = []
        
        # Limit properties to avoid token overflow (top 10)
        limited_properties = available_properties[:10]
        
        # Get next question based on missing fields
        next_question = self._get_next_question(lead)
        
        # Build system prompt with guardrails
        system_prompt = self._build_system_prompt(lead, next_question, limited_properties)
        
        # Call LLM service
        ai_result = await self.llm_service.qualify_lead(
            lead_data=lead,
            incoming_message=message_text,
            available_properties=limited_properties,
        )
        
        # Convert to AIResponse
        ai_response = AIResponse(
            reply_text=ai_result.reply_text,
            extracted_fields=ai_result.extracted_fields,
            missing_fields=ai_result.missing_fields,
            intent=ai_result.intent,
            handoff_needed=ai_result.handoff_needed,
            confidence=ai_result.confidence,
        )
        
        # Confidence check: < 0.7 triggers handoff
        if ai_response.confidence < 0.7:
            ai_response.handoff_needed = True
        
        return ai_response
    
    def _get_next_question(self, lead: dict[str, Any]) -> str:
        """Get next question based on missing fields in order"""
        fields_missing = lead.get("fields_missing", [])
        
        if not fields_missing:
            return "Thank you! I've collected all your details. Let me connect you with an agent."
        
        next_field = fields_missing[0]
        questions = {
            "budget": "What's your budget range? (e.g., 30-50 lakhs)",
            "locality": "Which locality interests you?",
            "bhk": "How many bedrooms do you prefer?",
            "timeline": "When are you planning to buy/rent?",
            "purpose": "Is this for self-use or investment?",
            "loan_needed": "Will you need a home loan?"
        }
        return questions.get(next_field, "Tell me more about your requirements?")
    
    def _build_system_prompt(
        self,
        lead: dict[str, Any],
        next_question: str,
        properties: list[dict[str, Any]]
    ) -> str:
        """
        Build system prompt with guardrails.
        
        Guardrails:
        - No price negotiation
        - No inventing data
        - No legal advice
        - < 60 words per response
        - One question at a time
        - Only database properties
        """
        qualification_data = lead.get("qualification_data", {})
        fields_asked = lead.get("fields_asked", [])
        
        properties_summary = self._format_properties(properties)
        
        system_prompt = f"""You are a professional real estate qualification assistant for {lead.get('workspace_id', 'our workspace')}.

**Your Role:** Ask one qualification question at a time to understand the buyer's needs.

**Current Qualification State:**
- Already asked: {', '.join(fields_asked) if fields_asked else 'None yet'}
- Current data:
  - Budget: Rs. {qualification_data.get('budget_min') or '?'} - {qualification_data.get('budget_max') or '?'}
  - Locality: {qualification_data.get('locality') or 'Not specified'}
  - BHK: {qualification_data.get('bhk') or 'Not specified'}
  - Timeline: {qualification_data.get('timeline') or 'Not specified'}
  - Purpose: {qualification_data.get('purpose') or 'Not specified'}
  - Loan needed: {qualification_data.get('loan_needed') or 'Not specified'}

**Next Question:** {next_question}

**STRICT Guardrails:**
1. NEVER offer discounts or negotiate on price
2. NEVER invent property prices or availability
3. NEVER give legal, tax, or investment advice
4. Keep response under 60 words (count before JSON output)
5. Ask only one question per message
6. Be friendly and professional
7. Detect and respond to frustration by offering handoff
8. Only suggest properties from the database below
9. Detect price negotiation attempts and trigger handoff

**Available Properties in Database:**
{properties_summary}

**Intent Detection:**
- "interested": Buyer is engaged, asking qualifying questions
- "visit_request": Buyer wants to schedule site visit
- "human_request": Buyer wants to talk to agent (handoff)
- "opt_out": Buyer wants to stop receiving messages
- "info": Buyer asking for information
- "other": Other intent

**Response Format (JSON ONLY):**
{{
    "reply_text": "Your response to the buyer (must be under 60 words)",
    "extracted_fields": {{"field_name": value}},
    "missing_fields": ["field1", "field2"],
    "intent": "info|interested|visit_request|human_request|opt_out|other",
    "handoff_needed": false,
    "confidence": 0.85
}}"""
        return system_prompt
    
    def _format_properties(self, properties: list[dict[str, Any]]) -> str:
        """Format properties for LLM context, limited to avoid token overflow"""
        if not properties:
            return "No properties available in database."
        
        formatted = "- " + "\n- ".join([
            f"{p.get('title', 'Property')} | Price: Rs. {p.get('price', '?')}L | "
            f"{p.get('bhk', '?')}BHK | {p.get('locality', '?')}"
            for p in properties[:10]
        ])
        return formatted


class FakeLLMService(LLMService):
    async def qualify_lead(
        self,
        lead_data: dict[str, Any],
        incoming_message: str,
        available_properties: list[dict[str, Any]],
    ) -> AIQualificationResult:
        text = incoming_message.strip()
        lower = text.lower()
        is_hinglish = any(
            word in lower
            for word in (
                "hai",
                "chahiye",
                "mein",
                "mujhe",
                "karna",
                "bataye",
                "karo",
                "lena",
                "rehna",
            )
        )
        fields: dict[str, Any] = {}
        budget_match = re.search(
            r"(?:₹|rs\.?\s*)\s*([\d,.]+)\s*(crores?|cr|lakhs?|lacs?|lac|k)?|([\d,.]+)\s*(crores?|cr|lakhs?|lacs?|lac|k)\b",
            lower,
        )
        if budget_match:
            amount = float((budget_match.group(1) or budget_match.group(3)).replace(",", ""))
            unit = (budget_match.group(2) or budget_match.group(4) or "").lower()
            multiplier = (
                10_000_000
                if unit in {"crore", "crores", "cr"}
                else 100_000
                if unit in {"lakh", "lakhs", "lac", "lacs", "l"}
                else 1
            )
            fields["budget_min"] = fields["budget_max"] = int(amount * multiplier)
        bhk = re.search(r"\b([1-5])\s*(?:bhk|bedroom)", lower)
        if bhk:
            fields["bhk"] = int(bhk.group(1))
        localities = {
            "vaishali nagar",
            "mansarovar",
            "jagatpura",
            "malviya nagar",
            "c-scheme",
            "ajmer road",
            "tonk road",
            "bani park",
        }
        locality = next((name for name in localities if name in lower), None)
        if locality:
            fields["locality"] = locality.title()
        if any(word in lower for word in ("investment", "invest")):
            fields["purpose"] = "Investment"
        elif any(word in lower for word in ("live", "family", "self use", "rehna")):
            fields["purpose"] = "Self Use"
        if any(word in lower for word in ("no loan", "without loan")):
            fields["loan_needed"] = False
        elif any(word in lower for word in ("loan", "home loan")):
            fields["loan_needed"] = True
        if any(
            word in lower
            for word in ("immediately", "asap", "within a month", "this month", "30 days")
        ):
            fields["timeline"] = "Within 30 days"
        elif any(word in lower for word in ("3 months", "three months", "quarter")):
            fields["timeline"] = "Within 3 months"
        current_qualification = lead_data.get("qualification", {})
        missing = []
        if not (current_qualification.get("budget_min") or current_qualification.get("budget_max") or fields.get("budget_max")):
            missing.append("budget")
        missing.extend(
            key
            for key in ("locality", "bhk", "timeline", "purpose", "loan_needed")
            if current_qualification.get(key) is None and key not in fields
        )
        wants_visit = any(
            phrase in lower
            for phrase in (
                "site visit",
                "visit book",
                "visit schedule",
                "dekhne aana",
                "visit karna",
            )
        )
        if wants_visit and not missing:
            date_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", lower)
            time_match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", lower)
            if date_match and time_match and available_properties:
                visit_at = f"{date_match.group(1)}T{time_match.group(0)}:00"
                selected_property = available_properties[0]
                return AIQualificationResult(
                    reply_text="Let me confirm that available slot for you.",
                    extracted_fields={
                        "visit_datetime": visit_at,
                        "visit_property_id": selected_property.get("id"),
                    },
                    missing_fields=[],
                    intent="visit_request",
                    handoff_needed=False,
                    confidence=0.8,
                )
            return AIQualificationResult(
                reply_text="Kaunsi date aur time aapke liye convenient hai?"
                if is_hinglish
                else "What date and time would work for your site visit?",
                extracted_fields=fields,
                missing_fields=[],
                intent="visit_request",
                handoff_needed=False,
                confidence=0.8,
            )
        if any(
            phrase in lower
            for phrase in (
                "human",
                "agent",
                "call me",
                "person",
                "frustrated",
                "frustrating",
                "angry",
                "bad service",
                "discount",
                "negotiate",
                "lower the price",
            )
        ):
            intent, handoff = "human_request", True
            reply = (
                "Hamari team ka agent aapse jald sampark karega."
                if is_hinglish
                else "An agent from our team will get back to you shortly."
            )
        elif missing:
            intent, handoff = "interested", False
            next_field = missing[0]
            prompts = {
                "budget": "What budget range are you considering?",
                "locality": "Which Jaipur locality do you prefer?",
                "bhk": "How many bedrooms do you need?",
                "timeline": "When are you planning to buy?",
                "purpose": "Is this for self use or investment?",
                "loan_needed": "Will you need a home loan?",
            }
            hinglish_prompts = {
                "budget": "Aapka budget range kya hai?",
                "locality": "Jaipur mein kaunsi locality prefer karenge?",
                "bhk": "Aapko kitne bedroom chahiye?",
                "timeline": "Aap kab tak property lena plan kar rahe hain?",
                "purpose": "Property self use ke liye hai ya investment?",
                "loan_needed": "Kya aapko home loan chahiye?",
            }
            reply = hinglish_prompts[next_field] if is_hinglish else prompts[next_field]
        elif available_properties:
            intent, handoff = "interested", False
            reply = (
                "Matching available properties mili hain. Kya site visit book karna chahenge?"
                if is_hinglish
                else "I found matching available properties. Would you like to book a site visit?"
            )
        else:
            intent, handoff, reply = (
                "interested",
                False,
                "Thanks, I have recorded your requirements. An agent will share suitable options shortly.",
            )
        return AIQualificationResult(
            reply_text=reply,
            extracted_fields=fields,
            missing_fields=missing,
            intent=intent,
            handoff_needed=handoff,
            confidence=0.8,
        )


class ClaudeLLMService(LLMService):
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or settings.ANTHROPIC_API_KEY
        self.model = model or settings.AI_MODEL_NAME

    async def qualify_lead(
        self,
        lead_data: dict[str, Any],
        incoming_message: str,
        available_properties: list[dict[str, Any]],
    ) -> AIQualificationResult:
        prompt = {
            "lead": lead_data,
            "message": incoming_message,
            "available_properties": available_properties,
            "rules": "Reply in English or Hinglish matching the buyer. Under 60 words, one question, never invent price/availability. Return JSON only with reply_text, extracted_fields, missing_fields, intent, handoff_needed, confidence.",
        }
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=4) as client:
                    response = await client.post(
                        "https://api.anthropic.com/v1/messages",
                        headers={
                            "x-api-key": self.api_key,
                            "anthropic-version": "2023-06-01",
                            "content-type": "application/json",
                        },
                        json={
                            "model": self.model,
                            "max_tokens": 500,
                            "messages": [{"role": "user", "content": json.dumps(prompt)}],
                        },
                    )
                    response.raise_for_status()
                    content = response.json()["content"][0]["text"]
                    result = AIQualificationResult.model_validate_json(content)
                    if len(result.reply_text.split()) > 60:
                        raise ValueError("Reply exceeds 60 words")
                    return result
            except (httpx.HTTPError, KeyError, ValueError, ValidationError):
                if attempt == 1:
                    break
        return AIQualificationResult(
            reply_text="An agent from our team will get back to you shortly.",
            extracted_fields={},
            missing_fields=[],
            intent="human_request",
            handoff_needed=True,
            confidence=0.0,
        )


def get_llm_service() -> LLMService:
    if settings.LLM_PROVIDER.lower() == "anthropic" and settings.ANTHROPIC_API_KEY:
        return ClaudeLLMService()
    return FakeLLMService()
