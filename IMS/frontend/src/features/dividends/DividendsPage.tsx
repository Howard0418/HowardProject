import { useCallback, useEffect, useState } from "react";
import { useTheme } from "../../app/ThemeContext";
import { apiClient } from "../../services/apiClient";

interface DividendRow {
  dividend_id: string;
  symbol: string;
  name: string;
  market_code: string;
  currency: string;
  ex_date: string;
  pay_date: string;
  per_share: string;
  shares_eligible: string;
  gross_amount: string;
  tax_withheld: string;
  net_amount: string;
  status: "ESTIMATED" | "PAID";
  is_drip: boolean;
}

interface AnnualDividendRow {
  year: string;
  paid_twd: string;
  estimated_twd: string;
}

export function DividendsPage() {
  const { privacyMode } = useTheme();
  const [items, setItems] = useState<DividendRow[]>([]);
  const [annual, setAnnual] = useState<AnnualDividendRow[]>([]);

  const loadAll = useCallback(async () => {
    const [listRes, annRes] = await Promise.all([
      apiClient.get<{ items: DividendRow[] }>("/api/v1/dividends"),
      apiClient.get<{ items: AnnualDividendRow[] }>("/api/v1/dividends/annual")
    ]);
    setItems(listRes.data.items);
    setAnnual(annRes.data.items);
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const markPaid = async (dividendId: string) => {
    await apiClient.patch(`/api/v1/dividends/${dividendId}`, { status: "PAID" });
    await loadAll();
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <section className="ims-card">
        <h3 className="ims-card-title">年度股息收入統計（已入帳與預估嚴格分離）</h3>
        <div className="ims-grid-kpi">
          {annual.map((a) => (
            <div key={a.year} className="ims-card">
              <div className="ims-kpi-label">{a.year} 年度</div>
              <div className="ims-kpi-value ims-num">
                {privacyMode ? "****" : `NT$ ${a.paid_twd}`}
              </div>
              <div className="ims-muted" style={{ fontSize: "0.8rem" }}>
                預估未入帳：{privacyMode ? "****" : `NT$ ${a.estimated_twd}`}
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="ims-card">
        <h3 className="ims-card-title">除權息與股息發放明細</h3>
        <div className="ims-table-wrap">
          <table className="ims-table">
            <thead>
              <tr>
                <th>標的</th>
                <th>除息日</th>
                <th>發放日</th>
                <th>每股股息</th>
                <th>參與股數</th>
                <th>實領淨額</th>
                <th>DRIP 再投入</th>
                <th>狀態</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {items.map((d) => (
                <tr key={d.dividend_id}>
                  <td><strong>{d.symbol}</strong> {d.name}</td>
                  <td className="ims-num">{d.ex_date}</td>
                  <td className="ims-num">{d.pay_date}</td>
                  <td className="ims-num">{d.currency} {d.per_share}</td>
                  <td className="ims-num">{privacyMode ? "***" : d.shares_eligible}</td>
                  <td className="ims-num">{privacyMode ? "****" : `${d.currency} ${d.net_amount}`}</td>
                  <td>{d.is_drip ? "是" : "否"}</td>
                  <td>
                    <span className={`ims-badge ${d.status === "PAID" ? "ims-badge-ok" : "ims-badge-est"}`}>
                      {d.status === "PAID" ? "已入帳" : "預估"}
                    </span>
                  </td>
                  <td>
                    {d.status === "ESTIMATED" ? (
                      <button
                        type="button"
                        className="ims-btn-outline"
                        onClick={() => void markPaid(d.dividend_id)}
                      >
                        確認入帳
                      </button>
                    ) : (
                      <span className="ims-muted">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
