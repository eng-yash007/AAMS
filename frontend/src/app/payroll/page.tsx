"use client";

import React, { useEffect, useState } from "react";
import { Calculator, Download, Lock, Plus, Eye, Trash2, X } from "lucide-react";
import { apiDownload, apiFetch } from "@/lib/api";
import { useActivePeriod } from "@/lib/period";
import { ModalMotion } from "@/components/ui/MotionPrimitives";

export default function PayrollPage() {
  const { year, month, setYear, setMonth, ready } = useActivePeriod();
  const [run, setRun] = useState<any>(null);
  const [employees, setEmployees] = useState<any[]>([]);
  const [adjustments, setAdjustments] = useState<any[]>([]);
  const [selectedSlip, setSelectedSlip] = useState<any>(null);
  const [showAdjModal, setShowAdjModal] = useState(false);
  const [adjForm, setAdjForm] = useState({
    employee_id: "",
    adjustment_date: new Date().toISOString().slice(0, 10),
    adjustment_type: "ADVANCE",
    amount: "",
    reason: "",
  });
  const [loading, setLoading] = useState(false);

  const loadPayroll = () => {
    apiFetch(`/api/payroll?year=${year}&month=${month}`).then(setRun).catch(console.error);
    apiFetch<any[]>(`/api/payroll/adjustments?year=${year}&month=${month}`).then(setAdjustments).catch(console.error);
    apiFetch<any[]>("/api/employees").then(setEmployees).catch(console.error);
  };

  useEffect(() => {
    if (!ready) return;
    loadPayroll();
  }, [year, month, ready]);

  const handleGenerate = async () => {
    setLoading(true);
    try {
      await apiFetch("/api/payroll/generate", {
        method: "POST",
        body: JSON.stringify({ year, month }),
      });
      loadPayroll();
    } catch (e: any) {
      alert(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleFinalize = async () => {
    if (!run) return;
    if (!confirm(`Finalize and lock payroll for ${month}/${year}? This cannot be undone.`)) return;
    await apiFetch(`/api/payroll/${run.id}/finalize`, { method: "POST" });
    loadPayroll();
  };

  const handleAddAdj = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/payroll/adjustments", {
      method: "POST",
      body: JSON.stringify({
        employee_id: Number(adjForm.employee_id),
        adjustment_date: adjForm.adjustment_date,
        year,
        month,
        adjustment_type: adjForm.adjustment_type,
        amount: Number(adjForm.amount),
        reason: adjForm.reason,
      }),
    });
    setShowAdjModal(false);
    setAdjForm({
      employee_id: "",
      adjustment_date: new Date().toISOString().slice(0, 10),
      adjustment_type: "ADVANCE",
      amount: "",
      reason: "",
    });
    loadPayroll();
  };

  const handleDeleteAdj = async (id: number) => {
    if (!confirm("Delete this advance/bonus entry?")) return;
    await apiFetch(`/api/payroll/adjustments/${id}`, { method: "DELETE" });
    loadPayroll();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Salary & Payroll</h1>
          <p className="text-sm text-slate-500">
            Salary ÷ 30 days · Overtime +₹10/10m · Shortfall -₹10/10m · Wednesday Sandwich Rule
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={month}
            onChange={(e) => setMonth(Number(e.target.value))}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm font-medium"
          >
            {Array.from({ length: 12 }, (_, i) => (
              <option key={i + 1} value={i + 1}>
                {new Date(2000, i, 1).toLocaleString("en", { month: "long" })}
              </option>
            ))}
          </select>
          <select
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm font-medium"
          >
            {[2024, 2025, 2026, 2027].map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>

          <button
            onClick={() => setShowAdjModal(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-sm font-semibold text-slate-700"
          >
            <Plus className="h-4 w-4" /> Bonus / Advance
          </button>

          {(!run || run.status !== "FINALIZED") && (
            <button
              onClick={handleGenerate}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
            >
              <Calculator className="h-4 w-4" /> {run ? "Recalculate" : "Generate Payroll"}
            </button>
          )}

          {run && run.status === "DRAFT" && (
            <button
              onClick={handleFinalize}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold"
            >
              <Lock className="h-4 w-4" /> Finalize & Lock
            </button>
          )}
        </div>
      </div>

      {!run ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center shadow-sm">
          <Calculator className="h-10 w-10 text-indigo-500 mx-auto mb-3" />
          <h2 className="text-base font-bold text-slate-900">No Payroll Generated for {month}/{year}</h2>
          <p className="text-sm text-slate-500 mt-1 mb-4">
            Click &quot;Generate Payroll&quot; to compute salaries for all staff.
          </p>
          <button
            onClick={handleGenerate}
            className="px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold"
          >
            Generate Payroll Now
          </button>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs font-semibold text-slate-500 uppercase">Status</div>
              <div className="mt-1">
                <span
                  className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-bold ${
                    run.status === "FINALIZED" ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"
                  }`}
                >
                  {run.status}
                </span>
              </div>
            </div>
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs font-semibold text-slate-500 uppercase">Total Basic</div>
              <div className="mt-1 text-xl font-bold text-slate-900">₹{run.total_gross.toLocaleString("en-IN")}</div>
            </div>
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs font-semibold text-slate-500 uppercase">Total Deductions</div>
              <div className="mt-1 text-xl font-bold text-rose-600">- ₹{run.total_deductions.toLocaleString("en-IN")}</div>
            </div>
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs font-semibold text-slate-500 uppercase">Total Payable Salary</div>
              <div className="mt-1 text-xl font-bold text-emerald-700">₹{run.total_net_payable.toLocaleString("en-IN")}</div>
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 text-slate-600 font-semibold uppercase border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Staff (Machine ID)</th>
                    <th className="px-4 py-3">Basic Salary</th>
                    <th className="px-4 py-3">Present / Off / Absent</th>
                    <th className="px-4 py-3">Earned (Paid Days)</th>
                    <th className="px-4 py-3">OT (mins)</th>
                    <th className="px-4 py-3">Shortfall (mins)</th>
                    <th className="px-4 py-3">OT − Shortfall</th>
                    <th className="px-4 py-3">Total Payable</th>
                    <th className="px-4 py-3 text-right">Slip</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {run.items.map((item: any) => {
                    const netOtSf = item.net_ot_shortfall_adjustment ?? item.overtime_earnings - item.shortfall_deduction;
                    return (
                      <tr key={item.id} className="hover:bg-slate-50/70">
                        <td className="px-4 py-3">
                          <div className="font-semibold text-slate-900">{item.employee_name}</div>
                          <div className="text-[11px] text-slate-500">Machine ID: {item.biometric_id}</div>
                        </td>
                        <td className="px-4 py-3 font-medium">₹{item.monthly_basic_salary.toLocaleString("en-IN")}</td>
                        <td className="px-4 py-3">
                          {item.present_days}P · {item.weekly_off_paid_days}W ·{" "}
                          <span className="text-rose-600 font-semibold">
                            {item.absent_days + item.sandwich_absent_days}A
                          </span>
                          {item.half_time_chutti_days > 0 && (
                            <span className="ml-1 text-orange-600">· {item.half_time_chutti_days}H</span>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium text-slate-900">
                            ₹{(item.calculation_breakdown?.earned_base_salary ?? item.monthly_basic_salary).toLocaleString("en-IN")}
                          </div>
                          <div className="text-[10px] text-slate-500">
                            {item.calculation_breakdown?.paid_days ?? item.payable_working_days} / {item.payable_working_days} days
                          </div>
                        </td>
                        <td className="px-4 py-3 text-blue-600 font-semibold">
                          {item.approved_overtime_minutes}m
                        </td>
                        <td className="px-4 py-3 text-orange-600 font-semibold">
                          {item.deductible_shortfall_minutes}m
                        </td>
                        <td className={`px-4 py-3 font-semibold ${netOtSf >= 0 ? "text-emerald-700" : "text-rose-600"}`}>
                          {netOtSf >= 0 ? `+ ₹${netOtSf}` : `- ₹${Math.abs(netOtSf)}`}
                          <div className="text-[10px] text-slate-400">
                            Net {item.approved_overtime_minutes - item.deductible_shortfall_minutes}m
                          </div>
                        </td>
                        <td className={`px-4 py-3 font-bold text-sm ${item.net_payable_salary < 0 ? "text-rose-600" : "text-slate-900"}`}>
                          {item.net_payable_salary < 0
                            ? `- ₹${Math.abs(item.net_payable_salary).toLocaleString("en-IN")}`
                            : `₹${item.net_payable_salary.toLocaleString("en-IN")}`}
                          {item.net_payable_salary < 0 && (
                            <div className="text-[10px] font-normal text-rose-500">
                              Carry-forward to next month
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3 text-right space-x-1">
                          <button
                            onClick={() => setSelectedSlip(item)}
                            title="View Breakdown"
                            className="p-1.5 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50"
                          >
                            <Eye className="h-4 w-4" />
                          </button>
                          <button
                            onClick={() =>
                              apiDownload(
                                `/api/reports/salary-slip/${item.employee_id}/pdf?year=${year}&month=${month}`,
                                `salary_slip_${item.biometric_id}_${year}_${month}.pdf`
                              )
                            }
                            title="Download PDF"
                            className="p-1.5 rounded-lg text-slate-500 hover:text-emerald-600 hover:bg-emerald-50"
                          >
                            <Download className="h-4 w-4" />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Advances & Bonuses Ledger */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="p-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h2 className="text-sm font-bold text-slate-900">Salary Advances & Bonuses Ledger (With Date)</h2>
                <p className="text-xs text-slate-500">Exact record of when each advance or bonus was given</p>
              </div>
              <button
                onClick={() => setShowAdjModal(true)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-indigo-50 text-indigo-700 text-xs font-semibold hover:bg-indigo-100"
              >
                <Plus className="h-3.5 w-3.5" /> Add Entry
              </button>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 text-slate-600 font-semibold uppercase border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Staff</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Reason</th>
                    <th className="px-4 py-3">Amount</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {adjustments.map((adj) => (
                    <tr key={adj.id}>
                      <td className="px-4 py-2.5 font-medium text-slate-900">{adj.adjustment_date}</td>
                      <td className="px-4 py-2.5 font-semibold">{adj.employee_name}</td>
                      <td className="px-4 py-2.5">
                        <span
                          className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                            adj.adjustment_type === "ADVANCE" || adj.adjustment_type === "DEDUCTION"
                              ? "bg-rose-100 text-rose-700"
                              : "bg-emerald-100 text-emerald-700"
                          }`}
                        >
                          {adj.adjustment_type}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 text-slate-600">{adj.reason}</td>
                      <td className="px-4 py-2.5 font-bold">
                        {adj.adjustment_type === "ADVANCE" || adj.adjustment_type === "DEDUCTION" ? "- " : "+ "}₹
                        {adj.amount.toLocaleString("en-IN")}
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        {run.status !== "FINALIZED" && (
                          <button
                            onClick={() => handleDeleteAdj(adj.id)}
                            className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                  {adjustments.length === 0 && (
                    <tr>
                      <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                        No salary advances or bonuses recorded for this month.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* Salary Statement Modal */}
      <ModalMotion open={!!selectedSlip} onClose={() => setSelectedSlip(null)}>
        {selectedSlip && (
          <div>
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-lg font-bold text-slate-900">
                  Mama Murliwala — {selectedSlip.employee_name}
                </h2>
                <p className="text-xs text-slate-500">
                  Machine ID: {selectedSlip.biometric_id} · {month}/{year} · Per-Day: ₹{selectedSlip.per_day_salary} (÷
                  {selectedSlip.payable_working_days} days)
                </p>
              </div>
              <button onClick={() => setSelectedSlip(null)} className="text-slate-400 hover:text-slate-600">
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="space-y-2.5 text-sm border-t border-b border-slate-100 py-4">
              <div className="flex justify-between">
                <span className="text-slate-600">Monthly Basic Salary</span>
                <span className="font-semibold">₹{selectedSlip.monthly_basic_salary.toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">
                  Earned Salary ({selectedSlip.calculation_breakdown?.paid_days ?? selectedSlip.payable_working_days} /{" "}
                  {selectedSlip.payable_working_days} paid days)
                </span>
                <span className="font-semibold text-slate-900">
                  ₹{(selectedSlip.calculation_breakdown?.earned_base_salary ?? selectedSlip.monthly_basic_salary).toLocaleString("en-IN")}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">Overtime ({selectedSlip.approved_overtime_minutes} mins)</span>
                <span className="text-blue-600 font-semibold">+ ₹{selectedSlip.overtime_earnings.toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">Shortfall ({selectedSlip.deductible_shortfall_minutes} mins)</span>
                <span className="text-orange-600 font-semibold">- ₹{selectedSlip.shortfall_deduction.toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between bg-slate-50 px-2 py-1.5 rounded-lg">
                <span className="font-medium text-slate-700">Net Overtime − Shortfall</span>
                <span className="font-bold">
                  {(selectedSlip.net_ot_shortfall_adjustment ?? 0) >= 0
                    ? `+ ₹${selectedSlip.net_ot_shortfall_adjustment}`
                    : `- ₹${Math.abs(selectedSlip.net_ot_shortfall_adjustment)}`}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">
                  Absence & Half-Chutti ({selectedSlip.absent_days + selectedSlip.sandwich_absent_days}A,{" "}
                  {selectedSlip.half_time_chutti_days}H)
                </span>
                <span className="text-rose-600 font-semibold">- ₹{selectedSlip.absence_deduction.toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">Bonuses & Incentives</span>
                <span className="text-emerald-600 font-semibold">+ ₹{selectedSlip.bonus_incentives.toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">Advances & Other Deductions</span>
                <span className="text-rose-600 font-semibold">
                  - ₹{selectedSlip.advances_other_deductions.toLocaleString("en-IN")}
                </span>
              </div>
              {(selectedSlip.calculation_breakdown?.carry_forward_advance ?? 0) > 0 && (
                <div className="flex justify-between">
                  <span className="text-slate-600">Previous Month Advance Balance</span>
                  <span className="text-rose-600 font-semibold">
                    - ₹{selectedSlip.calculation_breakdown.carry_forward_advance.toLocaleString("en-IN")}
                  </span>
                </div>
              )}
              {selectedSlip.calculation_breakdown?.adjustments_list?.length > 0 && (
                <div className="bg-slate-50 rounded-xl p-2.5 space-y-1 text-xs">
                  <div className="font-semibold text-slate-700">Dated Advances / Bonuses:</div>
                  {selectedSlip.calculation_breakdown.adjustments_list.map((a: any) => (
                    <div key={a.id} className="flex justify-between text-slate-600">
                      <span>
                        {a.date} · {a.type} ({a.reason})
                      </span>
                      <span className="font-semibold">
                        {a.type === "ADVANCE" || a.type === "DEDUCTION" ? "-" : "+"}₹{a.amount.toLocaleString("en-IN")}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="flex justify-between items-center pt-4">
              <span className="text-base font-bold text-slate-900">Total Payable Salary</span>
              <span className={`text-2xl font-bold ${selectedSlip.net_payable_salary < 0 ? "text-rose-600" : "text-emerald-700"}`}>
                {selectedSlip.net_payable_salary < 0
                  ? `- ₹${Math.abs(selectedSlip.net_payable_salary).toLocaleString("en-IN")}`
                  : `₹${selectedSlip.net_payable_salary.toLocaleString("en-IN")}`}
              </span>
            </div>
          </div>
        )}
      </ModalMotion>

      {/* Adjustment Modal */}
      <ModalMotion open={showAdjModal} onClose={() => setShowAdjModal(false)} maxWidth="max-w-md">
        <h2 className="text-lg font-bold text-slate-900 mb-4">Add Bonus / Advance</h2>
            <form onSubmit={handleAddAdj} className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Staff</label>
                <select
                  value={adjForm.employee_id}
                  onChange={(e) => setAdjForm({ ...adjForm, employee_id: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                >
                  <option value="">Select Staff</option>
                  {employees.map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.name} (Machine ID: {e.biometric_id})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Date *</label>
                <input
                  type="date"
                  value={adjForm.adjustment_date}
                  onChange={(e) => setAdjForm({ ...adjForm, adjustment_date: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Type</label>
                <select
                  value={adjForm.adjustment_type}
                  onChange={(e) => setAdjForm({ ...adjForm, adjustment_type: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                >
                  <option value="BONUS">Bonus (+)</option>
                  <option value="INCENTIVE">Incentive (+)</option>
                  <option value="ADVANCE">Salary Advance (-)</option>
                  <option value="DEDUCTION">Other Deduction (-)</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Amount (₹)</label>
                <input
                  type="number"
                  value={adjForm.amount}
                  onChange={(e) => setAdjForm({ ...adjForm, amount: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Reason</label>
                <input
                  type="text"
                  value={adjForm.reason}
                  onChange={(e) => setAdjForm({ ...adjForm, reason: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                />
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowAdjModal(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-sm"
                >
                  Cancel
                </button>
                <button type="submit" className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold">
                  Save & Recalculate
                </button>
              </div>
            </form>
      </ModalMotion>
    </div>
  );
}
