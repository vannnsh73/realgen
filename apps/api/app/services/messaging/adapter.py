from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class MessagingAdapter(ABC):
    @abstractmethod
    async def send_text_message(
        self,
        to_phone: str,
        message: str,
        workspace_id: str
    ) -> Dict[str, Any]:
        """Send a free-form WhatsApp text message within the 24h window."""
        pass

    @abstractmethod
    async def send_template_message(
        self,
        to_phone: str,
        template_name: str,
        parameters: Optional[Dict[str, Any]],
        workspace_id: str
    ) -> Dict[str, Any]:
        """Send a pre-approved WhatsApp template message."""
        pass
