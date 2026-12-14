import fs from 'node:fs'
import path from 'node:path'
import type { IncomingMessage, ServerResponse } from 'node:http'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

const AUDIO_ROOT = path.resolve(import.meta.dirname, '../../04_學習資源/X_audio_all')
const AUDIO_PREFIX = '/audio/x_audio_all/'

function serveAudioMiddleware(
  req: IncomingMessage,
  res: ServerResponse,
  next: () => void,
) {
  const urlPath = (req.url ?? '').split('?')[0]
  if (!urlPath.startsWith(AUDIO_PREFIX)) {
    next()
    return
  }

  let filename: string
  try {
    filename = decodeURIComponent(urlPath.slice(AUDIO_PREFIX.length))
  } catch {
    res.statusCode = 400
    res.end('Bad Request')
    return
  }

  // Reject path traversal; only allow flat filenames inside AUDIO_ROOT
  if (!filename || filename.includes('/') || filename.includes('\\') || filename.includes('..')) {
    res.statusCode = 403
    res.end('Forbidden')
    return
  }

  const filePath = path.join(AUDIO_ROOT, filename)
  if (!fs.existsSync(filePath)) {
    res.statusCode = 404
    res.end('Not Found')
    return
  }

  const stat = fs.statSync(filePath)
  const total = stat.size
  const range = req.headers.range

  res.setHeader('Content-Type', 'audio/mpeg')
  res.setHeader('Accept-Ranges', 'bytes')
  res.setHeader('Cache-Control', 'public, max-age=3600')

  if (range) {
    const match = /bytes=(\d*)-(\d*)/.exec(range)
    if (match) {
      const start = match[1] ? Number.parseInt(match[1], 10) : 0
      const end = match[2] ? Math.min(Number.parseInt(match[2], 10), total - 1) : total - 1
      if (start >= total || start > end) {
        res.statusCode = 416
        res.setHeader('Content-Range', `bytes */${total}`)
        res.end()
        return
      }
      res.statusCode = 206
      res.setHeader('Content-Range', `bytes ${start}-${end}/${total}`)
      res.setHeader('Content-Length', end - start + 1)
      fs.createReadStream(filePath, { start, end }).pipe(res)
      return
    }
  }

  res.statusCode = 200
  res.setHeader('Content-Length', total)
  fs.createReadStream(filePath).pipe(res)
}

function localAudioPlugin(): Plugin {
  return {
    name: 'local-x-audio-all',
    configureServer(server) {
      server.middlewares.use(serveAudioMiddleware)
    },
    configurePreviewServer(server) {
      server.middlewares.use(serveAudioMiddleware)
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss(), localAudioPlugin()],
  server: {
    proxy: {
      '/api/nhk-rss': {
        target: 'https://www3.nhk.or.jp/rss/news',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api\/nhk-rss/, ''),
      },
      '/api/youtube': {
        target: 'https://www.youtube.com',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api\/youtube/, ''),
      },
    },
  },
})
