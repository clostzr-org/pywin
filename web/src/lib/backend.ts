import type { Area } from 'react-easy-crop'
import type { CropFormat } from './cropImage'

const rawBase = import.meta.env.VITE_API_BASE ?? ''
export const API_BASE = rawBase.replace(/\/+$/, '')

const formatNames: Record<CropFormat, string> = {
  'image/png': 'png',
  'image/jpeg': 'jpeg',
  'image/webp': 'webp',
}

let healthCheck: Promise<boolean> | null = null

/** True when the local FastAPI server is answering on /api/health. */
export function checkBackend(): Promise<boolean> {
  if (!healthCheck) {
    healthCheck = (async () => {
      const controller = new AbortController()
      const timer = window.setTimeout(() => controller.abort(), 1500)
      try {
        const response = await fetch(`${API_BASE}/api/health`, {
          signal: controller.signal,
          cache: 'no-store',
        })
        if (!response.ok) return false
        if (!response.headers.get('content-type')?.includes('application/json')) return false
        const data = (await response.json()) as { ok?: boolean }
        return data.ok === true
      } catch {
        return false
      } finally {
        window.clearTimeout(timer)
      }
    })()
  }
  return healthCheck
}

type ServerCropOptions = {
  file: File
  crop: Area
  format: CropFormat
  quality: number
}

/** Upload the source file and let Pillow produce the crop. */
export async function cropViaServer({
  file,
  crop,
  format,
  quality,
}: ServerCropOptions): Promise<Blob> {
  const body = new FormData()
  body.append('file', file, file.name)
  body.append('x', String(Math.round(crop.x)))
  body.append('y', String(Math.round(crop.y)))
  body.append('width', String(Math.round(crop.width)))
  body.append('height', String(Math.round(crop.height)))
  body.append('format', formatNames[format])
  body.append('quality', String(Math.round(quality * 100)))

  const response = await fetch(`${API_BASE}/api/crop`, { method: 'POST', body })
  if (!response.ok) {
    let detail = `Server returned ${response.status}.`
    try {
      const payload = (await response.json()) as { detail?: string }
      if (payload.detail) detail = payload.detail
    } catch {
      // Response was not JSON; keep the status message.
    }
    throw new Error(detail)
  }
  return response.blob()
}
