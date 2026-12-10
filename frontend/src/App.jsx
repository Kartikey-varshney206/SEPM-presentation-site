import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity,
  ArrowRight,
  Bus,
  Car,
  CheckCircle2,
  ChevronRight,
  Clock,
  Code2,
  Cpu,
  Download,
  ExternalLink,
  FileCode,
  FolderOpen,
  GraduationCap,
  Home,
  Layers,
  LogIn,
  LogOut,
  Package,
  Plane,
  Play,
  RefreshCw,
  Search,
  ShieldCheck,
  Ship,
  Terminal,
  TrainFront,
  XCircle,
} from 'lucide-react'

function normalizeApiBase(raw) {
  const trimmed = (raw || '').trim().replace(/\/+$/, '')
  if (!trimmed) return ''
  if (/^https?:\/\//i.test(trimmed)) return trimmed
  if (trimmed.startsWith('localhost') || trimmed.startsWith('127.0.0.1')) return `http://${trimmed}`
  return `https://${trimmed}`
}

const API_BASE = normalizeApiBase(import.meta.env.VITE_API_BASE)

function withApiBase(path) {
  if (!path || /^https?:\/\//i.test(path)) return path
  return `${API_BASE}${path.startsWith('/') ? path : `/${path}`}`
}

const ICON_MAP = {
  car: Car,
  bus: Bus,
  train: TrainFront,
  plane: Plane,
  ship: Ship,
  package: Package,
  cpu: Cpu,
  'graduation-cap': GraduationCap,
}

function parseHashRoute() {
  const raw = window.location.hash.replace(/^#\/?/, '')
  const parts = raw.split('/').filter(Boolean)
  if (parts[0] === 'pending') {
    return { view: 'pending', catId: null, agentId: null }
  }
  if (parts[0] === 'agents') {
    if (parts[1] && parts[2]) {
      return { view: 'agent', catId: parts[1], agentId: parts[2] }
    }
    if (parts[1]) {
      return { view: 'subagents', catId: parts[1], agentId: null }
    }
    return { view: 'categories', catId: null, agentId: null }
  }
  return { view: 'dashboard', catId: null, agentId: null }
}

function buildHash(view, catId = null, agentId = null) {
  if (view === 'pending') return '#/pending'
  if (view === 'categories') return '#/agents'
  if (view === 'subagents' && catId) return `#/agents/${catId}`
  if (view === 'agent' && catId && agentId) return `#/agents/${catId}/${agentId}`
  return '#/'
}

function BrandLogo() {
  return (
    <svg width="38" height="38" viewBox="0 0 64 64" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="sepmNavGrad" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#fb923c" />
          <stop offset="100%" stopColor="#ea580c" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="16" fill="url(#sepmNavGrad)" />
      <path d="M21 22L12 32L21 42" stroke="#ffffff" strokeWidth="4.2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M43 22L52 32L43 42" stroke="#ffffff" strokeWidth="4.2" strokeLinecap="round" strokeLinejoin="round" />
      <line x1="32" y1="21" x2="26" y2="38" stroke="#ffedd5" strokeWidth="2.5" strokeLinecap="round" />
      <line x1="32" y1="21" x2="38" y2="38" stroke="#ffedd5" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      <line x1="26" y1="38" x2="38" y2="38" stroke="#ffedd5" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="32" cy="21" r="4" fill="#ffffff" />
      <circle cx="26" cy="38" r="3.6" fill="#ffffff" />
      <circle cx="38" cy="38" r="3.6" fill="#ffffff" />
    </svg>
  )
}

function formatBytes(bytes) {
  if (!bytes) return ''
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function CategoryIcon({ name, size = 20 }) {
  const Icon = ICON_MAP[name] || Layers
  return <Icon size={size} />
}

function StatusTag({ agent }) {
  if (agent.status === 'pending') {
    return (
      <span className="tag pending">
        <Clock size={12} /> Awaiting ZIP
      </span>
    )
  }
  if (agent.runtime?.verified === true) {
    return (
      <span className="tag verified">
        <CheckCircle2 size={12} /> Working Live
      </span>
    )
  }
  if (agent.runtime?.verified === false) {
    return (
      <span className="tag failed">
        <XCircle size={12} /> Needs Check
      </span>
    )
  }
  return (
    <span className="tag available">
      <Activity size={12} /> Ready
    </span>
  )
}

export default function App() {
  const [catalog, setCatalog] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const initialRoute = useMemo(() => parseHashRoute(), [])
  const [view, setView] = useState(initialRoute.view)
  const [selectedCatId, setSelectedCatId] = useState(initialRoute.catId)
  const [selectedAgentId, setSelectedAgentId] = useState(initialRoute.agentId)

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')

  // Subagent live runner state
  const [activeTab, setActiveTab] = useState('run') // 'run' | 'embed' | 'code'
  const [running, setRunning] = useState(false)
  const [runResult, setRunResult] = useState(null)
  const [typedCmd, setTypedCmd] = useState('')
  const [isTyping, setIsTyping] = useState(false)
  const [queryInput, setQueryInput] = useState('')
  const [paramValues, setParamValues] = useState({})
  const [filesData, setFilesData] = useState({ files: [], selected: null, content: null })
  const [loadingFile, setLoadingFile] = useState(false)

  // Health sweep state
  const [sweeping, setSweeping] = useState(false)
  const [sweepReport, setSweepReport] = useState(null)
  const [sweepError, setSweepError] = useState(null)
  const [showAllSweepResults, setShowAllSweepResults] = useState(false)

  const loadedAgentRef = useRef(null)
  const typeTimerRef = useRef(null)

  const fetchCatalog = useCallback(async (silent = false) => {
    if (!silent) setLoading(true)
    try {
      const res = await fetch(withApiBase('/api/catalog'))
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      setCatalog(data)
      setError(null)
    } catch (err) {
      const target = API_BASE || 'http://127.0.0.1:8000'
      setError(`Backend unreachable at ${target} (${err.message}). Wait ~20s if Railway is starting up, or start FastAPI on port 8000.`)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    // Ensure initial URL has a valid hash so Chrome Back stays within the SPA
    if (!window.location.hash) {
      window.history.replaceState(initialRoute, '', '#/')
    }

    fetchCatalog()
    const timer = setInterval(async () => {
      try {
        const res = await fetch(withApiBase('/api/stats'))
        if (res.ok) {
          const stats = await res.json()
          setCatalog((prev) => (prev ? { ...prev, stats } : prev))
        }
      } catch {
        // ignore background poll failures
      }
    }, 5000)

    const onPopOrHash = () => {
      const route = parseHashRoute()
      setView(route.view)
      setSelectedCatId(route.catId)
      setSelectedAgentId(route.agentId)
      if (route.view !== 'agent') {
        loadedAgentRef.current = null
      }
      window.scrollTo(0, 0)
    }

    window.addEventListener('popstate', onPopOrHash)
    window.addEventListener('hashchange', onPopOrHash)
    return () => {
      clearInterval(timer)
      window.removeEventListener('popstate', onPopOrHash)
      window.removeEventListener('hashchange', onPopOrHash)
    }
  }, [fetchCatalog, initialRoute])

  const categories = catalog?.categories || []
  const subagents = catalog?.subagents || []
  const stats = catalog?.stats || {
    total_categories: 8,
    total_subagents: 66,
    uploaded_count: 55,
    pending_count: 11,
    verified_working_count: 0,
  }

  const selectedCategory = useMemo(
    () => categories.find((c) => c.id === selectedCatId) || null,
    [categories, selectedCatId],
  )

  const selectedAgent = useMemo(
    () => subagents.find((a) => a.id === selectedAgentId) || null,
    [subagents, selectedAgentId],
  )

  const categorySubagents = useMemo(() => {
    return subagents.filter((a) => {
      if (selectedCatId && a.category_id !== selectedCatId) return false
      if (statusFilter !== 'all' && a.status !== statusFilter) return false
      if (search.trim()) {
        const q = search.toLowerCase()
        return (
          a.name.toLowerCase().includes(q) ||
          a.function.toLowerCase().includes(q) ||
          (a.docs?.summary || '').toLowerCase().includes(q) ||
          a.tech.toLowerCase().includes(q)
        )
      }
      return true
    })
  }, [subagents, selectedCatId, statusFilter, search])

  const loadAgentFiles = useCallback(async (agentId, path = null) => {
    setLoadingFile(true)
    try {
      const url = path
        ? `/api/agents/${agentId}/files?path=${encodeURIComponent(path)}`
        : `/api/agents/${agentId}/files`
      const res = await fetch(withApiBase(url))
      if (res.ok) {
        setFilesData(await res.json())
      }
    } finally {
      setLoadingFile(false)
    }
  }, [])

  const executeAgent = useCallback(async (agentId, body = {}, fallbackQuery = '', fallbackParams = {}) => {
    if (typeTimerRef.current) {
      clearInterval(typeTimerRef.current)
      typeTimerRef.current = null
    }
    setRunning(true)
    setRunResult(null)
    setTypedCmd('')
    setIsTyping(true)

    const entryName = (body.entryName || 'agent.py').split('/').pop()
    const modeStr = body.mode && body.mode !== 'demo' ? ` --${body.mode}` : ''
    const qStr = (body.query || '').trim() ? ` "${(body.query || '').trim()}"` : ''
    const fullCmd = ` $ python ${entryName}${modeStr}${qStr}`

    let idx = 0
    let typingDone = false
    let fetchedData = null
    let fetchError = null
    let fetchDone = false

    const tryFinish = () => {
      if (!typingDone || !fetchDone) return
      if (fetchError) {
        setRunResult({ ok: false, stderr: String(fetchError), stdout: '' })
      } else if (fetchedData) {
        setRunResult(fetchedData)
        if (fetchedData.stats) {
          setCatalog((prev) => {
            if (!prev) return prev
            return {
              ...prev,
              stats: fetchedData.stats,
              subagents: prev.subagents.map((s) =>
                s.id === agentId
                  ? { ...s, runtime: { ...(s.runtime || {}), verified: Boolean(fetchedData.ok), duration_ms: fetchedData.duration_ms } }
                  : s,
              ),
            }
          })
        }
      }
      setRunning(false)
    }

    typeTimerRef.current = setInterval(() => {
      idx += 1
      setTypedCmd(fullCmd.slice(0, idx))
      if (idx >= fullCmd.length) {
        clearInterval(typeTimerRef.current)
        typeTimerRef.current = null
        setIsTyping(false)
        typingDone = true
        tryFinish()
      }
    }, 16)

    try {
      const payload = {
        mode: body.mode || 'demo',
        query: body.query !== undefined ? body.query : fallbackQuery,
        params: body.params !== undefined ? body.params : fallbackParams,
      }
      const res = await fetch(withApiBase(`/api/agents/${agentId}/run`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      fetchedData = await res.json()
    } catch (err) {
      fetchError = err
    } finally {
      fetchDone = true
      tryFinish()
    }
  }, [])

  // Initialize agent workspace cleanly WITHOUT auto-running until user clicks Run
  useEffect(() => {
    if (view !== 'agent' || !selectedAgent || selectedAgent.status === 'pending') return
    if (loadedAgentRef.current === selectedAgent.id) return
    loadedAgentRef.current = selectedAgent.id

    if (typeTimerRef.current) {
      clearInterval(typeTimerRef.current)
      typeTimerRef.current = null
    }
    setRunning(false)
    setIsTyping(false)
    setTypedCmd('')
    setRunResult(null)
    setQueryInput('')
    setActiveTab('run')

    const defaults = {}
      ; (selectedAgent.fields || []).forEach((f) => {
        defaults[f.name] = f.default
      })
    setParamValues(defaults)

    loadAgentFiles(selectedAgent.id)
  }, [view, selectedAgent, loadAgentFiles])

  const navigateTo = (nextView, catId = null, agentId = null) => {
    const targetHash = buildHash(nextView, catId, agentId)
    if (window.location.hash !== targetHash) {
      window.history.pushState({ view: nextView, catId, agentId }, '', targetHash)
    }
    if (typeTimerRef.current) {
      clearInterval(typeTimerRef.current)
      typeTimerRef.current = null
    }
    setRunning(false)
    setIsTyping(false)
    setTypedCmd('')
    setRunResult(null)
    setView(nextView)
    setSelectedCatId(catId)
    setSelectedAgentId(agentId)
    if (nextView !== 'agent') {
      loadedAgentRef.current = null
    }
    window.scrollTo(0, 0)
  }

  const goHome = () => navigateTo('dashboard')
  const goCategories = () => navigateTo('categories')
  const goPending = () => {
    setSearch('')
    navigateTo('pending')
  }

  const pendingGrouped = useMemo(() => {
    const q = search.trim().toLowerCase()
    const folderHint = { 'cat-2': 'agent 2/', 'cat-4': 'agent 4/', 'cat-7': 'agent 7/' }
    return categories
      .map((cat) => {
        const items = subagents.filter((a) => {
          if (a.category_id !== cat.id || a.status !== 'pending') return false
          if (!q) return true
          return (
            a.name.toLowerCase().includes(q) ||
            a.function.toLowerCase().includes(q) ||
            cat.title.toLowerCase().includes(q)
          )
        })
        return { category: cat, folder: folderHint[cat.id] || `agent ${cat.number}/`, items }
      })
      .filter((g) => g.items.length > 0)
  }, [categories, subagents, search])

  const openCategory = (catId) => {
    setSearch('')
    setStatusFilter('all')
    navigateTo('subagents', catId, null)
  }

  const openAgent = (agent) => {
    if (agent.status === 'pending') return
    loadedAgentRef.current = null
    navigateTo('agent', agent.category_id, agent.id)
  }

  const handleHealthSweep = async () => {
    setSweeping(true)
    setSweepReport(null)
    setSweepError(null)
    try {
      const res = await fetch(withApiBase('/api/health-check'), { method: 'POST' })
      if (!res.ok) {
        const txt = await res.text()
        throw new Error(`HTTP ${res.status}: ${txt.slice(0, 240)}`)
      }
      const data = await res.json()
      setSweepReport(data.report)
      await fetchCatalog(true)
    } catch (err) {
      setSweepError(err?.message || String(err))
    } finally {
      setSweeping(false)
    }
  }

  const paddedNum = selectedAgent ? String(selectedAgent.number).padStart(2, '0') : '00'

  return (
    <div>
      {/* Minimal Clean Topbar */}
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand" onClick={goHome}>
            <div className="brand-mark-svg">
              <BrandLogo />
            </div>
            <div>
              <div className="brand-title">Software Engineering &amp; Project Management</div>
              <div className="brand-sub">Transport AI Agents Repository</div>
            </div>
          </div>

          <div className="top-actions">
            {view !== 'dashboard' && (
              <button className="btn" onClick={goHome}>
                <Home size={15} /> Dashboard
              </button>
            )}
            {view !== 'categories' && view !== 'dashboard' && (
              <button className="btn" onClick={goCategories}>
                <Layers size={15} /> All 8 Agents
              </button>
            )}
            <button
              className={`btn ${view === 'pending' ? 'soft' : ''}`}
              onClick={goPending}
            >
              <Clock size={15} /> Awaiting ZIP ({stats.pending_count})
            </button>
            <button className="btn" onClick={() => fetchCatalog()} disabled={loading}>
              <RefreshCw size={15} className={loading ? 'spin' : ''} /> Sync
            </button>
          </div>
        </div>
      </header>

      <main className="container">
        {error && (
          <div className="main-fn-box" style={{ borderLeftColor: 'var(--rose)', color: 'var(--rose)' }}>
            {error}
          </div>
        )}

        {/* SCREEN 1: UNCLUTTERED DASHBOARD */}
        {view === 'dashboard' && (
          <section className="dashboard-shell">
            <div className="sepm-eyebrow">
              <span className="live-dot" /> SEPM &middot; Live Project Dashboard
            </div>
            <h1 className="dash-heading">Software Engineering and Project Management</h1>
            <p className="dash-subtitle">
              Unified portfolio of AI Agents in the Transport Industry — tracking every main domain,
              uploaded subagent source archive, live working status, and pending tracks.
            </p>

            {/* Big Bold Live Count Blocks */}
            <div className="big-stats-grid">
              <div className="big-stat-card highlight clickable" onClick={goCategories}>
                <div className="big-stat-label">AI Agents</div>
                <div className="big-stat-number mono" style={{ color: 'var(--orange)' }}>
                  {stats.total_categories}
                </div>
                <div className="big-stat-foot">Browse all 8 domains &rarr;</div>
              </div>

              <div className="big-stat-card">
                <div className="big-stat-label">Total Subagents</div>
                <div className="big-stat-number mono">{stats.total_subagents}</div>
                <div className="big-stat-foot">Across all 8 AI agents</div>
              </div>

              <div className="big-stat-card">
                <div className="big-stat-label">Working Live</div>
                <div className="big-stat-number mono" style={{ color: 'var(--emerald)' }}>
                  {stats.verified_working_count}
                </div>
                <div className="big-stat-foot">
                  Out of {stats.uploaded_count} uploaded
                </div>
              </div>

              <div className="big-stat-card clickable" onClick={goPending}>
                <div className="big-stat-label">Awaiting ZIP</div>
                <div className="big-stat-number mono" style={{ color: 'var(--amber)' }}>
                  {stats.pending_count}
                </div>
                <div className="big-stat-foot" style={{ color: 'var(--orange)', fontWeight: 600 }}>
                  View all {stats.pending_count} pending &rarr;
                </div>
              </div>
            </div>

            {sweepError && (
              <div
                className="main-fn-box"
                style={{
                  marginBottom: 24,
                  borderLeftColor: '#dc2626',
                  background: '#fef2f2',
                  color: '#991b1b',
                }}
              >
                <div style={{ fontWeight: 700, marginBottom: 4 }}>Live Verification Request Failed</div>
                <div className="mono" style={{ fontSize: '0.84rem' }}>{sweepError}</div>
              </div>
            )}

            {sweepReport && (
              <div
                className="main-fn-box"
                style={{
                  marginBottom: 24,
                  borderLeftColor: sweepReport.failed > 0 ? '#dc2626' : 'var(--emerald)',
                  background: sweepReport.failed > 0 ? '#fff5f5' : undefined,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
                  <div>
                    <strong>Live Verification Complete:</strong> {sweepReport.passed} / {sweepReport.checked}{' '}
                    uploaded subagents passed live execution (
                    <span style={{ color: sweepReport.failed > 0 ? '#dc2626' : 'var(--emerald)', fontWeight: 700 }}>
                      {sweepReport.failed} failed
                    </span>
                    ){sweepReport.total_duration_ms ? ` · ${(sweepReport.total_duration_ms / 1000).toFixed(1)}s` : ''}.
                  </div>
                  <button
                    type="button"
                    className="btn soft"
                    style={{ padding: '6px 12px', fontSize: '0.8rem' }}
                    onClick={() => setShowAllSweepResults((v) => !v)}
                  >
                    {showAllSweepResults ? 'Hide Checked List' : `Inspect All Checked (${sweepReport.checked})`}
                  </button>
                </div>

                {sweepReport.failed > 0 && (
                  <div style={{ marginTop: 14, display: 'grid', gap: 10 }}>
                    <div style={{ fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em', color: '#dc2626' }}>
                      Failed Subagents &amp; Debug Diagnostics ({sweepReport.failed})
                    </div>
                    {(sweepReport.failures || (sweepReport.results || []).filter((r) => !r.ok)).map((f) => (
                      <div
                        key={f.id}
                        style={{
                          padding: '12px 14px',
                          borderRadius: 12,
                          border: '1px solid #fecaca',
                          background: '#ffffff',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
                          <div>
                            <strong style={{ color: '#991b1b' }}>{f.id} · {f.name}</strong>
                            {f.entry_file && (
                              <div className="mono" style={{ fontSize: '0.74rem', color: 'var(--text-dim)', marginTop: 2 }}>
                                Entry: {f.entry_file} · {f.duration_ms} ms
                              </div>
                            )}
                          </div>
                          {f.category_id && (
                            <button
                              type="button"
                              className="btn soft"
                              style={{ padding: '5px 10px', fontSize: '0.78rem' }}
                              onClick={() => navigateTo('agent', f.category_id, f.id)}
                            >
                              Inspect Agent &rarr;
                            </button>
                          )}
                        </div>
                        <div
                          className="mono"
                          style={{
                            marginTop: 8,
                            padding: '8px 10px',
                            borderRadius: 8,
                            background: '#fef2f2',
                            color: '#b91c1c',
                            fontSize: '0.8rem',
                            fontWeight: 600,
                          }}
                        >
                          Reason: {f.error || 'Unknown execution error'}
                        </div>
                        {(f.stderr || f.stdout) && (
                          <pre
                            className="terminal"
                            style={{
                              marginTop: 8,
                              marginBottom: 0,
                              maxHeight: 180,
                              overflow: 'auto',
                              fontSize: '0.74rem',
                              whiteSpace: 'pre-wrap',
                            }}
                          >
                            {f.stderr ? `[stderr]\n${f.stderr}` : ''}
                            {f.stderr && f.stdout ? '\n\n' : ''}
                            {f.stdout ? `[stdout]\n${f.stdout}` : ''}
                          </pre>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {showAllSweepResults && Array.isArray(sweepReport.results) && (
                  <div
                    style={{
                      marginTop: 14,
                      maxHeight: 260,
                      overflowY: 'auto',
                      borderTop: '1px solid var(--border-strong)',
                      paddingTop: 10,
                      display: 'grid',
                      gridTemplateColumns: 'repeat(auto-fill, minmax(250px, 1fr))',
                      gap: 8,
                    }}
                  >
                    {sweepReport.results.map((r) => (
                      <div
                        key={r.id}
                        style={{
                          padding: '7px 10px',
                          borderRadius: 8,
                          border: `1px solid ${r.ok ? '#bbf7d0' : '#fecaca'}`,
                          background: r.ok ? '#f0fdf4' : '#fef2f2',
                          fontSize: '0.78rem',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          gap: 8,
                        }}
                      >
                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          <strong className="mono">{r.id}</strong> {r.name}
                        </span>
                        <span className="mono" style={{ color: r.ok ? '#15803d' : '#b91c1c', fontWeight: 700, flexShrink: 0 }}>
                          {r.ok ? 'PASS' : 'FAIL'} · {r.duration_ms}ms
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Primary Browse CTA Below */}
            <div className="browse-cta-card">
              <div>
                <h2 style={{ margin: '0 0 6px', fontSize: '1.25rem', fontWeight: 700 }}>
                  Explore All {stats.total_categories} Transport AI Agent Domains
                </h2>
                <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: '0.93rem' }}>
                  Open any domain to inspect its subagents, Input &rarr; Processing &rarr; Output workflow,
                  live demos, and source code.
                </p>
              </div>
              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                <button className="btn soft" onClick={handleHealthSweep} disabled={sweeping}>
                  <ShieldCheck size={17} className={sweeping ? 'spin' : ''} />
                  {sweeping ? 'Verifying Live...' : 'Verify All Live'}
                </button>
                <button className="btn primary browse-cta-btn" onClick={goCategories}>
                  Browse the AI Agents <ArrowRight size={18} />
                </button>
              </div>
            </div>
          </section>
        )}

        {/* SCREEN: AWAITING ZIP FILES */}
        {view === 'pending' && (
          <>
            <nav className="breadcrumb">
              <button className="crumb-link" onClick={goHome}>
                <Home size={14} /> Home
              </button>
              <ChevronRight size={14} />
              <span className="crumb-current">Awaiting ZIP ({stats.pending_count})</span>
            </nav>

            <div className="section-header">
              <div>
                <h1 className="section-title">Awaiting ZIP Files ({stats.pending_count})</h1>
                <p className="section-sub">
                  Reserved empty tracks across the 8 domains that are still waiting for source code ZIP uploads.
                </p>
              </div>

              <div style={{ position: 'relative' }}>
                <Search
                  size={15}
                  style={{
                    position: 'absolute',
                    left: 11,
                    top: '50%',
                    transform: 'translateY(-50%)',
                    color: 'var(--text-dim)',
                  }}
                />
                <input
                  className="search-input"
                  style={{ paddingLeft: 34, width: 260 }}
                  type="text"
                  placeholder="Search awaited subagents..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
            </div>

            {pendingGrouped.length === 0 ? (
              <div className="main-fn-box" style={{ borderLeftColor: 'var(--emerald)' }}>
                {stats.pending_count === 0
                  ? 'All 66 subagents have been uploaded!'
                  : 'No awaiting ZIP entries match your search.'}
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 28 }}>
                {pendingGrouped.map(({ category, folder, items }) => (
                  <section key={category.id}>
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: 12,
                        marginBottom: 14,
                        flexWrap: 'wrap',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <div className="cat-icon" style={{ width: 34, height: 34 }}>
                          <CategoryIcon name={category.icon} size={17} />
                        </div>
                        <div>
                          <h2 style={{ margin: 0, fontSize: '1.12rem', fontWeight: 700 }}>
                            {category.number}. {category.title}
                          </h2>
                          <div style={{ fontSize: '0.8rem', color: 'var(--text-dim)' }}>
                            {items.length} awaited &bull; Upload folder:{' '}
                            <code className="mono">{folder}</code>
                          </div>
                        </div>
                      </div>

                      <button className="btn soft" onClick={() => openCategory(category.id)}>
                        Open Category <ChevronRight size={15} />
                      </button>
                    </div>

                    <div className="sub-grid">
                      {items.map((agent) => (
                        <div key={agent.id} className="sub-card pending">
                          <div>
                            <div
                              style={{
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'space-between',
                                marginBottom: 10,
                              }}
                            >
                              <span className="mono" style={{ fontSize: '0.76rem', color: 'var(--text-dim)' }}>
                                #{agent.id} &middot; Agent {String(agent.number).padStart(2, '0')}
                              </span>
                              <StatusTag agent={agent} />
                            </div>
                            <h3 style={{ margin: '0 0 6px', fontSize: '1.02rem', fontWeight: 700 }}>
                              {agent.name}
                            </h3>
                            <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--text-muted)', lineHeight: 1.5 }}>
                              {agent.function}
                            </p>
                          </div>

                          <div
                            style={{
                              padding: '10px 12px',
                              borderRadius: 10,
                              background: '#fff7ed',
                              border: '1px dashed #fed7aa',
                              fontSize: '0.78rem',
                              color: '#b45309',
                            }}
                          >
                            Awaiting ZIP in <code className="mono">{folder}</code>
                          </div>
                        </div>
                      ))}
                    </div>
                  </section>
                ))}
              </div>
            )}
          </>
        )}

        {/* SCREEN 2: ALL 8 AI AGENT CATEGORIES */}
        {view === 'categories' && (
          <>
            <nav className="breadcrumb">
              <button className="crumb-link" onClick={goHome}>
                <Home size={14} /> Home
              </button>
              <ChevronRight size={14} />
              <span className="crumb-current">AI Agents</span>
            </nav>

            <div className="section-header">
              <div>
                <h1 className="section-title">All {categories.length} AI Agents</h1>
                <p className="section-sub">
                  Select an AI agent category to view its subagents ({stats.uploaded_count} uploaded &bull;{' '}
                  {stats.pending_count} awaiting ZIP).
                </p>
              </div>
            </div>

            <div className="cat-grid">
              {categories.map((cat) => {
                const pct = cat.expected_count
                  ? Math.round((cat.uploaded_count / cat.expected_count) * 100)
                  : 0
                return (
                  <div key={cat.id} className="cat-card" onClick={() => openCategory(cat.id)}>
                    <div>
                      <div
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          marginBottom: 16,
                        }}
                      >
                        <div className="cat-icon">
                          <CategoryIcon name={cat.icon} size={21} />
                        </div>
                        <span className={`tag ${cat.pending_count === 0 ? 'verified' : 'available'}`}>
                          {cat.uploaded_count}/{cat.expected_count} Uploaded
                        </span>
                      </div>

                      <div
                        style={{
                          fontSize: '0.74rem',
                          fontWeight: 700,
                          textTransform: 'uppercase',
                          letterSpacing: '0.06em',
                          color: 'var(--orange)',
                          marginBottom: 4,
                        }}
                      >
                        Agent {String(cat.number).padStart(2, '0')}
                      </div>
                      <h2 style={{ margin: '0 0 6px', fontSize: '1.05rem', fontWeight: 700 }}>
                        {cat.title}
                      </h2>
                      <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--text-muted)', lineHeight: 1.45 }}>
                        {cat.subtitle}
                      </p>
                    </div>

                    <div>
                      <div
                        style={{
                          display: 'flex',
                          justifyContent: 'space-between',
                          fontSize: '0.78rem',
                          color: 'var(--text-dim)',
                        }}
                      >
                        <span>
                          <strong className="mono" style={{ color: 'var(--emerald)' }}>
                            {cat.verified_count}
                          </strong>{' '}
                          working
                        </span>
                        <span>
                          {cat.pending_count > 0 ? `${cat.pending_count} awaiting ZIP` : 'Complete'}
                        </span>
                      </div>
                      <div className="progress-track">
                        <div className="progress-bar" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          </>
        )}

        {/* SCREEN 3: SUBAGENTS FOR SELECTED CATEGORY */}
        {view === 'subagents' && selectedCategory && (
          <>
            <nav className="breadcrumb">
              <button className="crumb-link" onClick={goHome}>
                <Home size={14} /> Home
              </button>
              <ChevronRight size={14} />
              <button className="crumb-link" onClick={goCategories}>
                AI Agents
              </button>
              <ChevronRight size={14} />
              <span className="crumb-current">{selectedCategory.short_title}</span>
            </nav>

            <div className="section-header">
              <div>
                <h1 className="section-title">
                  {selectedCategory.number}. {selectedCategory.title}
                </h1>
                <p className="section-sub">
                  {selectedCategory.uploaded_count} working subagent(s) &bull;{' '}
                  {selectedCategory.pending_count} empty slot(s) awaiting ZIP
                </p>
              </div>

              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                <div style={{ position: 'relative' }}>
                  <Search
                    size={15}
                    style={{
                      position: 'absolute',
                      left: 11,
                      top: '50%',
                      transform: 'translateY(-50%)',
                      color: 'var(--text-dim)',
                    }}
                  />
                  <input
                    className="search-input"
                    style={{ paddingLeft: 34, width: 240 }}
                    type="text"
                    placeholder="Filter subagents..."
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </div>
                <select
                  className="search-input"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                >
                  <option value="all">All ({selectedCategory.expected_count})</option>
                  <option value="available">Uploaded ({selectedCategory.uploaded_count})</option>
                  <option value="pending">Awaiting ZIP ({selectedCategory.pending_count})</option>
                </select>
              </div>
            </div>

            <div className="sub-grid">
              {categorySubagents.map((agent) => {
                const isPending = agent.status === 'pending'
                return (
                  <div
                    key={agent.id}
                    className={`sub-card ${isPending ? 'pending' : ''}`}
                    onClick={() => !isPending && openAgent(agent)}
                  >
                    <div>
                      <div
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          marginBottom: 10,
                        }}
                      >
                        <span className="mono" style={{ fontSize: '0.76rem', color: 'var(--text-dim)' }}>
                          Agent {String(agent.number).padStart(2, '0')}
                        </span>
                        <StatusTag agent={agent} />
                      </div>
                      <h3 style={{ margin: '0 0 6px', fontSize: '1.02rem', fontWeight: 700 }}>
                        {agent.name}
                      </h3>
                      <p
                        style={{
                          margin: 0,
                          fontSize: '0.85rem',
                          color: 'var(--text-muted)',
                          lineHeight: 1.5,
                          display: '-webkit-box',
                          WebkitLineClamp: 3,
                          WebkitBoxOrient: 'vertical',
                          overflow: 'hidden',
                        }}
                      >
                        {isPending ? agent.function : (agent.docs?.summary || agent.function)}
                      </p>
                    </div>

                    {isPending ? (
                      <div
                        style={{
                          padding: '10px 12px',
                          borderRadius: 10,
                          background: '#fff7ed',
                          border: '1px dashed #fed7aa',
                          fontSize: '0.78rem',
                          color: '#b45309',
                        }}
                      >
                        Empty section — waiting for ZIP submission.
                      </div>
                    ) : (
                      <div
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          gap: 8,
                          paddingTop: 12,
                          borderTop: '1px solid var(--border)',
                          fontSize: '0.8rem',
                        }}
                      >
                        <span style={{ color: 'var(--text-dim)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {agent.tech}
                        </span>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexShrink: 0 }}>
                          {agent.embed_url && (
                            <a
                              href={withApiBase(agent.embed_url)}
                              target="_blank"
                              rel="noreferrer"
                              onClick={(e) => e.stopPropagation()}
                              title={agent.embed_title || `Open ${agent.name} Website`}
                              style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: 4,
                                color: '#ea580c',
                                textDecoration: 'none',
                                fontWeight: 600,
                                padding: '3px 8px',
                                borderRadius: 7,
                                border: '1px solid var(--orange-border)',
                                background: '#fff7ed',
                              }}
                            >
                              <ExternalLink size={12} /> Web
                            </a>
                          )}
                          {agent.download_url && (
                            <a
                              href={withApiBase(agent.download_url)}
                              download
                              onClick={(e) => e.stopPropagation()}
                              title={`Download ${agent.name} ZIP`}
                              style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: 4,
                                color: 'var(--text-muted)',
                                textDecoration: 'none',
                                fontWeight: 600,
                                padding: '3px 8px',
                                borderRadius: 7,
                                border: '1px solid var(--border-strong)',
                                background: 'var(--bg-soft)',
                              }}
                            >
                              <Download size={12} /> ZIP
                            </a>
                          )}
                          <span
                            style={{
                              color: 'var(--orange)',
                              fontWeight: 600,
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: 4,
                            }}
                          >
                            Open <ChevronRight size={14} />
                          </span>
                        </div>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </>
        )}

        {/* SCREEN 4: SUBAGENT DETAIL */}
        {view === 'agent' && selectedAgent && (
          <>
            <nav className="breadcrumb">
              <button className="crumb-link" onClick={goHome}>
                <Home size={14} /> Home
              </button>
              <ChevronRight size={14} />
              <button className="crumb-link" onClick={() => openCategory(selectedAgent.category_id)}>
                {selectedCategory?.short_title || 'Category'}
              </button>
              <ChevronRight size={14} />
              <span className="crumb-current">{selectedAgent.name}</span>
            </nav>

            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
              <div>
                <div className="agent-eyebrow">
                  {selectedCategory?.short_title} &middot; Agent {paddedNum}
                </div>
                <h1 className="agent-title">{selectedAgent.name}</h1>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                <StatusTag agent={selectedAgent} />
                {selectedAgent.alt_website_url && (
                  <a
                    href={withApiBase(selectedAgent.alt_website_url)}
                    target="_blank"
                    rel="noreferrer"
                    className="btn soft"
                    style={{ textDecoration: 'none' }}
                  >
                    {selectedAgent.alt_website_title || 'Standalone Website'} <ExternalLink size={14} />
                  </a>
                )}
                {selectedAgent.embed_url && (
                  <a
                    href={withApiBase(selectedAgent.embed_url)}
                    target="_blank"
                    rel="noreferrer"
                    className="btn primary"
                    style={{ textDecoration: 'none' }}
                  >
                    Open Website <ExternalLink size={15} />
                  </a>
                )}
              </div>
            </div>

            {/* MAIN FUNCTION Card */}
            <div className="main-fn-box">
              <div className="main-fn-label">MAIN FUNCTION</div>
              <p className="main-fn-text">
                {selectedAgent.docs?.summary || selectedAgent.function}
              </p>
            </div>

            {/* HOW IT WORKS: Input -> Processing -> Output */}
            {selectedAgent.docs?.inputs && (
              <>
                <h2 className="how-heading">How it works</h2>
                <div className="pipeline-row">
                  <div className="pipeline-card">
                    <div className="pipeline-card-head">
                      <div className="pipeline-icon">
                        <LogIn size={16} />
                      </div>
                      <span>Input</span>
                    </div>
                    <ul className="pipeline-list">
                      {selectedAgent.docs.inputs.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="pipeline-arrow">
                    <ArrowRight size={20} />
                  </div>

                  <div className="pipeline-card">
                    <div className="pipeline-card-head">
                      <div className="pipeline-icon">
                        <Cpu size={16} />
                      </div>
                      <span>Processing</span>
                    </div>
                    <ul className="pipeline-list">
                      {selectedAgent.docs.processing.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="pipeline-arrow">
                    <ArrowRight size={20} />
                  </div>

                  <div className="pipeline-card">
                    <div className="pipeline-card-head">
                      <div className="pipeline-icon">
                        <LogOut size={16} />
                      </div>
                      <span>Output</span>
                    </div>
                    <ul className="pipeline-list">
                      {selectedAgent.docs.outputs.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </>
            )}

            {/* Live Working Demo & Source Code */}
            <div className="runner-panel">
              <div className="tabs">
                <button
                  className={`btn ${activeTab === 'run' ? 'soft' : ''}`}
                  onClick={() => setActiveTab('run')}
                >
                  <Terminal size={15} /> Live Working Output
                </button>
                {selectedAgent.embed_url && (
                  <button
                    className={`btn ${activeTab === 'embed' ? 'soft' : ''}`}
                    onClick={() => setActiveTab('embed')}
                  >
                    <Activity size={15} /> {selectedAgent.embed_title || 'Interactive UI'}
                  </button>
                )}
                <button
                  className={`btn ${activeTab === 'code' ? 'soft' : ''}`}
                  onClick={() => setActiveTab('code')}
                >
                  <Code2 size={15} /> Source Code ({filesData.files?.length || 0} files)
                </button>

                {runResult && (
                  <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 10 }}>
                    <span className={`tag ${runResult.ok ? 'verified' : 'failed'}`}>
                      {runResult.ok ? 'PASS (EXIT 0)' : `EXIT ${runResult.exit_code}`}
                    </span>
                    <span className="mono" style={{ fontSize: '0.78rem', color: 'var(--text-dim)' }}>
                      {runResult.duration_ms} ms
                    </span>
                  </div>
                )}
              </div>

              {activeTab === 'run' && (
                <>
                  <div className="controls-row">
                    {(selectedAgent.presets || []).map((preset, idx) => (
                      <button
                        key={idx}
                        className={`btn ${idx === 0 ? 'primary' : ''}`}
                        disabled={running}
                        onClick={() => {
                          if (preset.query) setQueryInput(preset.query)
                          if (preset.params) setParamValues((prev) => ({ ...prev, ...preset.params }))
                          executeAgent(
                            selectedAgent.id,
                            {
                              mode: preset.mode || 'demo',
                              query: preset.query ?? queryInput,
                              params: preset.params ?? paramValues,
                              entryName: selectedAgent.entry_file || 'agent.py',
                            },
                            queryInput,
                            paramValues,
                          )
                        }}
                      >
                        <Play size={14} /> {preset.label}
                      </button>
                    ))}
                  </div>

                  {(selectedAgent.fields?.length > 0 || selectedAgent.query_placeholder) && (
                    <div className="controls-row">
                      {(selectedAgent.fields || []).map((f) => (
                        <div key={f.name} className="field-group">
                          <label>{f.label}</label>
                          {f.type === 'select' ? (
                            <select
                              value={paramValues[f.name] ?? f.default}
                              onChange={(e) =>
                                setParamValues((prev) => ({ ...prev, [f.name]: e.target.value }))
                              }
                            >
                              {f.options.map((opt) => (
                                <option key={opt} value={opt}>
                                  {opt || '(All Routes)'}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <input
                              type="number"
                              min={f.min}
                              max={f.max}
                              value={paramValues[f.name] ?? f.default}
                              onChange={(e) =>
                                setParamValues((prev) => ({ ...prev, [f.name]: e.target.value }))
                              }
                            />
                          )}
                        </div>
                      ))}

                      {selectedAgent.query_placeholder && (
                        <div className="field-group" style={{ flex: 1, minWidth: 260 }}>
                          <label>Interactive Command / Query</label>
                          <input
                            type="text"
                            placeholder={selectedAgent.query_placeholder}
                            value={queryInput}
                            onChange={(e) => setQueryInput(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') {
                                executeAgent(
                                  selectedAgent.id,
                                  { mode: 'query', query: queryInput, entryName: selectedAgent.entry_file || 'agent.py' },
                                  queryInput,
                                  paramValues,
                                )
                              }
                            }}
                          />
                        </div>
                      )}

                      <button
                        className="btn primary"
                        disabled={running}
                        onClick={() =>
                          executeAgent(
                            selectedAgent.id,
                            {
                              mode: selectedAgent.query_placeholder ? 'query' : 'custom',
                              query: queryInput,
                              params: paramValues,
                              entryName: selectedAgent.entry_file || 'agent.py',
                            },
                            queryInput,
                            paramValues,
                          )
                        }
                      >
                        <Play size={14} /> {running ? 'Running...' : 'Run'}
                      </button>
                    </div>
                  )}

                  <div className="terminal-window">
                    <div className="terminal-bar">
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <div className="terminal-dots">
                          <span className="terminal-dot" style={{ background: '#ea580c' }} />
                          <span className="terminal-dot" style={{ background: '#f59e0b' }} />
                          <span className="terminal-dot" style={{ background: '#10b981' }} />
                        </div>
                        <span>
                          sepm/agent{selectedCategory?.number || selectedAgent.category_id.replace('cat-', '')}/subagent{selectedAgent.number}
                        </span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        {runResult && (
                          <span style={{ color: runResult.ok ? '#34d399' : '#f87171' }}>
                            {runResult.ok ? `EXIT 0 · ${runResult.duration_ms} ms` : `EXIT ${runResult.exit_code}`}
                          </span>
                        )}
                        {running && <span style={{ color: '#fb923c' }}>RUNNING...</span>}
                      </div>
                    </div>

                    <div className="terminal">
                      <span className="term-line-prompt">
                        sepm/agent{selectedCategory?.number || selectedAgent.category_id.replace('cat-', '')}/subagent{selectedAgent.number}
                        {typedCmd && <span className="term-cmd">{typedCmd}</span>}
                        {(isTyping || (!runResult && !running)) && <span className="term-cursor" />}
                      </span>
                      {running && !runResult && !isTyping && (
                        <div style={{ color: '#a8a29e' }}>Executing...</div>
                      )}
                      {runResult && (
                        <div className="term-output-reveal">
                          {`${runResult.stdout || '(No standard output)'}${runResult.stderr ? `\n\n[stderr]\n${runResult.stderr}` : ''}`}
                        </div>
                      )}
                    </div>
                  </div>

                  {runResult?.artifacts?.map((art, i) => (
                    <div key={i} className="chart-frame">
                      <div style={{ fontWeight: 600, fontSize: '0.86rem', marginBottom: 8 }}>
                        {art.title}
                      </div>
                      <img src={art.url} alt={art.title} />
                    </div>
                  ))}
                </>
              )}

              {activeTab === 'embed' && selectedAgent.embed_url && (
                <iframe
                  src={withApiBase(selectedAgent.embed_url)}
                  title={selectedAgent.embed_title || selectedAgent.name}
                  className="embed-frame"
                />
              )}

              {activeTab === 'code' && (
                <div className="code-layout">
                  <div className="file-list">
                    <div
                      style={{
                        fontSize: '0.74rem',
                        color: 'var(--text-dim)',
                        padding: '4px 8px 6px',
                        display: 'flex',
                        alignItems: 'center',
                        gap: 6,
                      }}
                    >
                      <FolderOpen size={13} /> Source Files
                    </div>
                    {(filesData.files || []).map((f) => (
                      <button
                        key={f.path}
                        className={`file-item ${filesData.selected === f.path ? 'active' : ''}`}
                        onClick={() => loadAgentFiles(selectedAgent.id, f.path)}
                      >
                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          <FileCode size={12} style={{ marginRight: 6, verticalAlign: 'middle' }} />
                          {f.path}
                        </span>
                        {f.is_entry && (
                          <span style={{ fontSize: '0.65rem', color: 'var(--emerald)' }}>ENTRY</span>
                        )}
                      </button>
                    ))}
                  </div>
                  <div className="terminal" style={{ maxHeight: 480 }}>
                    {loadingFile ? 'Loading file...' : filesData.content || '(Empty file)'}
                  </div>
                </div>
              )}
            </div>

            {/* Download Source Archive Footer */}
            {selectedAgent.download_url && (
              <div
                className="browse-cta-card"
                style={{ marginTop: 22, padding: '20px 24px' }}
              >
                <div>
                  <div className="main-fn-label" style={{ marginBottom: 4 }}>
                    DOWNLOAD SOURCE ARCHIVE
                  </div>
                  <div style={{ fontSize: '0.92rem', color: 'var(--text-muted)' }}>
                    {selectedAgent.is_bundled ? (
                      <>
                        Download this subagent&apos;s standalone ZIP or the full{' '}
                        <code className="mono">{selectedAgent.zip_name}</code> bundle (
                        {formatBytes(selectedAgent.zip_size)}).
                      </>
                    ) : (
                      <>
                        Original archive: <code className="mono">{selectedAgent.zip_name}</code> (
                        {formatBytes(selectedAgent.zip_size)})
                      </>
                    )}
                  </div>
                </div>

                <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                  <a
                    href={withApiBase(selectedAgent.download_url)}
                    download
                    className="btn primary"
                    style={{ textDecoration: 'none' }}
                  >
                    <Download size={16} /> Download Subagent ZIP
                  </a>
                  {selectedAgent.bundle_download_url && (
                    <a
                      href={withApiBase(selectedAgent.bundle_download_url)}
                      download
                      className="btn soft"
                      style={{ textDecoration: 'none' }}
                    >
                      <Download size={16} /> Full Bundle ({selectedAgent.zip_name})
                    </a>
                  )}
                </div>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  )
}
