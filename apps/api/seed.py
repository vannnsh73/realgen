from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.database import SessionLocal, init_db
from app.core.security import get_password_hash
from app.models.interaction import Interaction, InteractionSender, InteractionType
from app.models.lead import LeadStatus
from app.models.property import Property
from app.models.user import User, UserRole
from app.models.workspace import Workspace
from app.services.lead_service import LeadService


def seed() -> None:
    init_db()
    with SessionLocal() as db:
        workspace = db.scalar(select(Workspace).where(Workspace.key == "apex-jaipur-demo"))
        if workspace:
            print("Demo workspace already exists; seed skipped.")
            return
        workspace = Workspace(name="Apex Realty Jaipur", key="apex-jaipur-demo", plan="starter", settings={"city": "Jaipur", "auto_assign": True, "round_robin_index": 0, "webhook_key": "apex-jaipur-demo-key-2026"}, whatsapp_config=None)
        db.add(workspace)
        db.flush()
        owner = User(workspace_id=workspace.id, name="Rohit Sharma", email="rohit@apexrealty.in", password_hash=get_password_hash("Password123!"), role=UserRole.OWNER)
        agent = User(workspace_id=workspace.id, name="Vikram Singh", email="vikram@apexrealty.in", password_hash=owner.password_hash, role=UserRole.AGENT)
        db.add_all([owner, agent])
        db.flush()
        properties = [
            ("Greenfield 2 BHK Flat", "Mansarovar", 6_500_000, 2),
            ("Royal Palm 3 BHK Apartment", "Jagatpura", 8_500_000, 3),
            ("3 BHK Luxury Villa", "Vaishali Nagar", 13_500_000, 3),
            ("Prestige Sky Penthouse", "C-Scheme", 32_000_000, 4),
        ]
        db.add_all([Property(workspace_id=workspace.id, title=title, locality=locality, price=price, bhk=bhk) for title, locality, price, bhk in properties])
        db.flush()
        samples = [
            ("Priya Mehta", "+919829011001", "Vaishali Nagar", 3, 12_000_000, LeadStatus.SITE_VISIT),
            ("Rajesh Joshi", "+919829011002", "C-Scheme", 4, 30_000_000, LeadStatus.NEGOTIATION),
            ("Sunita Choudhary", "+919829011003", "Jagatpura", 3, 8_000_000, LeadStatus.NEW),
            ("Aman Verma", "+919829011004", "Mansarovar", 2, 6_000_000, LeadStatus.QUALIFIED),
        ]
        for index, (name, phone, locality, bhk, budget, status) in enumerate(samples):
            lead, _ = LeadService.create_or_merge_lead(db, workspace.id, name=name, phone=phone, source="seed", qualification={"locality": locality, "bhk": bhk, "budget_min": budget * 0.9, "budget_max": budget, "timeline": "Within 30 days"}, status=status, assigned_to=agent.id if index % 2 else owner.id)
            lead.created_at = datetime.now(UTC) - timedelta(days=index + 1)
            db.add(Interaction(workspace_id=workspace.id, lead_id=lead.id, type=InteractionType.INTAKE, body=f"Inbound lead captured via {lead.source}.", sender=InteractionSender.SYSTEM))
        db.commit()
        print("Demo workspace, users, properties, and leads created.")
        print("Owner login: rohit@apexrealty.in / Password123!")


if __name__ == "__main__":
    seed()
