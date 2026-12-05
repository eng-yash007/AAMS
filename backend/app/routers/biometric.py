import json
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_admin
from app.models.models import AdminUser, BiometricDevice, BiometricRawLog
from app.services.audit import log_audit
from app.services.biometric_importer import import_biometric_file, preview_biometric_file

router = APIRouter(prefix="/api/biometric", tags=["Biometric"])


@router.get("/devices")
def list_devices(db: Session = Depends(get_db), _: AdminUser = Depends(get_current_admin)):
    return db.query(BiometricDevice).all()


@router.post("/devices")
def create_device(
    name: str = Form(...),
    brand: str = Form("Generic / USB Export"),
    model: Optional[str] = Form(None),
    connection_type: str = Form("USB_CSV_EXCEL"),
    serial_number: Optional[str] = Form(None),
    notes: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    dev = BiometricDevice(
        name=name,
        brand=brand,
        model=model,
        connection_type=connection_type,
        serial_number=serial_number,
        notes=notes,
    )
    db.add(dev)
    db.flush()
    log_audit(db, "CREATE_DEVICE", "BiometricDevice", dev.id, {"name": name, "brand": brand}, admin.id, admin.username)
    db.commit()
    db.refresh(dev)
    return dev


@router.post("/preview")
async def preview_upload(
    file: UploadFile = File(...),
    _: AdminUser = Depends(get_current_admin),
):
    content = await file.read()
    try:
        return preview_biometric_file(content, file.filename or "upload.csv")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {e}")


@router.post("/import")
async def import_upload(
    file: UploadFile = File(...),
    mapping_json: Optional[str] = Form(None),
    device_id: Optional[int] = Form(None),
    auto_create_missing: bool = Form(True),
    clock_mode: str = Form("12HR_SHIFT_INFER"),
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    content = await file.read()
    mapping = json.loads(mapping_json) if mapping_json else None
    try:
        result = import_biometric_file(
            db,
            content,
            file.filename or "upload.csv",
            mapping=mapping,
            device_id=device_id,
            auto_create_missing=auto_create_missing,
            clock_mode=clock_mode,
        )
        log_audit(
            db,
            "BIOMETRIC_IMPORT",
            "BiometricRawLog",
            result["batch_id"],
            {"filename": file.filename, **result},
            admin.id,
            admin.username,
        )
        db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Import failed: {e}")


@router.get("/raw-logs")
def list_raw_logs(
    employee_id: Optional[int] = None,
    limit: int = 100,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    q = db.query(BiometricRawLog)
    if employee_id:
        q = q.filter(BiometricRawLog.employee_id == employee_id)
    return q.order_by(BiometricRawLog.punch_time.desc()).limit(limit).all()
