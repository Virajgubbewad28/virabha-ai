import React from 'react'
import {
  Activity,
  ArrowRight,
  BarChart3,
  BookOpen,
  CheckCircle2,
  Cpu,
  Database,
  Layers,
  Lock,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react'

const METRICS_STRIP = [
  {
    value: '0%',
    label: 'Math Hallucinations',
    detail: '100% Python quant computation before LLM temp = 0.0 synthesis',
    accent: 'text-emerald-400',
  },
  {
    value: '5 Gates',
    label: 'Deterministic Guardrails',
    detail: 'Weinstein 30W SMA, RS Alpha, 20 SMA Kill-Switch, Risk Cap, Lock',
    accent: 'text-ice-cyan',
  },
  {
    value: '8 Baskets',
    label: 'Equal-Weight NSE Sectors',
    detail: '64 liquid stocks ranked without mega-cap weighting bias',
    accent: 'text-cerulean',
  },
  {
    value: '204 Chunks',
    label: 'Grounded Playbook RAG',
    detail: 'Hybrid dense + TF-IDF citations + Gemini/Groq failover',
    accent: 'text-amber-400',
  },
]

const FIVE_GATES_BENTO = [
  {
    gate: 'GATE 01',
    title: 'Stan Weinstein 30W SMA Stage Filter',
    badge: 'HARD REJECT',
    badgeClass: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    desc: 'Resamples daily NSE OHLCV to Friday weekly bars. Stage 4 downtrends trigger an instant swing rejection so you never catch falling knives.',
    icon: Layers,
    span: 'md:col-span-2',
  },
  {
    gate: 'GATE 02',
    title: 'Comparative RS & Equal-Weight Sector Alpha',
    badge: 'VS NIFTY 50',
    badgeClass: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    desc: 'Measures 55D/123D relative strength against NIFTY 50, 52W high proximity, Golden Alignment (50 > 200 SMA), and Wagner & Pedicelli equal-weighted sector NAV.',
    icon: TrendingUp,
    span: 'md:col-span-2',
  },
  {
    gate: 'GATE 03',
    title: 'Setup Matrix & 20 SMA Kill-Switch',
    badge: '4 SETUPS',
    badgeClass: 'bg-cerulean/20 text-ice-cyan border-ice-cyan/30',
    desc: 'Evaluates 44 SMA Rising Pullbacks, Swing Breakouts, Supertrend(10,3), and optional 3H Heikin Ashi while blocking longs below the 20 SMA.',
    icon: Activity,
    span: 'md:col-span-1',
  },
  {
    gate: 'GATE 04',
    title: 'Unleveraged 0.5%–2.0% Risk Sizing',
    badge: 'CASH CAPPED',
    badgeClass: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    desc: 'Clamps risk per trade, derives exact share count capped by available INR cash, and plots verified 1:2 and 1:3 reward targets.',
    icon: ShieldCheck,
    span: 'md:col-span-1',
  },
  {
    gate: 'GATE 05',
    title: '6-Point Behavioral Lock & Journal Dispatch',
    badge: 'CLOUD SAVED',
    badgeClass: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    desc: 'Blocks Telegram and n8n execution alerts until all 6 discipline confirmations pass, persisting every verified trade plan to your PostgreSQL Trade Journal.',
    icon: Lock,
    span: 'md:col-span-2',
  },
]

const SECTOR_PREVIEW = [
  { name: 'NIFTY PHARMA', ret: '+8.66%', leader: 'DIVISLAB +29.7%', positive: true },
  { name: 'NIFTY BANK', ret: '+7.36%', leader: 'KOTAKBANK +14.4%', positive: true },
  { name: 'NIFTY REALTY', ret: '+6.38%', leader: 'DLF +12.3%', positive: true },
  { name: 'NIFTY METAL', ret: '-11.81%', leader: 'Avoid / Stage 4', positive: false },
]

export default function LandingPage({ onLaunchTerminal, onOpenSectors, onOpenJournal }) {
  return (
    <div className="min-h-screen bg-marine-bg text-crisp-white flex flex-col">
      {/* Sticky Glassmorphic V&V Navbar */}
      <header className="sticky top-0 z-40 bg-marine-bg/85 backdrop-blur-md border-b border-marine-border">
        <div className="max-w-[1360px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 shrink-0">
            <div className="w-10 h-10 rounded-md bg-white/95 border border-ice-cyan/40 p-1 flex items-center justify-center shadow-[0_0_20px_rgba(123,224,255,0.14)] shrink-0">
              <img
                src="/vv-logo.png"
                alt="V&V Brand Emblem"
                className="w-full h-full object-contain"
              />
            </div>
            <div className="flex flex-col">
              <span className="font-headline text-lg font-bold tracking-tight text-crisp-white leading-none">
                Virabha AI
              </span>
              <span className="font-mono text-[11px] text-ice-cyan tracking-wide mt-0.5">
                by V&amp;V • V-GROUPS
              </span>
            </div>
          </div>

          <nav aria-label="Primary" className="hidden md:flex items-center gap-6">
            <a
              href="#five-gates"
              className="text-sm font-medium text-slate-body hover:text-ice-cyan transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cerulean rounded px-1"
            >
              5-Gate Architecture
            </a>
            <a
              href="#intelligence"
              className="text-sm font-medium text-slate-body hover:text-ice-cyan transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cerulean rounded px-1"
            >
              Sector &amp; AI Engine
            </a>
            <button
              type="button"
              onClick={onOpenSectors}
              className="text-sm font-medium text-slate-body hover:text-ice-cyan transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cerulean rounded px-1"
            >
              Sector Scanner
            </button>
            <button
              type="button"
              onClick={onOpenJournal}
              className="text-sm font-medium text-slate-body hover:text-ice-cyan transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cerulean rounded px-1"
            >
              Trade Journal
            </button>
          </nav>

          <div className="flex items-center gap-2.5 shrink-0">
            <button
              type="button"
              onClick={onOpenJournal}
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-2 rounded-md border border-marine-border bg-marine-card hover:bg-marine-elevated text-xs font-semibold text-slate-body hover:text-crisp-white transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cerulean"
            >
              <BookOpen className="w-3.5 h-3.5 text-ice-cyan" />
              Journal
            </button>
            <button
              type="button"
              onClick={() => onLaunchTerminal()}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-cerulean hover:bg-ice-cyan text-on-cerulean text-xs sm:text-sm font-bold transition-colors shadow-[0_0_24px_rgba(29,143,225,0.35)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ice-cyan"
            >
              Launch Terminal
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero Section */}
        <section className="relative overflow-hidden border-b border-marine-border">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_20%_15%,rgba(29,143,225,0.18),transparent_48%),radial-gradient(circle_at_85%_20%,rgba(123,224,255,0.10),transparent_42%)]"
          />

          <div className="relative max-w-[1360px] mx-auto px-4 sm:px-6 py-14 lg:py-20 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
            {/* Hero Copy */}
            <div className="lg:col-span-6 flex flex-col gap-6">
              <div className="inline-flex items-center gap-2 self-start px-3 py-1.5 rounded-full bg-marine-card border border-marine-border text-xs font-mono text-ice-cyan">
                <span className="w-2 h-2 rounded-full bg-emerald-400 shadow-[0_0_8px_#10B981]" />
                LIVE NSE EQUITY CO-PILOT • UPSTOX V3 + NSE MCP
              </div>

              <h1 className="font-display text-4xl sm:text-5xl lg:text-[54px] font-bold tracking-tight leading-[1.08] text-crisp-white">
                Stop Letting AI Guess Your{' '}
                <span className="text-transparent bg-clip-text bg-gradient-to-r from-ice-cyan via-cerulean to-emerald-400">
                  Stop-Loss.
                </span>
              </h1>

              <p className="text-base sm:text-lg text-slate-body leading-relaxed max-w-xl">
                Virabha AI separates precision Python mathematics from zero-temperature language
                synthesis. Every NSE swing plan passes five deterministic gates—Stage filter,
                Comparative RS, 20 SMA Kill-Switch, exact INR position sizing, and a 6-point
                behavioral lock—before a single alert fires.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  onClick={() => onLaunchTerminal()}
                  className="inline-flex items-center gap-2 px-5 py-3 rounded-md bg-cerulean hover:bg-ice-cyan text-on-cerulean font-bold text-sm transition-colors shadow-[0_0_28px_rgba(29,143,225,0.35)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ice-cyan"
                >
                  Open Co-Pilot Terminal
                  <ArrowRight className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={onOpenSectors}
                  className="inline-flex items-center gap-2 px-5 py-3 rounded-md bg-marine-card hover:bg-marine-elevated border border-marine-border text-crisp-white font-semibold text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cerulean"
                >
                  <BarChart3 className="w-4 h-4 text-ice-cyan" />
                  Scan 8 NSE Sectors
                </button>
                <button
                  type="button"
                  onClick={onOpenJournal}
                  className="inline-flex items-center gap-2 px-4 py-3 rounded-md bg-marine-bg hover:bg-marine-card border border-marine-border text-slate-body hover:text-crisp-white font-semibold text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cerulean"
                >
                  <Database className="w-4 h-4 text-emerald-400" />
                  Trade Journal
                </button>
              </div>

              <div className="flex flex-wrap items-center gap-5 pt-2 text-xs text-slate-muted font-mono">
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                  Split-Adjusted Candles
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                  Gemini -&gt; Groq Failover
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                  Telegram + n8n + Postgres
                </span>
              </div>
            </div>

            {/* Floating HDFCBANK 5-Gate Preview Card */}
            <div className="lg:col-span-6">
              <div className="rounded-lg bg-marine-card border border-marine-border shadow-[0_24px_64px_rgba(0,0,0,0.55)] overflow-hidden">
                <div className="px-5 py-3.5 bg-marine-elevated border-b border-marine-border flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <span className="font-mono text-sm font-bold text-crisp-white">HDFCBANK</span>
                    <span className="px-2 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/30 font-mono text-[11px] font-semibold text-emerald-300">
                      HIGH CONVICTION SWING
                    </span>
                  </div>
                  <div className="flex items-center gap-2 font-mono text-xs">
                    <span className="text-slate-muted">Confluence</span>
                    <span className="text-emerald-400 font-bold tabular-nums">70 / 100</span>
                  </div>
                </div>

                <div className="p-5 flex flex-col gap-3.5">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div className="rounded-md bg-marine-bg/80 border border-marine-border p-3">
                      <span className="font-mono text-[11px] text-ice-cyan uppercase">
                        Gate 1 • Stage Filter
                      </span>
                      <p className="mt-1 text-sm font-semibold text-crisp-white">
                        Stage 2 (Advancing Uptrend)
                      </p>
                      <p className="mt-0.5 font-mono text-xs text-slate-muted tabular-nums">
                        Close ₹862.00 &gt; 30W SMA ₹760.12 (+1.03%)
                      </p>
                    </div>

                    <div className="rounded-md bg-marine-bg/80 border border-marine-border p-3">
                      <span className="font-mono text-[11px] text-emerald-400 uppercase">
                        Gate 2 • Relative Strength
                      </span>
                      <p className="mt-1 text-sm font-semibold text-crisp-white">
                        Outperforming NIFTY 50 &amp; Bank
                      </p>
                      <p className="mt-0.5 font-mono text-xs text-slate-muted tabular-nums">
                        55D RS +11.03% • Sector Alpha +13.72%
                      </p>
                    </div>
                  </div>

                  <div className="rounded-md bg-marine-bg/80 border border-marine-border p-3 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-mono text-[11px] text-amber-400 uppercase">
                        Gate 3 • Deterministic Setup
                      </span>
                      <p className="text-sm font-semibold text-crisp-white">
                        Setup C: RS + Supertrend(10,3) Triggered
                      </p>
                    </div>
                    <span className="px-2.5 py-1 rounded-full bg-emerald-500/15 border border-emerald-500/30 font-mono text-[11px] font-semibold text-emerald-300">
                      20 SMA KILL-SWITCH OPEN
                    </span>
                  </div>

                  <div className="rounded-md bg-marine-elevated border border-cerulean/30 p-3.5 grid grid-cols-2 sm:grid-cols-4 gap-3 font-mono tabular-nums">
                    <div>
                      <span className="block text-[10px] text-slate-muted uppercase">Entry</span>
                      <span className="text-sm font-bold text-crisp-white">₹862.00</span>
                    </div>
                    <div>
                      <span className="block text-[10px] text-rose-300 uppercase">Stop Loss</span>
                      <span className="text-sm font-bold text-rose-400">₹820.49</span>
                    </div>
                    <div>
                      <span className="block text-[10px] text-emerald-300 uppercase">Target 1:2</span>
                      <span className="text-sm font-bold text-emerald-400">₹945.02</span>
                    </div>
                    <div>
                      <span className="block text-[10px] text-ice-cyan uppercase">Qty (1.5% Risk)</span>
                      <span className="text-sm font-bold text-ice-cyan">36 Shares</span>
                    </div>
                  </div>

                  <div className="pt-1 flex flex-wrap items-center justify-between gap-3">
                    <span className="text-xs text-slate-muted">
                      Gate 5 Lock: 6-point checklist + Telegram / PostgreSQL Journal ready
                    </span>
                    <button
                      type="button"
                      onClick={() => onLaunchTerminal('HDFCBANK')}
                      className="inline-flex items-center gap-1.5 text-xs font-bold text-ice-cyan hover:text-crisp-white transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cerulean rounded px-1"
                    >
                      Run Live HDFCBANK Scan
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 4-Card Metrics Strip */}
        <section className="max-w-[1360px] mx-auto px-4 sm:px-6 -mt-6 relative z-10">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {METRICS_STRIP.map((m) => (
              <div
                key={m.label}
                className="rounded-md bg-marine-card border border-marine-border p-4 shadow-lg"
              >
                <span className={`font-mono text-2xl font-bold tabular-nums ${m.accent}`}>
                  {m.value}
                </span>
                <h2 className="mt-1 font-title text-sm font-semibold text-crisp-white">
                  {m.label}
                </h2>
                <p className="mt-1 text-xs text-slate-muted leading-relaxed">{m.detail}</p>
              </div>
            ))}
          </div>
        </section>

        {/* 5-Gate Bento Grid */}
        <section id="five-gates" className="max-w-[1360px] mx-auto px-4 sm:px-6 py-16">
          <div className="max-w-2xl mb-8">
            <span className="font-mono text-xs uppercase tracking-wider text-ice-cyan">
              Deterministic-First Hybrid Architecture
            </span>
            <h2 className="mt-2 font-display text-3xl font-bold text-crisp-white">
              Five Sequential Gates Between Chaos and Execution
            </h2>
            <p className="mt-2 text-sm text-slate-body leading-relaxed">
              No setup is scored or summarized until quantitative validation succeeds in Python.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            {FIVE_GATES_BENTO.map((card) => {
              const Icon = card.icon
              return (
                <article
                  key={card.gate}
                  className={`${card.span} rounded-md bg-marine-card border border-marine-border hover:border-cerulean/50 transition-colors p-5 flex flex-col justify-between gap-4`}
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold text-cerulean">{card.gate}</span>
                      <span
                        className={`px-2 py-0.5 rounded-full border font-mono text-[10px] font-semibold ${card.badgeClass}`}
                      >
                        {card.badge}
                      </span>
                    </div>
                    <div className="mt-3 flex items-center gap-2.5">
                      <div className="w-8 h-8 rounded bg-marine-elevated border border-marine-border flex items-center justify-center shrink-0">
                        <Icon className="w-4 h-4 text-ice-cyan" />
                      </div>
                      <h3 className="font-title text-base font-bold text-crisp-white">
                        {card.title}
                      </h3>
                    </div>
                    <p className="mt-2.5 text-sm text-slate-body leading-relaxed">{card.desc}</p>
                  </div>
                </article>
              )
            })}
          </div>
        </section>

        {/* Equal-Weight Sector Scanner & RAG/ML Showcase */}
        <section
          id="intelligence"
          className="border-y border-marine-border bg-marine-card/50 py-16"
        >
          <div className="max-w-[1360px] mx-auto px-4 sm:px-6 grid grid-cols-1 lg:grid-cols-2 gap-8 items-stretch">
            {/* Equal-Weight Sector Scanner Card */}
            <article className="rounded-md bg-marine-card border border-marine-border p-6 flex flex-col justify-between gap-5">
              <div>
                <div className="flex items-center justify-between gap-3">
                  <span className="font-mono text-xs text-ice-cyan uppercase">
                    Wagner &amp; Pedicelli Equal-Weight NAV
                  </span>
                  <span className="font-mono text-xs text-slate-muted">63-Bar Lookback</span>
                </div>
                <h2 className="mt-2 font-display text-2xl font-bold text-crisp-white">
                  True Sector Rotation Without Mega-Cap Skew
                </h2>
                <p className="mt-2 text-sm text-slate-body leading-relaxed">
                  Cap-weighted indices let a single heavyweight mask broad weakness. Virabha AI
                  normalizes every constituent in 8 NSE sector baskets equally to surface true
                  institutional leadership.
                </p>

                <div className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {SECTOR_PREVIEW.map((sec) => (
                    <div
                      key={sec.name}
                      className="rounded bg-marine-bg border border-marine-border px-3.5 py-2.5 flex items-center justify-between"
                    >
                      <div>
                        <span className="font-mono text-xs font-semibold text-crisp-white block">
                          {sec.name}
                        </span>
                        <span className="font-mono text-[11px] text-slate-muted">{sec.leader}</span>
                      </div>
                      <span
                        className={`font-mono text-xs font-bold tabular-nums ${
                          sec.positive ? 'text-emerald-400' : 'text-rose-400'
                        }`}
                      >
                        {sec.ret}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <button
                type="button"
                onClick={onOpenSectors}
                className="self-start inline-flex items-center gap-2 px-4 py-2.5 rounded-md bg-marine-elevated hover:bg-deep-navy border border-cerulean/40 text-xs font-bold text-ice-cyan transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cerulean"
              >
                Open Live Sector Scanner
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </article>

            {/* Hybrid Vector RAG & Chronological ML Card */}
            <article className="rounded-md bg-marine-card border border-marine-border p-6 flex flex-col justify-between gap-5">
              <div>
                <div className="flex items-center justify-between gap-3">
                  <span className="font-mono text-xs text-emerald-400 uppercase">
                    Hybrid AI + Chronological ML Advisory
                  </span>
                  <span className="font-mono text-xs text-slate-muted">Zero Lookahead Bias</span>
                </div>
                <h2 className="mt-2 font-display text-2xl font-bold text-crisp-white">
                  Traceable Playbook RAG &amp; Multi-LLM Failover
                </h2>
                <p className="mt-2 text-sm text-slate-body leading-relaxed">
                  Conceptual queries search 204 curated playbook and transcript chunks via Gemini
                  embeddings blended with TF-IDF lexical scoring—returning exact source citations.
                </p>

                <div className="mt-5 flex flex-col gap-3">
                  <div className="rounded bg-marine-bg border border-marine-border p-3.5 flex items-start gap-3">
                    <Sparkles className="w-4 h-4 text-ice-cyan shrink-0 mt-0.5" />
                    <div>
                      <h3 className="text-xs font-bold text-crisp-white">
                        Gemini -&gt; Groq -&gt; Deterministic Template Router
                      </h3>
                      <p className="mt-0.5 text-xs text-slate-muted">
                        Automatic failover keeps analysis available even under upstream rate limits.
                      </p>
                    </div>
                  </div>
                  <div className="rounded bg-marine-bg border border-marine-border p-3.5 flex items-start gap-3">
                    <Cpu className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                    <div>
                      <h3 className="text-xs font-bold text-crisp-white">
                        Random Forest Regime Advisory (80/20 Time Split)
                      </h3>
                      <p className="mt-0.5 text-xs text-slate-muted">
                        Tracks out-of-sample swing continuation probability alongside hard rules.
                      </p>
                    </div>
                  </div>
                </div>
              </div>

              <button
                type="button"
                onClick={() => onLaunchTerminal()}
                className="self-start inline-flex items-center gap-2 px-4 py-2.5 rounded-md bg-cerulean hover:bg-ice-cyan text-on-cerulean text-xs font-bold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ice-cyan"
              >
                Ask Virabha AI Co-Pilot
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </article>
          </div>
        </section>

        {/* Bottom CTA Banner */}
        <section className="max-w-[1360px] mx-auto px-4 sm:px-6 py-16">
          <div className="rounded-lg bg-gradient-to-r from-deep-navy/80 via-marine-elevated to-marine-card border border-cerulean/40 p-8 sm:p-10 flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6">
            <div className="max-w-xl">
              <h2 className="font-display text-2xl sm:text-3xl font-bold text-crisp-white">
                Trade NSE Equities With Verified Discipline.
              </h2>
              <p className="mt-2 text-sm text-slate-body">
                Inspect live candlestick overlays, validate 1%–2% cash-capped risk, and log every
                verified swing execution plan in your PostgreSQL Trade Journal.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3 shrink-0">
              <button
                type="button"
                onClick={() => onLaunchTerminal()}
                className="inline-flex items-center gap-2 px-5 py-3 rounded-md bg-cerulean hover:bg-ice-cyan text-on-cerulean font-bold text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ice-cyan"
              >
                Launch Co-Pilot Terminal
                <ArrowRight className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={onOpenJournal}
                className="inline-flex items-center gap-2 px-5 py-3 rounded-md bg-marine-card hover:bg-marine-elevated border border-marine-border text-crisp-white font-semibold text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cerulean"
              >
                View Trade Journal
              </button>
            </div>
          </div>
        </section>
      </main>

      {/* Clean V&V Footer */}
      <footer className="border-t border-marine-border bg-marine-card/40">
        <div className="max-w-[1360px] mx-auto px-4 sm:px-6 py-6 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-7 h-7 rounded bg-white/95 border border-ice-cyan/40 p-0.5 flex items-center justify-center">
              <img src="/vv-logo.png" alt="V&V" className="w-full h-full object-contain" />
            </div>
            <span className="text-xs text-slate-body font-medium">
              Virabha AI by <strong className="text-crisp-white">V&amp;V • V-GROUPS</strong>
            </span>
          </div>
          <p className="text-xs text-slate-muted text-center sm:text-right">
            Deterministic quantitative swing research &amp; portfolio discipline co-pilot. Not SEBI-registered investment advice.
          </p>
        </div>
      </footer>
    </div>
  )
}
