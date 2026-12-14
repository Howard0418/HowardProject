import { useEffect, useState } from "react";
import { useTheme } from "../../app/ThemeContext";
import { MetricValue } from "../../components/MetricValue";
import { apiClient } from "../../services/apiClient";
import type { MetricValueData } from "../../services/types";

interface PerformanceMetrics {
  period_returns: Record<string, MetricValueData>;
  market_returns: Record<string, MetricValueData>;
  total_return_with_dividends_pct: MetricValueData;
  fx_pnl_twd: MetricValueData;
  xirr_pct: MetricValueData;
  twr_pct: MetricValueData;
  max_drawdown_pct: MetricValueData;
}

interface AllocationData {
  by_currency: Array<{ label: string; value_twd: string; weight_pct: string | null }>;
  by_sector: Array<{ label: string; value_twd: string; weight_pct: string | null }>;
  by_asset_type: Array<{ label: string; value_twd: string; weight_pct: string | null }>;
  hhi_index: string | null;
}

export function PerformancePage() {
  const { privacyMode } = useTheme();
  const [metrics, setMetrics] = useState<PerformanceMetrics | null>(null);
  const [allocation, setAllocation] = useState<AllocationData | null>(null);

  useEffect(() => {
    void Promise.all([
      apiClient.get<PerformanceMetrics>("/api/v1/performance/metrics"),
      apiClient.get<AllocationData>("/api/v1/performance/allocation")
    ]).then(([mRes, aRes]) => {
      setMetrics(mRes.data);
      setAllocation(aRes.data);
    });
  }, []);

  if (!metrics || !allocation) {
    return <div className="ims-card">正在載入投資績效與配置分析...</div>;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <section className="ims-grid-kpi">
        <div className="ims-card">
          <div className="ims-kpi-label">含息總報酬率</div>
          <div className="ims-kpi-value"><MetricValue metric={metrics.total_return_with_dividends_pct} suffix="%" /></div>
        </div>
        <div className="ims-card">
          <div className="ims-kpi-label">年化內部報酬率（XIRR）</div>
          <div className="ims-kpi-value"><MetricValue metric={metrics.xirr_pct} suffix="%" /></div>
        </div>
        <div className="ims-card">
          <div className="ims-kpi-label">時間加權報酬率（TWR）</div>
          <div className="ims-kpi-value"><MetricValue metric={metrics.twr_pct} suffix="%" /></div>
        </div>
        <div className="ims-card">
          <div className="ims-kpi-label">最大回撤（Max Drawdown）</div>
          <div className="ims-kpi-value"><MetricValue metric={metrics.max_drawdown_pct} suffix="%" /></div>
        </div>
        <div className="ims-card">
          <div className="ims-kpi-label">匯率損益（TWD）</div>
          <div className="ims-kpi-value"><MetricValue metric={metrics.fx_pnl_twd} prefix="NT$ " masked={privacyMode} /></div>
        </div>
        <div className="ims-card">
          <div className="ims-kpi-label">持股集中度（HHI）</div>
          <div className="ims-kpi-value ims-num">{allocation.hhi_index ?? "UNKNOWN"}</div>
        </div>
      </section>

      <div className="ims-grid-2">
        <section className="ims-card">
          <h3 className="ims-card-title">區間與市場報酬率</h3>
          <div className="ims-table-wrap">
            <table className="ims-table">
              <thead>
                <tr><th>維度</th><th>報酬率</th></tr>
              </thead>
              <tbody>
                {Object.entries(metrics.period_returns).map(([k, v]) => (
                  <tr key={k}><td>期間 {k}</td><td><MetricValue metric={v} suffix="%" /></td></tr>
                ))}
                {Object.entries(metrics.market_returns).map(([k, v]) => (
                  <tr key={k}><td>市場 {k}</td><td><MetricValue metric={v} suffix="%" /></td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="ims-card">
          <h3 className="ims-card-title">產業與幣別配置</h3>
          <div className="ims-table-wrap">
            <table className="ims-table">
              <thead>
                <tr><th>分類</th><th>市值（TWD）</th><th>權重</th></tr>
              </thead>
              <tbody>
                {allocation.by_sector.map((s) => (
                  <tr key={s.label}>
                    <td>{s.label}</td>
                    <td className="ims-num">{privacyMode ? "****" : `NT$ ${s.value_twd}`}</td>
                    <td className="ims-num">{s.weight_pct ?? "UNKNOWN"}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
}
