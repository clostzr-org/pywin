import type { Area } from 'react-easy-crop'

export type CropFormat = 'image/png' | 'image/jpeg' | 'image/webp'

type CropOptions = {
  imageSrc: string
  crop: Area
  format: CropFormat
  quality: number
}

function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image()
    image.onload = () => resolve(image)
    image.onerror = () => reject(new Error('The image could not be decoded.'))
    image.src = src
  })
}

export async function cropImage({
  imageSrc,
  crop,
  format,
  quality,
}: CropOptions): Promise<Blob> {
  const image = await loadImage(imageSrc)
  const width = Math.max(1, Math.round(crop.width))
  const height = Math.max(1, Math.round(crop.height))
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height

  const context = canvas.getContext('2d')
  if (!context) throw new Error('Canvas rendering is not available in this browser.')

  if (format === 'image/jpeg') {
    context.fillStyle = '#ffffff'
    context.fillRect(0, 0, width, height)
  }

  context.imageSmoothingEnabled = true
  context.imageSmoothingQuality = 'high'
  context.drawImage(
    image,
    Math.max(0, Math.round(crop.x)),
    Math.max(0, Math.round(crop.y)),
    width,
    height,
    0,
    0,
    width,
    height,
  )

  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (blob) resolve(blob)
        else reject(new Error('The browser could not create the cropped image.'))
      },
      format,
      format === 'image/png' ? undefined : quality,
    )
  })
}

export function extensionFor(format: CropFormat): string {
  if (format === 'image/jpeg') return 'jpg'
  if (format === 'image/webp') return 'webp'
  return 'png'
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function safeFileStem(name: string): string {
  const stem = name.replace(/\.[^.]+$/, '')
  return (
    stem
      .replace(/[<>:"/\\|?*\u0000-\u001f]/g, '')
      .trim()
      .slice(0, 80) || 'image'
  )
}
