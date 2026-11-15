from typing import Any, Dict, List, Optional
from app.services.messaging.adapter import MessagingAdapter


class FakeAdapter(MessagingAdapter):
    """
    Fake messaging adapter used for local dev and automated tests.
    Stores sent messages in memory so assertions can verify outbound deliveries.
    """
    def __init__(self):
        self.sent_messages: List[Dict[str, Any]] = []

    async def send_text_message(
        self,
        to_phone: str,
        message: str,
        workspace_id: str
    ) -> Dict[str, Any]:
        record = {
            "type": "text",
            "to_phone": to_phone,
            "message": message,
            "workspace_id": workspace_id,
            "message_id": f"fake_msg_{len(self.sent_messages) + 1}",
            "status": "delivered",
        }
        self.sent_messages.append(record)
        return record

    async def send_template_message(
        self,
        to_phone: str,
        template_name: str,
        parameters: Optional[Dict[str, Any]],
        workspace_id: str
    ) -> Dict[str, Any]:
        record = {
            "type": "template",
            "to_phone": to_phone,
            "template_name": template_name,
            "parameters": parameters or {},
            "workspace_id": workspace_id,
            "message_id": f"fake_tmpl_{len(self.sent_messages) + 1}",
            "status": "delivered",
        }
        self.sent_messages.append(record)
        return record

    def clear(self):
        self.sent_messages.clear()


fake_messaging_adapter = FakeAdapter()
