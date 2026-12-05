"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "./api";

const STORAGE_KEY = "mama_murliwala_active_period";

export function saveActivePeriod(year: number, month: number) {
  if (typeof window !== "undefined") {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ year, month }));
  }
}

export function useActivePeriod() {
  const now = new Date();
  const [year, setYearState] = useState<number>(now.getFullYear());
  const [month, setMonthState] = useState<number>(now.getMonth() + 1);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? localStorage.getItem(STORAGE_KEY) : null;
    if (saved) {
      try {
        const parsed = JSON.parse(saved);
        if (parsed.year && parsed.month) {
          setYearState(parsed.year);
          setMonthState(parsed.month);
          setReady(true);
          return;
        }
      } catch {
        // ignore invalid storage
      }
    }

    apiFetch<{ year: number; month: number }>("/api/dashboard/latest-period")
      .then((res) => {
        setYearState(res.year);
        setMonthState(res.month);
        saveActivePeriod(res.year, res.month);
      })
      .catch(() => {})
      .finally(() => setReady(true));
  }, []);

  const setYear = (y: number) => {
    setYearState(y);
    saveActivePeriod(y, month);
  };

  const setMonth = (m: number) => {
    setMonthState(m);
    saveActivePeriod(year, m);
  };

  return { year, month, setYear, setMonth, ready };
}
