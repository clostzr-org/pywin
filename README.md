# pywin
python scripts for windows

## API keys

Secrets live only in `.env` at the repository root. Copy `.env.example` to `.env` and fill in your
own provider keys. `.env` is gitignored, along with every other `.env` variant.

The scripts read credentials from the environment; no API key belongs in source code.

## Web app

The `web` directory contains the **pywin control deck**, a React + Vite catalog for the scripts in
this repository. It lists every tool with search, categories, pinning, and copyable commands, and
includes a browser crop studio.

```powershell
cd web
npm install
npm run dev
```

### Local Python backend (optional)

The site is fully static by default. To let the app call real Python, start the FastAPI server:

```powershell
py -m pip install -r server\requirements.txt
cd web
npm run start        # builds the UI, then serves it on http://127.0.0.1:8000
```

For development with hot reload, run `npm run server` in one terminal (port 8000) and `npm run dev`
in another; Vite proxies `/api` to the backend. When the server is running, the crop studio shows
**PYTHON SERVER** and crops through Pillow. With no backend it falls back to the in-browser canvas.

### Deploy

Deploy the static site to Cloudflare Pages (unchanged, no backend required):

```powershell
cd web
npm run deploy
```

See `web/README.md` for details.

## Image cropping

Two ways to crop an image:

- **In the browser** — open the control deck and use **Crop studio**. Pick a file, frame the crop, and download PNG/JPG/WebP. Without a backend nothing is uploaded; with the local server running, the crop is rendered by Pillow.
- **On Windows** — run `py scripts\crop_image.py`. It opens a native file picker, lets you drag a
  crop rectangle, and saves the result with Pillow.
