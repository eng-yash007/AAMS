"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { apiFetch, clearToken, getToken, setToken } from "./api";

interface AdminUser {
  id: number;
  username: string;
  full_name: string;
  role: string;
}

interface AuthContextType {
  admin: AdminUser | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType>({
  admin: null,
  loading: true,
  login: async () => {},
  logout: () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [admin, setAdmin] = useState<AdminUser | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setLoading(false);
      if (pathname !== "/login") {
        router.push("/login");
      }
      return;
    }
    apiFetch<AdminUser>("/api/auth/me")
      .then((user) => setAdmin(user))
      .catch(() => {
        clearToken();
        if (pathname !== "/login") router.push("/login");
      })
      .finally(() => setLoading(false));
  }, [pathname, router]);

  const login = async (username: string, password: string) => {
    const res = await apiFetch<{ access_token: string; admin: AdminUser }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    setToken(res.access_token);
    setAdmin(res.admin);
    router.push("/");
  };

  const logout = () => {
    clearToken();
    setAdmin(null);
    router.push("/login");
  };

  return (
    <AuthContext.Provider value={{ admin, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
