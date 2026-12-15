"use client";

import React, { createContext, useContext, useEffect, useState } from "react";

type Theme = "light" | "dark";

interface ThemeState {
  theme: Theme;
  toggleTheme: () => void;
  setTheme: (theme: Theme) => void;
}

const ThemeContext = createContext<ThemeState | null>(null);
const THEME_KEY = "nexus_theme";

export type UserAccent = "cyan" | "cobalt" | "violet" | "emerald" | "amber" | "pink" | "red";

export function setUserAccent(roleNames: string[] = []) {
  if (!roleNames.length) {
    clearUserAccent();
    return;
  }
  const role = roleNames.map((name) => name.toLowerCase()).join(" ");
  let accent: UserAccent = "cyan";

  if (role.includes("super")) accent = "red";
  else if (role.includes("org") || role.includes("admin")) accent = "cobalt";
  else if (role.includes("hr")) accent = "violet";
  else if (role.includes("payroll")) accent = "emerald";
  else if (role.includes("manager")) accent = "amber";
  else accent = "pink";

  document.documentElement.dataset.accent = accent;
}

export function clearUserAccent() {
  delete document.documentElement.dataset.accent;
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = useState<Theme>("dark");

  useEffect(() => {
    const saved = localStorage.getItem(THEME_KEY) as Theme | null;
    const initial: Theme = saved === "light" ? "light" : "dark";
    setThemeState(initial);
    document.documentElement.classList.toggle("dark", initial === "dark");
  }, []);

  const setTheme = (next: Theme) => {
    setThemeState(next);
    localStorage.setItem(THEME_KEY, next);
    document.documentElement.classList.toggle("dark", next === "dark");
  };

  const toggleTheme = () => setTheme(theme === "light" ? "dark" : "light");

  return (
    <ThemeContext.Provider value={{ theme, toggleTheme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error("useTheme must be used inside ThemeProvider");
  return ctx;
}
