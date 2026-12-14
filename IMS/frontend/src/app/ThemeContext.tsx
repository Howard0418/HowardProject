import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { ColorConvention, ThemeMode } from "../services/types";

interface ThemeContextValue {
  theme: ThemeMode;
  setTheme: (mode: ThemeMode) => void;
  toggleTheme: () => void;
  twColorConvention: ColorConvention;
  usColorConvention: ColorConvention;
  setTwColorConvention: (c: ColorConvention) => void;
  setUsColorConvention: (c: ColorConvention) => void;
  privacyMode: boolean;
  setPrivacyMode: (enabled: boolean) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<ThemeMode>(() => {
    try {
      const saved = localStorage.getItem("ims_theme");
      return saved === "light" ? "light" : "dark";
    } catch {
      return "dark";
    }
  });
  const [twColorConvention, setTwColorConvention] = useState<ColorConvention>("RED_UP_GREEN_DOWN");
  const [usColorConvention, setUsColorConvention] = useState<ColorConvention>("GREEN_UP_RED_DOWN");
  const [privacyMode, setPrivacyMode] = useState(false);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("ims_theme", theme);
    } catch {
      // ignore storage errors
    }
  }, [theme]);

  const setTheme = (mode: ThemeMode) => setThemeState(mode);
  const toggleTheme = () => setThemeState((prev) => (prev === "dark" ? "light" : "dark"));

  return (
    <ThemeContext.Provider
      value={{
        theme,
        setTheme,
        toggleTheme,
        twColorConvention,
        usColorConvention,
        setTwColorConvention,
        setUsColorConvention,
        privacyMode,
        setPrivacyMode
      }}
    >
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme(): ThemeContextValue {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error("useTheme must be used within ThemeProvider");
  return ctx;
}
