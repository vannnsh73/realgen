import csv
import io
import re
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.services.lead_service import LeadService


class CSVService:
    COLUMN_ALIASES = {
        "name": {"name", "client", "buyer", "lead_name", "customer"},
        "phone": {"phone", "mobile", "contact", "phone_number", "cell"},
        "email": {"email", "email_address", "mail"},
        "locality": {"locality", "area", "city", "location", "neighborhood", "region"},
        "budget": {"budget", "price", "amount", "budget_range", "price_range"},
        "bhk": {"bhk", "configuration", "bedrooms", "bedroom", "units"},
        "source": {"source", "channel", "lead_source", "origin"},
        "campaign": {"campaign", "campaign_name", "utm_campaign"},
        "tags": {"tags", "labels", "categories", "category"},
        "timeline": {"timeline", "timeframe", "urgency", "when"},
        "purpose": {"purpose", "intent", "use_case", "usage"},
    }

    @classmethod
    def detect_columns(cls, headers: list[str]) -> dict[str, str | None]:
        normalized = {str(header).strip().lower().replace(" ", "_"): header for header in headers}
        result: dict[str, str | None] = {}
        for name, aliases in cls.COLUMN_ALIASES.items():
            result[name] = next(
                (normalized[alias] for alias in aliases if alias in normalized), None
            )
        # Common spreadsheet headings such as "Locality / Area" and "BHK Configuration".
        for name, header in normalized.items():
            if result["locality"] is None and ("locality" in name or "area" in name):
                result["locality"] = header
            if result["bhk"] is None and ("bhk" in name or "bedroom" in name):
                result["bhk"] = header
            if result["budget"] is None and ("budget" in name or "price" in name):
                result["budget"] = header
        return result

    @classmethod
    def import_csv(cls, db: Session, workspace_id: UUID, file_content: str) -> dict[str, Any]:
        reader = csv.DictReader(io.StringIO(file_content))
        if not reader.fieldnames:
            return {"total_rows_processed": 0, "created": 0, "duplicates": 0, "errors": ["CSV file is empty or malformed."], "warnings": []}
        columns = cls.detect_columns(reader.fieldnames)
        if not columns["phone"]:
            return {"total_rows_processed": 0, "created": 0, "duplicates": 0, "errors": ["CSV needs a phone or mobile column."], "warnings": []}
        created = duplicates = 0
        errors: list[str] = []
        warnings: list[str] = []
        for row_number, row in enumerate(reader, start=2):
            def value(key: str, current_row: dict[str, str | None] = row) -> str:
                column = columns[key]
                return str(current_row.get(column) or "").strip() if column else ""
            phone = value("phone")
            if not phone:
                errors.append(f"Row {row_number}: Missing phone number.")
                continue
            budget_text = value("budget")
            digits = re.sub(r"[^\d]", "", budget_text)
            bhk_match = re.search(r"\d+", value("bhk"))
            qualification = {
                "budget_min": float(digits) if digits else None,
                "budget_max": float(digits) if digits else None,
                "locality": value("locality") or None,
                "bhk": int(bhk_match.group()) if bhk_match else None,
                "timeline": value("timeline") or None,
                "purpose": value("purpose") or None,
                "loan_needed": None,
            }
            try:
                lead, was_created = LeadService.create_or_merge_lead(
                    db, workspace_id, name=value("name") or "CSV Import Lead", phone=phone,
                    email=value("email") or None, source=value("source") or "csv_import",
                    campaign=value("campaign") or None, qualification=qualification,
                    tags=[tag.strip() for tag in value("tags").split(";") if tag.strip()],
                )
                if was_created:
                    created += 1
                else:
                    duplicates += 1
                    warnings.append(f"Row {row_number}: Merged with an existing lead ending {lead.phone[-4:]}")
            except Exception:
                db.rollback()
                errors.append(f"Row {row_number}: Could not import this record; check its fields and phone number.")
        return {"total_rows_processed": created + duplicates + len(errors), "created": created, "duplicates": duplicates, "errors": errors, "warnings": warnings}
