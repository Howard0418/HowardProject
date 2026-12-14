import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type RoutePath =
  | "/dashboard"
  | "/portfolio"
  | "/orders"
  | "/historical-cost"
  | "/dividends"
  | "/performance"
  | "/notifications"
  | "/imports"
  | "/taishin"
  | "/settings";

const VALID_ROUTES: RoutePath[] = [
  "/dashboard",
  "/portfolio",
  "/orders",
  "/historical-cost",
  "/dividends",
  "/performance",
  "/notifications",
  "/imports",
  "/taishin",
  "/settings"
];

function parseHashRoute(): RoutePath {
  const raw = window.location.hash.replace(/^#/, "") || "/dashboard";
  return (VALID_ROUTES.includes(raw as RoutePath) ? raw : "/dashboard") as RoutePath;
}

interface RouterContextValue {
  path: RoutePath;
  navigate: (next: RoutePath) => void;
}

const RouterContext = createContext<RouterContextValue | null>(null);

export function RouterProvider({ children }: { children: ReactNode }) {
  const [path, setPath] = useState<RoutePath>(parseHashRoute);

  useEffect(() => {
    const onHashChange = () => setPath(parseHashRoute());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const navigate = (next: RoutePath) => {
    window.location.hash = next;
    setPath(next);
  };

  return (
    <RouterContext.Provider value={{ path, navigate }}>
      {children}
    </RouterContext.Provider>
  );
}

export function useRouter(): RouterContextValue {
  const ctx = useContext(RouterContext);
  if (!ctx) throw new Error("useRouter must be used within RouterProvider");
  return ctx;
}
