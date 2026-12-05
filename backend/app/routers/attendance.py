import calendar
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_admin, require_admin_role
from app.models.models import (
    AdminUser,
    AttendanceCorrection,
    AttendanceRecord,
    Employee,
    Holiday,
    LeaveRecord,
    OvertimeApproval,
    PayrollRun,
)
from app.services.payroll_engine import generate_or_refresh_payroll_run
from app.schemas.schemas import (
    AttendanceCorrectionRequest,
    HolidayCreate,
    LeaveCreate,
    OvertimeDecision,
)
from app.services.attendance_engine import (
    apply_sandwich_rule,
    calculate_metrics_from_punches,
    get_or_create_payroll_rule,
    recalculate_employee_range,
    recalculate_month_for_all_employees,
)
from app.services.audit import log_audit

router = APIRouter(prefix="/api/attendance", tags=["Attendance"])


@router.get("")
def list_attendance(
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    employee_id: Optional[int] = Query(default=None),
    department: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    last_day = calendar.monthrange(year, month)[1]
    start_date = date(year, month, 1)
    end_date = date(year, month, last_day)

    q = (
        db.query(AttendanceRecord, Employee)
        .join(Employee, AttendanceRecord.employee_id == Employee.id)
        .filter(
            AttendanceRecord.attendance_date >= start_date,
            AttendanceRecord.attendance_date <= end_date,
        )
    )
    if employee_id:
        q = q.filter(AttendanceRecord.employee_id == employee_id)
    if department:
        q = q.filter(Employee.department == department)
    if status:
        q = q.filter(AttendanceRecord.status == status)

    rows = q.order_by(AttendanceRecord.attendance_date.asc(), Employee.employee_code.asc()).all()
    return [
        {
            "id": rec.id,
            "employee_id": rec.employee_id,
            "employee_code": emp.employee_code,
            "employee_name": emp.name,
            "department": emp.department,
            "designation": emp.designation,
            "attendance_date": rec.attendance_date,
            "checkin_time": rec.checkin_time,
            "checkout_time": rec.checkout_time,
            "punch_count": rec.punch_count,
            "expected_minutes": rec.expected_minutes,
            "actual_minutes": rec.actual_minutes,
            "late_minutes": rec.late_minutes,
            "early_departure_minutes": rec.early_departure_minutes,
            "overtime_minutes": rec.overtime_minutes,
            "shortfall_minutes": rec.shortfall_minutes,
            "approved_chutti": rec.approved_chutti,
            "status": rec.status,
            "is_weekly_off": rec.is_weekly_off,
            "is_sandwich_deducted": rec.is_sandwich_deducted,
            "is_disputed": rec.is_disputed,
            "is_manually_corrected": rec.is_manually_corrected,
            "is_sample": rec.is_sample,
            "notes": rec.notes,
        }
        for rec, emp in rows
    ]


@router.get("/employee/{employee_id}/summary")
def employee_monthly_summary(
    employee_id: int,
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    last_day = calendar.monthrange(year, month)[1]
    start_date = date(year, month, 1)
    end_date = date(year, month, last_day)

    records = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.attendance_date >= start_date,
            AttendanceRecord.attendance_date <= end_date,
        )
        .order_by(AttendanceRecord.attendance_date.asc())
        .all()
    )

    is_exempt = bool(getattr(emp, "exempt_ot_shortfall", False))
    present_days = sum(1 for r in records if r.status in ("PRESENT", "LATE", "OVERTIME", "CHUTTI_FULL"))
    absent_days = sum(1 for r in records if r.status in ("ABSENT", "SANDWICH_ABSENT"))
    sandwich_days = sum(1 for r in records if r.status == "SANDWICH_ABSENT")
    full_chutti_days = sum(1 for r in records if r.approved_chutti == "FULL_TIME" or r.status == "CHUTTI_FULL")
    half_chutti_days = sum(1 for r in records if r.approved_chutti == "HALF_TIME" or r.status == "CHUTTI_HALF")
    late_days = 0 if is_exempt else sum(1 for r in records if r.late_minutes > 0)
    overtime_days = 0 if is_exempt else sum(1 for r in records if r.overtime_minutes > 0)
    incomplete_days = sum(1 for r in records if r.status == "MISSING_PUNCH" or (not is_exempt and r.shortfall_minutes > 0))
    weekly_off_days = sum(1 for r in records if r.status == "WEEKLY_OFF")

    total_actual_min = sum(r.actual_minutes for r in records)
    total_expected_min = sum(r.expected_minutes for r in records if not r.is_weekly_off and r.status not in ("HOLIDAY", "LEAVE"))
    total_ot_min = 0 if is_exempt else sum(r.overtime_minutes for r in records)
    total_shortfall_min = 0 if is_exempt else sum(r.shortfall_minutes for r in records)

    return {
        "employee": {
            "id": emp.id,
            "biometric_id": emp.biometric_id,
            "name": emp.name,
            "monthly_salary": emp.monthly_salary,
            "daily_duty_hours": emp.daily_duty_hours,
            "expected_checkin": emp.expected_checkin,
            "expected_checkout": emp.expected_checkout,
            "weekly_off_day": emp.weekly_off_day,
            "exempt_ot_shortfall": is_exempt,
        },
        "summary": {
            "total_working_days": len([r for r in records if not r.is_weekly_off and r.status != "HOLIDAY"]),
            "present_days": present_days,
            "absent_days": absent_days,
            "sandwich_absent_days": sandwich_days,
            "full_time_chutti_days": full_chutti_days,
            "half_time_chutti_days": half_chutti_days,
            "late_arrival_days": late_days,
            "overtime_days": overtime_days,
            "incomplete_duty_days": incomplete_days,
            "weekly_off_days": weekly_off_days,
            "total_working_hours": round(total_actual_min / 60.0, 2),
            "total_expected_hours": round(total_expected_min / 60.0, 2),
            "total_overtime_minutes": total_ot_min,
            "total_shortfall_minutes": total_shortfall_min,
        },
        "records": [
            {
                "id": r.id,
                "attendance_date": r.attendance_date,
                "checkin_time": r.checkin_time,
                "checkout_time": r.checkout_time,
                "expected_minutes": r.expected_minutes,
                "actual_minutes": r.actual_minutes,
                "late_minutes": 0 if is_exempt else r.late_minutes,
                "overtime_minutes": 0 if is_exempt else r.overtime_minutes,
                "shortfall_minutes": 0 if is_exempt else r.shortfall_minutes,
                "approved_chutti": r.approved_chutti,
                "status": "PRESENT" if (is_exempt and r.status in ("LATE", "OVERTIME")) else r.status,
                "is_weekly_off": r.is_weekly_off,
                "is_sandwich_deducted": r.is_sandwich_deducted,
                "is_disputed": r.is_disputed,
                "is_manually_corrected": r.is_manually_corrected,
                "is_sample": r.is_sample,
                "notes": r.notes,
            }
            for r in records
        ],
    }


@router.post("/recalculate")
def trigger_recalculate(
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    recalculate_month_for_all_employees(db, year, month)
    log_audit(db, "RECALCULATE_MONTH", "AttendanceRecord", f"{year}-{month:02d}", None, admin.id, admin.username)
    db.commit()
    return {"message": f"Recalculated attendance for {year}-{month:02d}"}


@router.put("/{record_id}/correct")
def correct_attendance_record(
    record_id: int,
    payload: AttendanceCorrectionRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    rec = db.query(AttendanceRecord).filter(AttendanceRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Attendance record not found")

    emp = db.query(Employee).filter(Employee.id == rec.employee_id).first()
    rules = get_or_create_payroll_rule(db)

    correction = AttendanceCorrection(
        attendance_record_id=rec.id,
        old_checkin=rec.checkin_time,
        old_checkout=rec.checkout_time,
        new_checkin=payload.new_checkin if payload.new_checkin is not None else rec.checkin_time,
        new_checkout=payload.new_checkout if payload.new_checkout is not None else rec.checkout_time,
        old_status=rec.status,
        new_status=payload.new_status or rec.status,
        reason=payload.reason,
        corrected_by=admin.username,
    )
    db.add(correction)

    if payload.new_checkin is not None:
        rec.checkin_time = payload.new_checkin
    if payload.new_checkout is not None:
        rec.checkout_time = payload.new_checkout
    if payload.is_disputed is not None:
        rec.is_disputed = payload.is_disputed

    if payload.new_checkin is not None or payload.new_checkout is not None:
        metrics = calculate_metrics_from_punches(emp, rec.attendance_date, rec.checkin_time, rec.checkout_time, rules)
        rec.expected_minutes = metrics["expected_minutes"]
        rec.actual_minutes = metrics["actual_minutes"]
        rec.late_minutes = metrics["late_minutes"]
        rec.early_departure_minutes = metrics["early_departure_minutes"]
        rec.overtime_minutes = metrics["overtime_minutes"]
        rec.shortfall_minutes = metrics["shortfall_minutes"]
        rec.status = payload.new_status or metrics["status"]
    elif payload.new_status:
        rec.status = payload.new_status

    if payload.approved_chutti == "FULL_TIME":
        rec.approved_chutti = "FULL_TIME"
        rec.status = "CHUTTI_FULL"
        rec.shortfall_minutes = 0
    elif payload.approved_chutti == "HALF_TIME":
        rec.approved_chutti = "HALF_TIME"
        rec.status = "CHUTTI_HALF"
        rec.shortfall_minutes = 0
    elif payload.approved_chutti == "NONE":
        rec.approved_chutti = None

    rec.is_manually_corrected = True
    rec.notes = f"Corrected by {admin.username}: {payload.reason}"
    db.flush()

    # Re-apply sandwich rule around this date
    apply_sandwich_rule(db, emp, rec.attendance_date, rec.attendance_date, rules)
    log_audit(
        db,
        "CORRECT_ATTENDANCE",
        "AttendanceRecord",
        rec.id,
        {"employee": emp.name, "date": str(rec.attendance_date), "reason": payload.reason, "new_status": rec.status},
        admin.id,
        admin.username,
    )
    db.commit()
    db.refresh(rec)

    draft = (
        db.query(PayrollRun)
        .filter(
            PayrollRun.year == rec.attendance_date.year,
            PayrollRun.month == rec.attendance_date.month,
            PayrollRun.status == "DRAFT",
        )
        .first()
    )
    if draft:
        generate_or_refresh_payroll_run(db, rec.attendance_date.year, rec.attendance_date.month)

    return rec


# Holidays
@router.get("/holidays")
def list_holidays(db: Session = Depends(get_db), _: AdminUser = Depends(get_current_admin)):
    return db.query(Holiday).order_by(Holiday.holiday_date.asc()).all()


@router.post("/holidays")
def create_holiday(
    payload: HolidayCreate,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    if db.query(Holiday).filter(Holiday.holiday_date == payload.holiday_date).first():
        raise HTTPException(status_code=400, detail="Holiday already exists for this date")
    h = Holiday(**payload.model_dump())
    db.add(h)
    db.flush()
    log_audit(db, "CREATE_HOLIDAY", "Holiday", h.id, payload.model_dump(), admin.id, admin.username)
    db.commit()
    db.refresh(h)
    return h


# Leaves
@router.get("/leaves")
def list_leaves(
    employee_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    q = db.query(LeaveRecord, Employee).join(Employee, LeaveRecord.employee_id == Employee.id)
    if employee_id:
        q = q.filter(LeaveRecord.employee_id == employee_id)
    rows = q.order_by(LeaveRecord.start_date.desc()).all()
    return [
        {
            "id": lv.id,
            "employee_id": lv.employee_id,
            "employee_name": emp.name,
            "employee_code": emp.employee_code,
            "start_date": lv.start_date,
            "end_date": lv.end_date,
            "leave_type": lv.leave_type,
            "status": lv.status,
            "reason": lv.reason,
            "approved_by": lv.approved_by,
        }
        for lv, emp in rows
    ]


@router.post("/leaves")
def create_leave(
    payload: LeaveCreate,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    lv = LeaveRecord(**payload.model_dump(), approved_by=admin.username if payload.status == "APPROVED" else None)
    db.add(lv)
    db.flush()
    recalculate_employee_range(db, emp, payload.start_date, payload.end_date)
    log_audit(db, "CREATE_LEAVE", "LeaveRecord", lv.id, payload.model_dump(), admin.id, admin.username)
    db.commit()
    db.refresh(lv)
    return lv


# Overtime Approvals
@router.get("/overtime")
def list_overtime_approvals(
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    q = db.query(OvertimeApproval, Employee).join(Employee, OvertimeApproval.employee_id == Employee.id)
    if status:
        q = q.filter(OvertimeApproval.status == status)
    rows = q.order_by(OvertimeApproval.attendance_date.desc()).all()
    return [
        {
            "id": ot.id,
            "employee_id": ot.employee_id,
            "employee_name": emp.name,
            "employee_code": emp.employee_code,
            "attendance_date": ot.attendance_date,
            "overtime_minutes": ot.overtime_minutes,
            "approved_minutes": ot.approved_minutes,
            "status": ot.status,
            "approved_by": ot.approved_by,
            "notes": ot.notes,
        }
        for ot, emp in rows
    ]


@router.put("/overtime/{ot_id}")
def decide_overtime(
    ot_id: int,
    payload: OvertimeDecision,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    ot = db.query(OvertimeApproval).filter(OvertimeApproval.id == ot_id).first()
    if not ot:
        raise HTTPException(status_code=404, detail="Overtime record not found")
    ot.status = payload.status
    ot.approved_minutes = (
        payload.approved_minutes if payload.approved_minutes is not None else ot.overtime_minutes
    ) if payload.status == "APPROVED" else 0
    ot.approved_by = admin.username
    ot.notes = payload.notes
    log_audit(db, "OVERTIME_DECISION", "OvertimeApproval", ot.id, payload.model_dump(), admin.id, admin.username)
    db.commit()
    db.refresh(ot)
    return ot
