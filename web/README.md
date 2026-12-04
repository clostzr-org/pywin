# pywin control deck

A React + Vite catalog for the Windows scripts in this repository. It is a browsable field manual
with copyable commands, categories, pinning, detail drawers, and a browser crop studio.

The site is static by default. An optional local FastAPI server (in `../server`) adds real Python
endpoints, so the crop studio can render through Pillow instead of the browser canvas.

## Local development

```powershell
cd web
npm install
npm run dev
```

Run the optional backend alongside it:

```powershell
npm run server
```

Vite proxies `/api` to `http://127.0.0.1:8000`, and the crop studio switches to **PYTHON SERVER**
mode when `/api/health` answers.

## Build

```powershell
npm run build
```

The static output lands in `web/dist`.

## Run the whole thing locally

```powershell
npm run start
```

Builds the UI, then serves both the site and `/api` on `http://127.0.0.1:8000` via FastAPI.

## Deploy to Cloudflare Pages

```powershell
npm run deploy
```

This builds the site and uploads `dist` to the `pywin-dashboard` Pages project. The hosted site has
no backend, bindings, or runtime secrets; the crop studio falls back to canvas rendering there.

## Catalog data

Tool metadata lives in `src/data.ts`. When a script is added or renamed, update that file so the
deck stays in sync.

## API surface

The local server exposes:

- `GET /api/health` — readiness probe used by the UI
- `POST /api/crop` — multipart `file` plus `x`, `y`, `width`, `height`, `format`, `quality`; returns
  the encoded image
