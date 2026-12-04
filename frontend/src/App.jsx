import React, { useState, useEffect, useRef } from 'react'
import ReactMarkdown from 'react-markdown'
import { Bot, ChevronDown, BarChart3 } from 'lucide-react'
import { api } from './api'
import CandlestickChart from './components/CandlestickChart'
import FiveGatePanel from './components/FiveGatePanel'
import ChecklistDispatch from './components/ChecklistDispatch'
import SectorScanner from './components/SectorScanner'
import LandingPage from './components/LandingPage'
import TradeJournal from './components/TradeJournal'

const QUICK_TICKERS = ['RELIANCE', 'TCS', 'SUNPHARMA', 'TVSMOTOR', 'DLF', 'BAJFINANCE']

function extractFundamentalCards(f) {
  if (!f || Object.keys(f).length === 0) return []
  const kr = f.key_ratios || f
  const pe = kr.pe_ratio ?? kr.pe ?? kr.trailingPE
  const roe = kr.roe_pct ?? kr.roe
  const mcap = kr.market_cap_cr ?? kr.market_cap
  const de = kr.debt_to_equity ?? kr.debtToEquity
  return [
    { label: 'P/E Ratio', value: pe != null ? `${pe}x` : '—' },
    { label: 'ROE', value: roe != null ? `${roe}%` : '—', highlight: true },
    {
      label: 'Market Cap',
      value: mcap != null ? `₹${Number(mcap).toLocaleString('en-IN')} Cr` : '—',
    },
    { label: 'Debt / Equity', value: de != null ? `${de}` : '—', highlight: true },
  ]
}

export default function App() {
  const [activeTab, setActiveTab] = useState('landing') // landing | copilot | sector | journal
  const [health, setHealth] = useState(null)

  // Controls
  const [capital, setCapital] = useState(100000)
  const [riskPct, setRiskPct] = useState(1.5)
  const [persona, setPersona] = useState('swing_trader')
  const [enable3H, setEnable3H] = useState(false)
  const [selectedTicker, setSelectedTicker] = useState('')

  // Chat & Analysis State
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [currentAnalysis, setCurrentAnalysis] = useState(null)
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      provider: 'system',
      text: 'Welcome to **Virabha AI**. Click any NSE Quick Scan ticker above or ask me a question (e.g., *"Analyze SUNPHARMA for a swing setup"* or *"Explain the 20 SMA Kill-Switch"*).',
    },
  ])
  const threadEndRef = useRef(null)

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null))
  }, [])

  useEffect(() => {
    threadEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const runDirectSymbol = async (symbol) => {
    setActiveTab('copilot')
    setSelectedTicker(symbol)
    setLoading(true)
    setMessages((prev) => [
      ...prev,
      {
        role: 'user',
        text: `Analyze ${symbol} for a ${persona === 'swing_trader' ? 'high-conviction swing setup' : 'long-term investment view'}`,
      },
    ])
    try {
      const res = await api.analyze({
        symbol,
        capital_inr: Number(capital) || 100000,
        risk_pct: Number(riskPct) || 1.5,
        persona,
        enable_3h_heikin_ashi: enable3H,
        include_sector_nav: true,
      })
      setCurrentAnalysis(res.analysis)
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.ai_narrative,
          provider: res.llm_provider,
          citations: res.citations || [],
          score: res.analysis?.gate3_setups?.confluence_score,
          latencyMs: res._latencyMs,
        },
      ])
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `**Error:** ${err.message}`, provider: 'error' },
      ])
    } finally {
      setLoading(false)
    }
  }

  const handleChatSubmit = async (e) => {
    e.preventDefault()
    const query = input.trim()
    if (!query || loading) return
    setInput('')
    setLoading(true)
    setMessages((prev) => [...prev, { role: 'user', text: query }])

    try {
      const res = await api.chat({
        message: query,
        capital_inr: Number(capital) || 100000,
        risk_pct: Number(riskPct) || 1.5,
        persona,
        enable_3h_heikin_ashi: enable3H,
      })
      if (res.analysis) {
        setCurrentAnalysis(res.analysis)
        setSelectedTicker(res.analysis.symbol)
      }
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.ai_narrative,
          provider: res.llm_provider,
          citations: res.citations || [],
          score: res.analysis?.gate3_setups?.confluence_score,
          latencyMs: res._latencyMs,
        },
      ])
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `**Error:** ${err.message}`, provider: 'error' },
      ])
    } finally {
      setLoading(false)
    }
  }

  const fundamentalCards = extractFundamentalCards(currentAnalysis?.fundamentals)

  if (activeTab === 'landing') {
    return (
      <LandingPage
        onLaunchTerminal={(sym) => {
          if (typeof sym === 'string' && sym.trim()) {
            runDirectSymbol(sym)
          } else {
            setActiveTab('copilot')
          }
        }}
        onOpenSectors={() => setActiveTab('sector')}
        onOpenJournal={() => setActiveTab('journal')}
      />
    )
  }

  return (
    <div className="min-h-screen flex flex-col bg-surface">
      {/* 1. TOP STICKY NAVIGATION BAR */}
      <header className="sticky top-0 z-30 bg-surface/85 backdrop-blur-md border-b border-outline-variant">
        <div className="max-w-[1440px] mx-auto px-gutter-lg h-16 flex items-center justify-between gap-gutter-md">
          {/* Left: V&V Brand Logo (returns to Landing Page) */}
          <button
            type="button"
            onClick={() => setActiveTab('landing')}
            className="flex items-center gap-gutter-sm shrink-0 text-left rounded-md p-1 -ml-1 hover:bg-surface-container/60 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            title="Return to Virabha AI Overview"
          >
            <div className="w-9 h-9 rounded-md bg-white/95 border border-ice-cyan/40 p-0.5 flex items-center justify-center shrink-0 overflow-hidden shadow-[0_0_16px_rgba(123,224,255,0.16)]">
              <img
                src="/vv-logo.png"
                alt="Virabha AI by V&V"
                className="w-full h-full object-contain"
              />
            </div>
            <div className="flex flex-col">
              <span className="font-headline text-headline-md text-on-surface leading-none">
                Virabha AI
              </span>
              <span className="font-mono text-[11px] text-ice-cyan mt-0.5">
                by V&amp;V • V-GROUPS
              </span>
            </div>
          </button>

          {/* Center: Segmented Tab Switcher */}
          <nav aria-label="Workspace Views" className="inline-flex items-center p-gutter-xs rounded bg-surface-container border border-outline-variant gap-gutter-xs shrink-0">
            <button
              type="button"
              onClick={() => setActiveTab('copilot')}
              aria-current={activeTab === 'copilot' ? 'page' : undefined}
              className={`px-gutter-md py-gutter-xs rounded-sm font-label text-label-lg transition-colors duration-state-change ${
                activeTab === 'copilot'
                  ? 'bg-surface-container-highest text-on-surface'
                  : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              Co-Pilot Terminal
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('sector')}
              aria-current={activeTab === 'sector' ? 'page' : undefined}
              className={`px-gutter-md py-gutter-xs rounded-sm font-label text-label-lg transition-colors duration-state-change ${
                activeTab === 'sector'
                  ? 'bg-surface-container-highest text-on-surface'
                  : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              Equal-Weight Sector Scan
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('journal')}
              aria-current={activeTab === 'journal' ? 'page' : undefined}
              className={`px-gutter-md py-gutter-xs rounded-sm font-label text-label-lg transition-colors duration-state-change ${
                activeTab === 'journal'
                  ? 'bg-surface-container-highest text-on-surface'
                  : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              Trade Journal
            </button>
          </nav>

          {/* Right: 5 Live System Health Pills */}
          <div className="hidden xl:flex items-center gap-gutter-sm shrink-0">
            <HealthPill ok={health?.status === 'ok'} label="FastAPI" />
            <HealthPill ok={health?.integrations?.upstox_analytics_configured} label="Upstox V3" />
            <HealthPill ok={health?.integrations?.gemini_configured} label="Gemini" />
            <HealthPill ok={health?.integrations?.groq_configured} label="Groq" />
            <HealthPill ok={health?.integrations?.telegram_configured} label="Telegram" />
          </div>
        </div>
      </header>

      {/* 2. SUB-HEADER RISK & PERSONA CONTROL STRIP */}
      {activeTab === 'copilot' && (
        <section className="bg-surface-container-low border-b border-outline-variant">
          <div className="max-w-[1440px] mx-auto px-gutter-lg py-gutter-sm flex flex-wrap items-center justify-between gap-gutter-md">
            <div className="flex flex-wrap items-center gap-gutter-md">
              {/* Capital Input */}
              <label className="flex items-center justify-between gap-gutter-sm w-48 rounded-sm bg-surface-container border border-outline-variant px-gutter-sm py-gutter-xs focus-within:border-primary">
                <span className="font-label text-label-sm text-on-surface-variant">Capital (₹)</span>
                <input
                  type="number"
                  value={capital}
                  min={5000}
                  step={10000}
                  onChange={(e) => setCapital(e.target.value)}
                  className="w-24 text-right bg-transparent border-0 p-0 font-mono text-mono-sm text-on-surface tabular-nums focus:outline-none"
                />
              </label>

              {/* Risk % Input */}
              <label className="flex items-center justify-between gap-gutter-sm w-44 rounded-sm bg-surface-container border border-outline-variant px-gutter-sm py-gutter-xs focus-within:border-primary">
                <span className="font-label text-label-sm text-on-surface-variant">
                  Risk % (Max 2%)
                </span>
                <input
                  type="number"
                  value={riskPct}
                  min={0.5}
                  max={5}
                  step={0.25}
                  onChange={(e) => setRiskPct(e.target.value)}
                  className="w-12 text-right bg-transparent border-0 p-0 font-mono text-mono-sm text-primary tabular-nums focus:outline-none"
                />
              </label>

              {/* Persona Toggle */}
              <div className="inline-flex items-center p-gutter-xs rounded-sm bg-surface-container border border-outline-variant gap-gutter-xs">
                <button
                  type="button"
                  onClick={() => setPersona('swing_trader')}
                  className={`px-gutter-sm py-gutter-xs rounded-sm font-label text-label-sm transition-colors duration-state-change ${
                    persona === 'swing_trader'
                      ? 'bg-success text-on-success'
                      : 'text-on-surface-variant hover:text-on-surface'
                  }`}
                >
                  Swing Trader
                </button>
                <button
                  type="button"
                  onClick={() => setPersona('long_term_investor')}
                  className={`px-gutter-sm py-gutter-xs rounded-sm font-label text-label-sm transition-colors duration-state-change ${
                    persona === 'long_term_investor'
                      ? 'bg-primary text-on-primary'
                      : 'text-on-surface-variant hover:text-on-surface'
                  }`}
                >
                  Long-Term Investor
                </button>
              </div>

              {/* 3H Heikin Ashi Toggle */}
              <label className="inline-flex items-center gap-gutter-sm cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={enable3H}
                  onChange={(e) => setEnable3H(e.target.checked)}
                  className="sr-only peer"
                />
                <span className="relative w-9 h-5 rounded-full bg-surface-container-highest border border-outline-variant peer-checked:bg-primary/30 peer-checked:border-primary transition-colors after:content-[''] after:absolute after:top-0.5 after:left-0.5 after:w-3.5 after:h-3.5 after:rounded-full after:bg-on-surface-variant peer-checked:after:translate-x-4 peer-checked:after:bg-primary after:transition-transform" />
                <span className="font-label text-label-sm text-on-surface-variant">
                  3H Heikin Ashi (Upstox)
                </span>
              </label>
            </div>

            {/* Quick Scan Ticker Chips */}
            <div className="flex flex-wrap items-center gap-gutter-xs">
              <span className="font-label text-label-sm text-on-surface-variant mr-gutter-xs">
                Quick Scan:
              </span>
              {QUICK_TICKERS.map((sym) => {
                const active = selectedTicker === sym
                return (
                  <button
                    key={sym}
                    type="button"
                    disabled={loading}
                    onClick={() => runDirectSymbol(sym)}
                    className={`px-gutter-sm py-gutter-xs rounded-full border font-mono text-mono-sm transition-colors duration-state-change disabled:opacity-50 ${
                      active
                        ? 'bg-primary-container border-primary text-on-primary-container'
                        : 'bg-surface-container border-outline-variant text-on-surface-variant hover:text-on-surface hover:border-primary/50'
                    }`}
                  >
                    {sym}
                  </button>
                )
              })}
            </div>
          </div>
        </section>
      )}

      {/* 3. WORKSPACE BODY */}
      {activeTab === 'sector' ? (
        <SectorScanner onSelectSymbol={runDirectSymbol} />
      ) : activeTab === 'journal' ? (
        <TradeJournal onSelectSymbol={runDirectSymbol} />
      ) : (
        <main className="flex-1 max-w-[1440px] w-full mx-auto px-gutter-lg py-gutter-md">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md items-start">
            {/* LEFT COLUMN (4 cols): Sticky AI Co-Pilot Chat */}
            <aside className="lg:col-span-4 lg:sticky lg:top-20 rounded bg-surface-container border border-outline-variant flex flex-col lg:h-[calc(100vh-140px)] overflow-hidden">
              <div className="px-gutter-md py-gutter-sm border-b border-outline-variant flex items-center justify-between gap-gutter-sm bg-surface-container-high/50">
                <div className="flex items-center gap-gutter-xs min-w-0">
                  <Bot className="w-4 h-4 text-primary shrink-0" />
                  <h2 className="font-label text-label-lg text-on-surface whitespace-nowrap">
                    Virabha AI Co-Pilot Chat
                  </h2>
                </div>
                <span className="inline-flex items-center px-gutter-sm py-gutter-xs rounded-full bg-primary-container text-on-primary-container border border-primary/30 font-label text-label-sm shrink-0">
                  Grounded Playbook
                </span>
              </div>

              <div className="flex-1 overflow-y-auto p-gutter-md flex flex-col gap-gutter-md">
                {messages.map((m, idx) =>
                  m.role === 'user' ? (
                    <div key={idx} className="flex justify-end">
                      <div className="max-w-[88%] rounded bg-primary-container border border-primary/30 px-gutter-md py-gutter-sm">
                        <p className="font-body text-body-md text-on-primary-container">{m.text}</p>
                      </div>
                    </div>
                  ) : (
                    <article
                      key={idx}
                      className="rounded bg-surface-container-high border border-outline-variant p-gutter-md flex flex-col gap-gutter-sm"
                    >
                      {m.score !== undefined && (
                        <div className="flex items-center justify-between gap-gutter-sm">
                          <span className="font-label text-label-sm text-primary uppercase">
                            5-Gate Deterministic Synthesis
                          </span>
                          <span className="font-mono text-mono-sm text-success tabular-nums">
                            {m.score}/100
                          </span>
                        </div>
                      )}

                      <div className="markdown-body font-body text-body-sm">
                        <ReactMarkdown>{m.text}</ReactMarkdown>
                      </div>

                      {m.citations && m.citations.length > 0 && (
                        <details className="mt-gutter-xs rounded-sm bg-surface-container border border-outline-variant px-gutter-sm py-gutter-xs">
                          <summary className="cursor-pointer font-label text-label-sm text-on-surface-variant flex items-center justify-between select-none">
                            <span>Playbook Source Citations ({m.citations.length} rules)</span>
                            <ChevronDown className="w-3.5 h-3.5" />
                          </summary>
                          <div className="pt-gutter-xs mt-gutter-xs border-t border-outline-variant flex flex-col gap-gutter-xs font-mono text-[11px] text-on-surface-variant">
                            {m.citations.map((c, i) => (
                              <span key={i}>• {c}</span>
                            ))}
                          </div>
                        </details>
                      )}

                      {m.provider && m.provider !== 'system' && (
                        <div className="pt-gutter-xs border-t border-outline-variant flex items-center justify-between font-mono text-[11px] text-on-surface-variant">
                          <span>Model: {m.provider}</span>
                          {m.latencyMs && <span className="tabular-nums">{m.latencyMs}ms</span>}
                        </div>
                      )}
                    </article>
                  )
                )}

                {loading && (
                  <div className="rounded bg-surface-container-high border border-primary/30 p-gutter-md font-mono text-mono-sm text-primary animate-pulse">
                    Running Upstox V3 + NSE MCP + 5-Gate Quant Engine...
                  </div>
                )}
                <div ref={threadEndRef} />
              </div>

              <form
                onSubmit={handleChatSubmit}
                className="p-gutter-sm border-t border-outline-variant bg-surface-container-low flex items-center gap-gutter-sm"
              >
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Ask about any NSE ticker or strategy rule..."
                  className="flex-1 rounded-sm bg-surface-container border border-outline-variant px-gutter-sm py-gutter-sm font-body text-body-sm text-on-surface placeholder:text-outline focus:border-primary focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={loading}
                  className="inline-flex items-center justify-center px-gutter-md py-gutter-sm rounded-sm bg-primary text-on-primary font-label text-label-lg transition-colors duration-state-change hover:opacity-90 disabled:opacity-50"
                >
                  Send
                </button>
              </form>
            </aside>

            {/* RIGHT COLUMN (8 cols): Quantitative Analytics Workspace */}
            <div className="lg:col-span-8 flex flex-col gap-gutter-md">
              {!currentAnalysis ? (
                <div className="flex min-h-[560px] flex-col items-center justify-center rounded-md border border-dashed border-outline-variant bg-surface-container/60 p-gutter-xl text-center">
                  <BarChart3 className="w-12 h-12 text-primary/70" />
                  <h2 className="mt-gutter-md font-headline text-headline-md text-on-surface">
                    Deterministic 5-Gate Swing Engine Ready
                  </h2>
                  <p className="mt-gutter-sm max-w-md font-body text-body-sm text-on-surface-variant">
                    Click any NSE stock in the Quick Scan strip (such as{' '}
                    <strong className="text-primary">SUNPHARMA</strong> or{' '}
                    <strong className="text-primary">TVSMOTOR</strong>) or type a ticker in the
                    Co-Pilot Chat to run live Upstox V3 + NSE MCP analysis.
                  </p>
                </div>
              ) : (
                <>
                  <FiveGatePanel analysis={currentAnalysis} />

                  <CandlestickChart
                    series={currentAnalysis.chart_series}
                    symbol={currentAnalysis.symbol}
                    entryPrice={currentAnalysis.gate4_position_plan.entry_price}
                    stopLoss={currentAnalysis.gate4_position_plan.stop_loss}
                    target12={currentAnalysis.gate4_position_plan.target_1_2}
                    enable3H={enable3H}
                  />

                  <ChecklistDispatch analysis={currentAnalysis} persona={persona} />

                  {/* G) BOTTOM 2-COLUMN STRIP: Fundamentals & Latest News */}
                  <section className="grid grid-cols-1 md:grid-cols-2 gap-gutter-md items-stretch">
                    <article className="h-full rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col gap-gutter-sm">
                      <div className="flex items-center justify-between">
                        <h2 className="font-title text-title-sm text-on-surface">
                          Fundamental Snapshot
                        </h2>
                        <span className="font-mono text-[11px] text-on-surface-variant">
                          {currentAnalysis.fundamentals?.source || 'analytics'}
                        </span>
                      </div>
                      <div className="grid grid-cols-2 gap-gutter-sm">
                        {fundamentalCards.length > 0 ? (
                          fundamentalCards.map((item) => (
                            <div
                              key={item.label}
                              className="rounded-sm bg-surface-container-high border border-outline-variant p-gutter-sm flex items-center justify-between"
                            >
                              <span className="font-body text-body-sm text-on-surface-variant">
                                {item.label}
                              </span>
                              <span
                                className={`font-mono text-mono-sm tabular-nums ${
                                  item.highlight ? 'text-success' : 'text-on-surface'
                                }`}
                              >
                                {item.value}
                              </span>
                            </div>
                          ))
                        ) : (
                          <p className="col-span-2 font-body text-body-sm text-on-surface-variant">
                            Fundamental ratios unavailable for this symbol.
                          </p>
                        )}
                      </div>
                    </article>

                    <article className="h-full rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col gap-gutter-sm">
                      <h2 className="font-title text-title-sm text-on-surface">
                        Latest Stock News
                      </h2>
                      <ul className="flex flex-col gap-gutter-xs">
                        {(currentAnalysis.recent_news || []).length === 0 ? (
                          <li className="font-body text-body-sm text-on-surface-variant">
                            No recent 7-day news headlines returned by Upstox News API.
                          </li>
                        ) : (
                          currentAnalysis.recent_news.slice(0, 4).map((n, i) => (
                            <li
                              key={i}
                              className="flex items-start justify-between gap-gutter-sm pb-gutter-xs border-b border-outline-variant last:border-b-0 last:pb-0"
                            >
                              <span className="font-body text-body-sm text-on-surface">
                                {n.headline || n.title || n.summary || 'Market update'}
                              </span>
                              {n.published_at && (
                                <span className="font-mono text-[11px] text-on-surface-variant shrink-0">
                                  {String(n.published_at).slice(0, 10)}
                                </span>
                              )}
                            </li>
                          ))
                        )}
                      </ul>
                    </article>
                  </section>
                </>
              )}
            </div>
          </div>
        </main>
      )}
    </div>
  )
}

function HealthPill({ ok, label }) {
  return (
    <span className="inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-full bg-surface-container border border-outline-variant text-on-surface-variant font-mono text-mono-sm">
      <span
        className={`w-2 h-2 rounded-full ${
          ok ? 'bg-success shadow-[0_0_8px_#10B981]' : 'bg-error shadow-[0_0_8px_#F43F5E]'
        }`}
      />
      <span>{label}</span>
    </span>
  )
}