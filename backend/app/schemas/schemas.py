from datetime import date, datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


# Auth
class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    admin: dict[str, Any]


# Employee
class EmployeeBase(BaseModel):
    employee_code: Optional[str] = Field(default=None, max_length=32)
    biometric_id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=120)
    department: str = "General"
    designation: str = "Staff"
    monthly_salary: float = Field(..., ge=0)
    daily_duty_hours: float = Field(..., gt=0, le=24)
    expected_checkin: str = Field(default="10:00", pattern=r"^\d{2}:\d{2}$")
    expected_checkout: str = Field(default="18:00", pattern=r"^\d{2}:\d{2}$")
    weekly_off_day: int = Field(default=2, ge=0, le=6)
    free_paid_leaves_per_month: int = Field(default=0, ge=0, le=31)
    exempt_ot_shortfall: bool = False
    date_of_joining: date
    status: str = Field(default="Active")
    phone: Optional[str] = None


class EmployeeCreate(EmployeeBase):
    pass


class EmployeeUpdate(BaseModel):
    biometric_id: Optional[str] = None
    name: Optional[str] = None
    department: Optional[str] = None
    designation: Optional[str] = None
    monthly_salary: Optional[float] = Field(default=None, ge=0)
    daily_duty_hours: Optional[float] = Field(default=None, gt=0, le=24)
    expected_checkin: Optional[str] = None
    expected_checkout: Optional[str] = None
    weekly_off_day: Optional[int] = Field(default=None, ge=0, le=6)
    free_paid_leaves_per_month: Optional[int] = Field(default=None, ge=0, le=31)
    exempt_ot_shortfall: Optional[bool] = None
    date_of_joining: Optional[date] = None
    status: Optional[str] = None
    phone: Optional[str] = None


class EmployeeOut(EmployeeBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Attendance
class AttendanceCorrectionRequest(BaseModel):
    new_checkin: Optional[datetime] = None
    new_checkout: Optional[datetime] = None
    new_status: Optional[str] = None
    approved_chutti: Optional[str] = None  # FULL_TIME, HALF_TIME, or NONE
    is_disputed: Optional[bool] = None
    reason: str = Field(..., min_length=3)


class AttendanceRecordOut(BaseModel):
    id: int
    employee_id: int
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    department: Optional[str] = None
    attendance_date: date
    checkin_time: Optional[datetime] = None
    checkout_time: Optional[datetime] = None
    punch_count: int
    expected_minutes: int
    actual_minutes: int
    late_minutes: int
    early_departure_minutes: int
    overtime_minutes: int
    shortfall_minutes: int
    status: str
    is_weekly_off: bool
    is_sandwich_deducted: bool
    is_disputed: bool
    is_manually_corrected: bool
    is_sample: bool
    notes: Optional[str] = None

    class Config:
        from_attributes = True


# Leave & Holiday
class HolidayCreate(BaseModel):
    holiday_date: date
    name: str
    is_paid: bool = True


class LeaveCreate(BaseModel):
    employee_id: int
    start_date: date
    end_date: date
    leave_type: str = "PAID"
    status: str = "APPROVED"
    reason: Optional[str] = None


# Overtime
class OvertimeDecision(BaseModel):
    status: str = Field(..., pattern="^(APPROVED|REJECTED)$")
    approved_minutes: Optional[int] = Field(default=None, ge=0)
    notes: Optional[str] = None


# Payroll Rules
class PayrollRuleUpdate(BaseModel):
    grace_period_minutes: Optional[int] = Field(default=None, ge=0, le=120)
    overtime_grace_minutes: Optional[int] = Field(default=None, ge=0, le=120)
    half_day_threshold_pct: Optional[float] = Field(default=None, gt=0, le=100)
    deduction_mode: Optional[str] = None
    slab_minutes: Optional[int] = Field(default=None, gt=0)
    slab_amount: Optional[float] = Field(default=None, ge=0)
    overtime_slab_minutes: Optional[int] = Field(default=None, gt=0)
    overtime_slab_amount: Optional[float] = Field(default=None, ge=0)
    overtime_multiplier: Optional[float] = Field(default=None, ge=0)
    overtime_min_minutes: Optional[int] = Field(default=None, ge=0)
    require_overtime_approval: Optional[bool] = None
    sandwich_rule_enabled: Optional[bool] = None
    sandwich_mode: Optional[str] = None
    working_days_basis: Optional[str] = None
    fixed_month_days: Optional[int] = Field(default=None, ge=1, le=31)
    auto_deduct_missing_punch: Optional[bool] = None


class SalaryAdjustmentCreate(BaseModel):
    employee_id: int
    adjustment_date: Optional[date] = None
    year: Optional[int] = None
    month: Optional[int] = None
    adjustment_type: str = Field(..., pattern="^(BONUS|INCENTIVE|ADVANCE|DEDUCTION)$")
    amount: float = Field(..., gt=0)
    reason: str = Field(..., min_length=2)


class PayrollGenerateRequest(BaseModel):
    year: int
    month: int = Field(..., ge=1, le=12)
