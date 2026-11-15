from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.consent import Consent
from app.models.interaction import Interaction, InteractionSender, InteractionType
from app.models.lead import Lead, LeadStatus
from app.models.property import Property
from app.models.site_visit import SiteVisit
from app.models.task import Task
from app.models.workspace import Workspace


def test_operation_collections_are_workspace_scoped(isolated_database):
    from app.core.database import SessionLocal

    now = datetime.now(UTC)
    with SessionLocal() as db:
        first = Workspace(name="First", key="first")
        second = Workspace(name="Second", key="second")
        db.add_all([first, second])
        db.flush()
        lead_a = Lead(workspace_id=first.id, name="A", phone="+919800000001", status=LeadStatus.NEW)
        lead_b = Lead(workspace_id=second.id, name="B", phone="+919800000002", status=LeadStatus.NEW)
        property_a = Property(workspace_id=first.id, title="A", type="Home", locality="Jaipur", price=1, bhk=1)
        property_b = Property(workspace_id=second.id, title="B", type="Home", locality="Jaipur", price=1, bhk=1)
        db.add_all([lead_a, lead_b, property_a, property_b])
        db.flush()
        db.add_all([
            SiteVisit(workspace_id=first.id, lead_id=lead_a.id, property_id=property_a.id, scheduled_at=now),
            SiteVisit(workspace_id=second.id, lead_id=lead_b.id, property_id=property_b.id, scheduled_at=now),
            Task(workspace_id=first.id, lead_id=lead_a.id, title="A", due_at=now),
            Task(workspace_id=second.id, lead_id=lead_b.id, title="B", due_at=now),
            Consent(workspace_id=first.id, lead_id=lead_a.id, wording="yes", source="form"),
            Consent(workspace_id=second.id, lead_id=lead_b.id, wording="yes", source="form"),
            AuditLog(workspace_id=first.id, action="view", entity="lead", entity_id=str(lead_a.id)),
            AuditLog(workspace_id=second.id, action="view", entity="lead", entity_id=str(lead_b.id)),
            Interaction(workspace_id=first.id, lead_id=lead_a.id, type=InteractionType.NOTE, body="note", sender=InteractionSender.SYSTEM),
            Interaction(workspace_id=second.id, lead_id=lead_b.id, type=InteractionType.NOTE, body="note", sender=InteractionSender.SYSTEM),
        ])
        db.commit()
        assert len(db.scalars(select(Property).where(Property.workspace_id == first.id)).all()) == 1
        assert len(db.scalars(select(SiteVisit).where(SiteVisit.workspace_id == first.id)).all()) == 1
        assert len(db.scalars(select(Task).where(Task.workspace_id == first.id)).all()) == 1
        assert len(db.scalars(select(Consent).where(Consent.workspace_id == first.id)).all()) == 1
        assert len(db.scalars(select(AuditLog).where(AuditLog.workspace_id == first.id)).all()) == 1
        assert len(db.scalars(select(Interaction).where(Interaction.workspace_id == first.id)).all()) == 1


def test_leads_are_workspace_scoped(isolated_database):
    from app.core.database import SessionLocal

    with SessionLocal() as db:
        first = Workspace(name="First", key="first")
        second = Workspace(name="Second", key="second")
        db.add_all([first, second])
        db.flush()
        db.add_all([Lead(workspace_id=first.id, name="A", phone="+919800000001"), Lead(workspace_id=second.id, name="B", phone="+919800000002")])
        db.commit()
        assert len(db.scalars(select(Lead).where(Lead.workspace_id == first.id)).all()) == 1
