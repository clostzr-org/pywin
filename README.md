# pywin
python scripts for windows

## API keys

Secrets live only in `.env` at the repository root. Copy `.env.example` to `.env` and fill in your
own provider keys. `.env` is gitignored, along with every other `.env` variant.

The scripts read credentials from the environment; no API key belongs in source code.

## Web app

The `web` directory contains the **pywin control deck**, a static React + Vite catalog for the
scripts in this repository. It lists every tool with search, categories, pinning, and copyable
commands. It does not execute scripts in the browser.

```powershell
cd web
npm install
npm run dev
```

Deploy the static site to Cloudflare Pages:

```powershell
cd web
npm run deploy
```

See `web/README.md` for details.
