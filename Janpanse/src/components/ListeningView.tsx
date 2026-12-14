import { useEffect, useMemo, useRef, useState } from 'react'
import {
  CheckCircle2,
  Circle,
  Headphones,
  ListMusic,
  Pause,
  Play,
  Repeat1,
  RotateCcw,
  RotateCw,
  Search,
  SkipBack,
  SkipForward,
  Star,
  Volume2,
} from 'lucide-react'

interface ListeningTrack {
  id: string
  lesson: string
  trackNo: number
  slug: string
  category: string
  filename: string
  sizeBytes: number
}

interface ListeningManifest {
  source: string
  totalTracks: number
  lessons: string[]
  tracks: ListeningTrack[]
}

interface ListeningProgress {
  completedIds: string[]
  favoriteIds: string[]
  lastTrackId: string | null
}

const STORAGE_KEY = 'kotonoha_listening_progress_v1'

const CATEGORY_LABELS: Record<string, { label: string; jp: string; badge: string }> = {
  kiku: { label: '聽力', jp: 'きく', badge: 'bg-[#edf2f6] text-[#2b4c65]' },
  hanasu: { label: '口說', jp: 'はなす', badge: 'bg-[#eef5ef] text-[#2f6846]' },
  katachi: { label: '句型', jp: 'かたち', badge: 'bg-[#f6f0e6] text-[#8a5a1f]' },
  kotoba: { label: '單字', jp: 'ことば', badge: 'bg-[#f3eef8] text-[#5e3d8c]' },
  kaiwa: { label: '對話', jp: 'かいわ', badge: 'bg-[#fbefec] text-[#b4432a]' },
  kana: { label: '假名', jp: 'かな', badge: 'bg-[#eef4f5] text-[#2c646d]' },
  kyoshitsu: { label: '教室用語', jp: 'きょうしつ', badge: 'bg-[#f2efe9] text-[#5a5650]' },
  yomu: { label: '朗讀', jp: 'よむ', badge: 'bg-[#f5eef2] text-[#80395c]' },
  other: { label: '其他', jp: 'その他', badge: 'bg-[#f2efe9] text-[#6b6863]' },
}

const SPEED_OPTIONS = [0.75, 1.0, 1.25, 1.5]

function loadProgress(): ListeningProgress {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return { completedIds: [], favoriteIds: [], lastTrackId: null }
    const parsed = JSON.parse(raw) as Partial<ListeningProgress>
    return {
      completedIds: Array.isArray(parsed.completedIds) ? parsed.completedIds : [],
      favoriteIds: Array.isArray(parsed.favoriteIds) ? parsed.favoriteIds : [],
      lastTrackId: typeof parsed.lastTrackId === 'string' ? parsed.lastTrackId : null,
    }
  } catch {
    return { completedIds: [], favoriteIds: [], lastTrackId: null }
  }
}

function saveProgress(progress: ListeningProgress) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(progress))
  } catch {
    // Ignore storage quota errors
  }
}

function formatTime(sec: number): string {
  if (!Number.isFinite(sec) || sec < 0) return '0:00'
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

function formatTrackTitle(track: ListeningTrack): string {
  const meta = CATEGORY_LABELS[track.category] ?? CATEGORY_LABELS.other
  return `第 ${track.lesson} 課 #${String(track.trackNo).padStart(2, '0')} · ${meta.label} (${track.slug})`
}

export function ListeningView() {
  const [manifest, setManifest] = useState<ListeningManifest | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [progress, setProgress] = useState<ListeningProgress>(() => loadProgress())

  const [selectedLesson, setSelectedLesson] = useState<string>('01')
  const [selectedCategory, setSelectedCategory] = useState<string>('ALL')
  const [keyword, setKeyword] = useState('')

  const [currentTrackId, setCurrentTrackId] = useState<string | null>(
    () => loadProgress().lastTrackId,
  )
  const [isPlaying, setIsPlaying] = useState(false)
  const [currentTime, setCurrentTime] = useState(0)
  const [duration, setDuration] = useState(0)
  const [playbackRate, setPlaybackRate] = useState(1.0)
  const [loopOne, setLoopOne] = useState(false)
  const [autoNext, setAutoNext] = useState(true)
  const [audioError, setAudioError] = useState<string | null>(null)

  const audioRef = useRef<HTMLAudioElement | null>(null)
  const shouldAutoPlayRef = useRef(false)

  useEffect(() => {
    let active = true
    fetch('/data/listening-manifest.json')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json() as Promise<ListeningManifest>
      })
      .then((data) => {
        if (!active) return
        setManifest(data)
        setLoadError(null)
        setCurrentTrackId((prev) => {
          if (prev && data.tracks.some((t) => t.id === prev)) return prev
          const firstLesson01 = data.tracks.find((t) => t.lesson === '01')
          return firstLesson01?.id ?? data.tracks[0]?.id ?? null
        })
      })
      .catch(() => {
        if (!active) return
        setLoadError('無法載入聽力音檔清單（/data/listening-manifest.json）。')
      })
    return () => {
      active = false
    }
  }, [])

  const completedSet = useMemo(() => new Set(progress.completedIds), [progress.completedIds])
  const favoriteSet = useMemo(() => new Set(progress.favoriteIds), [progress.favoriteIds])

  const allTracks = useMemo(() => manifest?.tracks ?? [], [manifest])

  const filteredTracks = useMemo(() => {
    const q = keyword.trim().toLowerCase()
    return allTracks.filter((t) => {
      if (selectedLesson !== 'ALL' && t.lesson !== selectedLesson) return false
      if (selectedCategory === 'FAV' && !favoriteSet.has(t.id)) return false
      if (
        selectedCategory !== 'ALL' &&
        selectedCategory !== 'FAV' &&
        t.category !== selectedCategory
      ) {
        return false
      }
      if (q) {
        const hay = `${t.id} ${t.lesson} ${t.slug} ${t.filename}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [allTracks, selectedLesson, selectedCategory, keyword, favoriteSet])

  const currentTrack = useMemo(
    () => allTracks.find((t) => t.id === currentTrackId) ?? null,
    [allTracks, currentTrackId],
  )

  const currentAudioUrl = useMemo(() => {
    if (!currentTrack) return ''
    return `/audio/x_audio_all/${encodeURIComponent(currentTrack.filename)}`
  }, [currentTrack])

  useEffect(() => {
    const el = audioRef.current
    if (!el) return
    el.playbackRate = playbackRate
  }, [playbackRate, currentAudioUrl])

  useEffect(() => {
    const el = audioRef.current
    if (!el || !currentAudioUrl) return
    el.load()
    if (shouldAutoPlayRef.current) {
      shouldAutoPlayRef.current = false
      el.play().catch(() => {
        setIsPlaying(false)
      })
    }
  }, [currentAudioUrl])

  const selectTrack = (track: ListeningTrack, autoPlay = true) => {
    if (track.id === currentTrackId && audioRef.current) {
      if (isPlaying) {
        audioRef.current.pause()
      } else {
        audioRef.current.play().catch(() => setIsPlaying(false))
      }
      return
    }
    shouldAutoPlayRef.current = autoPlay
    setAudioError(null)
    setCurrentTime(0)
    setDuration(0)
    setCurrentTrackId(track.id)
    setProgress((prev) => {
      if (prev.lastTrackId === track.id) return prev
      const next = { ...prev, lastTrackId: track.id }
      saveProgress(next)
      return next
    })
  }

  const togglePlayPause = () => {
    const el = audioRef.current
    if (!el || !currentTrack) return
    if (isPlaying) {
      el.pause()
    } else {
      el.play().catch(() => {
        setAudioError('音檔播放失敗，請確認是透過 start-web.bat（Vite 伺服器）開啟本網頁。')
      })
    }
  }

  const stepTrack = (delta: number) => {
    const pool = filteredTracks.length > 0 ? filteredTracks : allTracks
    if (pool.length === 0) return
    const idx = pool.findIndex((t) => t.id === currentTrackId)
    const nextIdx = idx === -1 ? 0 : (idx + delta + pool.length) % pool.length
    selectTrack(pool[nextIdx], true)
  }

  const seekBy = (deltaSec: number) => {
    const el = audioRef.current
    if (!el || !Number.isFinite(el.duration)) return
    el.currentTime = Math.max(0, Math.min(el.duration, el.currentTime + deltaSec))
  }

  const toggleCompleted = (trackId: string) => {
    setProgress((prev) => {
      const exists = prev.completedIds.includes(trackId)
      const nextCompleted = exists
        ? prev.completedIds.filter((id) => id !== trackId)
        : [...prev.completedIds, trackId]
      const next = { ...prev, completedIds: nextCompleted }
      saveProgress(next)
      return next
    })
  }

  const markCompleted = (trackId: string) => {
    setProgress((prev) => {
      if (prev.completedIds.includes(trackId)) return prev
      const next = { ...prev, completedIds: [...prev.completedIds, trackId] }
      saveProgress(next)
      return next
    })
  }

  const toggleFavorite = (trackId: string) => {
    setProgress((prev) => {
      const exists = prev.favoriteIds.includes(trackId)
      const nextFav = exists
        ? prev.favoriteIds.filter((id) => id !== trackId)
        : [trackId, ...prev.favoriteIds]
      const next = { ...prev, favoriteIds: nextFav }
      saveProgress(next)
      return next
    })
  }

  const handleEnded = () => {
    if (currentTrack) {
      markCompleted(currentTrack.id)
    }
    if (loopOne && audioRef.current) {
      audioRef.current.currentTime = 0
      audioRef.current.play().catch(() => setIsPlaying(false))
      return
    }
    if (autoNext) {
      stepTrack(1)
    } else {
      setIsPlaying(false)
    }
  }

  const lessonStats = useMemo(() => {
    const map: Record<string, { total: number; done: number }> = {}
    for (const t of allTracks) {
      if (!map[t.lesson]) map[t.lesson] = { total: 0, done: 0 }
      map[t.lesson].total += 1
      if (completedSet.has(t.id)) map[t.lesson].done += 1
    }
    return map
  }, [allTracks, completedSet])

  const overallPercent =
    allTracks.length > 0 ? Math.round((completedSet.size / allTracks.length) * 100) : 0

  return (
    <div className="space-y-6">
      {/* Header */}
      <section className="rounded-2xl border border-[#e6e1d8] bg-white p-5 shadow-xs sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full bg-[#edf2f6] px-3 py-1 text-xs font-medium text-[#2b4c65]">
              <Headphones className="h-3.5 w-3.5" />
              真人教材音檔整合（X_audio_all）
            </div>
            <h1 className="font-jp-serif mt-2 text-2xl font-semibold text-[#2b2b2b]">
              日文聽力練習室
            </h1>
            <p className="mt-1 text-sm text-[#6b6863]">
              已整合 04_學習資源 的 {manifest?.totalTracks ?? 465} 筆課程音檔（第 00～18 課），支援倍速、單曲循環與自動連播。
            </p>
          </div>

          <div className="min-w-[180px] rounded-xl border border-[#e6e1d8] bg-[#faf8f5] px-4 py-3">
            <div className="flex items-center justify-between text-xs text-[#6b6863]">
              <span>總聽力進度</span>
              <span className="font-semibold text-[#2b4c65]">{overallPercent}%</span>
            </div>
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-[#e6e1d8]">
              <div
                className="h-full rounded-full bg-[#2b4c65] transition-all"
                style={{ width: `${overallPercent}%` }}
              />
            </div>
            <div className="mt-1.5 text-[11px] text-[#6b6863]">
              已聽 {completedSet.size} / {allTracks.length} 軌 · 收藏 {favoriteSet.size} 軌
            </div>
          </div>
        </div>
      </section>

      {loadError && (
        <div className="rounded-xl border border-[#c84b31]/30 bg-[#fbefec] px-4 py-3 text-sm text-[#c84b31]">
          {loadError}
        </div>
      )}

      {/* Player Card */}
      <section className="rounded-2xl border border-[#e6e1d8] bg-white p-5 shadow-xs">
        <audio
          ref={audioRef}
          src={currentAudioUrl}
          onPlay={() => setIsPlaying(true)}
          onPause={() => setIsPlaying(false)}
          onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
          onLoadedMetadata={(e) => {
            setDuration(e.currentTarget.duration)
            e.currentTarget.playbackRate = playbackRate
          }}
          onEnded={handleEnded}
          onError={() => {
            setIsPlaying(false)
            setAudioError(
              '無法讀取音檔串流。請確認是透過 start-web.bat（Vite 本機伺服器）開啟，且 04_學習資源/X_audio_all 資料夾存在。',
            )
          }}
        />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#2b4c65] text-white">
              <Volume2 className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-semibold text-[#2b2b2b]">
                {currentTrack ? formatTrackTitle(currentTrack) : '請從下方清單選擇音檔'}
              </div>
              <div className="text-xs text-[#6b6863]">
                {currentTrack ? currentTrack.filename : '尚未選擇音軌'}
              </div>
            </div>
          </div>

          {currentTrack && (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => toggleFavorite(currentTrack.id)}
                className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                  favoriteSet.has(currentTrack.id)
                    ? 'border-[#d49b38]/40 bg-[#fdf6e7] text-[#a66f14]'
                    : 'border-[#e6e1d8] bg-white text-[#6b6863] hover:text-[#2b2b2b]'
                }`}
              >
                <Star
                  className={`h-3.5 w-3.5 ${favoriteSet.has(currentTrack.id) ? 'fill-current' : ''}`}
                />
                {favoriteSet.has(currentTrack.id) ? '已收藏' : '收藏'}
              </button>
              <button
                type="button"
                onClick={() => toggleCompleted(currentTrack.id)}
                className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                  completedSet.has(currentTrack.id)
                    ? 'border-[#2f6846]/30 bg-[#eef5ef] text-[#2f6846]'
                    : 'border-[#e6e1d8] bg-white text-[#6b6863] hover:text-[#2b2b2b]'
                }`}
              >
                {completedSet.has(currentTrack.id) ? (
                  <CheckCircle2 className="h-3.5 w-3.5" />
                ) : (
                  <Circle className="h-3.5 w-3.5" />
                )}
                {completedSet.has(currentTrack.id) ? '已聽過' : '標記已聽'}
              </button>
            </div>
          )}
        </div>

        {/* Progress Bar */}
        <div className="mt-4 flex items-center gap-3">
          <span className="w-10 text-right font-mono text-xs text-[#6b6863]">
            {formatTime(currentTime)}
          </span>
          <input
            type="range"
            min={0}
            max={duration || 0}
            step={0.1}
            value={Math.min(currentTime, duration || 0)}
            onChange={(e) => {
              const val = Number(e.target.value)
              if (audioRef.current) audioRef.current.currentTime = val
              setCurrentTime(val)
            }}
            disabled={!currentTrack || duration === 0}
            className="h-1.5 flex-1 cursor-pointer accent-[#2b4c65]"
          />
          <span className="w-10 font-mono text-xs text-[#6b6863]">
            {formatTime(duration)}
          </span>
        </div>

        {/* Controls */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => stepTrack(-1)}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[#e6e1d8] bg-white text-[#2b2b2b] hover:bg-[#f2efe9]"
              title="上一首"
            >
              <SkipBack className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => seekBy(-3)}
              className="inline-flex h-9 items-center gap-1 rounded-lg border border-[#e6e1d8] bg-white px-2.5 text-xs font-medium text-[#2b2b2b] hover:bg-[#f2efe9]"
              title="倒退 3 秒"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              3s
            </button>
            <button
              type="button"
              onClick={togglePlayPause}
              disabled={!currentTrack}
              className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-[#2b4c65] text-white shadow-xs transition-transform hover:bg-[#233f54] active:scale-95 disabled:opacity-40"
              title={isPlaying ? '暫停' : '播放'}
            >
              {isPlaying ? <Pause className="h-5 w-5" /> : <Play className="ml-0.5 h-5 w-5" />}
            </button>
            <button
              type="button"
              onClick={() => seekBy(3)}
              className="inline-flex h-9 items-center gap-1 rounded-lg border border-[#e6e1d8] bg-white px-2.5 text-xs font-medium text-[#2b2b2b] hover:bg-[#f2efe9]"
              title="前進 3 秒"
            >
              3s
              <RotateCw className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => stepTrack(1)}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[#e6e1d8] bg-white text-[#2b2b2b] hover:bg-[#f2efe9]"
              title="下一首"
            >
              <SkipForward className="h-4 w-4" />
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center rounded-lg border border-[#e6e1d8] bg-[#faf8f5] p-0.5">
              {SPEED_OPTIONS.map((spd) => (
                <button
                  key={spd}
                  type="button"
                  onClick={() => setPlaybackRate(spd)}
                  className={`rounded-md px-2 py-1 text-xs font-medium transition-colors ${
                    playbackRate === spd
                      ? 'bg-[#2b4c65] text-white'
                      : 'text-[#6b6863] hover:text-[#2b2b2b]'
                  }`}
                >
                  {spd}x
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => setLoopOne((v) => !v)}
              className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                loopOne
                  ? 'border-[#2b4c65]/40 bg-[#edf2f6] text-[#2b4c65]'
                  : 'border-[#e6e1d8] bg-white text-[#6b6863]'
              }`}
            >
              <Repeat1 className="h-3.5 w-3.5" />
              單曲循環
            </button>

            <button
              type="button"
              onClick={() => setAutoNext((v) => !v)}
              className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                autoNext
                  ? 'border-[#2b4c65]/40 bg-[#edf2f6] text-[#2b4c65]'
                  : 'border-[#e6e1d8] bg-white text-[#6b6863]'
              }`}
            >
              <ListMusic className="h-3.5 w-3.5" />
              自動連播
            </button>
          </div>
        </div>

        {audioError && (
          <div className="mt-3 rounded-lg border border-[#c84b31]/30 bg-[#fbefec] px-3 py-2 text-xs text-[#c84b31]">
            {audioError}
          </div>
        )}
      </section>

      {/* Filters & Track List */}
      <section className="rounded-2xl border border-[#e6e1d8] bg-white p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          {/* Lesson Tabs */}
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setSelectedLesson('ALL')}
              className={`rounded-lg px-2.5 py-1 text-xs font-medium transition-colors ${
                selectedLesson === 'ALL'
                  ? 'bg-[#2b4c65] text-white'
                  : 'bg-[#f2efe9] text-[#6b6863] hover:text-[#2b2b2b]'
              }`}
            >
              全部 ({allTracks.length})
            </button>
            {(manifest?.lessons ?? []).map((lesson) => {
              const st = lessonStats[lesson] ?? { total: 0, done: 0 }
              const active = selectedLesson === lesson
              return (
                <button
                  key={lesson}
                  type="button"
                  onClick={() => setSelectedLesson(lesson)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-medium transition-colors ${
                    active
                      ? 'bg-[#2b4c65] text-white'
                      : 'bg-[#f2efe9] text-[#6b6863] hover:text-[#2b2b2b]'
                  }`}
                >
                  第{lesson}課
                  <span className={`ml-1 text-[10px] ${active ? 'text-white/80' : 'text-[#8c8881]'}`}>
                    {st.done}/{st.total}
                  </span>
                </button>
              )
            })}
          </div>
        </div>

        {/* Category + Search */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#e6e1d8] pt-4">
          <div className="flex flex-wrap items-center gap-1.5">
            {[
              { id: 'ALL', label: '全部分類' },
              { id: 'kiku', label: '聽力' },
              { id: 'hanasu', label: '口說' },
              { id: 'katachi', label: '句型' },
              { id: 'kotoba', label: '單字' },
              { id: 'kaiwa', label: '對話' },
              { id: 'kana', label: '假名' },
              { id: 'kyoshitsu', label: '教室用語' },
              { id: 'FAV', label: `★ 收藏 (${favoriteSet.size})` },
            ].map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => setSelectedCategory(cat.id)}
                className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                  selectedCategory === cat.id
                    ? 'border-[#2b4c65] bg-[#edf2f6] text-[#2b4c65]'
                    : 'border-[#e6e1d8] bg-white text-[#6b6863] hover:text-[#2b2b2b]'
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>

          <div className="relative w-full sm:w-56">
            <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-[#8c8881]" />
            <input
              type="text"
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              placeholder="搜尋檔名、課別、類型..."
              className="w-full rounded-lg border border-[#e6e1d8] bg-[#faf8f5] py-1.5 pr-3 pl-8 text-xs text-[#2b2b2b] focus:border-[#2b4c65] focus:outline-none"
            />
          </div>
        </div>

        {/* List */}
        <div className="mt-4 max-h-[460px] divide-y divide-[#f0ece4] overflow-y-auto rounded-xl border border-[#e6e1d8]">
          {filteredTracks.length === 0 ? (
            <div className="py-10 text-center text-sm text-[#6b6863]">
              沒有符合條件的音檔。
            </div>
          ) : (
            filteredTracks.map((track) => {
              const active = track.id === currentTrackId
              const done = completedSet.has(track.id)
              const fav = favoriteSet.has(track.id)
              const meta = CATEGORY_LABELS[track.category] ?? CATEGORY_LABELS.other
              return (
                <div
                  key={track.id}
                  className={`flex items-center justify-between gap-3 px-3.5 py-2.5 transition-colors ${
                    active ? 'bg-[#edf2f6]/70' : 'hover:bg-[#faf8f5]'
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => selectTrack(track, true)}
                    className="flex min-w-0 flex-1 items-center gap-3 text-left"
                  >
                    <span
                      className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${
                        active
                          ? 'bg-[#2b4c65] text-white'
                          : 'border border-[#e6e1d8] bg-white text-[#6b6863]'
                      }`}
                    >
                      {active && isPlaying ? (
                        <Pause className="h-3.5 w-3.5" />
                      ) : (
                        <Play className="ml-0.5 h-3.5 w-3.5" />
                      )}
                    </span>

                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs font-semibold text-[#2b4c65]">
                          {track.id}
                        </span>
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${meta.badge}`}
                        >
                          {meta.label} · {meta.jp}
                        </span>
                        <span className="truncate text-sm font-medium text-[#2b2b2b]">
                          {track.slug}
                        </span>
                      </div>
                      <div className="truncate text-[11px] text-[#8c8881]">{track.filename}</div>
                    </div>
                  </button>

                  <div className="flex shrink-0 items-center gap-1">
                    <button
                      type="button"
                      onClick={() => toggleFavorite(track.id)}
                      className={`rounded-md p-1.5 transition-colors ${
                        fav ? 'text-[#c98b1e]' : 'text-[#b5b0a6] hover:text-[#6b6863]'
                      }`}
                      title={fav ? '取消收藏' : '加入收藏'}
                    >
                      <Star className={`h-4 w-4 ${fav ? 'fill-current' : ''}`} />
                    </button>
                    <button
                      type="button"
                      onClick={() => toggleCompleted(track.id)}
                      className={`rounded-md p-1.5 transition-colors ${
                        done ? 'text-[#2f6846]' : 'text-[#b5b0a6] hover:text-[#6b6863]'
                      }`}
                      title={done ? '取消已聽標記' : '標記已聽'}
                    >
                      {done ? (
                        <CheckCircle2 className="h-4 w-4" />
                      ) : (
                        <Circle className="h-4 w-4" />
                      )}
                    </button>
                  </div>
                </div>
              )
            })
          )}
        </div>
      </section>
    </div>
  )
}
