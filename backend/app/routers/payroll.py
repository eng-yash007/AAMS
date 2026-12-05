import json
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_admin, require_admin_role
from app.models.models import AdminUser, Employee, PayrollItem, PayrollRun, SalaryAdjustment
from app.schemas.schemas import PayrollGenerateRequest, PayrollRuleUpdate, SalaryAdjustmentCreate
from app.services.attendance_engine import get_or_create_payroll_rule
from app.services.audit import log_audit
from app.services.payroll_engine import finalize_payroll_run, generate_or_refresh_payroll_run

router = APIRouter(prefix="/api/payroll", tags=["Payroll"])


@router.get("/rules")
def get_rules(db: Session = Depends(get_db), _: AdminUser = Depends(get_current_admin)):
    return get_or_create_payroll_rule(db)


@router.put("/rules")
def update_rules(
    payload: PayrollRuleUpdate,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_role),
):
    rule = get_or_create_payroll_rule(db)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(rule, k, v)
    log_audit(db, "UPDATE_PAYROLL_RULES", "PayrollRule", rule.id, updates, admin.id, admin.username)
    db.commit()
    db.refresh(rule)
    return rule


@router.get("/adjustments")
def list_adjustments(
    year: Optional[int] = None,
    month: Optional[int] = None,
    employee_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    q = db.query(SalaryAdjustment, Employee).join(Employee, SalaryAdjustment.employee_id == Employee.id)
    if year:
        q = q.filter(SalaryAdjustment.year == year)
    if month:
        q = q.filter(SalaryAdjustment.month == month)
    if employee_id:
        q = q.filter(SalaryAdjustment.employee_id == employee_id)
    rows = q.order_by(SalaryAdjustment.adjustment_date.desc(), SalaryAdjustment.created_at.desc()).all()
    return [
        {
            "id": adj.id,
            "employee_id": adj.employee_id,
            "employee_name": emp.name,
            "biometric_id": emp.biometric_id,
            "adjustment_date": adj.adjustment_date,
            "year": adj.year,
            "month": adj.month,
            "adjustment_type": adj.adjustment_type,
            "amount": adj.amount,
            "reason": adj.reason,
            "created_by": adj.created_by,
            "created_at": adj.created_at,
        }
        for adj, emp in rows
    ]


@router.post("/adjustments")
def create_adjustment(
    payload: SalaryAdjustmentCreate,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_role),
):
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    adj_date = payload.adjustment_date or date.today()
    yr = payload.year or adj_date.year
    mo = payload.month or adj_date.month
    adj = SalaryAdjustment(
        employee_id=payload.employee_id,
        adjustment_date=adj_date,
        year=yr,
        month=mo,
        adjustment_type=payload.adjustment_type,
        amount=payload.amount,
        reason=payload.reason,
        created_by=admin.username,
    )
    db.add(adj)
    db.flush()
    log_audit(db, "CREATE_SALARY_ADJUSTMENT", "SalaryAdjustment", adj.id, payload.model_dump(), admin.id, admin.username)
    db.commit()
    db.refresh(adj)

    draft = db.query(PayrollRun).filter(PayrollRun.year == yr, PayrollRun.month == mo, PayrollRun.status == "DRAFT").first()
    if draft:
        generate_or_refresh_payroll_run(db, yr, mo)
    return adj


@router.delete("/adjustments/{adj_id}")
def delete_adjustment(
    adj_id: int,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_role),
):
    adj = db.query(SalaryAdjustment).filter(SalaryAdjustment.id == adj_id).first()
    if not adj:
        raise HTTPException(status_code=404, detail="Adjustment not found")
    yr, mo = adj.year, adj.month
    db.delete(adj)
    log_audit(db, "DELETE_SALARY_ADJUSTMENT", "SalaryAdjustment", adj_id, {"year": yr, "month": mo}, admin.id, admin.username)
    db.commit()

    draft = db.query(PayrollRun).filter(PayrollRun.year == yr, PayrollRun.month == mo, PayrollRun.status == "DRAFT").first()
    if draft:
        generate_or_refresh_payroll_run(db, yr, mo)
    return {"message": "Adjustment deleted"}


@router.post("/generate")
def generate_payroll(
    payload: PayrollGenerateRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_role),
):
    try:
        run = generate_or_refresh_payroll_run(db, payload.year, payload.month)
        log_audit(
            db,
            "GENERATE_PAYROLL",
            "PayrollRun",
            run.id,
            {"year": payload.year, "month": payload.month, "total_net_payable": run.total_net_payable},
            admin.id,
            admin.username,
        )
        db.commit()
        return {"id": run.id, "year": run.year, "month": run.month, "status": run.status}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("")
def get_payroll_run(
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    run = db.query(PayrollRun).filter(PayrollRun.year == year, PayrollRun.month == month).first()
    if not run:
        return None

    rows = (
        db.query(PayrollItem, Employee)
        .join(Employee, PayrollItem.employee_id == Employee.id)
        .filter(PayrollItem.payroll_run_id == run.id)
        .order_by(Employee.employee_code.asc())
        .all()
    )
    items = []
    for item, emp in rows:
        items.append(
            {
                "id": item.id,
                "employee_id": emp.id,
                "biometric_id": emp.biometric_id,
                "employee_name": emp.name,
                "daily_duty_hours": emp.daily_duty_hours,
                "monthly_basic_salary": item.monthly_basic_salary,
                "payable_working_days": item.payable_working_days,
                "present_days": item.present_days,
                "weekly_off_paid_days": item.weekly_off_paid_days,
                "sandwich_absent_days": item.sandwich_absent_days,
                "absent_days": item.absent_days,
                "full_time_chutti_days": item.full_time_chutti_days,
                "half_time_chutti_days": item.half_time_chutti_days,
                "late_days": item.late_days,
                "expected_hours": item.expected_hours,
                "actual_hours": item.actual_hours,
                "shortfall_hours": item.shortfall_hours,
                "deductible_shortfall_minutes": item.deductible_shortfall_minutes,
                "approved_overtime_minutes": item.approved_overtime_minutes,
                "approved_overtime_hours": item.approved_overtime_hours,
                "net_ot_shortfall_adjustment": item.net_ot_shortfall_adjustment,
                "per_day_salary": item.per_day_salary,
                "per_hour_rate": item.per_hour_rate,
                "absence_deduction": item.absence_deduction,
                "shortfall_deduction": item.shortfall_deduction,
                "overtime_earnings": item.overtime_earnings,
                "bonus_incentives": item.bonus_incentives,
                "advances_other_deductions": item.advances_other_deductions,
                "net_payable_salary": item.net_payable_salary,
                "calculation_breakdown": json.loads(item.calculation_breakdown or "{}"),
            }
        )

    return {
        "id": run.id,
        "year": run.year,
        "month": run.month,
        "status": run.status,
        "total_gross": run.total_gross,
        "total_deductions": run.total_deductions,
        "total_overtime": run.total_overtime,
        "total_net_payable": run.total_net_payable,
        "finalized_by": run.finalized_by,
        "finalized_at": run.finalized_at,
        "items": items,
    }


@router.post("/{run_id}/finalize")
def finalize_payroll(
    run_id: int,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_role),
):
    run = db.query(PayrollRun).filter(PayrollRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Payroll run not found")
    if run.status == "FINALIZED":
        raise HTTPException(status_code=400, detail="Payroll is already finalized")

    finalize_payroll_run(db, run, admin.username)
    log_audit(db, "FINALIZE_PAYROLL", "PayrollRun", run.id, {"year": run.year, "month": run.month}, admin.id, admin.username)
    db.commit()
    return {"message": f"Payroll for {run.year}-{run.month:02d} finalized", "status": run.status}
