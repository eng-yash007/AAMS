"use client";

import React, { useEffect, useState } from "react";
import { Save, ShieldAlert } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function SettingsPage() {
  const [rules, setRules] = useState<any>(null);
  const [logs, setLogs] = useState<any[]>([]);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    apiFetch("/api/payroll/rules").then(setRules).catch(console.error);
    apiFetch<any[]>("/api/audit-logs?limit=50").then(setLogs).catch(console.error);
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaved(false);
    const updated = await apiFetch("/api/payroll/rules", {
      method: "PUT",
      body: JSON.stringify(rules),
    });
    setRules(updated);
    setSaved(true);
    apiFetch<any[]>("/api/audit-logs?limit=50").then(setLogs).catch(console.error);
  };

  if (!rules) return <div className="p-8 text-sm text-slate-500">Loading settings...</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Simple Payroll Rules & Audit Log</h1>
        <p className="text-sm text-slate-500">
          Salary ÷ 30 days · Overtime & Shortfall ₹10 per 10 mins · Wednesday Sandwich Rule
        </p>
      </div>

      <form onSubmit={handleSave} className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-slate-900">Payroll Calculation Rules</h2>
          {saved && <span className="text-xs font-semibold text-emerald-600">Rules saved!</span>}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Salary Divisor Basis</label>
            <select
              value={rules.working_days_basis}
              onChange={(e) => setRules({ ...rules, working_days_basis: e.target.value })}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
            >
              <option value="FIXED_30_DAYS">Fixed 30 Days (28/30/31 day month → ÷ 30)</option>
              <option value="CALENDAR_DAYS">Actual Calendar Days (28/30/31)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Overtime Pay (₹ per 10 mins)</label>
            <input
              type="number"
              value={rules.overtime_slab_amount}
              onChange={(e) => setRules({ ...rules, overtime_slab_amount: Number(e.target.value) })}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Shortfall Deduction (₹ per 10 mins)</label>
            <input
              type="number"
              value={rules.slab_amount}
              onChange={(e) => setRules({ ...rules, slab_amount: Number(e.target.value) })}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Late Grace Period (Minutes)</label>
            <input
              type="number"
              value={rules.grace_period_minutes}
              onChange={(e) => setRules({ ...rules, grace_period_minutes: Number(e.target.value) })}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Overtime Grace Period (Minutes)</label>
            <input
              type="number"
              value={rules.overtime_grace_minutes ?? 15}
              onChange={(e) => setRules({ ...rules, overtime_grace_minutes: Number(e.target.value) })}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Wednesday Sandwich Rule</label>
            <select
              value={rules.sandwich_mode}
              onChange={(e) => setRules({ ...rules, sandwich_mode: e.target.value })}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
            >
              <option value="ANY_ADJACENT">Tuesday OR Thursday Absent → Wed Deducted</option>
              <option value="BOTH_ADJACENT">Tuesday AND Thursday Absent → Wed Deducted</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-6 pt-2">
          <label className="inline-flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={rules.sandwich_rule_enabled}
              onChange={(e) => setRules({ ...rules, sandwich_rule_enabled: e.target.checked })}
              className="rounded border-slate-300"
            />
            Enable Wednesday Sandwich Rule
          </label>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
          >
            <Save className="h-4 w-4" /> Save Rules
          </button>
        </div>
      </form>

      {/* Audit Logs */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-indigo-600" />
          <h2 className="text-base font-bold text-slate-900">Admin Audit Log</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600 font-semibold uppercase border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Admin</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Entity</th>
                <th className="px-4 py-3">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((log) => (
                <tr key={log.id}>
                  <td className="px-4 py-2.5 text-slate-500 whitespace-nowrap">
                    {new Date(log.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 font-semibold">{log.admin_username}</td>
                  <td className="px-4 py-2.5">
                    <span className="px-2 py-0.5 rounded bg-slate-100 font-mono text-[11px]">{log.action}</span>
                  </td>
                  <td className="px-4 py-2.5">
                    {log.entity_type} #{log.entity_id}
                  </td>
                  <td className="px-4 py-2.5 text-slate-600 max-w-md truncate">{log.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
