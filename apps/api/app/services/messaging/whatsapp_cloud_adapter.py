from typing import Any, Dict, Optional
import httpx
from app.core.config import settings
from app.services.messaging.adapter import MessagingAdapter


class WhatsAppCloudAdapter(MessagingAdapter):
    """
    Adapter integrating with Meta WhatsApp Cloud API.
    """
    def __init__(self, token: str | None = None, phone_number_id: str | None = None):
        self.token = token or settings.WHATSAPP_API_TOKEN
        self.phone_number_id = phone_number_id or settings.WHATSAPP_PHONE_NUMBER_ID
        if not self.token or not self.phone_number_id:
            raise ValueError("WhatsApp Cloud token and workspace phone number ID must be configured")
        self.base_url = f"https://graph.facebook.com/v20.0/{self.phone_number_id}/messages"

    async def send_text_message(
        self,
        to_phone: str,
        message: str,
        workspace_id: str
    ) -> Dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": to_phone,
            "type": "text",
            "text": {"body": message}
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(self.base_url, headers=headers, json=payload, timeout=10.0)
            resp.raise_for_status()
            return resp.json()

    async def send_template_message(
        self,
        to_phone: str,
        template_name: str,
        parameters: Optional[Dict[str, Any]],
        workspace_id: str
    ) -> Dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": to_phone,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": "en_US"},
                "components": [{
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": str(value)}
                        for value in (parameters or {}).values()
                    ],
                }] if parameters else [],
            }
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(self.base_url, headers=headers, json=payload, timeout=10.0)
            resp.raise_for_status()
            return resp.json()
