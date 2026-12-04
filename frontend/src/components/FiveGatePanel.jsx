import React from 'react'

const verdictBadgeClass = (verdict) => {
  if (verdict?.includes('HIGH_CONVICTION'))
    return 'bg-success text-on-success'
  if (verdict?.includes('REJECT_STAGE_4'))
    return 'bg-error text-on-error'
  if (verdict?.includes('WATCHLIST'))
    return 'bg-warning text-on-warning'
  return 'bg-surface-container-highest text-on-surface-variant border border-outline-variant'
}

const setupCardClass = (status) => {
  if (status === 'TRIGGERED')
    return 'bg-success-container/30 border-success shadow-[0_0_16px_rgba(16,185,129,0.16)]'
  if (status === 'BLOCKED')
    return 'bg-error-container/25 border-error/50'
  return 'bg-surface-container-high border-outline-variant'
}

const setupPillClass = (status) => {
  if (status === 'TRIGGERED') return 'bg-success text-on-success'
  if (status === 'BLOCKED')
    return 'bg-error-container text-on-error-container border border-error/30'
  if (status === 'WATCHLIST')
    return 'bg-warning-container text-on-warning-container border border-warning/30'
  return 'bg-surface-container text-on-surface-variant border border-outline-variant'
}

export default function FiveGatePanel({ analysis }) {
  const { gate1_stage: g1, gate2_strength: g2, gate3_setups: g3, gate4_position_plan: g4 } =
    analysis

  const score = Math.max(0, Math.min(100, Number(g3.confluence_score) || 0))
  const circumference = 163.36
  const dashOffset = circumference * (1 - score / 100)
  const scoreStroke = score >= 70 ? '#10B981' : score >= 50 ? '#F59E0B' : '#F43F5E'
  const scoreTextClass =
    score >= 70 ? 'text-success' : score >= 50 ? 'text-warning' : 'text-error'

  const gatesPassedCount = [
    !g1.hard_reject_swing,
    g2.passed,
    g3.kill_switch_above_20sma,
    Boolean(g3.active_primary_setup),
    g4.quantity > 0,
  ].filter(Boolean).length

  const t12Pct =
    g4.entry_price > 0 ? (((g4.target_1_2 - g4.entry_price) / g4.entry_price) * 100).toFixed(2) : '0.00'
  const t13Pct =
    g4.entry_price > 0 ? (((g4.target_1_3 - g4.entry_price) / g4.entry_price) * 100).toFixed(2) : '0.00'

  return (
    <div className="flex flex-col gap-gutter-md">
      {/* A) VERDICT HERO BANNER */}
      <section className="rounded-md bg-surface-container border border-outline-variant p-gutter-md flex flex-wrap items-center justify-between gap-gutter-md">
        <div className="flex flex-col gap-gutter-sm">
          <div className="flex flex-wrap items-center gap-gutter-sm">
            <h1 className="font-display text-display-lg text-on-surface tracking-tight">
              {analysis.symbol}
            </h1>
            <span className="px-gutter-sm py-gutter-xs rounded-sm bg-surface-container-high border border-outline-variant font-mono text-mono-lg text-on-surface tabular-nums">
              ₹{Number(analysis.last_close).toLocaleString('en-IN')}
            </span>
            <span className="px-gutter-sm py-gutter-xs rounded-full bg-surface-container-high border border-outline-variant font-mono text-mono-sm text-on-surface-variant tabular-nums">
              {analysis.data_source} • {analysis.as_of_date}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-gutter-sm">
            <span className="px-gutter-sm py-gutter-xs rounded-sm bg-primary-container text-on-primary-container border border-primary/30 font-mono text-mono-sm">
              {g3.market_regime}
            </span>
            <span
              className={`px-gutter-md py-gutter-xs rounded-full font-label text-label-sm uppercase tracking-wider ${verdictBadgeClass(
                analysis.verdict
              )}`}
            >
              {analysis.verdict.replace(/_/g, ' ')}
            </span>
          </div>
        </div>

        {/* Radial Confluence Score */}
        <div className="flex items-center gap-gutter-md bg-surface-container-high border border-outline-variant rounded px-gutter-md py-gutter-sm">
          <div className="relative w-16 h-16 flex items-center justify-center">
            <svg className="w-16 h-16 -rotate-90" viewBox="0 0 64 64" aria-hidden="true">
              <circle cx="32" cy="32" r="26" fill="none" stroke="#1E293B" strokeWidth="6" />
              <circle
                cx="32"
                cy="32"
                r="26"
                fill="none"
                stroke={scoreStroke}
                strokeWidth="6"
                strokeLinecap="round"
                strokeDasharray={circumference}
                strokeDashoffset={dashOffset}
              />
            </svg>
            <span className="absolute font-mono text-mono-md text-on-surface tabular-nums">
              {score}
            </span>
          </div>
          <div className="flex flex-col">
            <span className="font-label text-label-sm text-on-surface-variant">
              Confluence Score
            </span>
            <span className={`font-mono text-mono-md tabular-nums ${scoreTextClass}`}>
              {score} / 100
            </span>
            <span className="font-body text-body-sm text-on-surface-variant">
              {gatesPassedCount} of 5 Gates Active
            </span>
          </div>
        </div>
      </section>

      {/* B) 2-COLUMN GATE ROW (Gate 1 & Gate 2) */}
      <section className="grid grid-cols-1 md:grid-cols-2 gap-gutter-md items-stretch">
        {/* Gate 1 — Weinstein 30W Stage */}
        <article className="h-full rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col justify-between gap-gutter-md">
          <header className="flex items-start justify-between gap-gutter-sm">
            <div>
              <h2 className="font-title text-title-sm text-on-surface">
                Gate 1 — Weinstein 30W Stage
              </h2>
              <p
                className={`font-body text-body-sm ${
                  g1.hard_reject_swing ? 'text-error' : 'text-success'
                }`}
              >
                {g1.stage}
              </p>
            </div>
            <span
              className={`px-gutter-sm py-gutter-xs rounded-full font-label text-label-sm shrink-0 border ${
                g1.hard_reject_swing
                  ? 'bg-error-container text-on-error-container border-error/30'
                  : 'bg-success-container text-on-success-container border-success/30'
              }`}
            >
              {g1.hard_reject_swing ? 'HARD REJECT' : 'CLEARED'}
            </span>
          </header>

          <p className="font-body text-body-sm text-on-surface-variant">{g1.reason}</p>

          <div className="grid grid-cols-3 gap-gutter-sm">
            <div className="rounded-sm bg-surface-container-high border border-outline-variant p-gutter-sm">
              <span className="block font-label text-label-sm text-on-surface-variant">
                Weekly Close
              </span>
              <span className="font-mono text-mono-md text-on-surface tabular-nums">
                ₹{g1.weekly_close}
              </span>
            </div>
            <div className="rounded-sm bg-surface-container-high border border-outline-variant p-gutter-sm">
              <span className="block font-label text-label-sm text-on-surface-variant">
                30W SMA
              </span>
              <span className="font-mono text-mono-md text-on-surface tabular-nums">
                ₹{g1.sma_30w}
              </span>
            </div>
            <div className="rounded-sm bg-surface-container-high border border-outline-variant p-gutter-sm">
              <span className="block font-label text-label-sm text-on-surface-variant">
                4W Slope
              </span>
              <span
                className={`font-mono text-mono-md tabular-nums ${
                  g1.sma_30w_slope_pct >= 0 ? 'text-success' : 'text-error'
                }`}
              >
                {g1.sma_30w_slope_pct > 0 ? '+' : ''}
                {g1.sma_30w_slope_pct}%
              </span>
            </div>
          </div>
        </article>

        {/* Gate 2 — Relative Strength & Sector */}
        <article className="h-full rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col justify-between gap-gutter-md">
          <header className="flex items-start justify-between gap-gutter-sm">
            <div>
              <h2 className="font-title text-title-sm text-on-surface">
                Gate 2 — Relative Strength &amp; Sector
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Benchmark &amp; Equal-Weight Sector Alpha
              </p>
            </div>
            <span
              className={`px-gutter-sm py-gutter-xs rounded-full font-label text-label-sm shrink-0 border ${
                g2.passed
                  ? 'bg-success-container text-on-success-container border-success/30'
                  : 'bg-warning-container text-on-warning-container border-warning/30'
              }`}
            >
              {g2.passed ? 'OUTPERFORMER' : 'LAGGING / MIXED'}
            </span>
          </header>

          <div className="grid grid-cols-3 gap-gutter-sm">
            <div className="rounded-sm bg-surface-container-high border border-outline-variant p-gutter-sm">
              <span className="block font-label text-label-sm text-on-surface-variant">
                RS 55D vs Nifty
              </span>
              <span
                className={`font-mono text-mono-md tabular-nums ${
                  g2.rs_55d_pct >= 0 ? 'text-success' : 'text-error'
                }`}
              >
                {g2.rs_55d_pct > 0 ? '+' : ''}
                {g2.rs_55d_pct}%
              </span>
            </div>
            <div className="rounded-sm bg-surface-container-high border border-outline-variant p-gutter-sm">
              <span className="block font-label text-label-sm text-on-surface-variant">
                RS 123D
              </span>
              <span
                className={`font-mono text-mono-md tabular-nums ${
                  g2.rs_123d_pct >= 0 ? 'text-success' : 'text-error'
                }`}
              >
                {g2.rs_123d_pct > 0 ? '+' : ''}
                {g2.rs_123d_pct}%
              </span>
            </div>
            <div className="rounded-sm bg-surface-container-high border border-outline-variant p-gutter-sm">
              <span className="block font-label text-label-sm text-on-surface-variant">
                From 52W High
              </span>
              <span
                className={`font-mono text-mono-md tabular-nums ${
                  g2.near_52w_high_leader ? 'text-success' : 'text-on-surface'
                }`}
              >
                -{g2.distance_from_52w_high_pct}%
              </span>
            </div>
          </div>

          <footer className="pt-gutter-xs border-t border-outline-variant flex flex-wrap items-center justify-between gap-gutter-sm font-mono text-mono-sm text-on-surface-variant">
            <span>
              Nifty 55D:{' '}
              <strong
                className={
                  g2.nifty_regime_55d === 'BULLISH'
                    ? 'text-success'
                    : g2.nifty_regime_55d === 'BEARISH'
                      ? 'text-error'
                      : 'text-warning'
                }
              >
                {g2.nifty_regime_55d}
              </strong>{' '}
              ({g2.nifty_return_55d_pct > 0 ? '+' : ''}
              {g2.nifty_return_55d_pct}%)
            </span>
            {g2.sector_name && (
              <span>
                Alpha:{' '}
                <strong
                  className={
                    (g2.stock_vs_sector_nav_3m_pct ?? 0) >= 0 ? 'text-primary' : 'text-error'
                  }
                >
                  {(g2.stock_vs_sector_nav_3m_pct ?? 0) > 0 ? '+' : ''}
                  {g2.stock_vs_sector_nav_3m_pct}% vs {g2.sector_name.replace('_', ' ')}
                </strong>
              </span>
            )}
          </footer>
        </article>
      </section>

      {/* C) GATE 3 — DETERMINISTIC SETUP MATRIX */}
      <section className="rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col gap-gutter-md">
        <header className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <h2 className="font-title text-title-sm text-on-surface">
            Gate 3 — Deterministic Setup Matrix
          </h2>
          <div className="flex flex-wrap items-center gap-gutter-xs">
            <span
              className={`px-gutter-sm py-gutter-xs rounded-full font-mono text-mono-sm border ${
                g3.kill_switch_above_20sma
                  ? 'bg-success-container text-on-success-container border-success/30'
                  : 'bg-error-container text-on-error-container border-error/30'
              }`}
            >
              20 SMA Kill-Switch: {g3.kill_switch_above_20sma ? 'OPEN (>20 SMA)' : 'BLOCKED (<20 SMA)'}
            </span>
            <span className="px-gutter-sm py-gutter-xs rounded-full bg-surface-container-high border border-outline-variant font-mono text-mono-sm text-on-surface tabular-nums">
              RSI(14): {g3.rsi_14}
            </span>
            <span className="px-gutter-sm py-gutter-xs rounded-full bg-surface-container-high border border-outline-variant font-mono text-mono-sm text-on-surface tabular-nums">
              ATR(14): ₹{g3.atr_14}
            </span>
          </div>
        </header>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-sm items-stretch">
          {g3.setups.map((s) => (
            <div
              key={s.setup_id}
              className={`rounded-sm border p-gutter-sm flex flex-col justify-between gap-gutter-sm ${setupCardClass(
                s.status
              )}`}
            >
              <div className="flex flex-col items-start gap-gutter-xs">
                <span
                  className={`px-gutter-sm py-gutter-xs rounded-full font-label text-label-sm ${setupPillClass(
                    s.status
                  )}`}
                >
                  {s.status}
                </span>
                <span className="font-label text-label-lg text-on-surface">{s.name}</span>
                <span className="font-body text-[11px] text-on-surface-variant">
                  {s.source_rule}
                </span>
              </div>
              <div className="space-y-1">
                <p className="font-body text-body-sm text-on-surface-variant leading-snug">
                  {s.notes}
                </p>
                {s.entry_price && s.stop_loss && (
                  <p className="font-mono text-mono-sm text-on-success-container tabular-nums">
                    Entry ₹{s.entry_price} • SL ₹{s.stop_loss}
                  </p>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* E) GATE 4 — EXACT POSITION SIZING & RISK MATH */}
      <section className="rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col gap-gutter-sm">
        <header className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <h2 className="font-title text-title-sm text-on-surface">
            Gate 4 — Exact Position Sizing &amp; Risk Math (Zero LLM Hallucination)
          </h2>
          <span className="font-mono text-mono-sm text-on-surface-variant tabular-nums">
            Capital ₹{Number(g4.capital_inr).toLocaleString('en-IN')} • Applied Risk {g4.applied_risk_pct}%
          </span>
        </header>

        {g4.risk_capped_warning && (
          <div className="rounded-sm border border-warning/40 bg-warning-container/60 px-gutter-sm py-gutter-xs font-body text-body-sm text-on-warning-container">
            {g4.risk_capped_warning}
          </div>
        )}

        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-gutter-sm">
          <div className="rounded-sm bg-surface-container-high border border-outline-variant p-gutter-sm flex flex-col gap-gutter-xs">
            <span className="font-label text-label-sm text-on-surface-variant">Entry Price</span>
            <span className="font-mono text-mono-md text-primary tabular-nums">₹{g4.entry_price}</span>
            <span className="font-mono text-mono-sm text-on-surface-variant">Trigger / Limit</span>
          </div>

          <div className="rounded-sm bg-surface-container-high border border-error/40 p-gutter-sm flex flex-col gap-gutter-xs">
            <span className="font-label text-label-sm text-on-surface-variant">Stop Loss</span>
            <span className="font-mono text-mono-md text-on-error-container tabular-nums">
              ₹{g4.stop_loss}
            </span>
            <span className="font-mono text-mono-sm text-on-error-container tabular-nums">
              -{g4.risk_pct_from_entry}%
            </span>
          </div>

          <div className="rounded-sm bg-surface-container-high border border-outline-variant p-gutter-sm flex flex-col gap-gutter-xs">
            <span className="font-label text-label-sm text-on-surface-variant">Position Qty</span>
            <span className="font-mono text-mono-md text-on-surface tabular-nums">
              {g4.quantity} shares
            </span>
            <span className="font-mono text-mono-sm text-on-surface-variant tabular-nums">
              ₹{Number(g4.capital_deployed_inr).toLocaleString('en-IN')}
            </span>
          </div>

          <div className="rounded-sm bg-surface-container-high border border-outline-variant p-gutter-sm flex flex-col gap-gutter-xs">
            <span className="font-label text-label-sm text-on-surface-variant">Max Risk</span>
            <span className="font-mono text-mono-md text-warning tabular-nums">
              ₹{Number(g4.actual_risk_inr).toLocaleString('en-IN')}
            </span>
            <span className="font-mono text-mono-sm text-on-surface-variant tabular-nums">
              {g4.applied_risk_pct}% cap
            </span>
          </div>

          <div className="rounded-sm bg-surface-container-high border border-success/40 p-gutter-sm flex flex-col gap-gutter-xs">
            <span className="font-label text-label-sm text-on-surface-variant">Target 1:2</span>
            <span className="font-mono text-mono-md text-success tabular-nums">₹{g4.target_1_2}</span>
            <span className="font-mono text-mono-sm text-success tabular-nums">+{t12Pct}%</span>
          </div>

          <div className="rounded-sm bg-surface-container-high border border-success/40 p-gutter-sm flex flex-col gap-gutter-xs">
            <span className="font-label text-label-sm text-on-surface-variant">Target 1:3</span>
            <span className="font-mono text-mono-md text-success tabular-nums">₹{g4.target_1_3}</span>
            <span className="font-mono text-mono-sm text-success tabular-nums">+{t13Pct}%</span>
          </div>
        </div>

        <p className="font-body text-[11px] text-on-surface-variant">
          Trailing Exit Rule: {g4.trailing_method}
        </p>
      </section>
    </div>
  )
}