import React, { useCallback, useEffect, useState } from 'react'
import { Activity, Database, RefreshCw, ShieldCheck, Trash2 } from 'lucide-react'
import { deleteJournalPlan, fetchJournal } from '../api'

function formatInr(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  return `₹${Number(value).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`
}

function formatTime(iso) {
  if (!iso) return '—'
  const dt = new Date(iso)
  if (Number.isNaN(dt.getTime())) return String(iso).slice(0, 16)
  return dt.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export default function TradeJournal({ onSelectSymbol }) {
  const [data, setData] = useState({ db_backend: 'sqlite', trade_plans: [], recent_analyses: [] })
  const [loading, setLoading] = useState(true)
  const [deletingId, setDeletingId] = useState(null)
  const [error, setError] = useState(null)

  const loadJournal = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetchJournal(30)
      setData({
        db_backend: res.db_backend || 'sqlite',
        trade_plans: res.trade_plans || [],
        recent_analyses: res.recent_analyses || [],
      })
    } catch (err) {
      setError(err.message || 'Failed to load Trade Journal')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadJournal()
  }, [loadJournal])

  const handleDelete = async (planId) => {
    if (deletingId !== null) return
    setDeletingId(planId)
    setError(null)
    try {
      await deleteJournalPlan(planId)
      setData((prev) => ({
        ...prev,
        trade_plans: prev.trade_plans.filter((p) => p.id !== planId),
      }))
    } catch (err) {
      setError(err.message || 'Failed to delete trade plan')
    } finally {
      setDeletingId(null)
    }
  }

  return (
    <main className="flex-1 max-w-[1440px] w-full mx-auto px-gutter-lg py-gutter-md flex flex-col gap-gutter-lg">
      {/* Header Bar */}
      <section className="rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-wrap items-center justify-between gap-gutter-md">
        <div>
          <div className="flex items-center gap-gutter-sm">
            <Database className="w-5 h-5 text-primary" />
            <h1 className="font-headline text-headline-lg text-on-surface">
              Verified Trade Journal &amp; Audit Log
            </h1>
            <span className="px-2 py-0.5 rounded-full bg-primary-container border border-primary/30 font-mono text-[11px] uppercase text-on-primary-container">
              {data.db_backend}
            </span>
          </div>
          <p className="mt-1 font-body text-body-sm text-on-surface-variant">
            Tracks Gate-5 confirmed execution plans and recent 5-Gate equity scans persisted in your database. Click any ticker to reload it in the Terminal.
          </p>
        </div>

        <button
          type="button"
          onClick={loadJournal}
          disabled={loading}
          className="inline-flex items-center gap-2 px-gutter-md py-gutter-xs rounded-sm bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-50 transition-opacity"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Journal
        </button>
      </section>

      {error && (
        <div
          role="alert"
          className="rounded bg-error-container border border-error/40 px-gutter-md py-gutter-sm text-body-sm text-on-error-container"
        >
          {error}
        </div>
      )}

      {/* 1. Gate-5 Verified Trade Plans */}
      <section className="rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col gap-gutter-md">
        <div className="flex items-center justify-between gap-gutter-sm">
          <div className="flex items-center gap-gutter-xs">
            <ShieldCheck className="w-4 h-4 text-success" />
            <h2 id="journal-plans-caption" className="font-title text-title-sm text-on-surface">
              Gate-5 Verified Trade Plans ({data.trade_plans.length})
            </h2>
          </div>
          <span className="font-mono text-[11px] text-on-surface-variant">
            6/6 Behavioral Checklist Passed
          </span>
        </div>

        {loading && data.trade_plans.length === 0 ? (
          <div className="py-8 text-center font-mono text-mono-sm text-primary animate-pulse">
            Loading persisted trade plans...
          </div>
        ) : data.trade_plans.length === 0 ? (
          <div className="rounded-sm border border-dashed border-outline-variant bg-surface-container-low p-6 text-center text-body-sm text-on-surface-variant">
            No Gate-5 trade plans dispatched yet. Run a stock scan, confirm all 6 discipline checks in Gate 5, and click Dispatch to log your first verified plan.
          </div>
        ) : (
          <div
            tabIndex={0}
            role="region"
            aria-labelledby="journal-plans-caption"
            className="overflow-x-auto max-w-full rounded-sm border border-outline-variant focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <table className="w-full text-left border-collapse">
              <caption className="sr-only">Gate-5 verified trade plans</caption>
              <thead className="bg-surface-container-high border-b border-outline-variant font-label text-label-sm text-on-surface-variant uppercase">
                <tr>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Symbol</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Setup &amp; Verdict</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Entry</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Stop Loss</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Targets (1:2 / 1:3)</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Qty &amp; Risk</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Channels</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Logged</th>
                  <th scope="col" className="px-3 py-2.5 text-right whitespace-nowrap">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant font-mono text-mono-sm tabular-nums">
                {data.trade_plans.map((plan) => (
                  <tr key={plan.id} className="hover:bg-surface-container-low/70 transition-colors">
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => onSelectSymbol?.(plan.symbol)}
                        className="font-bold text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded"
                      >
                        {plan.symbol}
                      </button>
                      <span className="block text-[10px] font-sans text-on-surface-variant uppercase">
                        {String(plan.persona || '').replace('_', ' ')}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 font-sans">
                      <span className="block text-xs font-semibold text-on-surface">
                        {plan.setup_name}
                      </span>
                      <span className="text-[11px] font-mono text-success">{plan.verdict}</span>
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap text-on-surface">
                      {formatInr(plan.entry_price)}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap text-error">
                      {formatInr(plan.stop_loss)}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap text-success">
                      {formatInr(plan.target_1_2)}
                      <span className="block text-[11px] text-on-surface-variant">
                        1:3 {formatInr(plan.target_1_3)}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap text-on-surface">
                      {plan.quantity} sh
                      <span className="block text-[11px] text-warning">
                        Risk {formatInr(plan.actual_risk_inr)}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <div className="flex items-center gap-1.5 text-[10px]">
                        <span
                          className={`px-1.5 py-0.5 rounded border ${
                            plan.telegram_ok
                              ? 'bg-success-container text-on-success-container border-success/30'
                              : 'bg-surface-container-high text-on-surface-variant border-outline-variant'
                          }`}
                        >
                          TG
                        </span>
                        <span
                          className={`px-1.5 py-0.5 rounded border ${
                            plan.n8n_ok
                              ? 'bg-success-container text-on-success-container border-success/30'
                              : 'bg-surface-container-high text-on-surface-variant border-outline-variant'
                          }`}
                        >
                          n8n
                        </span>
                      </div>
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap text-[11px] text-on-surface-variant">
                      {formatTime(plan.created_at)}
                    </td>
                    <td className="px-3 py-2.5 text-right whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => handleDelete(plan.id)}
                        disabled={deletingId === plan.id}
                        aria-label={`Delete trade plan ${plan.symbol}`}
                        className="inline-flex items-center justify-center p-1.5 rounded-sm text-on-surface-variant hover:text-error hover:bg-error-container/50 disabled:opacity-40 transition-colors"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* 2. Recent 5-Gate Equity Scans */}
      <section className="rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col gap-gutter-md">
        <div className="flex items-center justify-between gap-gutter-sm">
          <div className="flex items-center gap-gutter-xs">
            <Activity className="w-4 h-4 text-primary" />
            <h2 id="journal-scans-caption" className="font-title text-title-sm text-on-surface">
              Recent 5-Gate Equity Scans ({data.recent_analyses.length})
            </h2>
          </div>
          <span className="font-mono text-[11px] text-on-surface-variant">
            Latest Quant &amp; ML Snapshots
          </span>
        </div>

        {loading && data.recent_analyses.length === 0 ? (
          <div className="py-8 text-center font-mono text-mono-sm text-primary animate-pulse">
            Loading recent scan history...
          </div>
        ) : data.recent_analyses.length === 0 ? (
          <div className="rounded-sm border border-dashed border-outline-variant bg-surface-container-low p-6 text-center text-body-sm text-on-surface-variant">
            No equity scans recorded yet. Analyze any ticker in the Co-Pilot Terminal to log it here automatically.
          </div>
        ) : (
          <div
            tabIndex={0}
            role="region"
            aria-labelledby="journal-scans-caption"
            className="overflow-x-auto max-w-full rounded-sm border border-outline-variant focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <table className="w-full text-left border-collapse">
              <caption className="sr-only">Recent 5-Gate equity analysis logs</caption>
              <thead className="bg-surface-container-high border-b border-outline-variant font-label text-label-sm text-on-surface-variant uppercase">
                <tr>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Symbol</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Close</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Stage &amp; Verdict</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Confluence</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">55D RS</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">ML Prob</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Source / LLM</th>
                  <th scope="col" className="px-3 py-2.5 whitespace-nowrap">Scanned</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant font-mono text-mono-sm tabular-nums">
                {data.recent_analyses.map((scan) => (
                  <tr key={scan.id} className="hover:bg-surface-container-low/70 transition-colors">
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => onSelectSymbol?.(scan.symbol)}
                        className="font-bold text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded"
                      >
                        {scan.symbol}
                      </button>
                      <span className="block text-[10px] text-on-surface-variant">
                        {scan.as_of_date}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap text-on-surface">
                      {formatInr(scan.last_close)}
                    </td>
                    <td className="px-3 py-2.5 font-sans">
                      <span className="block text-xs font-medium text-on-surface">{scan.stage}</span>
                      <span className="text-[11px] font-mono text-primary">{scan.verdict}</span>
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <span
                        className={`font-bold ${
                          scan.confluence_score >= 65
                            ? 'text-success'
                            : scan.confluence_score >= 45
                              ? 'text-warning'
                              : 'text-error'
                        }`}
                      >
                        {scan.confluence_score}/100
                      </span>
                    </td>
                    <td
                      className={`px-3 py-2.5 whitespace-nowrap ${
                        scan.rs_55d_pct >= 0 ? 'text-success' : 'text-error'
                      }`}
                    >
                      {scan.rs_55d_pct >= 0 ? '+' : ''}
                      {Number(scan.rs_55d_pct).toFixed(2)}%
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap text-on-surface">
                      {scan.ml_probability_pct != null ? `${Number(scan.ml_probability_pct).toFixed(1)}%` : '—'}
                    </td>
                    <td className="px-3 py-2.5 text-[11px] text-on-surface-variant">
                      <span className="block">{scan.data_source}</span>
                      <span className="text-[10px]">{scan.llm_provider}</span>
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap text-[11px] text-on-surface-variant">
                      {formatTime(scan.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  )
}
