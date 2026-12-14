/**
 * Deterministic Fisher-Yates shuffle using a numeric seed so React useMemo
 * remains pure without calling Math.random() during render.
 */
export function seededShuffle<T>(items: readonly T[], seed: number): T[] {
  const arr = [...items]
  let s = seed | 0
  for (let i = arr.length - 1; i > 0; i--) {
    s = (s * 1664525 + 1013904223) | 0
    const j = Math.abs(s) % (i + 1)
    const tmp = arr[i]
    arr[i] = arr[j]
    arr[j] = tmp
  }
  return arr
}
