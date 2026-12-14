import { useCallback, useEffect, useState } from "react";
import { apiClient, ApiRequestError } from "../../services/apiClient";

interface TaishinEventRow {
  timestamp_utc: string;
  level: string;
  kind: string;
  message: string;
}

interface TaishinLiveQuote {
  symbol: string;
  name?: string | null;
  last_price?: string | null;
  ref_price?: string | null;
  open_price?: string | null;
  day_high?: string | null;
  day_low?: string | null;
  rise_stop_price?: string | null;
  fall_stop_price?: string | null;
  match_time?: string | null;
  updated_at_utc?: string | null;
}

interface TaishinInventoryRow {
  symbol: string;
  qty_custody: string;
  qty_odd: string;
  qty_credit: string;
  qty_debit: string;
  total_quantity: string;
  updated_at_utc: string;
}

interface TaishinStatusResponse {
  security: {
    read_only_enforced: boolean;
    auto_trading_enabled: boolean;
    localhost_only: boolean;
    credential_vault: string;
    has_stored_credentials: boolean;
    masked_username: string | null;
    plaintext_disk_storage: boolean;
  };
  broker: {
    sdk_installed: boolean;
    read_only_enforced: boolean;
    connected: boolean;
    is_sim: boolean;
    verified_status: string;
    accounts: { index: number; masked_account: string }[];
    orders_count: number;
    executions_count: number;
    inventory_count: number;
    inventory: TaishinInventoryRow[];
    last_error: string | null;
    last_sync_utc: string | null;
    events: TaishinEventRow[];
  };
  quote: {
    sdk_installed: boolean;
    solace_config_exists: boolean;
    read_only_enforced: boolean;
    connected: boolean;
    is_sim: boolean;
    exchange: string;
    verified: boolean | null;
    verified_message: string | null;
    subscribed_symbols: string[];
    live_quotes: TaishinLiveQuote[];
    last_error: string | null;
    events: TaishinEventRow[];
  };
}

export function TaishinBrokerPage() {
  const [status, setStatus] = useState<TaishinStatusResponse | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [isSim, setIsSim] = useState(true);
  const [symbolInput, setSymbolInput] = useState("2330, 0050, 2317");
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ kind: "ok" | "err"; text: string } | null>(null);

  const loadStatus = useCallback(async () => {
    try {
      const res = await apiClient.get<TaishinStatusResponse>("/api/v1/taishin/status");
      setStatus(res.data);
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiRequestError ? err.message : "無法載入台新證券連線狀態"
      });
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  // Auto-refresh live quotes & events every 3 seconds when connected
  useEffect(() => {
    if (!status?.broker.connected && !status?.quote.connected) return;
    const timer = window.setInterval(() => {
      void loadStatus();
    }, 3000);
    return () => window.clearInterval(timer);
  }, [status?.broker.connected, status?.quote.connected, loadStatus]);

  const runAction = async (label: string, fn: () => Promise<string>) => {
    setBusy(label);
    setNotice(null);
    try {
      const okMsg = await fn();
      setNotice({ kind: "ok", text: okMsg });
      await loadStatus();
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiRequestError ? err.message : String(err)
      });
    } finally {
      setBusy(null);
    }
  };

  const handleSaveCredentials = () =>
    void runAction("save-cred", async () => {
      if (!username.trim() || !password) {
        throw new Error("請輸入台新證券帳號與密碼");
      }
      const res = await apiClient.post<{ masked_username: string }>("/api/v1/taishin/credentials", {
        username: username.trim(),
        password
      });
      setPassword("");
      return `已透過 Windows 憑證管理員（DPAPI）加密儲存帳號 ${res.data.masked_username}（密碼已自畫面清空）`;
    });

  const handleClearCredentials = () =>
    void runAction("clear-cred", async () => {
      await apiClient.delete("/api/v1/taishin/credentials");
      setUsername("");
      setPassword("");
      return "已自本機憑證管理員清除台新證券憑證";
    });

  const handleBrokerConnect = () =>
    void runAction("broker-connect", async () => {
      const res = await apiClient.post<TaishinStatusResponse["broker"]>("/api/v1/taishin/broker/connect", {
        username: username.trim() || null,
        password: password || null,
        use_stored_credentials: true,
        is_sim: isSim,
        is_force: true,
        is_event: false
      });
      setPassword("");
      if (!res.data.connected) {
        throw new Error(res.data.last_error || "台新交易主機連線失敗");
      }
      return `台新交易主機連線成功（${isSim ? "驗證模式" : "正式唯讀模式"}，認證帳號數：${res.data.accounts.length}）`;
    });

  const handleBrokerDisconnect = () =>
    void runAction("broker-disconnect", async () => {
      await apiClient.post("/api/v1/taishin/broker/disconnect");
      return "已安全中斷台新交易主機連線";
    });

  const handleBrokerSync = () =>
    void runAction("broker-sync", async () => {
      const res = await apiClient.post<{ synced_accounts: string[] }>("/api/v1/taishin/broker/sync", {});
      return `已送出唯讀同步查詢（帳號：${res.data.synced_accounts.join(", ")}），資料將自動更新至持股與委託頁面`;
    });

  const handleQuoteConnect = () =>
    void runAction("quote-connect", async () => {
      const res = await apiClient.post<TaishinStatusResponse["quote"]>("/api/v1/taishin/quote/connect", {
        username: username.trim() || null,
        password: password || null,
        use_stored_credentials: true,
        exchange: "TWS",
        is_sim: isSim
      });
      setPassword("");
      if (!res.data.connected) {
        throw new Error(res.data.last_error || "台新行情主機連線失敗");
      }
      return `台新即時行情主機連線成功（TWS / ${isSim ? "驗證模式" : "正式行情"}）`;
    });

  const handleQuoteDisconnect = () =>
    void runAction("quote-disconnect", async () => {
      await apiClient.post("/api/v1/taishin/quote/disconnect");
      return "已中斷台新即時行情主機連線";
    });

  const handleSubscribe = (customSymbols?: string[]) =>
    void runAction("quote-sub", async () => {
      const list =
        customSymbols ??
        symbolInput
          .split(/[\s,，;；]+/)
          .map((s) => s.trim().toUpperCase())
          .filter(Boolean);
      if (list.length === 0) {
        throw new Error("請輸入至少一個台股代號（例如 2330）");
      }
      const res = await apiClient.post<{ newly_subscribed: string[]; failed: string[] }>(
        "/api/v1/taishin/quote/subscribe",
        { symbols: list }
      );
      return `已訂閱：${res.data.newly_subscribed.join(", ") || "無新增"}${
        res.data.failed.length ? `（失敗：${res.data.failed.join(", ")}）` : ""
      }`;
    });

  const handleUnsubscribe = (sym: string) =>
    void runAction("quote-unsub", async () => {
      await apiClient.post("/api/v1/taishin/quote/unsubscribe", { symbols: [sym] });
      return `已取消訂閱 ${sym}`;
    });

  const combinedEvents = [
    ...(status?.broker.events.map((e) => ({ ...e, channel: "交易帳務" })) ?? []),
    ...(status?.quote.events.map((e) => ({ ...e, channel: "即時行情" })) ?? [])
  ]
    .sort((a, b) => b.timestamp_utc.localeCompare(a.timestamp_utc))
    .slice(0, 20);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* Security Guard Banner */}
      <section className="ims-card" style={{ borderColor: "#0f766e" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
          <div>
            <h2 style={{ margin: 0, fontSize: 18 }}>台新證券 API 連線中心（MasterTradePy + SolPYAPI）</h2>
            <p className="ims-muted" style={{ margin: "4px 0 0" }}>
              嚴格唯讀監控架構：程式碼層級完全移除下單／改量／改價／刪單呼叫，所有連線僅限本機 127.0.0.1。
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <span className="ims-badge">🔒 嚴格唯讀</span>
            <span className="ims-badge">
              {status?.broker.sdk_installed ? "✅ MasterTradePy 已安裝" : "❌ 缺少 MasterTradePy"}
            </span>
            <span className="ims-badge">
              {status?.quote.sdk_installed ? "✅ PY_TradeD 已安裝" : "❌ 缺少 PY_TradeD"}
            </span>
            <span className="ims-badge">
              {status?.security.has_stored_credentials
                ? `🔐 DPAPI 已存憑證 (${status.security.masked_username})`
                : "🔓 尚未儲存憑證"}
            </span>
          </div>
        </div>
      </section>

      {notice && (
        <div
          className="ims-card"
          style={{ borderColor: notice.kind === "ok" ? "#16a34a" : "#dc2626" }}
          role="status"
        >
          {notice.kind === "ok" ? "✅ " : "⚠️ "}
          {notice.text}
        </div>
      )}

      {/* Step 1: Credentials & Mode */}
      <section className="ims-card">
        <h3 className="ims-card-title">步驟 1｜連線模式與安全憑證管理</h3>
        <div className="ims-grid-2">
          <div className="ims-form">
            <label className="ims-label">
              連線環境模式（首次使用請先以「驗證主機」完成台新線上驗證）
              <select
                className="ims-input"
                value={isSim ? "sim" : "live"}
                onChange={(e) => setIsSim(e.target.value === "sim")}
              >
                <option value="sim">🧪 線上驗證／模擬主機（is_sim=True，首次必跑）</option>
                <option value="live">🟢 正式台新主機（is_sim=False，嚴格唯讀查詢庫存與即時行情）</option>
              </select>
            </label>
            <label className="ims-label">
              台新證券身分證字號／帳號
              <input
                className="ims-input"
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder={
                  status?.security.has_stored_credentials
                    ? `已安全儲存 ${status.security.masked_username}（留空將直接沿用）`
                    : "輸入台新證券登入帳號"
                }
                autoComplete="off"
              />
            </label>
            <label className="ims-label">
              台新證券登入密碼（不會寫入磁碟或日誌，送出後自動清空）
              <input
                className="ims-input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={
                  status?.security.has_stored_credentials
                    ? "已安全儲存於 Windows 憑證管理員（留空將直接沿用）"
                    : "輸入密碼（可選擇僅本次連線或加密儲存）"
                }
                autoComplete="new-password"
              />
            </label>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <button
                type="button"
                className="ims-btn-outline"
                disabled={busy !== null}
                onClick={handleSaveCredentials}
              >
                🔐 安全存入 Windows 憑證管理員（DPAPI）
              </button>
              {status?.security.has_stored_credentials && (
                <button
                  type="button"
                  className="ims-btn-ghost"
                  disabled={busy !== null}
                  onClick={handleClearCredentials}
                >
                  🗑 清除已存憑證
                </button>
              )}
            </div>
          </div>

          <div className="ims-form" style={{ fontSize: 13 }}>
            <div style={{ fontWeight: 600 }}>🛡️ 資安保護與使用流程說明</div>
            <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.7 }}>
              <li>
                <strong>零明文落盤</strong>：勾選儲存時透過 Windows Credential Manager（DPAPI）加密保存，絕不寫入
                SQLite、<code>.env</code> 或 log；若不點儲存，直接按下方連線則為「僅本次工作階段」使用。
              </li>
              <li>
                <strong>先驗證、再正式</strong>：台新數位 API 首次使用須先以「驗證主機」登入一次，通過驗證後再切換「正式台新主機」查真實庫存與即時報價。
              </li>
              <li>
                <strong>雙因子與憑證</strong>：連線交易主機會自動執行 <code>CheckAccs</code> 雙因子認證，請確保電腦上的台新電子憑證有效。
              </li>
              <li>
                <strong>僅限台股</strong>：目前 <code>MasterTradePy</code> 與 <code>PY_TradeD</code> 支援台股（上市／上櫃）；美股複委託可持續透過「匯入與匯出」管理。
              </li>
            </ul>
          </div>
        </div>
      </section>

      {/* Step 2 & Step 3 side-by-side */}
      <div className="ims-grid-2">
        {/* Step 2: Broker (Inventory / Orders / Deals) */}
        <section className="ims-card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
            <h3 className="ims-card-title" style={{ margin: 0 }}>
              步驟 2｜交易主機（庫存／委託／成交回報）
            </h3>
            <span className="ims-badge">
              {status?.broker.connected
                ? `🟢 已連線 (${status.broker.is_sim ? "驗證" : "正式"})`
                : "⚪ 未連線"}
            </span>
          </div>
          <p className="ims-muted" style={{ fontSize: 13 }}>
            驗證狀態：{status?.broker.verified_status || "DISCONNECTED"}｜已同步庫存：
            {status?.broker.inventory_count ?? 0} 筆｜委託：{status?.broker.orders_count ?? 0}｜成交：
            {status?.broker.executions_count ?? 0}
          </p>
          {status?.broker.accounts && status.broker.accounts.length > 0 && (
            <div style={{ marginBottom: 10, fontSize: 13 }}>
              已認證帳號：
              {status.broker.accounts.map((a) => (
                <span key={a.index} className="ims-badge" style={{ marginLeft: 6 }}>
                  {a.masked_account}
                </span>
              ))}
            </div>
          )}
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 12 }}>
            {!status?.broker.connected ? (
              <button
                type="button"
                className="ims-btn-primary"
                disabled={busy !== null}
                onClick={handleBrokerConnect}
              >
                {busy === "broker-connect" ? "連線與雙因子認證中..." : "▶ 連線台新交易主機（唯讀）"}
              </button>
            ) : (
              <>
                <button
                  type="button"
                  className="ims-btn-primary"
                  disabled={busy !== null}
                  onClick={handleBrokerSync}
                >
                  {busy === "broker-sync" ? "同步中..." : "🔄 立即唯讀同步（庫存／委託／成交）"}
                </button>
                <button
                  type="button"
                  className="ims-btn-outline"
                  disabled={busy !== null}
                  onClick={handleBrokerDisconnect}
                >
                  ■ 中斷連線
                </button>
              </>
            )}
          </div>

          {status?.broker.inventory && status.broker.inventory.length > 0 && (
            <table className="ims-table">
              <thead>
                <tr>
                  <th>代號</th>
                  <th>集保股數</th>
                  <th>零股</th>
                  <th>融資</th>
                  <th>總股數</th>
                </tr>
              </thead>
              <tbody>
                {status.broker.inventory.map((row) => (
                  <tr key={row.symbol}>
                    <td>{row.symbol}</td>
                    <td>{row.qty_custody}</td>
                    <td>{row.qty_odd}</td>
                    <td>{row.qty_credit}</td>
                    <td>{row.total_quantity}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        {/* Step 3: Quote (Real-time Market Data) */}
        <section className="ims-card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
            <h3 className="ims-card-title" style={{ margin: 0 }}>
              步驟 3｜即時行情主機（Sol_D / 即時報價）
            </h3>
            <span className="ims-badge">
              {status?.quote.connected
                ? `🟢 已連線 (${status.quote.exchange} / ${status.quote.is_sim ? "驗證" : "正式"})`
                : "⚪ 未連線"}
            </span>
          </div>
          <p className="ims-muted" style={{ fontSize: 13 }}>
            Solace 設定檔：{status?.quote.solace_config_exists ? "✅ 就緒" : "❌ 缺少"}｜已訂閱標的：
            {status?.quote.subscribed_symbols.length ?? 0} 檔
            {status?.quote.verified !== null && status?.quote.verified !== undefined
              ? `｜行情驗證：${status.quote.verified ? "通過" : "未通過"}`
              : ""}
          </p>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 12 }}>
            {!status?.quote.connected ? (
              <button
                type="button"
                className="ims-btn-primary"
                disabled={busy !== null}
                onClick={handleQuoteConnect}
              >
                {busy === "quote-connect" ? "連線行情主機中..." : "▶ 連線台新即時行情主機"}
              </button>
            ) : (
              <button
                type="button"
                className="ims-btn-outline"
                disabled={busy !== null}
                onClick={handleQuoteDisconnect}
              >
                ■ 中斷行情連線
              </button>
            )}
          </div>

          <div style={{ display: "flex", gap: 8, marginBottom: 10 }}>
            <input
              className="ims-input"
              type="text"
              value={symbolInput}
              onChange={(e) => setSymbolInput(e.target.value)}
              placeholder="輸入台股代號，以逗號分隔（如 2330, 0050）"
            />
            <button
              type="button"
              className="ims-btn-outline"
              disabled={busy !== null || !status?.quote.connected}
              onClick={() => handleSubscribe()}
            >
              訂閱報價
            </button>
          </div>
          {status?.broker.inventory && status.broker.inventory.length > 0 && status.quote.connected && (
            <button
              type="button"
              className="ims-btn-ghost"
              style={{ marginBottom: 10 }}
              disabled={busy !== null}
              onClick={() => handleSubscribe(status.broker.inventory.map((i) => i.symbol))}
            >
              ⚡ 一鍵訂閱目前所有台新持股（{status.broker.inventory.length} 檔）
            </button>
          )}

          {status?.quote.subscribed_symbols && status.quote.subscribed_symbols.length > 0 && (
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 }}>
              {status.quote.subscribed_symbols.map((sym) => (
                <button
                  key={sym}
                  type="button"
                  className="ims-badge"
                  style={{ cursor: "pointer" }}
                  title="點擊取消訂閱"
                  onClick={() => handleUnsubscribe(sym)}
                >
                  {sym} ✕
                </button>
              ))}
            </div>
          )}

          {status?.quote.live_quotes && status.quote.live_quotes.length > 0 && (
            <table className="ims-table">
              <thead>
                <tr>
                  <th>代號</th>
                  <th>最新成交</th>
                  <th>參考價</th>
                  <th>最高 / 最低</th>
                  <th>漲停 / 跌停</th>
                </tr>
              </thead>
              <tbody>
                {status.quote.live_quotes.map((q) => (
                  <tr key={q.symbol}>
                    <td>
                      {q.symbol} {q.name ? `(${q.name})` : ""}
                    </td>
                    <td>{q.last_price ?? "—"}</td>
                    <td>{q.ref_price ?? "—"}</td>
                    <td>
                      {q.day_high ?? "—"} / {q.day_low ?? "—"}
                    </td>
                    <td>
                      {q.rise_stop_price ?? "—"} / {q.fall_stop_price ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>

      {/* Live Masked Event Log */}
      <section className="ims-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h3 className="ims-card-title" style={{ margin: 0 }}>
            台新 API 連線與驗證事件紀錄（自動去敏）
          </h3>
          <button type="button" className="ims-btn-ghost" onClick={() => void loadStatus()}>
            🔄 重新整理
          </button>
        </div>
        {combinedEvents.length === 0 ? (
          <p className="ims-muted">尚無連線事件。完成上方連線後，台新驗證狀態、庫存查詢與行情事件會即時顯示於此。</p>
        ) : (
          <table className="ims-table">
            <thead>
              <tr>
                <th>時間 (UTC)</th>
                <th>通道</th>
                <th>類型</th>
                <th>訊息</th>
              </tr>
            </thead>
            <tbody>
              {combinedEvents.map((ev, idx) => (
                <tr key={`${ev.timestamp_utc}-${idx}`}>
                  <td>{ev.timestamp_utc.slice(11, 19)}</td>
                  <td>{ev.channel}</td>
                  <td>{ev.kind}</td>
                  <td>{ev.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
