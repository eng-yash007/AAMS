import json
from typing import Any, Optional
from sqlalchemy.orm import Session
from app.models.models import AuditLog


def log_audit(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    details: Optional[Any] = None,
    admin_id: Optional[int] = None,
    admin_username: str = "system",
):
    detail_str = json.dumps(details, default=str) if isinstance(details, (dict, list)) else (str(details) if details else None)
    entry = AuditLog(
        admin_id=admin_id,
        admin_username=admin_username,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=detail_str,
    )
    db.add(entry)
