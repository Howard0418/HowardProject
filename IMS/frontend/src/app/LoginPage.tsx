import { useState, type FormEvent } from "react";
import { MockBanner } from "../components/MockBanner";
import { useAuth } from "./AuthContext";

export function LoginPage() {
  const { initialized, environment, error, setupOwner, login } = useAuth();
  const [username, setUsername] = useState("owner");
  const [password, setPassword] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    if (password.length < 8) {
      setLocalError("密碼長度至少需 8 碼");
      return;
    }
    setSubmitting(true);
    try {
      if (initialized) {
        await login(username.trim(), password);
      } else {
        await setupOwner(username.trim(), password);
      }
    } catch (err) {
      setLocalError(err instanceof Error ? err.message : "認證失敗");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="ims-auth-wrapper">
      <MockBanner environment={environment} />
      <main className="ims-auth-card">
        <div className="ims-brand-row">
          <span className="ims-logo-dot" />
          <h1>IMS 個人投資監控系統</h1>
        </div>
        <p className="ims-subtitle">
          {initialized
            ? "請登入您的本機擁有者帳號（唯讀監控，無自動交易功能）"
            : "首次啟動：請建立本機擁有者帳號（密碼至少 8 碼）"}
        </p>

        <form onSubmit={handleSubmit} className="ims-form">
          <label className="ims-label">
            帳號名稱
            <input
              className="ims-input"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              minLength={3}
              autoComplete="username"
            />
          </label>
          <label className="ims-label">
            密碼
            <input
              className="ims-input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={8}
              placeholder="至少 8 個字元"
              autoComplete={initialized ? "current-password" : "new-password"}
            />
          </label>
          {(localError || error) && (
            <div className="ims-alert-error" role="alert">
              {localError || error}
            </div>
          )}
          <button className="ims-btn-primary" type="submit" disabled={submitting}>
            {submitting ? "處理中..." : initialized ? "登入系統" : "建立帳號並進入"}
          </button>
        </form>

        <div className="ims-security-footnote">
          <span>安全底線：NT$0 零月費｜唯讀監控｜禁止下單</span>
        </div>
      </main>
    </div>
  );
}
