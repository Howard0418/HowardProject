import { AppShell } from "./app/AppShell";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { DividendsPage } from "./features/dividends/DividendsPage";
import { HistoricalCostPage } from "./features/historical-cost/HistoricalCostPage";
import { ImportsPage } from "./features/imports/ImportsPage";
import { NotificationsPage } from "./features/notifications/NotificationsPage";
import { OrdersExecutionsPage } from "./features/orders/OrdersExecutionsPage";
import { PerformancePage } from "./features/performance/PerformancePage";
import { PortfolioPage } from "./features/portfolio/PortfolioPage";
import { SettingsPage } from "./features/settings/SettingsPage";
import { TaishinBrokerPage } from "./features/taishin/TaishinBrokerPage";

export function App() {
  return (
    <AppShell
      slots={{
        dashboard: () => <DashboardPage />,
        portfolio: () => <PortfolioPage />,
        orders: () => <OrdersExecutionsPage />,
        historicalCost: () => <HistoricalCostPage />,
        dividends: () => <DividendsPage />,
        performance: () => <PerformancePage />,
        notifications: () => <NotificationsPage />,
        imports: () => <ImportsPage />,
        taishin: () => <TaishinBrokerPage />,
        settings: () => <SettingsPage />
      }}
    />
  );
}
