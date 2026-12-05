from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_admin, require_admin_role
from app.models.models import AdminUser, AttendanceRecord, Employee, PayrollRun
from app.schemas.schemas import EmployeeCreate, EmployeeOut, EmployeeUpdate
from app.services.attendance_engine import recalculate_employee_range
from app.services.audit import log_audit
from app.services.payroll_engine import generate_or_refresh_payroll_run

router = APIRouter(prefix="/api/employees", tags=["Employees"])


@router.get("", response_model=list[EmployeeOut])
def list_employees(
    status: Optional[str] = Query(default=None),
    department: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    q = db.query(Employee)
    if status:
        q = q.filter(Employee.status == status)
    if department:
        q = q.filter(Employee.department == department)
    if search:
        like = f"%{search}%"
        q = q.filter(
            (Employee.name.ilike(like))
            | (Employee.employee_code.ilike(like))
            | (Employee.biometric_id.ilike(like))
        )
    return q.order_by(Employee.employee_code.asc()).all()


@router.post("", response_model=EmployeeOut)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_role),
):
    data = payload.model_dump()
    if not data.get("employee_code"):
        data["employee_code"] = f"M-{data['biometric_id']}"
    if db.query(Employee).filter(Employee.employee_code == data["employee_code"]).first():
        raise HTTPException(status_code=400, detail="Machine/Employee ID already exists")
    if db.query(Employee).filter(Employee.biometric_id == data["biometric_id"]).first():
        raise HTTPException(status_code=400, detail="Machine ID already assigned to another employee")

    emp = Employee(**data)
    db.add(emp)
    db.flush()
    log_audit(db, "CREATE_EMPLOYEE", "Employee", emp.id, data, admin.id, admin.username)
    db.commit()
    db.refresh(emp)
    return emp


@router.get("/{employee_id}", response_model=EmployeeOut)
def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    return emp


@router.put("/{employee_id}", response_model=EmployeeOut)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_role),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    updates = payload.model_dump(exclude_unset=True)
    if "biometric_id" in updates:
        dup = (
            db.query(Employee)
            .filter(Employee.biometric_id == updates["biometric_id"], Employee.id != employee_id)
            .first()
        )
        if dup:
            raise HTTPException(status_code=400, detail="Biometric ID already assigned to another employee")

    for k, v in updates.items():
        setattr(emp, k, v)

    log_audit(db, "UPDATE_EMPLOYEE", "Employee", emp.id, updates, admin.id, admin.username)
    db.commit()
    db.refresh(emp)

    # Recalculate existing attendance months & DRAFT payrolls when shift/exempt/salary changes
    att_months = {
        (r.attendance_date.year, r.attendance_date.month)
        for r in db.query(AttendanceRecord.attendance_date).filter(AttendanceRecord.employee_id == emp.id).all()
    }
    for y, m in att_months:
        import calendar
        last_d = calendar.monthrange(y, m)[1]
        recalculate_employee_range(db, emp, date(y, m, 1), date(y, m, last_d))
        draft = db.query(PayrollRun).filter(PayrollRun.year == y, PayrollRun.month == m, PayrollRun.status == "DRAFT").first()
        if draft:
            generate_or_refresh_payroll_run(db, y, m)

    return emp


@router.delete("/{employee_id}")
def delete_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_role),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    emp_name = emp.name
    emp_code = emp.employee_code
    db.delete(emp)
    log_audit(db, "DELETE_EMPLOYEE", "Employee", employee_id, {"name": emp_name, "code": emp_code}, admin.id, admin.username)
    db.commit()
    return {"message": f"Employee {emp_name} ({emp_code}) deleted"}
