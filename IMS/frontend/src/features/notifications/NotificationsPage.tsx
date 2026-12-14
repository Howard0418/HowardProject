import { useCallback, useEffect, useState, type FormEvent } from "react";
import { apiClient } from "../../services/apiClient";
import type { NotificationItem, NotificationQuotaItem } from "../../services/types";

export const ALL_20_RULE_TYPES: ReadonlyArray<{ code: string; label: string }> = [
  { code: "EXECUTION_FILLED", label: "全部成交" },
  { code: "EXECUTION_PARTIAL", label: "部分成交" },
  { code: "ORDER_SUBMITTED", label: "委託送出" },
  { code: "ORDER_CANCELLED", label: "委託取消" },
  { code: "ORDER_REJECTED", label: "委託拒絕" },
  { code: "PRICE_ABOVE", label: "股價高於門檻" },
  { code: "PRICE_BELOW", label: "股價低於門檻" },
  { code: "PCT_CHANGE_UP", label: "漲幅達標" },
  { code: "PCT_CHANGE_DOWN", label: "跌幅達標" },
  { code: "UNREALIZED_PNL_ABOVE", label: "未實現獲利達標" },
  { code: "UNREALIZED_PNL_BELOW", label: "未實現虧損達標" },
  { code: "RETURN_PCT_ABOVE", label: "報酬率高於門檻" },
  { code: "RETURN_PCT_BELOW", label: "報酬率低於門檻" },
  { code: "COST_GAP_ABOVE", label: "高於歷史買進成本" },
  { code: "COST_GAP_BELOW", label: "低於歷史買進成本" },
  { code: "DIVIDEND_EX_DATE_REMINDER", label: "除權息日提醒" },
  { code: "DIVIDEND_PAID", label: "股息入帳通知" },
  { code: "QUOTE_STALE", label: "行情過期警示" },
  { code: "CONNECTION_LOST", label: "API 斷線警示" },
  { code: "FREE_QUOTA_WARNING", label: "免費額度警告" }
];

interface RuleItem {
  rule_id: string;
  name: string;
  rule_type: string;
  symbol: string;
  threshold: string | null;
  priority: "LOW" | "NORMAL" | "HIGH" | "CRITICAL";
  cooldown_seconds: number;
  quiet_hours_bypass: boolean;
  privacy_mask: boolean;
  channels: string[];
  enabled: boolean;
}

interface ChannelItem {
  channel: string;
  display_name: string;
  enabled: boolean;
  has_secret: boolean;
  mode: string;
}

export function NotificationsPage({
  initialRules,
  initialQuotas,
  initialChannels,
  initialHistory
}: {
  initialRules?: RuleItem[];
  initialQuotas?: NotificationQuotaItem[];
  initialChannels?: ChannelItem[];
  initialHistory?: NotificationItem[];
}) {
  const [rules, setRules] = useState<RuleItem[]>(initialRules ?? []);
  const [quotas, setQuotas] = useState<NotificationQuotaItem[]>(initialQuotas ?? []);
  const [channels, setChannels] = useState<ChannelItem[]>(initialChannels ?? []);
  const [history, setHistory] = useState<NotificationItem[]>(initialHistory ?? []);

  // New rule form state
  const [name, setName] = useState("");
  const [ruleType, setRuleType] = useState("PRICE_ABOVE");
  const [symbol, setSymbol] = useState("2330");
  const [threshold, setThreshold] = useState("1100.00");
  const [priority, setPriority] = useState<"LOW" | "NORMAL" | "HIGH" | "CRITICAL">("HIGH");
  const [cooldown, setCooldown] = useState(300);
  const [privacyMask, setPrivacyMask] = useState(false);

  // Channel secret update (cleared immediately after save; NEVER echoed back)
  const [secretInputs, setSecretInputs] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    const [rRes, qRes, cRes, hRes] = await Promise.all([
      apiClient.get<{ items: RuleItem[] }>("/api/v1/notifications/rules"),
      apiClient.get<{ items: NotificationQuotaItem[] }>("/api/v1/notifications/quotas"),
      apiClient.get<{ items: ChannelItem[] }>("/api/v1/notifications/channels"),
      apiClient.get<{ items: NotificationItem[] }>("/api/v1/notifications/history")
    ]);
    setRules(rRes.data.items);
    setQuotas(qRes.data.items);
    setChannels(cRes.data.items);
    setHistory(hRes.data.items);
  }, []);

  useEffect(() => {
    if (initialRules) return;
    void loadAll();
  }, [initialRules, loadAll]);

  const handleCreateRule = async (e: FormEvent) => {
    e.preventDefault();
    const res = await apiClient.post<RuleItem>("/api/v1/notifications/rules", {
      name: name.trim() || `${symbol} ${ruleType}`,
      rule_type: ruleType,
      symbol: symbol.trim() || "*",
      threshold: threshold.trim() || null,
      priority,
      cooldown_seconds: cooldown,
      privacy_mask: privacyMask,
      channels: ["WEB", "TELEGRAM"],
      enabled: true
    });
    setRules((prev) => [res.data, ...prev]);
    setName("");
    setFeedback("已新增通知規則");
  };

  const handleToggleRule = async (rule: RuleItem) => {
    const res = await apiClient.patch<RuleItem>(`/api/v1/notifications/rules/${rule.rule_id}`, {
      enabled: !rule.enabled
    });
    setRules((prev) => prev.map((r) => (r.rule_id === rule.rule_id ? res.data : r)));
  };

  const handleDeleteRule = async (ruleId: string) => {
    await apiClient.delete(`/api/v1/notifications/rules/${ruleId}`);
    setRules((prev) => prev.filter((r) => r.rule_id !== ruleId));
  };

  const handleUpdateQuota = async (channel: string, monthlyLimit: number, action: "STOP" | "FALLBACK") => {
    const res = await apiClient.patch<NotificationQuotaItem>("/api/v1/notifications/quotas", {
      channel,
      monthly_limit: monthlyLimit,
      exhausted_action: action
    });
    setQuotas((prev) => prev.map((q) => (q.channel === channel ? res.data : q)));
    setFeedback(`已更新 ${channel} 免費額度控管上限`);
  };

  const handleSaveChannelSecret = async (channel: string) => {
    const secretVal = secretInputs[channel] || "";
    const res = await apiClient.patch<ChannelItem>("/api/v1/notifications/channels", {
      channel,
      secret_value: secretVal || undefined
    });
    setChannels((prev) => prev.map((c) => (c.channel === channel ? res.data : c)));
    // Immediately clear plaintext input after saving
    setSecretInputs((prev) => ({ ...prev, [channel]: "" }));
    setFeedback(`已儲存 ${channel} 憑證（安全遮罩，不回顯明文）`);
  };

  const handleSendTest = async (channel: string) => {
    const res = await apiClient.post<NotificationItem>("/api/v1/notifications/test", {
      channel,
      message: "前端通知測試"
    });
    setHistory((prev) => [res.data, ...prev]);
    setFeedback(`已發送 ${channel} Mock 測試通知`);
  };

  const handleMarkRead = async (deliveryId: string) => {
    const res = await apiClient.post<NotificationItem>(`/api/v1/notifications/${deliveryId}/read`);
    setHistory((prev) => prev.map((h) => (h.delivery_id === deliveryId ? res.data : h)));
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {feedback && (
        <div className="ims-card" style={{ borderColor: "var(--accent)" }}>
          {feedback}
        </div>
      )}

      {/* 20-Rule Editor */}
      <section className="ims-card">
        <h3 className="ims-card-title">智慧通知規則管理（支援完整 20 類規則）</h3>
        <form onSubmit={(e) => void handleCreateRule(e)} style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 10, marginBottom: 16 }}>
          <input className="ims-input" placeholder="規則名稱" value={name} onChange={(e) => setName(e.target.value)} />
          <select className="ims-input" aria-label="規則類型" value={ruleType} onChange={(e) => setRuleType(e.target.value)}>
            {ALL_20_RULE_TYPES.map((rt) => (
              <option key={rt.code} value={rt.code}>{rt.label} ({rt.code})</option>
            ))}
          </select>
          <input className="ims-input" placeholder="標的代碼 (* 全部)" value={symbol} onChange={(e) => setSymbol(e.target.value)} />
          <input className="ims-input" placeholder="門檻數值" value={threshold} onChange={(e) => setThreshold(e.target.value)} />
          <select className="ims-input" aria-label="優先級" value={priority} onChange={(e) => setPriority(e.target.value as typeof priority)}>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="NORMAL">NORMAL</option>
            <option value="LOW">LOW</option>
          </select>
          <input className="ims-input" type="number" min={0} value={cooldown} onChange={(e) => setCooldown(Number(e.target.value))} placeholder="冷卻秒數" />
          <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: "0.84rem" }}>
            <input type="checkbox" checked={privacyMask} onChange={(e) => setPrivacyMask(e.target.checked)} />
            隱私遮蔽金額
          </label>
          <button type="submit" className="ims-btn-primary">新增通知規則</button>
        </form>

        <div className="ims-table-wrap">
          <table className="ims-table">
            <thead>
              <tr>
                <th>規則名稱</th>
                <th>類型</th>
                <th>標的</th>
                <th>門檻</th>
                <th>優先級</th>
                <th>冷卻(秒)</th>
                <th>狀態</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {rules.map((r) => (
                <tr key={r.rule_id}>
                  <td>{r.name}</td>
                  <td className="ims-num">{r.rule_type}</td>
                  <td>{r.symbol}</td>
                  <td className="ims-num">{r.threshold ?? "—"}</td>
                  <td><span className="ims-badge ims-badge-est">{r.priority}</span></td>
                  <td className="ims-num">{r.cooldown_seconds}</td>
                  <td>{r.enabled ? "啟用" : "停用"}</td>
                  <td style={{ display: "flex", gap: 6 }}>
                    <button type="button" className="ims-btn-outline" onClick={() => void handleToggleRule(r)}>
                      {r.enabled ? "停用" : "啟用"}
                    </button>
                    <button type="button" className="ims-btn-outline" onClick={() => void handleDeleteRule(r.rule_id)}>
                      刪除
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Free Quota Monitor & 6 Channel Config */}
      <div className="ims-grid-2">
        <section className="ims-card">
          <h3 className="ims-card-title">免費額度控管（NT$0 硬上限零超額）</h3>
          {quotas.map((q) => (
            <div key={q.channel} style={{ borderBottom: "1px solid var(--border)", paddingBottom: 10, marginBottom: 10 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <strong>{q.channel}</strong>
                <span className="ims-badge ims-badge-ok">禁止付費超額</span>
              </div>
              <div className="ims-muted ims-num" style={{ fontSize: "0.82rem", margin: "4px 0 8px" }}>
                已用 {q.used_count}｜剩餘 {q.remaining_count ?? "無上限"}｜耗盡動作：{q.exhausted_action}（備援 {q.fallback_channel}）
              </div>
              {q.monthly_limit !== null && (
                <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                  <label style={{ fontSize: "0.8rem" }}>
                    {q.channel} 免費上限：
                    <input
                      aria-label={`${q.channel} 免費額度上限`}
                      className="ims-input"
                      type="number"
                      min={0}
                      defaultValue={q.monthly_limit}
                      style={{ width: 96, marginLeft: 6 }}
                      onBlur={(e) => void handleUpdateQuota(q.channel, Number(e.target.value), q.exhausted_action)}
                    />
                  </label>
                  <button
                    type="button"
                    className="ims-btn-outline"
                    onClick={() =>
                      void handleUpdateQuota(
                        q.channel,
                        q.monthly_limit ?? 0,
                        q.exhausted_action === "FALLBACK" ? "STOP" : "FALLBACK"
                      )
                    }
                  >
                    切換為 {q.exhausted_action === "FALLBACK" ? "STOP" : "FALLBACK"}
                  </button>
                </div>
              )}
            </div>
          ))}
        </section>

        <section className="ims-card">
          <h3 className="ims-card-title">六大通知管道設定（憑證不回顯明文）</h3>
          {channels.map((ch) => (
            <div key={ch.channel} style={{ borderBottom: "1px solid var(--border)", paddingBottom: 10, marginBottom: 10 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                <strong>{ch.display_name}</strong>
                <div style={{ display: "flex", gap: 6 }}>
                  <span className="ims-badge ims-badge-unknown">{ch.mode}</span>
                  <span className={`ims-badge ${ch.has_secret ? "ims-badge-ok" : "ims-badge-unknown"}`}>
                    {ch.has_secret ? "已設定憑證（不回顯）" : "未設定憑證"}
                  </span>
                </div>
              </div>
              <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                {["LINE", "TELEGRAM", "EMAIL"].includes(ch.channel) && (
                  <>
                    <input
                      type="password"
                      className="ims-input"
                      aria-label={`${ch.channel} 憑證輸入`}
                      placeholder="輸入 Token / Key（儲存後清除不回顯）"
                      value={secretInputs[ch.channel] || ""}
                      onChange={(e) => setSecretInputs((p) => ({ ...p, [ch.channel]: e.target.value }))}
                      style={{ flex: 1 }}
                    />
                    <button
                      type="button"
                      className="ims-btn-outline"
                      onClick={() => void handleSaveChannelSecret(ch.channel)}
                    >
                      安全儲存
                    </button>
                  </>
                )}
                <button
                  type="button"
                  className="ims-btn-outline"
                  onClick={() => void handleSendTest(ch.channel)}
                >
                  Mock 測試
                </button>
              </div>
            </div>
          ))}
        </section>
      </div>

      {/* Web Notification Center */}
      <section className="ims-card">
        <h3 className="ims-card-title">網站通知中心與發送紀錄</h3>
        <div className="ims-table-wrap">
          <table className="ims-table">
            <thead>
              <tr>
                <th>標題</th>
                <th>內容</th>
                <th>管道</th>
                <th>狀態</th>
                <th>已讀</th>
              </tr>
            </thead>
            <tbody>
              {history.map((n) => (
                <tr key={n.delivery_id}>
                  <td><strong>{n.title}</strong></td>
                  <td>{n.body}</td>
                  <td><span className="ims-badge ims-badge-unknown">{n.channel}</span></td>
                  <td><span className="ims-badge ims-badge-ok">{n.status}</span></td>
                  <td>
                    {n.is_read ? (
                      <span className="ims-muted">已讀</span>
                    ) : (
                      <button type="button" className="ims-btn-outline" onClick={() => void handleMarkRead(n.delivery_id)}>
                        標記已讀
                      </button>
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
