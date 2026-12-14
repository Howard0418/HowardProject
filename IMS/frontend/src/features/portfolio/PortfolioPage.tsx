import { useCallback, useEffect, useState } from "react";
import { useTheme } from "../../app/ThemeContext";
import { PriceChange } from "../../components/PriceChange";
import { apiClient } from "../../services/apiClient";
import type { PositionItem } from "../../services/types";

interface LotRecord {
  lot_id: string;
  trade_date: string;
  original_quantity: string;
  remaining_quantity: string;
  buy_price: string;
  fee: string;
  total_cost: string;
  source: string;
}

interface ReconciliationRecord {
  reconciliation_id: string;
  account_id: string;
  checked_at_utc: string;
  status: string;
  discrepancy_count: number;
  items: Array<{
    symbol: string;
    ims_quantity: string;
    broker_quantity: string;
    quantity_diff: string;
    ims_wac_cost: string;
    broker_avg_cost: string;
    note: string;
  }>;
}

export function PortfolioPage({ initialPositions }: { initialPositions?: PositionItem[] }) {
  const { privacyMode } = useTheme();
  const [positions, setPositions] = useState<PositionItem[]>(initialPositions ?? []);
  const [selectedId, setSelectedId] = useState<string | null>(initialPositions?.[0]?.instrument_id ?? null);
  const [lots, setLots] = useState<LotRecord[]>([]);
  const [reconciliations, setReconciliations] = useState<ReconciliationRecord[]>([]);
  const [reconciling, setReconciling] = useState(false);

  const loadData = useCallback(async () => {
    const [posRes, recRes] = await Promise.all([
      apiClient.get<{ items: PositionItem[] }>("/api/v1/portfolio/positions"),
      apiClient.get<{ items: ReconciliationRecord[] }>("/api/v1/portfolio/reconciliations")
    ]);
    setPositions(posRes.data.items);
    setReconciliations(recRes.data.items);
    if (!selectedId && posRes.data.items.length > 0) {
      setSelectedId(posRes.data.items[0].instrument_id);
    }
  }, [selectedId]);

  useEffect(() => {
    if (!initialPositions) {
      void loadData();
    }
  }, [initialPositions, loadData]);

  useEffect(() => {
    if (!selectedId || initialPositions) return;
    void apiClient
      .get<{ lots: LotRecord[] }>(`/api/v1/portfolio/positions/${selectedId}/lots`)
      .then((res) => setLots(res.data.lots));
  }, [selectedId, initialPositions]);

  const handleReconcile = async () => {
    setReconciling(true);
    try {
      const res = await apiClient.post<ReconciliationRecord>("/api/v1/portfolio/reconcile");
      setReconciliations((prev) => [res.data, ...prev]);
    } finally {
      setReconciling(false);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <section className="ims-card">
        <div className="ims-card-title">
          <span>持股與雙成本法比較（加權平均 vs FIFO vs 券商成本）</span>
          <button
            type="button"
            className="ims-btn-primary"
            disabled={reconciling}
            onClick={() => void handleReconcile()}
          >
            {reconciling ? "核對中..." : "執行券商庫存核對"}
          </button>
        </div>
        <p className="ims-muted" style={{ marginTop: 0, fontSize: "0.82rem" }}>
          IMS 加權平均、IMS FIFO 與券商回報成本嚴格分欄顯示，絕不混用或覆蓋原始交易紀錄。
        </p>
        <div className="ims-table-wrap">
          <table className="ims-table">
            <thead>
              <tr>
                <th>標的</th>
                <th>股數</th>
                <th>現價</th>
                <th>IMS 加權平均成本</th>
                <th>IMS 加權未實現損益</th>
                <th>IMS FIFO 成本</th>
                <th>IMS FIFO 未實現損益</th>
                <th>券商回報成本</th>
                <th>批次</th>
              </tr>
            </thead>
            <tbody>
              {positions.map((pos) => (
                <tr key={pos.instrument_id}>
                  <td><strong>{pos.symbol}</strong> {pos.name}</td>
                  <td className="ims-num">{privacyMode ? "***" : pos.quantity}</td>
                  <td className="ims-num">{pos.last_price ?? "UNKNOWN"}</td>
                  <td className="ims-num">{pos.wac.avg_cost}</td>
                  <td>
                    <PriceChange
                      value={pos.wac.unrealized_pnl.value}
                      marketCode={pos.market_code}
                      prefix={`${pos.currency} `}
                      masked={privacyMode}
                    />
                  </td>
                  <td className="ims-num">{pos.fifo.avg_cost}</td>
                  <td>
                    <PriceChange
                      value={pos.fifo.unrealized_pnl.value}
                      marketCode={pos.market_code}
                      prefix={`${pos.currency} `}
                      masked={privacyMode}
                    />
                  </td>
                  <td className="ims-num">
                    {pos.broker_reported.avg_cost}{" "}
                    <span className="ims-badge ims-badge-unknown">券商</span>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="ims-btn-outline"
                      onClick={() => setSelectedId(pos.instrument_id)}
                    >
                      查看批次
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="ims-card">
        <h3 className="ims-card-title">買進批次明細（Tax Lots）</h3>
        {lots.length === 0 ? (
          <p className="ims-muted">請點選上方標的查看每批買進紀錄與剩餘股數。</p>
        ) : (
          <div className="ims-table-wrap">
            <table className="ims-table">
              <thead>
                <tr>
                  <th>批次編號</th>
                  <th>買進日期</th>
                  <th>原始股數</th>
                  <th>剩餘股數</th>
                  <th>買進單價</th>
                  <th>手續費</th>
                  <th>批次總成本</th>
                  <th>來源</th>
                </tr>
              </thead>
              <tbody>
                {lots.map((l) => (
                  <tr key={l.lot_id}>
                    <td className="ims-num">{l.lot_id}</td>
                    <td className="ims-num">{l.trade_date}</td>
                    <td className="ims-num">{privacyMode ? "***" : l.original_quantity}</td>
                    <td className="ims-num">{privacyMode ? "***" : l.remaining_quantity}</td>
                    <td className="ims-num">{l.buy_price}</td>
                    <td className="ims-num">{privacyMode ? "***" : l.fee}</td>
                    <td className="ims-num">{privacyMode ? "****" : l.total_cost}</td>
                    <td><span className="ims-badge ims-badge-unknown">{l.source}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="ims-card">
        <h3 className="ims-card-title">券商庫存差異核對紀錄（非破壞性）</h3>
        {reconciliations.length === 0 ? (
          <p className="ims-muted">尚無庫存核對紀錄。</p>
        ) : (
          reconciliations.slice(0, 3).map((rec) => (
            <div key={rec.reconciliation_id} style={{ marginBottom: 12 }}>
              <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 6 }}>
                <strong className="ims-num">{rec.reconciliation_id}</strong>
                <span className={`ims-badge ${rec.discrepancy_count === 0 ? "ims-badge-ok" : "ims-badge-warn"}`}>
                  {rec.status}（差異 {rec.discrepancy_count} 筆）
                </span>
                <span className="ims-muted ims-num" style={{ fontSize: "0.78rem" }}>{rec.checked_at_utc}</span>
              </div>
              <div className="ims-table-wrap">
                <table className="ims-table">
                  <thead>
                    <tr>
                      <th>標的</th>
                      <th>IMS 股數</th>
                      <th>券商股數</th>
                      <th>股數差</th>
                      <th>IMS 均價</th>
                      <th>券商均價</th>
                      <th>說明</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rec.items.map((item) => (
                      <tr key={item.symbol}>
                        <td><strong>{item.symbol}</strong></td>
                        <td className="ims-num">{item.ims_quantity}</td>
                        <td className="ims-num">{item.broker_quantity}</td>
                        <td className="ims-num">{item.quantity_diff}</td>
                        <td className="ims-num">{item.ims_wac_cost}</td>
                        <td className="ims-num">{item.broker_avg_cost}</td>
                        <td>{item.note}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))
        )}
      </section>
    </div>
  );
}
