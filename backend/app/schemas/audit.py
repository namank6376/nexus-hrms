import uuid
from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict


class AuditLogOut(BaseModel):
    id: uuid.UUID
    organization_id: Optional[uuid.UUID]
    actor_user_id: Optional[uuid.UUID]
    actor_email: Optional[str]
    request_id: Optional[str]
    event_type: str
    module: str
    resource_type: str
    resource_id: Optional[str]
    action: str
    outcome: str
    ip_address: Optional[str]
    before_state: Optional[Dict[str, Any]]
    after_state: Optional[Dict[str, Any]]
    extra_metadata: Dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
