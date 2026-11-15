from app.core.config import settings
from app.services.messaging.adapter import MessagingAdapter
from app.services.messaging.fake_adapter import fake_messaging_adapter
from app.services.messaging.whatsapp_cloud_adapter import WhatsAppCloudAdapter
from app.models.workspace import Workspace


def get_messaging_adapter(workspace: Workspace | None = None) -> MessagingAdapter:
    if settings.MESSAGING_PROVIDER.lower() == "whatsapp_cloud":
        phone_number_id = workspace.whatsapp_config.get("phone_number_id") if workspace else None
        return WhatsAppCloudAdapter(phone_number_id=phone_number_id)
    return fake_messaging_adapter
