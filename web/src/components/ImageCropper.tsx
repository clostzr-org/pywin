import { useEffect, useRef, useState } from 'react'
import Cropper, { type Area, type Point } from 'react-easy-crop'
import {
  AlertTriangle,
  Check,
  Crop,
  Download,
  ImagePlus,
  RotateCcw,
  ShieldCheck,
  Server,
  Upload,
  X,
} from 'lucide-react'
import 'react-easy-crop/react-easy-crop.css'
import { checkBackend, cropViaServer } from '../lib/backend'
import {
  cropImage,
  extensionFor,
  formatBytes,
  safeFileStem,
  type CropFormat,
} from '../lib/cropImage'

type ImageCropperProps = {
  onClose: () => void
}

type LoadedImage = {
  url: string
  file: File
  name: string
  size: number
  width: number
  height: number
}

const aspectPresets = [
  { label: '1:1', value: 1 },
  { label: '4:3', value: 4 / 3 },
  { label: '3:2', value: 3 / 2 },
  { label: '16:9', value: 16 / 9 },
  { label: '9:16', value: 9 / 16 },
]

const formats: Array<{ label: string; value: CropFormat; hint: string }> = [
  { label: 'PNG', value: 'image/png', hint: 'Lossless' },
  { label: 'JPG', value: 'image/jpeg', hint: 'Smallest' },
  { label: 'WEBP', value: 'image/webp', hint: 'Modern' },
]

function inspectImage(url: string): Promise<{ width: number; height: number }> {
  return new Promise((resolve, reject) => {
    const image = new Image()
    image.onload = () => resolve({ width: image.naturalWidth, height: image.naturalHeight })
    image.onerror = () => reject(new Error('That file could not be read as an image.'))
    image.src = url
  })
}

export default function ImageCropper({ onClose }: ImageCropperProps) {
  const [image, setImage] = useState<LoadedImage | null>(null)
  const [crop, setCrop] = useState<Point>({ x: 0, y: 0 })
  const [zoom, setZoom] = useState(1)
  const [aspect, setAspect] = useState(1)
  const [croppedArea, setCroppedArea] = useState<Area | null>(null)
  const [format, setFormat] = useState<CropFormat>('image/png')
  const [quality, setQuality] = useState(0.92)
  const [busy, setBusy] = useState(false)
  const [dragActive, setDragActive] = useState(false)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')
  const [serverReady, setServerReady] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    let active = true
    void checkBackend().then((ready) => {
      if (active) setServerReady(ready)
    })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    document.body.classList.add('crop-open')
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      document.body.classList.remove('crop-open')
    }
  }, [onClose])

  useEffect(() => {
    return () => {
      if (image) URL.revokeObjectURL(image.url)
    }
  }, [image])

  const loadFile = async (file?: File) => {
    if (!file) return
    setError('')
    setStatus('')
    if (file.type && !file.type.startsWith('image/')) {
      setError('Choose an image file (PNG, JPEG, WebP, GIF, or another browser-supported image).')
      return
    }
    if (file.size > 30 * 1024 * 1024) {
      setError('That image is over 30 MB. Use a smaller file.')
      return
    }

    const url = URL.createObjectURL(file)
    try {
      const { width, height } = await inspectImage(url)
      setImage({ url, file, name: file.name, size: file.size, width, height })
      setCrop({ x: 0, y: 0 })
      setZoom(1)
      setAspect(1)
      setCroppedArea(null)
      setFormat(file.type === 'image/jpeg' ? 'image/jpeg' : 'image/png')
      setStatus('Image loaded. Drag to reposition, then download your crop.')
    } catch {
      URL.revokeObjectURL(url)
      setError('That image could not be opened. Try a different file.')
    }
  }

  const resetFrame = () => {
    setCrop({ x: 0, y: 0 })
    setZoom(1)
    setAspect(1)
    setStatus('Frame reset.')
  }

  const download = async () => {
    if (!image || !croppedArea) return
    setBusy(true)
    setError('')
    setStatus('')
    try {
      let engine = 'browser canvas'
      let blob: Blob
      if (serverReady) {
        try {
          blob = await cropViaServer({
            file: image.file,
            crop: croppedArea,
            format,
            quality,
          })
          engine = 'Python + Pillow'
        } catch {
          blob = await cropImage({
            imageSrc: image.url,
            crop: croppedArea,
            format,
            quality,
          })
        }
      } else {
        blob = await cropImage({
          imageSrc: image.url,
          crop: croppedArea,
          format,
          quality,
        })
      }
      const objectUrl = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = objectUrl
      anchor.download = `${safeFileStem(image.name)}-crop.${extensionFor(format)}`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1500)
      setStatus(`Downloaded ${anchor.download} via ${engine}.`)
    } catch (downloadError) {
      setError(
        downloadError instanceof Error
          ? downloadError.message
          : 'The crop could not be generated.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <div
      className="crop-overlay"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <section
        className="crop-studio"
        role="dialog"
        aria-modal="true"
        aria-labelledby="crop-studio-title"
      >
        <header className="crop-head">
          <div className="crop-head-title">
            <span className="crop-kicker">
              <Crop size={14} />
              CROP STUDIO
            </span>
            <span className="crop-head-divider" />
            <span className="crop-filename">{image ? image.name : 'NO IMAGE LOADED'}</span>
          </div>
          <div className="crop-head-actions">
            <span
              className={`crop-local ${serverReady ? 'is-server' : ''}`}
              title={
                serverReady
                  ? 'Connected to the local FastAPI server; crops are rendered by Pillow.'
                  : 'No local server detected; crops are rendered in this tab.'
              }
            >
              {serverReady ? <Server size={13} /> : <ShieldCheck size={13} />}
              {serverReady ? 'PYTHON SERVER' : 'LOCAL ONLY'}
            </span>
            <button className="drawer-close" onClick={onClose} aria-label="Close crop studio">
              <X size={18} />
            </button>
          </div>
        </header>

        <div className="crop-body">
          <div
            className={`crop-stage ${image ? 'has-image' : 'is-empty'} ${
              dragActive ? 'is-dragging' : ''
            }`}
            onDragEnter={(event) => {
              event.preventDefault()
              setDragActive(true)
            }}
            onDragOver={(event) => event.preventDefault()}
            onDragLeave={(event) => {
              if (event.currentTarget === event.target) setDragActive(false)
            }}
            onDrop={(event) => {
              event.preventDefault()
              setDragActive(false)
              void loadFile(event.dataTransfer.files[0])
            }}
          >
            {image ? (
              <Cropper
                image={image.url}
                crop={crop}
                zoom={zoom}
                aspect={aspect}
                onCropChange={setCrop}
                onZoomChange={setZoom}
                onCropComplete={(_, pixels) => setCroppedArea(pixels)}
                objectFit="contain"
                showGrid
                restrictPosition
                onMediaLoaded={() => setError('')}
              />
            ) : (
              <div className="crop-empty">
                <div className="crop-empty-icon">
                  <ImagePlus size={30} strokeWidth={1.4} />
                </div>
                <h2 id="crop-studio-title">Choose an image to crop.</h2>
                <p>
                  Drop a file here or open the picker.{' '}
                  {serverReady
                    ? 'Crops are rendered by the local Python server on this machine.'
                    : 'The image stays in this browser and is never uploaded.'}
                </p>
                <button className="button button-primary" onClick={() => inputRef.current?.click()}>
                  <Upload size={15} />
                  Choose an image
                </button>
                <span className="crop-empty-hint">PNG · JPG · WEBP · GIF · up to 30 MB</span>
              </div>
            )}

            {image && (
              <>
                <div className="crop-stage-badge">
                  {image.width} × {image.height}px
                </div>
                <button
                  className="crop-choose-again"
                  onClick={() => inputRef.current?.click()}
                >
                  <ImagePlus size={13} />
                  Change image
                </button>
              </>
            )}

            {dragActive && (
              <div className="crop-drop-overlay">
                <Upload size={26} />
                <span>Drop to replace the image</span>
              </div>
            )}
          </div>

          <aside className="crop-panel">
            {image ? (
              <>
                <div className="crop-panel-section">
                  <div className="crop-panel-head">
                    <p className="crop-label">FRAME</p>
                    <button className="crop-reset" onClick={resetFrame}>
                      <RotateCcw size={12} />
                      Reset
                    </button>
                  </div>
                  <div className="aspect-grid">
                    {aspectPresets.map((preset) => (
                      <button
                        key={preset.label}
                        className={`aspect-button ${aspect === preset.value ? 'is-active' : ''}`}
                        onClick={() => {
                          setAspect(preset.value)
                          setCrop({ x: 0, y: 0 })
                          setZoom(1)
                        }}
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="crop-panel-section">
                  <div className="crop-panel-head">
                    <label className="crop-label" htmlFor="crop-zoom">
                      ZOOM
                    </label>
                    <span className="crop-value">{zoom.toFixed(1)}×</span>
                  </div>
                  <input
                    id="crop-zoom"
                    className="crop-range"
                    type="range"
                    min={1}
                    max={4}
                    step={0.01}
                    value={zoom}
                    onChange={(event) => setZoom(Number(event.target.value))}
                  />
                  <p className="crop-hint">Drag the image to reposition. Scroll to zoom.</p>
                </div>

                <div className="crop-panel-section">
                  <p className="crop-label">OUTPUT</p>
                  <div className="format-grid">
                    {formats.map((item) => (
                      <button
                        key={item.value}
                        className={`format-button ${format === item.value ? 'is-active' : ''}`}
                        onClick={() => setFormat(item.value)}
                      >
                        <strong>{item.label}</strong>
                        <span>{item.hint}</span>
                      </button>
                    ))}
                  </div>

                  {format !== 'image/png' && (
                    <div className="quality-row">
                      <div className="crop-panel-head">
                        <label className="crop-label" htmlFor="crop-quality">
                          QUALITY
                        </label>
                        <span className="crop-value">{Math.round(quality * 100)}%</span>
                      </div>
                      <input
                        id="crop-quality"
                        className="crop-range"
                        type="range"
                        min={0.5}
                        max={1}
                        step={0.01}
                        value={quality}
                        onChange={(event) => setQuality(Number(event.target.value))}
                      />
                    </div>
                  )}

                  <div className="crop-readout">
                    <span>CROP SIZE</span>
                    <strong>
                      {croppedArea
                        ? `${Math.round(croppedArea.width)} × ${Math.round(croppedArea.height)}`
                        : '—'}
                    </strong>
                  </div>
                  <div className="crop-readout">
                    <span>SOURCE</span>
                    <strong>{formatBytes(image.size)}</strong>
                  </div>
                </div>

                <div className="crop-panel-actions">
                  <button
                    className="button button-primary crop-download"
                    onClick={() => void download()}
                    disabled={busy || !croppedArea}
                  >
                    {busy ? (
                      'Preparing…'
                    ) : (
                      <>
                        <Download size={15} />
                        Download crop
                      </>
                    )}
                  </button>
                  <button
                    className="button button-ghost"
                    onClick={() => inputRef.current?.click()}
                  >
                    <ImagePlus size={15} />
                    Choose another
                  </button>
                </div>

                <p className="crop-privacy">
                  {serverReady ? <Server size={13} /> : <ShieldCheck size={13} />}
                  {serverReady
                    ? 'Handled by your local Python server on 127.0.0.1 — never sent to the internet.'
                    : 'Everything happens in this tab. Nothing is uploaded.'}
                </p>
              </>
            ) : (
              <div className="crop-panel-empty">
                <span className="crop-panel-index">01</span>
                <h3>How it works</h3>
                <ol>
                  <li>
                    <span>01</span>
                    Pick an image from your device.
                  </li>
                  <li>
                    <span>02</span>
                    Choose a frame and position the crop.
                  </li>
                  <li>
                    <span>03</span>
                    Download the result as PNG, JPG, or WebP.
                  </li>
                </ol>
                <div className="crop-panel-note">
                  <ShieldCheck size={14} />
                  <p>
                    {serverReady
                      ? 'No cloud, no accounts. The local Python server handles the file.'
                      : 'No uploads, no server, no account. The file stays on your machine.'}
                  </p>
                </div>
              </div>
            )}

            {(error || status) && (
              <div
                className={`crop-message ${error ? 'is-error' : 'is-success'}`}
                role="status"
                aria-live="polite"
              >
                {error ? <AlertTriangle size={14} /> : <Check size={14} />}
                <span>{error || status}</span>
              </div>
            )}
          </aside>
        </div>

        <footer className="crop-foot">
          <span>
            <span className="tiny-dot" />
            {serverReady ? 'PYTHON + PILLOW EXPORT' : 'CLIENT-SIDE CANVAS EXPORT'}
          </span>
          <span>
            {serverReady ? 'LOCAL SERVER · 127.0.0.1:8000' : 'NO UPLOAD · NO BACKEND'}
          </span>
        </footer>

        <input
          ref={inputRef}
          className="sr-only"
          type="file"
          accept="image/*"
          onChange={(event) => {
            void loadFile(event.target.files?.[0])
            event.target.value = ''
          }}
        />
      </section>
    </div>
  )
}
