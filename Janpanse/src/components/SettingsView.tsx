import React, { useEffect, useState } from 'react'
import { RefreshCw, RotateCcw, Volume2 } from 'lucide-react'
import {
  fetchVoicevoxSpeakers,
  getJapaneseVoices,
  speakJapanese,
  type VoicevoxSpeakerOption,
} from '../utils/speech'
import { DEFAULT_SETTINGS, type AppSettings } from '../utils/storage'

interface SettingsViewProps {
  settings: AppSettings
  onUpdateSettings: (patch: Partial<AppSettings>) => void
  onResetSettings: () => void
}

interface ToggleRowProps {
  title: string
  description: string
  checked: boolean
  onChange: (next: boolean) => void
}

const ToggleRow: React.FC<ToggleRowProps> = ({
  title,
  description,
  checked,
  onChange,
}) => (
  <div className="flex items-center justify-between gap-4 py-3.5 first:pt-0 last:pb-0">
    <div>
      <p className="text-sm font-medium text-[#2b2b2b]">{title}</p>
      <p className="mt-0.5 text-xs text-[#6b6863]">{description}</p>
    </div>
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full transition-colors ${
        checked ? 'bg-[#2b4c65]' : 'bg-[#e6e1d8]'
      }`}
    >
      <span
        className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
          checked ? 'translate-x-6' : 'translate-x-1'
        }`}
      />
    </button>
  </div>
)

export const SettingsView: React.FC<SettingsViewProps> = ({
  settings,
  onUpdateSettings,
  onResetSettings,
}) => {
  const [browserVoices, setBrowserVoices] = useState<SpeechSynthesisVoice[]>(() =>
    getJapaneseVoices(),
  )
  const [vvSpeakers, setVvSpeakers] = useState<VoicevoxSpeakerOption[]>([])
  const [vvStatus, setVvStatus] = useState<string | null>(null)
  const [vvLoading, setVvLoading] = useState(false)
  const [testSpeakError, setTestSpeakError] = useState<string | null>(null)

  useEffect(() => {
    const refresh = () => setBrowserVoices(getJapaneseVoices())
    refresh()
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.addEventListener?.('voiceschanged', refresh)
      return () => {
        window.speechSynthesis.removeEventListener?.('voiceschanged', refresh)
      }
    }
  }, [])

  const handleTestVoicevox = async () => {
    setVvLoading(true)
    setVvStatus(null)
    try {
      const speakers = await fetchVoicevoxSpeakers(settings.voicevoxUrl)
      setVvSpeakers(speakers)
      if (speakers.length > 0 && !speakers.some((s) => s.id === settings.voicevoxSpeakerId)) {
        onUpdateSettings({ voicevoxSpeakerId: speakers[0].id })
      }
      setVvStatus(`連線成功！已偵測到 ${speakers.length} 個 VOICEVOX 聲線。`)
    } catch {
      setVvStatus(
        '無法連線到本機 VOICEVOX（請確認已開啟 VOICEVOX 軟體，預設埠號 50021）。',
      )
    } finally {
      setVvLoading(false)
    }
  }

  const handleTestSpeak = () => {
    setTestSpeakError(null)
    speakJapanese('こんにちは、今日も日本語の勉強を頑張りましょう。', settings.speechRate, {
      voiceName: settings.selectedVoiceName,
      useVoicevox: settings.useVoicevox,
      voicevoxUrl: settings.voicevoxUrl,
      voicevoxSpeakerId: settings.voicevoxSpeakerId,
      onError: (reason) => {
        setTestSpeakError(
          reason === 'no-ja-voice'
            ? '試聽失敗：瀏覽器未偵測到日語語音包（且 VOICEVOX 未啟用或未連線）。'
            : '試聽失敗：目前瀏覽器不支援語音合成。',
        )
      },
    })
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e6e1d8] bg-white p-6">
        <div>
          <p className="font-jp-serif text-xs tracking-[0.2em] text-[#6b6863]">
            環境設定
          </p>
          <h1 className="mt-1 text-xl font-semibold text-[#2b2b2b]">
            網站開關與語音管理
          </h1>
          <p className="mt-1 text-xs text-[#6b6863]">
            所有開關會即時儲存於本機瀏覽器，不需重新整理即可套用。
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            onResetSettings()
            setVvStatus(null)
          }}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3.5 py-2 text-xs font-medium text-[#6b6863] hover:text-[#2b2b2b]"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          恢復預設設定
        </button>
      </div>

      {/* Appearance & Display Toggles */}
      <section className="rounded-xl border border-[#e6e1d8] bg-white p-6">
        <h2 className="mb-4 border-b border-[#f2efe9] pb-3 text-sm font-semibold text-[#2b2b2b]">
          介面與顯示開關
        </h2>
        <div className="divide-y divide-[#f2efe9]">
          <ToggleRow
            title="墨夜深色模式"
            description="切換為低對比深炭灰底色，適合夜間護眼閱讀。"
            checked={settings.theme === 'dark'}
            onChange={(v) => onUpdateSettings({ theme: v ? 'dark' : 'light' })}
          />
          <ToggleRow
            title="顯示漢字振假名（ふりがな）"
            description="在題目與選項的漢字上方顯示平假名讀音；關閉可測試純漢字閱讀。"
            checked={settings.showFurigana}
            onChange={(v) => onUpdateSettings({ showFurigana: v })}
          />
          <ToggleRow
            title="顯示鍵盤快捷鍵提示"
            description="在自由練習底部顯示 1–4 作答與方向鍵切題提示。"
            checked={settings.showShortcutHints}
            onChange={(v) => onUpdateSettings({ showShortcutHints: v })}
          />
        </div>
      </section>

      {/* Practice & Audio Behavior Toggles */}
      <section className="rounded-xl border border-[#e6e1d8] bg-white p-6">
        <h2 className="mb-4 border-b border-[#f2efe9] pb-3 text-sm font-semibold text-[#2b2b2b]">
          練習與自動發音開關
        </h2>
        <div className="divide-y divide-[#f2efe9]">
          <ToggleRow
            title="切換題目時自動朗讀"
            description="在自由練習與閃卡模式切換到新題目時，自動播放日語發音。"
            checked={settings.autoSpeakPrompt}
            onChange={(v) => onUpdateSettings({ autoSpeakPrompt: v })}
          />
          <ToggleRow
            title="作答後自動朗讀正解"
            description="在自由練習點選答案後，自動朗讀該題正解或例句。"
            checked={settings.autoSpeakAnswer}
            onChange={(v) => onUpdateSettings({ autoSpeakAnswer: v })}
          />
          <ToggleRow
            title="選項旁顯示個別發音按鈕"
            description="在每個日文選項右側顯示小喇叭，方便比對不同單字的讀音。"
            checked={settings.showOptionAudio}
            onChange={(v) => onUpdateSettings({ showOptionAudio: v })}
          />
        </div>
      </section>

      {/* Speech Engine & Voice Selection */}
      <section className="space-y-5 rounded-xl border border-[#e6e1d8] bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#f2efe9] pb-3">
          <div>
            <h2 className="text-sm font-semibold text-[#2b2b2b]">
              日語語音引擎與聲線管理
            </h2>
            <p className="mt-0.5 text-xs text-[#6b6863]">
              可調整語速、選擇瀏覽器日語聲線，或啟用本機免費開源的 VOICEVOX 引擎。
            </p>
          </div>
          <button
            type="button"
            onClick={handleTestSpeak}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#2b4c65] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#20394d]"
          >
            <Volume2 className="h-3.5 w-3.5" />
            試聽目前語音
          </button>
        </div>

        {testSpeakError && (
          <div className="rounded-lg border border-[#c84b31]/30 bg-[#fbefec] px-3.5 py-2 text-xs text-[#c84b31]">
            {testSpeakError}
          </div>
        )}

        {/* Speech Rate */}
        <div>
          <label className="mb-2 block text-xs font-medium text-[#6b6863]">
            預設朗讀語速
          </label>
          <div className="flex gap-2">
            {[
              { rate: 0.75, label: '0.75x 慢速' },
              { rate: 0.92, label: '1.0x 標準' },
              { rate: 1.15, label: '1.15x 偏快' },
            ].map((item) => (
              <button
                key={item.rate}
                type="button"
                onClick={() => onUpdateSettings({ speechRate: item.rate })}
                className={`flex-1 rounded-lg border py-2 text-xs font-medium transition-colors ${
                  Math.abs(settings.speechRate - item.rate) < 0.05
                    ? 'border-[#2b4c65] bg-[#edf2f6] text-[#2b4c65]'
                    : 'border-[#e6e1d8] bg-[#faf8f5] text-[#6b6863]'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>

        {/* Browser Voice Selector */}
        <div>
          <div className="mb-1.5 flex items-center justify-between">
            <label className="text-xs font-medium text-[#6b6863]">
              瀏覽器日語聲線（偵測到 {browserVoices.length} 個日語語音）
            </label>
            <button
              type="button"
              onClick={() => setBrowserVoices(getJapaneseVoices())}
              className="inline-flex items-center gap-1 text-xs text-[#2b4c65] hover:underline"
            >
              <RefreshCw className="h-3 w-3" />
              重新偵測
            </button>
          </div>
          <select
            value={settings.selectedVoiceName}
            onChange={(e) => onUpdateSettings({ selectedVoiceName: e.target.value })}
            className="w-full rounded-lg border border-[#e6e1d8] bg-[#faf8f5] px-3 py-2 text-xs text-[#2b2b2b]"
          >
            <option value="">自動挑選最佳日語語音（預設）</option>
            {browserVoices.map((v) => (
              <option key={v.name} value={v.name}>
                {v.name} ({v.lang})
              </option>
            ))}
          </select>
        </div>

        {/* VOICEVOX Integration */}
        <div className="rounded-lg border border-[#e6e1d8] bg-[#faf8f5] p-4 space-y-4">
          <ToggleRow
            title="啟用 VOICEVOX 本機高音質語音引擎（免費開源）"
            description="開啟後優先透過本機 VOICEVOX 發音；若未開啟 VOICEVOX 軟體則自動退回瀏覽器語音。"
            checked={settings.useVoicevox}
            onChange={(v) => onUpdateSettings({ useVoicevox: v })}
          />

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#6b6863]">
                VOICEVOX 本機位址
              </label>
              <input
                type="text"
                value={settings.voicevoxUrl}
                onChange={(e) =>
                  onUpdateSettings({
                    voicevoxUrl: e.target.value || DEFAULT_SETTINGS.voicevoxUrl,
                  })
                }
                className="w-full rounded-lg border border-[#e6e1d8] bg-white px-3 py-1.5 text-xs text-[#2b2b2b]"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-[#6b6863]">
                VOICEVOX 角色聲線
              </label>
              <div className="flex gap-2">
                {vvSpeakers.length > 0 ? (
                  <select
                    value={settings.voicevoxSpeakerId}
                    onChange={(e) =>
                      onUpdateSettings({ voicevoxSpeakerId: Number(e.target.value) })
                    }
                    className="flex-1 rounded-lg border border-[#e6e1d8] bg-white px-2.5 py-1.5 text-xs text-[#2b2b2b]"
                  >
                    {vvSpeakers.map((sp) => (
                      <option key={sp.id} value={sp.id}>
                        {sp.label}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    type="number"
                    min={0}
                    value={settings.voicevoxSpeakerId}
                    onChange={(e) =>
                      onUpdateSettings({
                        voicevoxSpeakerId: Number(e.target.value) || 0,
                      })
                    }
                    className="w-24 rounded-lg border border-[#e6e1d8] bg-white px-3 py-1.5 text-xs text-[#2b2b2b]"
                    title="Speaker ID"
                  />
                )}
                <button
                  type="button"
                  onClick={handleTestVoicevox}
                  disabled={vvLoading}
                  className="rounded-lg border border-[#2b4c65]/40 bg-white px-3 py-1.5 text-xs font-medium text-[#2b4c65] hover:bg-[#edf2f6]"
                >
                  {vvLoading ? '偵測中...' : '測試連線'}
                </button>
              </div>
            </div>
          </div>

          {vvStatus && (
            <p className="text-xs text-[#2b4c65]">{vvStatus}</p>
          )}
        </div>
      </section>
    </div>
  )
}
