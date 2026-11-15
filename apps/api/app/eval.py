"""Run a deterministic, offline smoke evaluation of the fake qualification flow."""

from app.services.ai.service import FakeLLMService


SAMPLES = [
    ("Need 2 BHK in Vaishali Nagar, budget 80 lakh", "budget_max"),
    ("3 bedroom near Mansarovar", "bhk"),
    ("I want investment in Jagatpura", "purpose"),
    ("Need a home in C-Scheme under 1 crore", "locality"),
    ("Family ke liye ghar chahiye, 3 BHK", "purpose"),
    ("Budget 75 lakh, ready within 30 days", "timeline"),
    ("Mujhe home loan nahi chahiye", "loan_needed"),
    ("Need 4 BHK in Tonk Road", "bhk"),
    ("Looking at Ajmer Road, 90 lakh", "locality"),
    ("I need a property in Bani Park", "locality"),
    ("Need 1 BHK in Jaipur", "bhk"),
    ("Budget is 1.2 crore", "budget_max"),
    ("I plan to buy immediately", "timeline"),
    ("Investment property, no loan", "purpose"),
    ("Need 3 BHK, home loan needed", "loan_needed"),
    ("Vaishali Nagar mein 2 BHK chahiye", "bhk"),
    ("Mansarovar mein family ke liye flat", "purpose"),
    ("Jagatpura investment ke liye dekh raha hoon", "purpose"),
    ("C-Scheme mein 85 lakh budget", "budget_max"),
    ("Malviya Nagar, buy within 3 months", "timeline"),
    ("Tonk Road par ghar chahiye", "locality"),
    ("I need 5 bedroom home", "bhk"),
    ("No loan, self use", "loan_needed"),
    ("Need a 2 BHK in Jaipur for investment", "bhk"),
    ("Budget ₹65 lakh and buying ASAP", "budget_max"),
    ("I want to speak to a human agent", "handoff"),
    ("This is frustrating, connect me to someone", "handoff"),
    ("I want to negotiate a discount", "handoff"),
    ("Can we book a site visit?", "visit_request"),
    ("Mujhe site visit karni hai", "visit_request"),
]


def run_eval() -> None:
    llm = FakeLLMService()
    for message, expected in SAMPLES:
        lead_data = {"qualification": {}}
        if expected == "visit_request":
            lead_data["qualification"] = {
                "budget_max": 10_000_000,
                "locality": "Vaishali Nagar",
                "bhk": 2,
                "timeline": "Within 3 months",
                "purpose": "Self Use",
                "loan_needed": False,
            }
        qualification = llm.qualify_lead(lead_data, message, [])
        try:
            qualification.send(None)
        except StopIteration as completed:
            result = completed.value
        else:
            raise RuntimeError("FakeLLM evaluation unexpectedly yielded")
        if expected == "handoff":
            assert result.handoff_needed, f"Expected handoff: {message}"
        elif expected == "visit_request":
            assert result.intent == expected, f"Expected visit intent: {message}"
        else:
            assert expected in result.extracted_fields, f"Expected {expected}: {message}"
        assert len(result.reply_text.split()) <= 60
    print(f"Passed {len(SAMPLES)} offline qualification cases")


if __name__ == "__main__":
    run_eval()
