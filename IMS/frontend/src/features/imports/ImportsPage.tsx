import { useCallback, useEffect, useState, type FormEvent } from "react";
import { apiClient } from "../../services/apiClient";

interface BatchRow {
  batch_id: string;
  source_type: string;
  file_name: string;
  status: string;
  inserted_count: number;
  duplicate_count: number;
  error_count: number;
  created_at_utc: string;
}

export function ImportsPage({ initialBatches }: { initialBatches?: BatchRow[] }) {
  const [batches, setBatches] = useState<BatchRow[]>(initialBatches ?? []);
  const [symbol, setSymbol] = useState("2330");
  const [txType, setTxType] = useState("BUY");
  const [quantity, setQuantity] = useState("100");
  const [price, setPrice] = useState("1050.00");
  const [fee, setFee] = useState("42.00");
  const [currency, setCurrency] = useState<"TWD" | "USD">("TWD");
  const [tradeDate, setTradeDate] = useState("2026-12-03");
  const [emailText, setEmailText] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadBatches = useCallback(async () => {
    const res = await apiClient.get<{ items: BatchRow[] }>("/api/v1/imports/batches");
    setBatches(res.data.items);
  }, []);

  useEffect(() => {
    if (initialBatches) return;
    void loadBatches();
  }, [initialBatches, loadBatches]);

  const handleManualSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const res = await apiClient.post<{ batch: BatchRow }>("/api/v1/imports/manual", {
      account_id: currency === "TWD" ? "acc-mock-tw-01" : "acc-mock-us-01",
      instrument_id: currency === "TWD" ? `inst-tw-${symbol.toLowerCase()}` : `inst-us-${symbol.toLowerCase()}`,
      symbol,
      tx_type: txType,
      quantity,
      price,
      fee: fee || null,
      tax: "0.00",
      currency,
      trade_date: tradeDate
    });
    setBatches((prev) => [res.data.batch, ...prev]);
    setStatusMsg(`已手動新增 ${symbol} ${txType} ${quantity} 股`);
  };

  const handleFileUpload = async (file: File | null) => {
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    const res = await apiClient.post<BatchRow>("/api/v1/imports/file", form);
    setBatches((prev) => [res.data, ...prev]);
    setStatusMsg(`檔案 ${res.data.file_name} 匯入完成（成功 ${res.data.inserted_count} 筆、錯誤 ${res.data.error_count} 筆）`);
  };

  const handleEmailPreview = async () => {
    if (!emailText.trim()) return;
    const res = await apiClient.post<{ parsed_lines: number }>("/api/v1/imports/email-preview", {
      raw_content: emailText,
      commit: false
    });
    setStatusMsg(`Email 預覽解析完成（共 ${res.data.parsed_lines} 行）`);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {statusMsg && (
        <div className="ims-card" style={{ borderColor: "var(--accent)" }}>
          {statusMsg}
        </div>
      )}

      <div className="ims-grid-2">
        <section className="ims-card">
          <h3 className="ims-card-title">手動輸入交易／定期定額／移轉</h3>
          <form onSubmit={(e) => void handleManualSubmit(e)} className="ims-form">
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
              <label className="ims-label">
                標的代碼
                <input className="ims-input" value={symbol} onChange={(e) => setSymbol(e.target.value)} required />
              </label>
              <label className="ims-label">
                交易類型
                <select className="ims-input" value={txType} onChange={(e) => setTxType(e.target.value)}>
                  <option value="BUY">買進 BUY</option>
                  <option value="SELL">賣出 SELL</option>
                  <option value="DCA_BUY">定期定額 DCA_BUY</option>
                  <option value="DRIP">股息再投入 DRIP</option>
                  <option value="TRANSFER_IN">庫存匯入 TRANSFER_IN</option>
                </select>
              </label>
              <label className="ims-label">
                股數（支援零股碎股）
                <input className="ims-input" value={quantity} onChange={(e) => setQuantity(e.target.value)} required />
              </label>
              <label className="ims-label">
                成交單價
                <input className="ims-input" value={price} onChange={(e) => setPrice(e.target.value)} required />
              </label>
              <label className="ims-label">
                手續費（留空則為 UNKNOWN）
                <input className="ims-input" value={fee} onChange={(e) => setFee(e.target.value)} />
              </label>
              <label className="ims-label">
                幣別
                <select className="ims-input" value={currency} onChange={(e) => setCurrency(e.target.value as "TWD" | "USD")}>
                  <option value="TWD">TWD</option>
                  <option value="USD">USD</option>
                </select>
              </label>
              <label className="ims-label">
                交易日期
                <input className="ims-input" type="date" value={tradeDate} onChange={(e) => setTradeDate(e.target.value)} required />
              </label>
            </div>
            <button type="submit" className="ims-btn-primary">送出手動交易紀錄</button>
          </form>
        </section>

        <section className="ims-card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <h3 className="ims-card-title">CSV / Excel 匯入、Email 解析與報表匯出</h3>
          <label className="ims-label">
            上傳 CSV 或 Excel（.xlsx）交易檔
            <input
              type="file"
              accept=".csv,.xlsx"
              aria-label="上傳交易檔案"
              className="ims-input"
              onChange={(e) => void handleFileUpload(e.target.files?.[0] ?? null)}
            />
          </label>
          <label className="ims-label">
            成交通知 Email 內容預覽解析
            <textarea
              className="ims-input"
              rows={3}
              placeholder="貼上券商成交回報 Email 文字進行解析預覽..."
              value={emailText}
              onChange={(e) => setEmailText(e.target.value)}
            />
          </label>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button type="button" className="ims-btn-outline" onClick={() => void handleEmailPreview()}>
              解析 Email 預覽
            </button>
            <a className="ims-btn-outline" href="/api/v1/exports/transactions?format=csv" download="ims_transactions.csv" style={{ textDecoration: "none" }}>
              匯出 CSV
            </a>
            <a className="ims-btn-outline" href="/api/v1/exports/transactions?format=json" download="ims_transactions.json" style={{ textDecoration: "none" }}>
              匯出 JSON
            </a>
          </div>
        </section>
      </div>

      <section className="ims-card">
        <h3 className="ims-card-title">資料匯入批次紀錄</h3>
        <div className="ims-table-wrap">
          <table className="ims-table">
            <thead>
              <tr>
                <th>批次編號</th>
                <th>來源</th>
                <th>檔名／摘要</th>
                <th>狀態</th>
                <th>新增</th>
                <th>去重跳過</th>
                <th>錯誤</th>
                <th>建立時間</th>
              </tr>
            </thead>
            <tbody>
              {batches.map((b) => (
                <tr key={b.batch_id}>
                  <td className="ims-num">{b.batch_id}</td>
                  <td><span className="ims-badge ims-badge-unknown">{b.source_type}</span></td>
                  <td>{b.file_name}</td>
                  <td><span className="ims-badge ims-badge-ok">{b.status}</span></td>
                  <td className="ims-num">{b.inserted_count}</td>
                  <td className="ims-num">{b.duplicate_count}</td>
                  <td className="ims-num">{b.error_count}</td>
                  <td className="ims-num">{b.created_at_utc}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
