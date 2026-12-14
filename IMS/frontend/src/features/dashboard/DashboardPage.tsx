import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../../app/AuthContext";
import { useTheme } from "../../app/ThemeContext";
import { MetricValue } from "../../components/MetricValue";
import { PriceChange } from "../../components/PriceChange";
import { apiClient } from "../../services/apiClient";
import type { CostMethod, DashboardSummary } from "../../services/types";
import { ImsWebSocketClient, type WsStatus } from "../../services/wsClient";

interface DashboardPageProps {
  initialData?: DashboardSummary | null;
  disableLiveSocket?: boolean;
}

export function DashboardPage({
  initialData = null,
  disableLiveSocket = false
}: DashboardPageProps) {
  const { environment } = useAuth();
  const { privacyMode } = useTheme();
  const [costMethod, setCostMethod] = useState<CostMethod>("WEIGHTED_AVG");
  const [data, setData] = useState<DashboardSummary | null>(initialData);
  const [loading, setLoading] = useState(!initialData);
  const [error, setError] = useState<string | null>(null);
  const [wsStatus, setWsStatus] = useState<WsStatus>("DISCONNECTED");
  const [simBusy, setSimBusy] = useState(false);

  const loadSummary = useCallback(async (method: CostMethod) => {
    try {
      const res = await apiClient.get<DashboardSummary>(
        `/api/v1/dashboard/summary?cost_method=${method}`
      );
      setData(res.data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "載入 Dashboard 資料失敗");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!initialData) {
      void loadSummary(costMethod);
    }
  }, [costMethod, initialData, loadSummary]);

  useEffect(() => {
    if (disableLiveSocket) return;
    const client = new ImsWebSocketClient({
      channels: ["quotes", "orders", "executions", "portfolio", "notifications", "health"],
      onStatusChange: setWsStatus,
      onReconnect: () => {
        void loadSummary(costMethod);
      },
      onMessage: (evt) => {
        if (
          evt.type === "quote.batch" ||
          evt.type === "execution.received" ||
          evt.type === "order.updated" ||
          evt.type === "pnl.batch" ||
          evt.type === "notification.center" ||
          evt.type === "health.connection"
        ) {
          void loadSummary(costMethod);
        }
      }
    });
    client.connect();
    return () => client.disconnect();
  }, [costMethod, disableLiveSocket, loadSummary]);

  const handleMethodChange = (next: CostMethod) => {
    setCostMethod(next);
    if (initialData) return;
    setLoading(true);
    void loadSummary(next);
  };

  const triggerMockExecution = async () => {
    setSimBusy(true);
    try {
      await apiClient.post("/api/v1/mock/simulate/execution", {
        instrument_id: "inst-tw-2330",
        symbol: "2330",
        name: "台積電",
        side: "BUY",
        quantity: "100",
        price: "1068.00"
      });
      await loadSummary(costMethod);
    } finally {
      setSimBusy(false);
    }
  };

  const triggerMockStaleToggle = async () => {
    setSimBusy(true);
    try {
      const nextStale = (data?.quote_status.stale_count ?? 0) === 0;
      await apiClient.post("/api/v1/mock/simulate/quote", {
        instrument_id: "inst-tw-2330",
        last_price: nextStale ? "1065.00" : "1072.00",
        is_stale: nextStale,
        freshness_status: nextStale ? "STALE" : "REALTIME_MOCK"
      });
      await loadSummary(costMethod);
    } finally {
      setSimBusy(false);
    }
  };

  if (loading && !data) {
    return <div className="ims-card">正在載入投資總覽 Dashboard...</div>;
  }
  if (error && !data) {
    return (
      <div className="ims-card ims-alert-error" role="alert">
        {error}
      </div>
    );
  }
  if (!data) {
    return <div className="ims-card">尚無投資組合資料</div>;
  }

  const methodKey = costMethod === "WEIGHTED_AVG" ? "wac" : "fifo";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* Header Toolbar */}
      <div className="ims-card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: "1.2rem" }}>個人投資總覽 Dashboard</h2>
          <div className="ims-muted" style={{ fontSize: "0.82rem" }}>
            參考匯率 USD/TWD：
            <span className="ims-num">{data.fx_usd_twd ?? "UNKNOWN"}</span>｜WebSocket：
            <span className={`ims-badge ${wsStatus === "CONNECTED" ? "ims-badge-ok" : "ims-badge-unknown"}`}>
              {wsStatus}
            </span>
          </div>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            className={costMethod === "WEIGHTED_AVG" ? "ims-btn-primary" : "ims-btn-outline"}
            onClick={() => handleMethodChange("WEIGHTED_AVG")}
          >
            加權平均成本
          </button>
          <button
            type="button"
            className={costMethod === "FIFO" ? "ims-btn-primary" : "ims-btn-outline"}
            onClick={() => handleMethodChange("FIFO")}
          >
            FIFO 先進先出
          </button>
          {environment === "mock" && (
            <>
              <button
                type="button"
                className="ims-btn-outline"
                disabled={simBusy}
                onClick={() => void triggerMockExecution()}
              >
                模擬注入成交
              </button>
              <button
                type="button"
                className="ims-btn-outline"
                disabled={simBusy}
                onClick={() => void triggerMockStaleToggle()}
              >
                模擬行情更新/過期
              </button>
            </>
          )}
        </div>
      </div>

      {/* Blocks 1-9: Core KPI Summary Cards */}
      <section className="ims-grid-kpi" aria-label="核心資產指標">
        <div className="ims-card" data-block="1-total-cost">
          <div className="ims-kpi-label">1. 總投資成本（TWD）</div>
          <div className="ims-kpi-value">
            <MetricValue metric={data.total_investment_cost_twd} prefix="NT$ " masked={privacyMode} />
          </div>
        </div>
        <div className="ims-card" data-block="2-total-mv">
          <div className="ims-kpi-label">2. 總市值（TWD）</div>
          <div className="ims-kpi-value">
            <MetricValue metric={data.total_market_value_twd} prefix="NT$ " masked={privacyMode} />
          </div>
        </div>
        <div className="ims-card" data-block="3-today-pnl">
          <div className="ims-kpi-label">3. 今日損益（TWD）</div>
          <div className="ims-kpi-value">
            {data.today_pnl_twd.status === "UNKNOWN" ? (
              <MetricValue metric={data.today_pnl_twd} masked={privacyMode} />
            ) : (
              <PriceChange value={data.today_pnl_twd.value} marketCode="TWSE" prefix="NT$ " masked={privacyMode} />
            )}
          </div>
        </div>
        <div className="ims-card" data-block="4-realized-pnl">
          <div className="ims-kpi-label">4. 已實現損益（TWD）</div>
          <div className="ims-kpi-value">
            <PriceChange value={data.realized_pnl_twd.value} marketCode="TWSE" prefix="NT$ " masked={privacyMode} />
          </div>
        </div>
        <div className="ims-card" data-block="5-unrealized-pnl">
          <div className="ims-kpi-label">5. 未實現損益（TWD）</div>
          <div className="ims-kpi-value">
            {data.unrealized_pnl_twd.status === "UNKNOWN" ? (
              <MetricValue metric={data.unrealized_pnl_twd} masked={privacyMode} />
            ) : (
              <PriceChange value={data.unrealized_pnl_twd.value} marketCode="TWSE" prefix="NT$ " masked={privacyMode} />
            )}
          </div>
        </div>
        <div className="ims-card" data-block="6-cum-return">
          <div className="ims-kpi-label">6. 累計報酬率</div>
          <div className="ims-kpi-value">
            {data.cumulative_return_pct.status === "UNKNOWN" || data.cumulative_return_pct.status === "UNDEFINED_DIV_ZERO" ? (
              <MetricValue metric={data.cumulative_return_pct} masked={privacyMode} />
            ) : (
              <PriceChange value={data.cumulative_return_pct.value} marketCode="TWSE" suffix="%" masked={privacyMode} />
            )}
          </div>
        </div>
        <div className="ims-card" data-block="7-tw-assets">
          <div className="ims-kpi-label">7. 台股資產（TWD）</div>
          <div className="ims-kpi-value">
            <MetricValue metric={data.tw_assets_twd} prefix="NT$ " masked={privacyMode} />
          </div>
        </div>
        <div className="ims-card" data-block="8-us-assets">
          <div className="ims-kpi-label">8. 美股資產</div>
          <div className="ims-kpi-value">
            <MetricValue metric={data.us_assets.market_value_usd} prefix="US$ " masked={privacyMode} />
          </div>
          <div className="ims-muted" style={{ fontSize: "0.78rem" }}>
            約 <MetricValue metric={data.us_assets.market_value_twd} prefix="NT$ " masked={privacyMode} />
          </div>
        </div>
        <div className="ims-card" data-block="9-dividends">
          <div className="ims-kpi-label">9. 股息收入（已入帳／預估）</div>
          <div className="ims-kpi-value">
            <MetricValue metric={data.dividend_income.paid_twd} prefix="NT$ " masked={privacyMode} />
          </div>
          <div className="ims-muted" style={{ fontSize: "0.78rem" }}>
            預估：<MetricValue metric={data.dividend_income.estimated_twd} prefix="NT$ " masked={privacyMode} />
          </div>
        </div>
      </section>

      {/* Block 10: Positions Table */}
      <section className="ims-card" data-block="10-positions">
        <h3 className="ims-card-title">
          <span>10. 持股明細（{costMethod === "WEIGHTED_AVG" ? "加權平均" : "FIFO"}）</span>
          <span className="ims-muted" style={{ fontSize: "0.78rem" }}>台股紅漲綠跌｜美股綠漲紅跌</span>
        </h3>
        {data.positions.length === 0 ? (
          <p className="ims-muted">目前尚無持股資料</p>
        ) : (
          <div className="ims-table-wrap">
            <table className="ims-table">
              <thead>
                <tr>
                  <th>標的</th>
                  <th>市場</th>
                  <th>股數</th>
                  <th>現價／狀態</th>
                  <th>IMS 均價</th>
                  <th>券商均價</th>
                  <th>市值</th>
                  <th>未實現損益</th>
                  <th>報酬率</th>
                </tr>
              </thead>
              <tbody>
                {data.positions.map((pos) => {
                  const cm = pos[methodKey];
                  return (
                    <tr key={pos.instrument_id}>
                      <td>
                        <strong>{pos.symbol}</strong> {pos.name}
                      </td>
                      <td>{pos.market_code}</td>
                      <td className="ims-num">{privacyMode ? "***" : pos.quantity}</td>
                      <td>
                        <span className="ims-num">{pos.last_price ?? "UNKNOWN"}</span>{" "}
                        {pos.is_stale && <span className="ims-badge ims-badge-warn">行情過期</span>}
                        {!pos.is_stale && pos.quote_freshness === "DELAYED" && (
                          <span className="ims-badge ims-badge-est">延遲報價</span>
                        )}
                      </td>
                      <td className="ims-num">{cm.avg_cost}</td>
                      <td className="ims-num">{pos.broker_reported.avg_cost}</td>
                      <td>
                        <MetricValue metric={pos.market_value} prefix={`${pos.currency} `} masked={privacyMode} />
                      </td>
                      <td>
                        {cm.unrealized_pnl.status === "UNKNOWN" ? (
                          <MetricValue metric={cm.unrealized_pnl} masked={privacyMode} />
                        ) : (
                          <PriceChange
                            value={cm.unrealized_pnl.value}
                            marketCode={pos.market_code}
                            prefix={`${pos.currency} `}
                            masked={privacyMode}
                          />
                        )}
                      </td>
                      <td>
                        <PriceChange value={cm.return_pct.value} marketCode={pos.market_code} suffix="%" masked={privacyMode} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Blocks 11 & 12: Latest Executions & Open Orders (Read-Only) */}
      <div className="ims-grid-2">
        <section className="ims-card" data-block="11-latest-executions">
          <h3 className="ims-card-title">11. 最新成交紀錄</h3>
          {data.latest_executions.length === 0 ? (
            <p className="ims-muted">尚無成交紀錄</p>
          ) : (
            <div className="ims-table-wrap">
              <table className="ims-table">
                <thead>
                  <tr>
                    <th>標的</th>
                    <th>方向</th>
                    <th>股數</th>
                    <th>成交價</th>
                    <th>手續費</th>
                  </tr>
                </thead>
                <tbody>
                  {data.latest_executions.map((e) => (
                    <tr key={e.execution_id}>
                      <td><strong>{e.symbol}</strong> {e.name}</td>
                      <td>{e.side === "BUY" ? "買進" : "賣出"}</td>
                      <td className="ims-num">{privacyMode ? "***" : e.quantity}</td>
                      <td className="ims-num">{e.price}</td>
                      <td><MetricValue metric={e.fee} masked={privacyMode} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="ims-card" data-block="12-open-orders">
          <h3 className="ims-card-title">
            <span>12. 未成交委託（唯讀監控）</span>
            <span className="ims-badge ims-badge-unknown">唯讀</span>
          </h3>
          {data.open_orders.length === 0 ? (
            <p className="ims-muted">目前無未成交委託</p>
          ) : (
            <div className="ims-table-wrap">
              <table className="ims-table">
                <thead>
                  <tr>
                    <th>標的</th>
                    <th>狀態</th>
                    <th>委託／已成交</th>
                    <th>限價</th>
                  </tr>
                </thead>
                <tbody>
                  {data.open_orders.map((o) => (
                    <tr key={o.order_id}>
                      <td><strong>{o.symbol}</strong> {o.name}</td>
                      <td><span className="ims-badge ims-badge-est">{o.status}</span></td>
                      <td className="ims-num">{o.filled_quantity} / {o.quantity}</td>
                      <td className="ims-num">{o.limit_price ?? "市價"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      {/* Blocks 13, 14, 15, 16: Notifications, Asset History, Historical Cost Summary, Allocation */}
      <div className="ims-grid-2">
        <section className="ims-card" data-block="13-latest-notifications">
          <h3 className="ims-card-title">13. 最新通知</h3>
          {data.latest_notifications.length === 0 ? (
            <p className="ims-muted">尚無通知訊息</p>
          ) : (
            <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "flex", flexDirection: "column", gap: 8 }}>
              {data.latest_notifications.map((n) => (
                <li key={n.delivery_id} style={{ borderBottom: "1px solid var(--border)", paddingBottom: 8 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                    <strong>{n.title}</strong>
                    <span className="ims-badge ims-badge-unknown">{n.channel}</span>
                  </div>
                  <div className="ims-muted" style={{ fontSize: "0.82rem" }}>{n.body}</div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="ims-card" data-block="14-asset-history">
          <h3 className="ims-card-title">14. 歷史資產變化摘要（TWD）</h3>
          <div className="ims-table-wrap">
            <table className="ims-table">
              <thead>
                <tr>
                  <th>日期</th>
                  <th>總資產市值（TWD）</th>
                </tr>
              </thead>
              <tbody>
                {data.asset_history_summary.map((pt) => (
                  <tr key={pt.date}>
                    <td className="ims-num">{pt.date}</td>
                    <td className="ims-num">{privacyMode ? "****" : `NT$ ${pt.total_value_twd}`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <div className="ims-grid-2">
        <section className="ims-card" data-block="15-historical-cost-summary">
          <h3 className="ims-card-title">15. 歷史買進成本比較摘要</h3>
          <div className="ims-table-wrap">
            <table className="ims-table">
              <thead>
                <tr>
                  <th>標的</th>
                  <th>現價</th>
                  <th>平均成本</th>
                  <th>漲跌幅</th>
                </tr>
              </thead>
              <tbody>
                {data.historical_cost_summary.map((row) => (
                  <tr key={row.instrument_id}>
                    <td><strong>{row.symbol}</strong> {row.name}</td>
                    <td className="ims-num">{row.last_price ?? "UNKNOWN"}</td>
                    <td className="ims-num">{row.avg_cost}</td>
                    <td><PriceChange value={row.return_pct.value} marketCode={row.market_code} suffix="%" /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="ims-card" data-block="16-asset-allocation">
          <h3 className="ims-card-title">16. 資產配置摘要</h3>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <div>
              <div className="ims-kpi-label">依資產類型</div>
              {data.asset_allocation.by_asset_type.map((a) => (
                <div key={a.label} style={{ display: "flex", justifyContent: "space-between", fontSize: "0.86rem" }}>
                  <span>{a.label}</span>
                  <span className="ims-num">{a.weight_pct ?? "UNKNOWN"}%</span>
                </div>
              ))}
            </div>
            <div>
              <div className="ims-kpi-label">依幣別</div>
              {data.asset_allocation.by_currency.map((c) => (
                <div key={c.label} style={{ display: "flex", justifyContent: "space-between", fontSize: "0.86rem" }}>
                  <span>{c.label}</span>
                  <span className="ims-num">{c.weight_pct ?? "UNKNOWN"}%</span>
                </div>
              ))}
            </div>
          </div>
        </section>
      </div>

      {/* Blocks 17, 18, 19: Quote Freshness, API Connections, Free Quotas */}
      <div className="ims-grid-kpi">
        <section className="ims-card" data-block="17-quote-status">
          <h3 className="ims-card-title">17. 行情更新狀態</h3>
          <div className="ims-muted" style={{ fontSize: "0.82rem" }}>
            最後更新：<span className="ims-num">{data.quote_status.last_quote_time_utc ?? "UNKNOWN"}</span>
          </div>
          <div style={{ display: "flex", gap: 8, marginTop: 8, flexWrap: "wrap" }}>
            <span className="ims-badge ims-badge-ok">追蹤標的：{data.quote_status.total_tracked}</span>
            <span className={`ims-badge ${data.quote_status.delayed_count > 0 ? "ims-badge-est" : "ims-badge-ok"}`}>
              延遲報價：{data.quote_status.delayed_count}
            </span>
            <span className={`ims-badge ${data.quote_status.stale_count > 0 ? "ims-badge-warn" : "ims-badge-ok"}`}>
              過期行情：{data.quote_status.stale_count}
            </span>
          </div>
        </section>

        <section className="ims-card" data-block="18-api-connections">
          <h3 className="ims-card-title">18. API 連線狀態</h3>
          {Object.entries(data.api_connections).map(([name, info]) => (
            <div key={name} style={{ display: "flex", justifyContent: "space-between", fontSize: "0.84rem", marginBottom: 4 }}>
              <span>{name} ({info.source})</span>
              <span className={`ims-badge ${info.status === "CONNECTED" ? "ims-badge-ok" : "ims-badge-warn"}`}>
                {info.status}
              </span>
            </div>
          ))}
        </section>

        <section className="ims-card" data-block="19-free-quotas">
          <h3 className="ims-card-title">19. 通知剩餘免費額度（NT$0）</h3>
          {data.notification_quotas.map((q) => (
            <div key={q.channel} style={{ display: "flex", justifyContent: "space-between", fontSize: "0.84rem", marginBottom: 4 }}>
              <span>{q.channel} ({q.exhausted_action})</span>
              <span className="ims-num">
                {q.remaining_count !== null ? `${q.remaining_count} / ${q.monthly_limit}` : `已用 ${q.used_count}（無上限）`}
              </span>
            </div>
          ))}
        </section>
      </div>
    </div>
  );
}
