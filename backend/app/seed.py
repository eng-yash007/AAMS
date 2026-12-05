from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.models import (
    AdminUser,
    BiometricDevice,
    PayrollRule,
    WeeklyOff,
)


def seed_initial_data(db: Session):
    # 1. Default Admin
    if not db.query(AdminUser).filter(AdminUser.username == "admin").first():
        admin = AdminUser(
            username="admin",
            full_name="System Administrator",
            email="admin@company.local",
            hashed_password=hash_password("admin123"),
            role="ADMIN",
            is_active=True,
        )
        db.add(admin)

    # 2. Default Payroll Rule (Salary / 30, ₹10/10m OT & Shortfall, Wednesday Sandwich Rule)
    if not db.query(PayrollRule).filter(PayrollRule.rule_name == "DEFAULT").first():
        rule = PayrollRule(
            rule_name="DEFAULT",
            grace_period_minutes=10,
            overtime_grace_minutes=15,
            half_day_threshold_pct=50.0,
            deduction_mode="SLAB_10_MIN",
            slab_minutes=10,
            slab_amount=10.0,
            overtime_slab_minutes=10,
            overtime_slab_amount=10.0,
            overtime_multiplier=1.0,
            overtime_min_minutes=10,
            require_overtime_approval=False,
            sandwich_rule_enabled=True,
            sandwich_mode="BOTH_ADJACENT",
            working_days_basis="FIXED_30_DAYS",
            fixed_month_days=30,
            auto_deduct_missing_punch=False,
        )
        db.add(rule)

    # 3. Default Weekly Off (Wednesday = 2)
    if not db.query(WeeklyOff).filter(WeeklyOff.day_of_week == 2).first():
        db.add(WeeklyOff(day_of_week=2, name="Wednesday", is_default=True))

    # 4. Default Biometric Device
    if not db.query(BiometricDevice).first():
        db.add(
            BiometricDevice(
                name="Main Gate Biometric Terminal",
                brand="USB / GLog TXT-CSV-Excel Export",
                model="Standard Biometric",
                connection_type="USB_CSV_EXCEL",
                notes="Weekly punch data extracted via USB / data cable as TXT, CSV, or Excel.",
            )
        )

    db.commit()
