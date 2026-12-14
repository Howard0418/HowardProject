import { useEffect, useState } from "react";
import { useTheme } from "../../app/ThemeContext";
import { MetricValue } from "../../components/MetricValue";
import { apiClient } from "../../services/apiClient";
import type { ExecutionItem, OrderItem } from "../../services/types";

interface OrderHistoryRow {
  seq: number;
  status: string;
  filled_quantity: string;
  timestamp_utc: string;
  note: string;
}

interface CorrectionRow {
  correction_id: string;
  reason: string;
  before_snapshot: Record<string, unknown>;
  after_snapshot: Record<string, unknown>;
  corrected_at_utc: string;
}

/**
 * Strictly READ-ONLY Orders & Executions Monitoring page.
 * SECURITY GUARANTEE: Zero place-order / modify-order / cancel-order UI controls.
 */
export function OrdersExecutionsPage({
  initialOrders,
  initialExecutions
}: {
  initialOrders?: OrderItem[];
  initialExecutions?: ExecutionItem[];
}) {
  const { privacyMode } = useTheme();
  const [orders, setOrders] = useState<OrderItem[]>(initialOrders ?? []);
  const [executions, setExecutions] = useState<ExecutionItem[]>(initialExecutions ?? []);
  const [selectedOrderHistory, setSelectedOrderHistory] = useState<{
    orderId: string;
    items: OrderHistoryRow[];
  } | null>(null);
  const [selectedCorrections, setSelectedCorrections] = useState<{
    executionId: string;
    items: CorrectionRow[];
  } | null>(null);

  useEffect(() => {
    if (initialOrders && initialExecutions) return;
    void Promise.all([
      apiClient.get<{ items: OrderItem[] }>("/api/v1/orders"),
      apiClient.get<{ items: ExecutionItem[] }>("/api/v1/executions")
    ]).then(([oRes, eRes]) => {
      setOrders(oRes.data.items);
      setExecutions(eRes.data.items);
    });
  }, [initialOrders, initialExecutions]);

  const loadOrderHistory = async (orderId: string) => {
    const res = await apiClient.get<{ history: OrderHistoryRow[] }>(
      `/api/v1/orders/${orderId}/history`
    );
    setSelectedOrderHistory({ orderId, items: res.data.history });
  };

  const loadCorrections = async (executionId: string) => {
    const res = await apiClient.get<{ items: CorrectionRow[] }>(
      `/api/v1/executions/${executionId}/corrections`
    );
    setSelectedCorrections({ executionId, items: res.data.items });
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <section className="ims-card">
        <div className="ims-card-title">
          <span>委託狀態監控（嚴格唯讀）</span>
          <span className="ims-badge ims-badge-unknown">僅供查詢｜禁止下單與改刪單</span>
        </div>
        <div className="ims-table-wrap">
          <table className="ims-table">
            <thead>
              <tr>
                <th>委託編號</th>
                <th>標的</th>
                <th>買賣別</th>
                <th>狀態</th>
                <th>已成交／總委託</th>
                <th>限價</th>
                <th>來源</th>
                <th>狀態歷程</th>
              </tr>
            </thead>
            <tbody>
              {orders.map((o) => (
                <tr key={o.order_id}>
                  <td className="ims-num">{o.order_id}</td>
                  <td><strong>{o.symbol}</strong> {o.name}</td>
                  <td>{o.side === "BUY" ? "買進" : "賣出"}</td>
                  <td><span className="ims-badge ims-badge-est">{o.status}</span></td>
                  <td className="ims-num">{privacyMode ? "***" : `${o.filled_quantity} / ${o.quantity}`}</td>
                  <td className="ims-num">{o.limit_price ?? "市價"}</td>
                  <td><span className="ims-badge ims-badge-unknown">{o.source}</span></td>
                  <td>
                    <button
                      type="button"
                      className="ims-btn-outline"
                      onClick={() => void loadOrderHistory(o.order_id)}
                    >
                      檢視歷程
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {selectedOrderHistory && (
          <div style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--border)" }}>
            <strong>委託 {selectedOrderHistory.orderId} 狀態變更歷史</strong>
            <ul>
              {selectedOrderHistory.items.map((h) => (
                <li key={h.seq} className="ims-num" style={{ fontSize: "0.84rem" }}>
                  #{h.seq} [{h.status}] 累計成交 {h.filled_quantity} — {h.note} ({h.timestamp_utc})
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>

      <section className="ims-card">
        <h3 className="ims-card-title">成交回報明細與修正稽核</h3>
        <div className="ims-table-wrap">
          <table className="ims-table">
            <thead>
              <tr>
                <th>成交編號</th>
                <th>關聯委託</th>
                <th>標的</th>
                <th>買賣別</th>
                <th>成交股數</th>
                <th>成交價</th>
                <th>成交金額</th>
                <th>手續費</th>
                <th>交易稅</th>
                <th>修正紀錄</th>
              </tr>
            </thead>
            <tbody>
              {executions.map((e) => (
                <tr key={e.execution_id}>
                  <td className="ims-num">{e.execution_id}</td>
                  <td className="ims-num">{e.order_id}</td>
                  <td><strong>{e.symbol}</strong> {e.name}</td>
                  <td>{e.side === "BUY" ? "買進" : "賣出"}</td>
                  <td className="ims-num">{privacyMode ? "***" : e.quantity}</td>
                  <td className="ims-num">{e.price}</td>
                  <td className="ims-num">{privacyMode ? "****" : `${e.currency} ${e.gross_amount}`}</td>
                  <td><MetricValue metric={e.fee} masked={privacyMode} /></td>
                  <td><MetricValue metric={e.tax} masked={privacyMode} /></td>
                  <td>
                    <button
                      type="button"
                      className="ims-btn-outline"
                      onClick={() => void loadCorrections(e.execution_id)}
                    >
                      修正快照
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {selectedCorrections && (
          <div style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--border)" }}>
            <strong>成交 {selectedCorrections.executionId} 修正紀錄</strong>
            {selectedCorrections.items.length === 0 ? (
              <p className="ims-muted">無修正紀錄。</p>
            ) : (
              selectedCorrections.items.map((c) => (
                <div key={c.correction_id} style={{ fontSize: "0.84rem", marginTop: 6 }}>
                  <div>原因：{c.reason}（{c.corrected_at_utc}）</div>
                  <div className="ims-muted ims-num">
                    Before: {JSON.stringify(c.before_snapshot)} → After: {JSON.stringify(c.after_snapshot)}
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </section>
    </div>
  );
}
