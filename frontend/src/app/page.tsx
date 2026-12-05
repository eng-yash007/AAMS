"use client";

import React, { useEffect, useState } from "react";
import { Users, UserCheck, UserX, IndianRupee } from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { apiFetch } from "@/lib/api";
import { useActivePeriod } from "@/lib/period";
import { useTheme } from "@/lib/theme";
import { AnimatedCard, AnimatedNumber, SpotlightCard } from "@/components/ui/MotionPrimitives";

export default function DashboardPage() {
  const { year, month, setYear, setMonth, ready } = useActivePeriod();
  const { theme } = useTheme();
  const isDark = theme === "dark";
  const gridColor = isDark ? "#1e293b" : "#e2e8f0";
  const tickColor = isDark ? "#94a3b8" : "#64748b";
  const tooltipStyle = isDark
    ? { backgroundColor: "#0f172a", borderColor: "#334155", color: "#f8fafc", borderRadius: "12px" }
    : { backgroundColor: "#ffffff", borderColor: "#e2e8f0", color: "#0f172a", borderRadius: "12px" };
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!ready) return;
    setLoading(true);
    apiFetch(`/api/dashboard/overview?year=${year}&month=${month}`)
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [year, month, ready]);

  const cards = data?.cards || {};
  const charts = data?.charts || {};

  const kpis = [
    { label: "Total Staff", value: Number(cards.total_employees ?? 0), prefix: "", icon: Users, color: "bg-indigo-50 text-indigo-600" },
    { label: "Present Today", value: Number(cards.present_today ?? 0), prefix: "", icon: UserCheck, color: "bg-emerald-50 text-emerald-600" },
    { label: "Absent Today", value: Number(cards.absent_today ?? 0), prefix: "", icon: UserX, color: "bg-rose-50 text-rose-600" },
    {
      label: "Total Payable Salary",
      value: Number(cards.estimated_monthly_payroll ?? 0),
      prefix: "₹",
      icon: IndianRupee,
      color: "bg-teal-50 text-teal-600",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Mama Murliwala — Dashboard</h1>
          <p className="text-sm text-slate-500">Simple monthly overview of staff attendance & payable salary</p>
        </div>

        <div className="flex items-center gap-2">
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
        </div>
      </div>

      {/* Minimal 4 KPI Cards with Spotlight & Animated Numbers */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map((kpi, idx) => {
          const Icon = kpi.icon;
          return (
            <SpotlightCard
              key={kpi.label}
              delay={idx * 0.05}
              className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm hover:shadow-md transition-shadow"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase tracking-wide">{kpi.label}</span>
                <div className={`h-9 w-9 rounded-xl flex items-center justify-center ${kpi.color}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-3 text-2xl font-bold text-slate-900">
                {loading ? "—" : <AnimatedNumber value={kpi.value} prefix={kpi.prefix} />}
              </div>
            </SpotlightCard>
          );
        })}
      </div>

      {/* 3 Clean Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <AnimatedCard delay={0.15} className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-800 mb-4">Employee-wise Working Hours</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.employee_working_hours || []}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: tickColor }} />
                <YAxis tick={{ fontSize: 11, fill: tickColor }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Legend />
                <Bar dataKey="expected" name="Expected Hrs" fill="#cbd5e1" radius={[6, 6, 0, 0]} />
                <Bar dataKey="actual" name="Actual Hrs" fill="#4f46e5" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </AnimatedCard>

        <AnimatedCard delay={0.2} className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-800 mb-4">Overtime vs Shortfall Comparison (Hrs)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.overtime_vs_shortfall || []}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: tickColor }} />
                <YAxis tick={{ fontSize: 11, fill: tickColor }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Legend />
                <Bar dataKey="overtime" name="Overtime (hrs)" fill="#3b82f6" radius={[6, 6, 0, 0]} />
                <Bar dataKey="shortfall" name="Shortfall (hrs)" fill="#f97316" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </AnimatedCard>
      </div>

      <AnimatedCard delay={0.25} className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
        <h2 className="text-sm font-bold text-slate-800 mb-4">Monthly Payroll Distribution (INR)</h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={charts.payroll_distribution || []}>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
              <XAxis dataKey="name" tick={{ fontSize: 12, fill: tickColor }} />
              <YAxis tick={{ fontSize: 11, fill: tickColor }} />
              <Tooltip
                contentStyle={tooltipStyle}
                formatter={(value: any, name: string) => {
                  const num = Number(value || 0);
                  if (name === "+/- Adjustment") {
                    return [num >= 0 ? `+ ₹${num.toLocaleString("en-IN")}` : `- ₹${Math.abs(num).toLocaleString("en-IN")}`, name];
                  }
                  return [`₹${num.toLocaleString("en-IN")}`, name];
                }}
              />
              <Legend />
              <Bar dataKey="basic" name="Earned Salary" fill="#94a3b8" radius={[6, 6, 0, 0]} />
              <Bar dataKey="change" name="+/- Adjustment" fill="#3b82f6" radius={[6, 6, 0, 0]} />
              <Bar dataKey="net" name="Net Payable" fill="#10b981" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </AnimatedCard>
    </div>
  );
}
