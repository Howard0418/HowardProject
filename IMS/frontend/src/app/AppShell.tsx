import { useState } from "react";
import { MockBanner } from "../components/MockBanner";
import { AuthProvider, useAuth } from "./AuthContext";
import { LoginPage } from "./LoginPage";
import { RouterProvider, useRouter, type RoutePath } from "./router";
import { ThemeProvider, useTheme } from "./ThemeContext";
import "./styles.css";

interface NavItem {
  path: RoutePath;
  label: string;
}

const NAV_ITEMS: NavItem[] = [
  { path: "/dashboard", label: "總覽 Dashboard" },
  { path: "/portfolio", label: "持股與成本對帳" },
  { path: "/orders", label: "委託與成交" },
  { path: "/historical-cost", label: "歷史成本圖表" },
  { path: "/dividends", label: "股息除權息" },
  { path: "/performance", label: "績效與配置" },
  { path: "/notifications", label: "通知與額度" },
  { path: "/imports", label: "匯入與匯出" },
  { path: "/taishin", label: "台新證券連線" },
  { path: "/settings", label: "系統與安全" }
];

export interface PageSlots {
  dashboard?: () => React.ReactNode;
  portfolio?: () => React.ReactNode;
  orders?: () => React.ReactNode;
  historicalCost?: () => React.ReactNode;
  dividends?: () => React.ReactNode;
  performance?: () => React.ReactNode;
  notifications?: () => React.ReactNode;
  imports?: () => React.ReactNode;
  taishin?: () => React.ReactNode;
  settings?: () => React.ReactNode;
}

function AuthenticatedShell({ slots }: { slots?: PageSlots }) {
  const { environment, username, logout } = useAuth();
  const { theme, toggleTheme, privacyMode, setPrivacyMode } = useTheme();
  const { path, navigate } = useRouter();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const renderPage = () => {
    switch (path) {
      case "/dashboard":
        return slots?.dashboard ? slots.dashboard() : <div className="ims-card">Dashboard 總覽（載入中）</div>;
      case "/portfolio":
        return slots?.portfolio ? slots.portfolio() : <div className="ims-card">持股與成本對帳</div>;
      case "/orders":
        return slots?.orders ? slots.orders() : <div className="ims-card">委託與成交監控（唯讀）</div>;
      case "/historical-cost":
        return slots?.historicalCost ? slots.historicalCost() : <div className="ims-card">歷史買進成本比較圖</div>;
      case "/dividends":
        return slots?.dividends ? slots.dividends() : <div className="ims-card">股息除權息管理</div>;
      case "/performance":
        return slots?.performance ? slots.performance() : <div className="ims-card">投資績效與配置分析</div>;
      case "/notifications":
        return slots?.notifications ? slots.notifications() : <div className="ims-card">智慧通知規則與中心</div>;
      case "/imports":
        return slots?.imports ? slots.imports() : <div className="ims-card">交易資料匯入與匯出</div>;
      case "/taishin":
        return slots?.taishin ? slots.taishin() : <div className="ims-card">台新證券 API 連線中心</div>;
      case "/settings":
        return slots?.settings ? slots.settings() : <div className="ims-card">系統設定、健康與備份</div>;
    }
  };

  return (
    <div className="ims-layout">
      <MockBanner environment={environment} />
      <header className="ims-mobile-topbar">
        <button
          type="button"
          className="ims-btn-outline"
          aria-label="切換行動裝置選單"
          aria-expanded={mobileNavOpen}
          onClick={() => setMobileNavOpen((prev) => !prev)}
        >
          {mobileNavOpen ? "關閉選單" : "☰ 選單"}
        </button>
        <span className="ims-sidebar-title">IMS 監控中心</span>
        <button type="button" className="ims-btn-outline" onClick={toggleTheme}>
          {theme === "dark" ? "淺色" : "深色"}
        </button>
      </header>
      <div className="ims-body">
        <aside
          className={`ims-sidebar ${mobileNavOpen ? "open" : ""}`}
          aria-label="主導覽選單"
        >
          <div className="ims-sidebar-header">
            <span className="ims-logo-dot" />
            <div>
              <div className="ims-sidebar-title">IMS 監控中心</div>
              <div className="ims-sidebar-sub">唯讀模式｜NT$0</div>
            </div>
          </div>
          <nav className="ims-nav">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.path}
                type="button"
                className={`ims-nav-btn ${path === item.path ? "active" : ""}`}
                onClick={() => {
                  navigate(item.path);
                  setMobileNavOpen(false);
                }}
              >
                {item.label}
              </button>
            ))}
          </nav>
          <div className="ims-sidebar-footer">
            <div className="ims-user-tag">使用者：{username}</div>
            <div className="ims-toolbar-row">
              <button
                type="button"
                className="ims-btn-ghost"
                onClick={toggleTheme}
                aria-label="切換深淺色主題"
              >
                {theme === "dark" ? "淺色模式" : "深色模式"}
              </button>
              <button
                type="button"
                className="ims-btn-ghost"
                onClick={() => setPrivacyMode(!privacyMode)}
              >
                {privacyMode ? "顯示金額" : "隱私遮蔽"}
              </button>
            </div>
            <button type="button" className="ims-btn-outline" onClick={() => void logout()}>
              登出
            </button>
          </div>
        </aside>
        <main className="ims-main">{renderPage()}</main>
      </div>
    </div>
  );
}

function RootRouter({ slots }: { slots?: PageSlots }) {
  const { loading, authenticated } = useAuth();
  if (loading) {
    return (
      <div className="ims-loading-screen">
        <span>正在載入 IMS 投資監控系統...</span>
      </div>
    );
  }
  if (!authenticated) {
    return <LoginPage />;
  }
  return <AuthenticatedShell slots={slots} />;
}

export function AppShell({ slots }: { slots?: PageSlots }) {
  return (
    <ThemeProvider>
      <AuthProvider>
        <RouterProvider>
          <RootRouter slots={slots} />
        </RouterProvider>
      </AuthProvider>
    </ThemeProvider>
  );
}
