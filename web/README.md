# pywin control deck

A static React + Vite catalog for the Windows scripts in this repository. It never executes
anything: it is a browsable field manual with copyable commands, categories, pinning, and detail
drawers.

## Local development

```powershell
cd web
npm install
npm run dev
```

## Build

```powershell
npm run build
```

The static output lands in `web/dist`.

## Deploy to Cloudflare Pages

```powershell
npm run deploy
```

This builds the site and uploads `dist` to the `pywin-dashboard` Pages project. The app has no
backend, bindings, or runtime secrets, so a plain static deployment is all it needs.

## Catalog data

Tool metadata lives in `src/data.ts`. When a script is added or renamed, update that file so the
deck stays in sync.
