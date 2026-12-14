import { useCallback, useEffect, useState } from "react";
import { useTheme } from "../../app/ThemeContext";
import { apiClient } from "../../services/apiClient";
import type { ColorConvention, SystemSettings } from "../../services/types";
import { detectPushCapability, registerWebPushDevice } from "../../sw/pushSupport";

interface HealthDetails {
  overall_status: string;
  environment: string;
  database: { engine: string; status: string; foreign_keys: boolean };
  scheduler: { status: string; single_instance_lock: boolean };
  outbox: { pending_events: number; dead_letter_events: number };
  stale_quotes_count: number;
  checked_at_utc: string;
}

interface AuditLogRow {
  audit_id: string;
  action: string;
  actor: string;
  target: string;
  detail: string;
  created_at_utc: string;
}

interface BackupRow {
  backup_id: string;
  file_name: string;
  sha256: string;
  size_bytes: number;
  excludes_secrets: boolean;
  created_at_utc: string;
}

interface BrokerRow {
  broker_code: string;
  broker_name: string;
  read_only_verified: boolean;
  api_status: string;
}

export function SettingsPage() {
  const {
    theme,
    setTheme,
    twColorConvention,
    usColorConvention,
    setTwColorConvention,
    setUsColorConvention,
    privacyMode,
    setPrivacyMode
  } = useTheme();
  const [settings, setSettings] = useState<SystemSettings | null>(null);
  const [health, setHealth] = useState<HealthDetails | null>(null);
  const [brokers, setBrokers] = useState<BrokerRow[]>([]);
  const [audits, setAudits] = useState<AuditLogRow[]>([]);
  const [backups, setBackups] = useState<BackupRow[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const pushCap = detectPushCapability();

  const loadAll = useCallback(async () => {
    const [sRes, hRes, bRes, aRes, bkRes] = await Promise.all([
      apiClient.get<SystemSettings>("/api/v1/settings"),
      apiClient.get<HealthDetails>("/api/v1/health/details"),
      apiClient.get<{ items: BrokerRow[] }>("/api/v1/brokers"),
      apiClient.get<{ items: AuditLogRow[] }>("/api/v1/audit-logs?limit=25"),
      apiClient.get<{ items: BackupRow[] }>("/api/v1/backups")
    ]);
    setSettings(sRes.data);
    setHealth(hRes.data);
    setBrokers(bRes.data.items);
    setAudits(aRes.data.items);
    setBackups(bkRes.data.items);
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const updateSettings = async (patch: Partial<SystemSettings>) => {
    const res = await apiClient.patch<SystemSettings>("/api/v1/settings", patch);
    setSettings(res.data);
    if (patch.theme) setTheme(patch.theme);
    if (patch.tw_color_convention) setTwColorConvention(patch.tw_color_convention);
    if (patch.us_color_convention) setUsColorConvention(patch.us_color_convention);
    if (patch.privacy_mode !== undefined) setPrivacyMode(patch.privacy_mode);
    setMsg("系統設定已儲存");
  };

  const createBackup = async () => {
    const res = await apiClient.post<BackupRow>("/api/v1/backups");
    setBackups((prev) => [res.data, ...prev]);
    setMsg(`已建立 SQLite WAL 安全備份 ${res.data.file_name}（排除機密）`);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {msg && (
        <div className="ims-card" style={{ borderColor: "var(--accent)" }}>
          {msg}
        </div>
      )}

      <div className="ims-grid-2">
        <section className="ims-card">
          <h3 className="ims-card-title">顯示與安全偏好設定</h3>
          <div className="ims-form">
            <label className="ims-label">
              外觀主題
              <select
                className="ims-input"
                value={theme}
                onChange={(e) => void updateSettings({ theme: e.target.value as "dark" | "light" })}
              >
                <option value="dark">深色模式 (Dark)</option>
                <option value="light">淺色模式 (Light)</option>
              </select>
            </label>
            <label className="ims-label">
              台股漲跌配色
              <select
                className="ims-input"
                value={twColorConvention}
                onChange={(e) => void updateSettings({ tw_color_convention: e.target.value as ColorConvention })}
              >
                <option value="RED_UP_GREEN_DOWN">紅漲綠跌（台股標準）</option>
                <option value="GREEN_UP_RED_DOWN">綠漲紅跌</option>
              </select>
            </label>
            <label className="ims-label">
              美股漲跌配色
              <select
                className="ims-input"
                value={usColorConvention}
                onChange={(e) => void updateSettings({ us_color_convention: e.target.value as ColorConvention })}
              >
                <option value="GREEN_UP_RED_DOWN">綠漲紅跌（美股標準）</option>
                <option value="RED_UP_GREEN_DOWN">紅漲綠跌</option>
              </select>
            </label>
            <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: "0.86rem" }}>
              <input
                type="checkbox"
                checked={privacyMode}
                onChange={(e) => void updateSettings({ privacy_mode: e.target.checked })}
              />
              啟用全域隱私遮蔽模式（隱藏帳戶金額與股數）
            </label>
            {settings && (
              <div className="ims-muted" style={{ fontSize: "0.8rem" }}>
                月費預算上限：NT${settings.subscription_budget_twd}｜真實券商 API：
                {settings.real_broker_api_locked ? "LOCKED（等待台新營業員回覆）" : "UNLOCKED"}
              </div>
            )}
          </div>
        </section>

        <section className="ims-card">
          <h3 className="ims-card-title">系統健康檢查與券商唯讀狀態</h3>
          {health && (
            <div style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: "0.85rem", marginBottom: 12 }}>
              <div>整體狀態：<span className="ims-badge ims-badge-ok">{health.overall_status}</span></div>
              <div>資料庫：{health.database.engine}（FK={String(health.database.foreign_keys)}）</div>
              <div>背景排程：{health.scheduler.status}（單實例鎖啟用）</div>
              <div>Outbox 積壓：{health.outbox.pending_events}｜Dead-Letter：{health.outbox.dead_letter_events}</div>
              <div>過期行情數：{health.stale_quotes_count}</div>
            </div>
          )}
          <div className="ims-table-wrap">
            <table className="ims-table">
              <thead>
                <tr><th>券商 Adapter</th><th>唯讀驗證</th><th>狀態</th></tr>
              </thead>
              <tbody>
                {brokers.map((b) => (
                  <tr key={b.broker_code}>
                    <td>{b.broker_name}</td>
                    <td>{b.read_only_verified ? "已驗證唯讀" : "未確認"}</td>
                    <td><span className="ims-badge ims-badge-unknown">{b.api_status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <section className="ims-card">
        <div className="ims-card-title">
          <span>PWA 行動裝置安裝與 Web Push 推播訂閱</span>
          <button
            type="button"
            className="ims-btn-outline"
            onClick={() => void registerWebPushDevice().then(setMsg)}
          >
            註冊本裝置推播
          </button>
        </div>
        <div className="ims-muted" style={{ fontSize: "0.84rem" }}>
          通知權限：<span className="ims-num">{pushCap.permission}</span>｜PWA 獨立模式：
          {pushCap.isStandalonePwa ? "是" : "否"}
        </div>
        {pushCap.needsIosHomeScreenInstall && (
          <div className="ims-alert-error" style={{ marginTop: 8 }}>
            偵測到 iOS 瀏覽器：請點選 Safari「分享」→「加入主畫面」，再從主畫面開啟即可接收 PWA Web Push 推播通知。
          </div>
        )}
      </section>

      <section className="ims-card">
        <div className="ims-card-title">
          <span>SQLite WAL 線上備份與安全校驗（不含機密）</span>
          <button type="button" className="ims-btn-primary" onClick={() => void createBackup()}>
            立即建立安全備份
          </button>
        </div>
        <div className="ims-table-wrap">
          <table className="ims-table">
            <thead>
              <tr><th>檔名</th><th>SHA-256</th><th>排除機密</th><th>建立時間</th></tr>
            </thead>
            <tbody>
              {backups.map((bk) => (
                <tr key={bk.backup_id}>
                  <td className="ims-num">{bk.file_name}</td>
                  <td className="ims-num">{bk.sha256.slice(0, 16)}...</td>
                  <td><span className="ims-badge ims-badge-ok">{bk.excludes_secrets ? "是" : "否"}</span></td>
                  <td className="ims-num">{bk.created_at_utc}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="ims-card">
        <h3 className="ims-card-title">稽核紀錄（Audit Log — 敏感資訊已遮罩）</h3>
        <div className="ims-table-wrap">
          <table className="ims-table">
            <thead>
              <tr><th>時間</th><th>操作</th><th>執行者</th><th>對象</th><th>說明</th></tr>
            </thead>
            <tbody>
              {audits.map((a) => (
                <tr key={a.audit_id}>
                  <td className="ims-num">{a.created_at_utc}</td>
                  <td className="ims-num">{a.action}</td>
                  <td>{a.actor}</td>
                  <td className="ims-num">{a.target}</td>
                  <td>{a.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
