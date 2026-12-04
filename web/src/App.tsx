import { useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowDown,
  ArrowUpRight,
  BookOpen,
  Check,
  Clapperboard,
  Copy,
  Crop,
  Eraser,
  ExternalLink,
  FolderClosed,
  Hammer,
  Layers,
  Monitor,
  Search,
  ShieldCheck,
  Sparkles,
  Star,
  Terminal,
  Wrench,
  X,
} from 'lucide-react'
import {
  categories,
  categoryMeta,
  repoUrl,
  sourceUrl,
  tools,
  type Category,
  type Tool,
} from './data'
import ImageCropper from './components/ImageCropper'
import './App.css'

type CategoryFilter = Category | 'All'
type SortMode = 'featured' | 'name' | 'category'

const categoryIcons = {
  AI: Sparkles,
  Files: FolderClosed,
  Windows: Monitor,
  Build: Hammer,
  Media: Clapperboard,
  Cleanup: Eraser,
} satisfies Record<Category, typeof Sparkles>

const launcherCount = 7

function GithubMark({ size = 18 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="currentColor"
      aria-hidden="true"
    >
      <path d="M12 .5C5.73.5.9 5.33.9 11.6c0 4.9 3.17 9.06 7.57 10.53.55.1.75-.24.75-.53v-2.05c-3.08.67-3.73-1.3-3.73-1.3-.5-1.28-1.23-1.62-1.23-1.62-1-.69.08-.68.08-.68 1.1.08 1.68 1.14 1.68 1.14.99 1.7 2.6 1.21 3.23.93.1-.72.39-1.21.7-1.49-2.46-.28-5.05-1.23-5.05-5.49 0-1.21.43-2.2 1.14-2.98-.11-.28-.5-1.41.11-2.94 0 0 .93-.3 3.05 1.14a10.5 10.5 0 0 1 5.55 0c2.12-1.44 3.05-1.14 3.05-1.14.61 1.53.22 2.66.11 2.94.71.78 1.14 1.77 1.14 2.98 0 4.27-2.6 5.2-5.07 5.48.4.35.76 1.03.76 2.08v3.09c0 .29.2.64.76.53a11.6 11.6 0 0 0 7.57-10.53C23.1 5.33 18.27.5 12 .5Z" />
    </svg>
  )
}

function loadFavorites(): string[] {
  try {
    const raw = localStorage.getItem('pywin-favorites')
    return raw ? (JSON.parse(raw) as string[]) : []
  } catch {
    return []
  }
}

function App() {
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState<CategoryFilter>('All')
  const [sort, setSort] = useState<SortMode>('featured')
  const [favorites, setFavorites] = useState<string[]>(loadFavorites)
  const [favoritesOnly, setFavoritesOnly] = useState(false)
  const [selected, setSelected] = useState<Tool | null>(null)
  const [cropOpen, setCropOpen] = useState(false)
  const [copied, setCopied] = useState<string | null>(null)
  const searchRef = useRef<HTMLInputElement>(null)
  const copyTimer = useRef<number | null>(null)

  const counts = useMemo(() => {
    const result = Object.fromEntries(
      categories.map((item) => [item, tools.filter((tool) => tool.category === item).length]),
    ) as Record<Category, number>
    return result
  }, [])

  const filteredTools = useMemo(() => {
    const needle = query.trim().toLowerCase()
    const matches = tools.filter((tool) => {
      const inCategory = category === 'All' || tool.category === category
      const inFavorites = !favoritesOnly || favorites.includes(tool.slug)
      if (!inCategory || !inFavorites) return false
      if (!needle) return true
      return [tool.name, tool.label, tool.file, tool.description, tool.category, ...tool.tags]
        .join(' ')
        .toLowerCase()
        .includes(needle)
    })

    return [...matches].sort((a, b) => {
      if (sort === 'name') return a.name.localeCompare(b.name)
      if (sort === 'category') {
        return a.category.localeCompare(b.category) || a.name.localeCompare(b.name)
      }
      return Number(Boolean(b.featured)) - Number(Boolean(a.featured)) || a.name.localeCompare(b.name)
    })
  }, [category, favorites, favoritesOnly, query, sort])

  useEffect(() => {
    try {
      localStorage.setItem('pywin-favorites', JSON.stringify(favorites))
    } catch {
      // Storage may be unavailable in private mode; favorites still work for the session.
    }
  }, [favorites])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      const isTyping =
        target?.tagName === 'INPUT' ||
        target?.tagName === 'TEXTAREA' ||
        target?.tagName === 'SELECT'

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        searchRef.current?.focus()
        return
      }

      if (event.key === '/' && !isTyping && !selected) {
        event.preventDefault()
        searchRef.current?.focus()
        return
      }

      if (event.key === 'Escape') {
        if (selected) {
          setSelected(null)
        } else if (query) {
          setQuery('')
        }
      }
    }

    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [query, selected])

  useEffect(() => {
    document.body.classList.toggle('drawer-open', Boolean(selected))
    return () => document.body.classList.remove('drawer-open')
  }, [selected])

  useEffect(() => {
    return () => {
      if (copyTimer.current) window.clearTimeout(copyTimer.current)
    }
  }, [])

  const copyText = async (text: string, key: string) => {
    try {
      await navigator.clipboard.writeText(text)
    } catch {
      const textarea = document.createElement('textarea')
      textarea.value = text
      textarea.style.position = 'fixed'
      textarea.style.opacity = '0'
      document.body.appendChild(textarea)
      textarea.select()
      document.execCommand('copy')
      textarea.remove()
    }

    setCopied(key)
    if (copyTimer.current) window.clearTimeout(copyTimer.current)
    copyTimer.current = window.setTimeout(() => setCopied(null), 1800)
  }

  const toggleFavorite = (slug: string) => {
    setFavorites((current) =>
      current.includes(slug) ? current.filter((item) => item !== slug) : [...current, slug],
    )
  }

  const chooseCategory = (next: CategoryFilter) => {
    setCategory(next)
    setFavoritesOnly(false)
    document.getElementById('tool-index')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const resetFilters = () => {
    setQuery('')
    setCategory('All')
    setFavoritesOnly(false)
    searchRef.current?.focus()
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <a className="brand" href="#top" aria-label="pywin control deck home">
          <span className="brand-mark">P</span>
          <span className="brand-copy">
            <strong>PYWIN</strong>
            <small>CONTROL DECK</small>
          </span>
        </a>

        <div className="sidebar-section">
          <p className="nav-label">INDEX</p>
          <button
            className={`nav-item ${category === 'All' && !favoritesOnly ? 'is-active' : ''}`}
            onClick={() => chooseCategory('All')}
          >
            <Layers size={16} strokeWidth={1.8} />
            <span>All tools</span>
            <span className="nav-count">{tools.length.toString().padStart(2, '0')}</span>
          </button>
          <button
            className={`nav-item ${favoritesOnly ? 'is-active' : ''}`}
            onClick={() => {
              setFavoritesOnly((current) => !current)
              document
                .getElementById('tool-index')
                ?.scrollIntoView({ behavior: 'smooth', block: 'start' })
            }}
          >
            <Star size={16} strokeWidth={1.8} />
            <span>Pinned</span>
            <span className="nav-count">{favorites.length.toString().padStart(2, '0')}</span>
          </button>
        </div>

        <div className="sidebar-section">
          <p className="nav-label">CATEGORIES</p>
          {categories.map((item) => {
            const Icon = categoryIcons[item]
            return (
              <button
                key={item}
                className={`nav-item ${category === item && !favoritesOnly ? 'is-active' : ''}`}
                onClick={() => chooseCategory(item)}
              >
                <Icon size={16} strokeWidth={1.8} />
                <span>{categoryMeta[item].label}</span>
                <span className="nav-count">{counts[item].toString().padStart(2, '0')}</span>
              </button>
            )
          })}
        </div>

        <div className="sidebar-section">
          <p className="nav-label">BROWSER TOOLS</p>
          <button
            className="nav-item nav-item-tool"
            onClick={() => setCropOpen(true)}
          >
            <Crop size={16} strokeWidth={1.8} />
            <span>Image cropper</span>
            <span className="nav-new">NEW</span>
          </button>
        </div>

        <div className="sidebar-note">
          <div className="note-top">
            <ShieldCheck size={15} />
            <span>LOCAL EXECUTION</span>
          </div>
          <p>
            Script cards are a static catalog. Copy a command and run it on Windows. The crop
            studio runs entirely in your browser.
          </p>
        </div>

        <div className="sidebar-footer">
          <a href={repoUrl} target="_blank" rel="noreferrer">
            <GithubMark size={15} />
            clostzr-org / pywin
            <ArrowUpRight size={13} />
          </a>
          <span className="build-tag">BUILD 001</span>
        </div>
      </aside>

      <div className="shell" id="top">
        <header className="topbar">
          <a className="mobile-brand" href="#top" aria-label="pywin control deck home">
            <span className="brand-mark">P</span>
            <strong>PYWIN</strong>
          </a>
          <div className="topbar-status">
            <span className="status-dot" />
            <span>LOCAL WORKSPACE</span>
            <span className="slash">/</span>
            <span className="muted">SCRIPT CATALOG</span>
          </div>

          <label className="search" htmlFor="tool-search">
            <Search size={17} strokeWidth={1.8} />
            <input
              ref={searchRef}
              id="tool-search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search tools, tags, commands…"
              autoComplete="off"
            />
            {query ? (
              <button
                type="button"
                className="search-clear"
                onClick={() => setQuery('')}
                aria-label="Clear search"
              >
                <X size={14} />
              </button>
            ) : (
              <kbd>Ctrl K</kbd>
            )}
          </label>

          <div className="topbar-actions">
            <span className="static-badge">
              <span />
              STATIC
            </span>
            <a
              className="icon-link"
              href={repoUrl}
              target="_blank"
              rel="noreferrer"
              aria-label="Open GitHub repository"
            >
              <GithubMark size={18} />
            </a>
          </div>
        </header>

        <main>
          <section className="hero">
            <div className="hero-copy">
              <div className="eyebrow">
                <span className="eyebrow-chip">PYWIN</span>
                <span>WINDOWS FIELD MANUAL</span>
                <span className="eyebrow-rule" />
                <span className="eyebrow-date">2026</span>
              </div>

              <h1>
                Small tools.
                <br />
                <span>Heavy</span> lifting.
              </h1>

              <p className="hero-lead">
                {tools.length} Windows utilities for the unglamorous jobs: renaming a folder,
                feeding the clipboard, compiling a scratch C++ file, or wiring up an AI key.
                Browse the deck, steal a command, run it locally.
              </p>

              <div className="hero-actions">
                <button
                  className="button button-primary"
                  onClick={() => {
                    searchRef.current?.focus()
                    document
                      .getElementById('tool-index')
                      ?.scrollIntoView({ behavior: 'smooth', block: 'start' })
                  }}
                >
                  Browse the deck
                  <ArrowDown size={16} />
                </button>
                <a className="button button-ghost" href={repoUrl} target="_blank" rel="noreferrer">
                  <BookOpen size={16} />
                  View source
                </a>
              </div>
            </div>

            <div className="quickstart" aria-label="Quick start terminal">
              <div className="quickstart-head">
                <div>
                  <Terminal size={15} />
                  <span>QUICK START</span>
                </div>
                <span className="quickstart-index">01</span>
              </div>
              <div className="terminal">
                <div className="terminal-line">
                  <span className="prompt">PS</span>
                  <span className="path">C:\github\pywin&gt;</span>
                  <span>cd pywin</span>
                </div>
                <div className="terminal-line">
                  <span className="prompt">PS</span>
                  <span className="path">pywin&gt;</span>
                  <span>py scripts\clpb.py -s</span>
                  <span className="string"> "ship it"</span>
                </div>
                <div className="terminal-line terminal-muted">
                  <span># clipboard now holds: ship it</span>
                </div>
                <div className="terminal-line terminal-muted">
                  <span># paste it into any app</span>
                  <span className="cursor" />
                </div>
              </div>
              <div className="quickstart-foot">
                <span>
                  <span className="tiny-dot" /> READY IN 2 STEPS
                </span>
                <span>NO INSTALL</span>
              </div>
            </div>
          </section>

          <section className="stats" aria-label="Deck statistics">
            <div className="stat">
              <strong>{tools.length.toString().padStart(2, '0')}</strong>
              <span>TOOLS</span>
            </div>
            <div className="stat">
              <strong>{categories.length.toString().padStart(2, '0')}</strong>
              <span>CATEGORIES</span>
            </div>
            <div className="stat">
              <strong>
                {tools.filter((tool) => tool.language === 'Python').length.toString().padStart(2, '0')}
              </strong>
              <span>PYTHON FILES</span>
            </div>
            <div className="stat">
              <strong>{launcherCount.toString().padStart(2, '0')}</strong>
              <span>CMD LAUNCHERS</span>
            </div>
            <div className="stat stat-wide">
              <div className="stat-icon">
                <Star size={16} />
              </div>
              <span>
                PINNED LOCALLY
                <small>Your favorites stay in this browser.</small>
              </span>
            </div>
          </section>

          <section className="studio-promo" aria-labelledby="studio-promo-title">
            <div className="studio-promo-copy">
              <div className="studio-promo-eyebrow">
                <span className="eyebrow-chip">NEW</span>
                <span>BROWSER TOOL / 01</span>
              </div>
              <h2 id="studio-promo-title">
                Crop an image.
                <br />
                <span>Right here.</span>
              </h2>
              <p>
                Open the crop studio, pick a photo, frame the part you want, and download a clean
                PNG, JPG, or WebP. The image never leaves your browser.
              </p>
              <div className="studio-promo-actions">
                <button className="button button-primary" onClick={() => setCropOpen(true)}>
                  <Crop size={16} />
                  Open crop studio
                </button>
                <span className="studio-promo-meta">
                  <ShieldCheck size={14} />
                  100% local
                </span>
              </div>
            </div>

            <div className="studio-promo-art" aria-hidden="true">
              <div className="studio-window">
                <div className="studio-window-bar">
                  <span className="window-dots">
                    <i />
                    <i />
                    <i />
                  </span>
                  <em>crop-studio</em>
                  <span className="studio-window-live">LOCAL</span>
                </div>
                <div className="studio-window-canvas">
                  <div className="studio-photo">
                    <div className="studio-sun" />
                    <div className="studio-hill studio-hill-back" />
                    <div className="studio-hill studio-hill-front" />
                  </div>
                  <div className="studio-frame">
                    <i className="studio-handle tl" />
                    <i className="studio-handle tr" />
                    <i className="studio-handle bl" />
                    <i className="studio-handle br" />
                    <span className="studio-frame-size">1080 × 1080</span>
                  </div>
                  <div className="studio-mini-toolbar">
                    <span className="is-active">1:1</span>
                    <span>4:3</span>
                    <span>16:9</span>
                  </div>
                </div>
              </div>
              <span className="studio-art-label">DRAG · ZOOM · EXPORT</span>
            </div>
          </section>

          <section className="tool-index" id="tool-index">
            <div className="section-head">
              <div>
                <p className="section-kicker">THE TOOLBOX</p>
                <h2>Tool index</h2>
              </div>
              <div className="index-meta">
                <span>
                  {filteredTools.length.toString().padStart(2, '0')} /{' '}
                  {tools.length.toString().padStart(2, '0')} shown
                </span>
                <span className="index-rule" />
              </div>
            </div>

            <div className="filters">
              <div className="chips" role="group" aria-label="Filter by category">
                <button
                  className={`chip ${category === 'All' && !favoritesOnly ? 'is-active' : ''}`}
                  onClick={() => {
                    setCategory('All')
                    setFavoritesOnly(false)
                  }}
                >
                  All
                  <span>{tools.length}</span>
                </button>
                {categories.map((item) => (
                  <button
                    key={item}
                    className={`chip ${category === item && !favoritesOnly ? 'is-active' : ''}`}
                    onClick={() => {
                      setCategory(item)
                      setFavoritesOnly(false)
                    }}
                  >
                    {categoryMeta[item].label}
                    <span>{counts[item]}</span>
                  </button>
                ))}
              </div>

              <div className="filter-actions">
                <button
                  className={`favorite-toggle ${favoritesOnly ? 'is-active' : ''}`}
                  onClick={() => setFavoritesOnly((current) => !current)}
                  aria-pressed={favoritesOnly}
                >
                  <Star size={15} fill={favoritesOnly ? 'currentColor' : 'none'} />
                  Pinned
                  {favorites.length > 0 && <span>{favorites.length}</span>}
                </button>
                <label className="sort">
                  <Wrench size={14} />
                  <span className="sr-only">Sort tools</span>
                  <select value={sort} onChange={(event) => setSort(event.target.value as SortMode)}>
                    <option value="featured">Featured</option>
                    <option value="name">A–Z</option>
                    <option value="category">Category</option>
                  </select>
                </label>
              </div>
            </div>

            {query && (
              <div className="search-summary">
                Results for <strong>“{query}”</strong>
                <button onClick={() => setQuery('')}>Clear</button>
              </div>
            )}

            {filteredTools.length > 0 ? (
              <div className="tool-grid">
                {filteredTools.map((tool, index) => {
                  const Icon = categoryIcons[tool.category]
                  const isPinned = favorites.includes(tool.slug)
                  return (
                    <article
                      key={tool.slug}
                      className="tool-card"
                      data-category={tool.category}
                      onClick={() => setSelected(tool)}
                    >
                      <div className="card-top">
                        <span className="card-number">
                          {(index + 1).toString().padStart(2, '0')}
                        </span>
                        <span className="card-category">
                          <Icon size={12} />
                          {tool.category}
                        </span>
                        <button
                          type="button"
                          className={`pin-button ${isPinned ? 'is-pinned' : ''}`}
                          onClick={(event) => {
                            event.stopPropagation()
                            toggleFavorite(tool.slug)
                          }}
                          aria-label={isPinned ? `Unpin ${tool.name}` : `Pin ${tool.name}`}
                          aria-pressed={isPinned}
                        >
                          <Star size={15} fill={isPinned ? 'currentColor' : 'none'} />
                        </button>
                      </div>

                      <div className="card-heading">
                        <div className="card-icon">
                          <Icon size={22} strokeWidth={1.5} />
                        </div>
                        <div>
                          <p className="card-label">{tool.label}</p>
                          <h3>
                            {tool.name}
                            <span>{tool.file.slice(tool.name.length)}</span>
                          </h3>
                        </div>
                      </div>

                      <p className="card-blurb">{tool.blurb}</p>

                      <div className="card-command">
                        <code>{tool.command}</code>
                        <button
                          type="button"
                          className={`copy-button ${copied === `${tool.slug}-card` ? 'is-copied' : ''}`}
                          onClick={(event) => {
                            event.stopPropagation()
                            copyText(tool.command, `${tool.slug}-card`)
                          }}
                          aria-label={`Copy command for ${tool.name}`}
                        >
                          {copied === `${tool.slug}-card` ? <Check size={14} /> : <Copy size={14} />}
                          {copied === `${tool.slug}-card` ? 'Copied' : 'Copy'}
                        </button>
                      </div>

                      <div className="card-foot">
                        <div className="card-tags">
                          {tool.tags.slice(0, 2).map((tag) => (
                            <span key={tag}>{tag}</span>
                          ))}
                        </div>
                        <span className="inspect">
                          Inspect
                          <ArrowUpRight size={14} />
                        </span>
                      </div>
                    </article>
                  )
                })}
              </div>
            ) : (
              <div className="empty-state">
                <div className="empty-icon">
                  <Search size={26} />
                </div>
                <h3>No tools on this shelf.</h3>
                <p>
                  {favoritesOnly
                    ? 'Pin a tool first, or widen the filter.'
                    : 'Try a different search or reset the filters.'}
                </p>
                <button className="button button-primary" onClick={resetFilters}>
                  Reset the deck
                </button>
              </div>
            )}
          </section>

          <section className="runbook">
            <div className="runbook-copy">
              <p className="section-kicker">OPERATOR NOTES</p>
              <h2>Three rules of the deck.</h2>
              <p>
                Nothing here is a service and nothing is hidden. These are local scripts with
                sharp edges — review before you run, point them at a copy first, and keep secrets
                in your environment file.
              </p>
            </div>
            <ol className="rules">
              <li>
                <span>01</span>
                <div>
                  <strong>Read the command</strong>
                  <p>Every card exposes the exact command. No hidden wrappers.</p>
                </div>
              </li>
              <li>
                <span>02</span>
                <div>
                  <strong>Start with a preview</strong>
                  <p>Rename and cleanup tools ask before touching files. Keep it that way.</p>
                </div>
              </li>
              <li>
                <span>03</span>
                <div>
                  <strong>Keep keys local</strong>
                  <p>API credentials belong in a parent .env, never in the deck or the repo.</p>
                </div>
              </li>
            </ol>
          </section>
        </main>

        <footer className="footer">
          <div>
            <span className="footer-mark">P</span>
            <span>PYWIN CONTROL DECK</span>
          </div>
          <div className="footer-meta">
            <span>STATIC · ZERO BACKEND</span>
            <span className="footer-dot" />
            <a href={repoUrl} target="_blank" rel="noreferrer">
              SOURCE
              <ArrowUpRight size={12} />
            </a>
            <span className="footer-dot" />
            <span>HOSTED ON CLOUDFLARE</span>
          </div>
        </footer>
      </div>

      {selected && (
        <div
          className="drawer-overlay"
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setSelected(null)
          }}
        >
          <section
            className="drawer"
            data-category={selected.category}
            role="dialog"
            aria-modal="true"
            aria-labelledby="drawer-title"
          >
            <div className="drawer-top" data-category={selected.category}>
              <div className="drawer-index">
                <span>{selected.category}</span>
                <span className="drawer-divider" />
                <span>{selected.language}</span>
              </div>
              <button
                className="drawer-close"
                onClick={() => setSelected(null)}
                aria-label="Close details"
              >
                <X size={18} />
              </button>
            </div>

            <div className="drawer-body">
              <div className="drawer-title-row">
                <div className="drawer-icon">
                  {(() => {
                    const Icon = categoryIcons[selected.category]
                    return <Icon size={26} strokeWidth={1.5} />
                  })()}
                </div>
                <div>
                  <p className="card-label">{selected.label}</p>
                  <h2 id="drawer-title">
                    {selected.name}
                    <span>{selected.file.slice(selected.name.length)}</span>
                  </h2>
                </div>
                <button
                  className={`pin-button drawer-pin ${
                    favorites.includes(selected.slug) ? 'is-pinned' : ''
                  }`}
                  onClick={() => toggleFavorite(selected.slug)}
                  aria-label={
                    favorites.includes(selected.slug)
                      ? `Unpin ${selected.name}`
                      : `Pin ${selected.name}`
                  }
                >
                  <Star
                    size={18}
                    fill={favorites.includes(selected.slug) ? 'currentColor' : 'none'}
                  />
                </button>
              </div>

              <p className="drawer-description">{selected.description}</p>

              <div className="drawer-section">
                <p className="drawer-label">RUN IT</p>
                {selected.examples.map((example) => {
                  const key = `${selected.slug}-${example.label}`
                  return (
                    <div className="example-row" key={example.label}>
                      <div>
                        <span>{example.label}</span>
                        <code>{example.command}</code>
                      </div>
                      <button
                        className={`copy-button ${copied === key ? 'is-copied' : ''}`}
                        onClick={() => copyText(example.command, key)}
                        aria-label={`Copy command: ${example.label}`}
                      >
                        {copied === key ? <Check size={14} /> : <Copy size={14} />}
                        {copied === key ? 'Copied' : 'Copy'}
                      </button>
                    </div>
                  )
                })}
              </div>

              <div className="drawer-columns">
                <div className="drawer-section">
                  <p className="drawer-label">WHAT IT DOES</p>
                  <ul className="detail-list">
                    {selected.abilities.map((ability) => (
                      <li key={ability}>
                        <Check size={13} />
                        {ability}
                      </li>
                    ))}
                  </ul>
                </div>
                <div className="drawer-section">
                  <p className="drawer-label">BEFORE YOU RUN</p>
                  <ul className="detail-list requirements">
                    {selected.requirements.map((requirement) => (
                      <li key={requirement}>
                        <span className="requirement-dot" />
                        {requirement}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="drawer-tags">
                {selected.tags.map((tag) => (
                  <span key={tag}>#{tag}</span>
                ))}
              </div>
            </div>

            <div className="drawer-foot">
              <span>
                <ShieldCheck size={14} />
                Runs locally. Review before executing.
              </span>
              <a href={sourceUrl(selected.file)} target="_blank" rel="noreferrer">
                Open source
                <ExternalLink size={13} />
              </a>
            </div>
          </section>
        </div>
      )}

      {cropOpen && <ImageCropper onClose={() => setCropOpen(false)} />}
    </div>
  )
}

export default App
