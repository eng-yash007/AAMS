from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class AdminUser(Base):
    __tablename__ = "admin_users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, nullable=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(32), default="ADMIN", nullable=False)  # ADMIN, HR_MANAGER
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    admin_id = Column(Integer, ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True)
    admin_username = Column(String(64), nullable=False, default="system")
    action = Column(String(64), nullable=False, index=True)
    entity_type = Column(String(64), nullable=False, index=True)
    entity_id = Column(String(64), nullable=True)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)


class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    employee_code = Column(String(32), unique=True, nullable=False, index=True)
    biometric_id = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    department = Column(String(80), nullable=False, default="General")
    designation = Column(String(80), nullable=False, default="Staff")
    monthly_salary = Column(Float, nullable=False, default=0.0)
    daily_duty_hours = Column(Float, nullable=False, default=8.0)
    expected_checkin = Column(String(5), nullable=False, default="10:00")  # HH:MM
    expected_checkout = Column(String(5), nullable=False, default="18:00")  # HH:MM
    weekly_off_day = Column(Integer, nullable=False, default=2)  # 0=Mon, 1=Tue, 2=Wed, ... 6=Sun
    free_paid_leaves_per_month = Column(Integer, nullable=False, default=0)
    exempt_ot_shortfall = Column(Boolean, nullable=False, default=False)
    date_of_joining = Column(Date, nullable=False, default=date.today)
    status = Column(String(16), nullable=False, default="Active", index=True)  # Active / Inactive
    phone = Column(String(32), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    raw_logs = relationship("BiometricRawLog", back_populates="employee", cascade="all, delete-orphan")
    attendance_records = relationship("AttendanceRecord", back_populates="employee", cascade="all, delete-orphan")
    leave_records = relationship("LeaveRecord", back_populates="employee", cascade="all, delete-orphan")
    shifts = relationship("EmployeeShift", back_populates="employee", cascade="all, delete-orphan")


class EmployeeShift(Base):
    __tablename__ = "employee_shifts"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    shift_name = Column(String(64), nullable=False, default="Regular")
    expected_checkin = Column(String(5), nullable=False)
    expected_checkout = Column(String(5), nullable=False)
    daily_duty_hours = Column(Float, nullable=False)
    effective_from = Column(Date, nullable=False)
    effective_to = Column(Date, nullable=True)

    employee = relationship("Employee", back_populates="shifts")


class BiometricDevice(Base):
    __tablename__ = "biometric_devices"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    brand = Column(String(64), nullable=False, default="Generic / USB Export")
    model = Column(String(64), nullable=True)
    connection_type = Column(String(32), nullable=False, default="USB_CSV_EXCEL")  # USB_CSV_EXCEL, LAN_TCP, API
    ip_address = Column(String(64), nullable=True)
    port = Column(Integer, nullable=True)
    serial_number = Column(String(64), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    last_sync_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)


class BiometricRawLog(Base):
    __tablename__ = "biometric_raw_logs"
    __table_args__ = (
        UniqueConstraint("employee_id", "punch_time", name="uq_employee_punch_time"),
        Index("ix_raw_logs_emp_date", "employee_id", "punch_time"),
    )

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    device_id = Column(Integer, ForeignKey("biometric_devices.id", ondelete="SET NULL"), nullable=True)
    biometric_id_raw = Column(String(64), nullable=False)
    punch_time = Column(DateTime, nullable=False, index=True)
    punch_type = Column(String(16), nullable=True)  # IN, OUT, or None
    source = Column(String(32), nullable=False, default="CSV_UPLOAD")  # CSV_UPLOAD, MANUAL, SAMPLE
    import_batch_id = Column(String(64), nullable=True, index=True)
    is_sample = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    employee = relationship("Employee", back_populates="raw_logs")


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("employee_id", "attendance_date", name="uq_employee_attendance_date"),
        Index("ix_att_date_status", "attendance_date", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    attendance_date = Column(Date, nullable=False, index=True)
    checkin_time = Column(DateTime, nullable=True)
    checkout_time = Column(DateTime, nullable=True)
    punch_count = Column(Integer, default=0, nullable=False)

    expected_minutes = Column(Integer, default=480, nullable=False)
    actual_minutes = Column(Integer, default=0, nullable=False)
    late_minutes = Column(Integer, default=0, nullable=False)
    early_departure_minutes = Column(Integer, default=0, nullable=False)
    overtime_minutes = Column(Integer, default=0, nullable=False)
    shortfall_minutes = Column(Integer, default=0, nullable=False)

    # Status: PRESENT, ABSENT, LATE, OVERTIME, WEEKLY_OFF, SANDWICH_ABSENT, HOLIDAY, CHUTTI_FULL, CHUTTI_HALF, MISSING_PUNCH
    status = Column(String(32), nullable=False, default="ABSENT")
    approved_chutti = Column(String(16), nullable=True)  # None, FULL_TIME, HALF_TIME
    is_weekly_off = Column(Boolean, default=False, nullable=False)
    is_sandwich_deducted = Column(Boolean, default=False, nullable=False)
    is_disputed = Column(Boolean, default=False, nullable=False)
    is_manually_corrected = Column(Boolean, default=False, nullable=False)
    is_sample = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    employee = relationship("Employee", back_populates="attendance_records")
    corrections = relationship("AttendanceCorrection", back_populates="attendance_record", cascade="all, delete-orphan")


class AttendanceCorrection(Base):
    __tablename__ = "attendance_corrections"

    id = Column(Integer, primary_key=True, index=True)
    attendance_record_id = Column(Integer, ForeignKey("attendance_records.id", ondelete="CASCADE"), nullable=False)
    old_checkin = Column(DateTime, nullable=True)
    old_checkout = Column(DateTime, nullable=True)
    new_checkin = Column(DateTime, nullable=True)
    new_checkout = Column(DateTime, nullable=True)
    old_status = Column(String(32), nullable=True)
    new_status = Column(String(32), nullable=True)
    reason = Column(Text, nullable=False)
    corrected_by = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    attendance_record = relationship("AttendanceRecord", back_populates="corrections")


class Holiday(Base):
    __tablename__ = "holidays"

    id = Column(Integer, primary_key=True, index=True)
    holiday_date = Column(Date, unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    is_paid = Column(Boolean, default=True, nullable=False)


class WeeklyOff(Base):
    __tablename__ = "weekly_offs"

    id = Column(Integer, primary_key=True, index=True)
    day_of_week = Column(Integer, nullable=False, unique=True)  # 0=Mon ... 2=Wed ... 6=Sun
    name = Column(String(32), nullable=False)
    is_default = Column(Boolean, default=False, nullable=False)


class LeaveRecord(Base):
    __tablename__ = "leave_records"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    start_date = Column(Date, nullable=False, index=True)
    end_date = Column(Date, nullable=False, index=True)
    leave_type = Column(String(32), nullable=False, default="PAID")  # PAID, UNPAID, SICK, CASUAL
    status = Column(String(24), nullable=False, default="APPROVED")  # PENDING, APPROVED, REJECTED
    reason = Column(Text, nullable=True)
    approved_by = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    employee = relationship("Employee", back_populates="leave_records")


class OvertimeApproval(Base):
    __tablename__ = "overtime_approvals"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    attendance_date = Column(Date, nullable=False, index=True)
    overtime_minutes = Column(Integer, nullable=False, default=0)
    status = Column(String(24), nullable=False, default="PENDING")  # PENDING, APPROVED, REJECTED
    approved_minutes = Column(Integer, nullable=False, default=0)
    approved_by = Column(String(64), nullable=True)
    notes = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class PayrollRule(Base):
    __tablename__ = "payroll_rules"

    id = Column(Integer, primary_key=True, index=True)
    rule_name = Column(String(64), unique=True, nullable=False, default="DEFAULT")
    grace_period_minutes = Column(Integer, default=10, nullable=False)
    overtime_grace_minutes = Column(Integer, default=15, nullable=False)
    half_day_threshold_pct = Column(Float, default=50.0, nullable=False)
    deduction_mode = Column(String(32), default="SLAB_10_MIN", nullable=False)  # SLAB_10_MIN or PRO_RATA_HOURLY
    slab_minutes = Column(Integer, default=10, nullable=False)
    slab_amount = Column(Float, default=10.0, nullable=False)  # ₹10 per 10 mins shortfall
    overtime_slab_minutes = Column(Integer, default=10, nullable=False)
    overtime_slab_amount = Column(Float, default=10.0, nullable=False)  # ₹10 per 10 mins overtime
    overtime_multiplier = Column(Float, default=1.0, nullable=False)
    overtime_min_minutes = Column(Integer, default=10, nullable=False)
    require_overtime_approval = Column(Boolean, default=False, nullable=False)
    sandwich_rule_enabled = Column(Boolean, default=True, nullable=False)
    sandwich_mode = Column(String(32), default="BOTH_ADJACENT", nullable=False)  # BOTH_ADJACENT or ANY_ADJACENT
    working_days_basis = Column(String(32), default="FIXED_30_DAYS", nullable=False)  # FIXED_30_DAYS or CALENDAR_DAYS
    fixed_month_days = Column(Integer, default=30, nullable=False)
    auto_deduct_missing_punch = Column(Boolean, default=False, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class PayrollRun(Base):
    __tablename__ = "payroll_runs"
    __table_args__ = (UniqueConstraint("year", "month", name="uq_payroll_year_month"),)

    id = Column(Integer, primary_key=True, index=True)
    year = Column(Integer, nullable=False, index=True)
    month = Column(Integer, nullable=False, index=True)
    status = Column(String(24), nullable=False, default="DRAFT")  # DRAFT, FINALIZED
    total_gross = Column(Float, default=0.0, nullable=False)
    total_deductions = Column(Float, default=0.0, nullable=False)
    total_overtime = Column(Float, default=0.0, nullable=False)
    total_net_payable = Column(Float, default=0.0, nullable=False)
    finalized_by = Column(String(64), nullable=True)
    finalized_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    items = relationship("PayrollItem", back_populates="payroll_run", cascade="all, delete-orphan")


class PayrollItem(Base):
    __tablename__ = "payroll_items"

    id = Column(Integer, primary_key=True, index=True)
    payroll_run_id = Column(Integer, ForeignKey("payroll_runs.id", ondelete="CASCADE"), nullable=False)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)

    monthly_basic_salary = Column(Float, nullable=False)
    payable_working_days = Column(Integer, nullable=False)
    present_days = Column(Integer, default=0, nullable=False)
    weekly_off_paid_days = Column(Integer, default=0, nullable=False)
    sandwich_absent_days = Column(Integer, default=0, nullable=False)
    absent_days = Column(Integer, default=0, nullable=False)
    half_days = Column(Integer, default=0, nullable=False)
    approved_leave_days = Column(Integer, default=0, nullable=False)
    late_days = Column(Integer, default=0, nullable=False)
    early_departure_days = Column(Integer, default=0, nullable=False)

    expected_hours = Column(Float, default=0.0, nullable=False)
    actual_hours = Column(Float, default=0.0, nullable=False)
    shortfall_hours = Column(Float, default=0.0, nullable=False)
    deductible_shortfall_minutes = Column(Integer, default=0, nullable=False)
    approved_overtime_minutes = Column(Integer, default=0, nullable=False)
    approved_overtime_hours = Column(Float, default=0.0, nullable=False)
    full_time_chutti_days = Column(Integer, default=0, nullable=False)
    half_time_chutti_days = Column(Integer, default=0, nullable=False)
    net_ot_shortfall_adjustment = Column(Float, default=0.0, nullable=False)

    per_day_salary = Column(Float, default=0.0, nullable=False)
    per_hour_rate = Column(Float, default=0.0, nullable=False)
    absence_deduction = Column(Float, default=0.0, nullable=False)
    shortfall_deduction = Column(Float, default=0.0, nullable=False)
    overtime_earnings = Column(Float, default=0.0, nullable=False)
    bonus_incentives = Column(Float, default=0.0, nullable=False)
    advances_other_deductions = Column(Float, default=0.0, nullable=False)
    net_payable_salary = Column(Float, default=0.0, nullable=False)
    calculation_breakdown = Column(Text, nullable=True)  # JSON transparent trace

    payroll_run = relationship("PayrollRun", back_populates="items")
    employee = relationship("Employee")


class SalaryAdjustment(Base):
    __tablename__ = "salary_adjustments"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    adjustment_date = Column(Date, nullable=False, default=date.today, index=True)
    year = Column(Integer, nullable=False, index=True)
    month = Column(Integer, nullable=False, index=True)
    adjustment_type = Column(String(24), nullable=False)  # BONUS, INCENTIVE, ADVANCE, DEDUCTION
    amount = Column(Float, nullable=False)
    reason = Column(Text, nullable=False)
    created_by = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
