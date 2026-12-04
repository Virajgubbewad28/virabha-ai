import React, { useState, useEffect } from 'react'
import { Send } from 'lucide-react'
import { api } from '../api'

export default function ChecklistDispatch({ analysis, persona }) {
  const g4 = analysis.gate4_position_plan
  const activeSetup =
    analysis.gate3_setups.setups.find((s) => s.triggered)?.name ||
    'Watchlist / ATR Reference Plan'

  const checkItems = [
    { key: 'trend_rising_confirmed', label: 'Trend rising (Stage 2 / 44 SMA)' },
    { key: 'setup_validated', label: 'Deterministic setup validated' },
    { key: 'emotionally_calm', label: 'Emotionally calm (no revenge trade)' },
    { key: 'independent_analysis_not_tip', label: 'Independent analysis (not a tip)' },
    { key: 'stop_loss_predefined', label: `SL predefined (₹${g4.stop_loss})` },
    {
      key: 'loss_financially_acceptable',
      label: `Loss acceptable (₹${Number(g4.actual_risk_inr).toLocaleString('en-IN')})`,
    },
  ]

  const emptyState = {
    trend_rising_confirmed: false,
    setup_validated: false,
    emotionally_calm: false,
    independent_analysis_not_tip: false,
    stop_loss_predefined: false,
    loss_financially_acceptable: false,
  }

  const [checks, setChecks] = useState(emptyState)
  const [sending, setSending] = useState(false)
  const [result, setResult] = useState(null)

  useEffect(() => {
    setChecks(emptyState)
    setResult(null)
  }, [analysis.symbol])

  const verifiedCount = Object.values(checks).filter(Boolean).length
  const allChecked = verifiedCount === 6

  const handleDispatch = async () => {
    if (!allChecked || sending) return
    setSending(true)
    setResult(null)
    try {
      const res = await api.dispatchPlan({
        symbol: analysis.symbol,
        verdict: analysis.verdict,
        entry_price: g4.entry_price,
        stop_loss: g4.stop_loss,
        target_1_2: g4.target_1_2,
        target_1_3: g4.target_1_3,
        quantity: g4.quantity,
        actual_risk_inr: g4.actual_risk_inr,
        setup_name: activeSetup,
        persona,
        checklist: checks,
        send_telegram: true,
        send_n8n: true,
      })
      setResult(res)
    } catch (err) {
      setResult({ status: 'error', reason: err.message })
    } finally {
      setSending(false)
    }
  }

  return (
    <section className="rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col gap-gutter-md">
      <header className="flex flex-wrap items-center justify-between gap-gutter-sm">
        <div>
          <h2 className="font-title text-title-sm text-on-surface">
            Gate 5 — 6-Point Behavioral Pre-Trade Checklist
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Confirm all 6 Video-6 discipline rules to unlock execution alert dispatch.
          </p>
        </div>
        <div className="flex items-center gap-gutter-sm">
          <button
            type="button"
            onClick={() =>
              setChecks(
                Object.fromEntries(checkItems.map((item) => [item.key, !allChecked]))
              )
            }
            className="font-label text-label-sm text-primary hover:underline"
          >
            {allChecked ? 'Reset all' : 'Confirm all 6'}
          </button>
          <span
            className={`font-mono text-mono-sm tabular-nums ${
              allChecked ? 'text-success' : 'text-warning'
            }`}
          >
            {verifiedCount} / 6 Verified
          </span>
        </div>
      </header>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-gutter-sm">
        {checkItems.map((item) => (
          <label
            key={item.key}
            className={`flex items-center gap-gutter-sm rounded-sm border p-gutter-sm cursor-pointer transition-colors duration-state-change ${
              checks[item.key]
                ? 'bg-success-container/30 border-success/50 text-on-surface'
                : 'bg-surface-container-high border-outline-variant text-on-surface-variant hover:border-success/40'
            }`}
          >
            <input
              type="checkbox"
              checked={checks[item.key]}
              onChange={(e) =>
                setChecks((prev) => ({ ...prev, [item.key]: e.target.checked }))
              }
              className="h-4 w-4 rounded-sm accent-success"
            />
            <span className="font-body text-body-sm">{item.label}</span>
          </label>
        ))}
      </div>

      <footer className="pt-gutter-sm border-t border-outline-variant flex flex-wrap items-center justify-between gap-gutter-sm">
        <button
          type="button"
          disabled={!allChecked || sending}
          onClick={handleDispatch}
          className={`inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-gutter-sm rounded-sm font-label text-label-lg transition-colors duration-state-change ${
            allChecked && !sending
              ? 'bg-success text-on-success hover:opacity-90'
              : 'bg-surface-container-highest text-outline cursor-not-allowed'
          }`}
        >
          <Send className="w-4 h-4" />
          <span>
            {sending
              ? 'Dispatching Alert...'
              : 'Dispatch Verified Trade Plan (Telegram + n8n)'}
          </span>
        </button>

        <div className="flex flex-wrap items-center gap-gutter-xs">
          <span
            className={`px-gutter-sm py-gutter-xs rounded-full border font-mono text-mono-sm ${
              result?.telegram?.ok
                ? 'bg-success-container text-on-success-container border-success/30'
                : result?.telegram
                  ? 'bg-error-container text-on-error-container border-error/30'
                  : 'bg-surface-container-high text-on-surface-variant border-outline-variant'
            }`}
          >
            Telegram:{' '}
            {result?.telegram?.ok
              ? 'Dispatched'
              : result?.telegram
                ? 'Failed'
                : allChecked
                  ? 'Armed'
                  : 'Locked'}
          </span>
          <span
            className={`px-gutter-sm py-gutter-xs rounded-full border font-mono text-mono-sm ${
              result?.n8n?.ok
                ? 'bg-success-container text-on-success-container border-success/30'
                : 'bg-surface-container-high text-on-surface-variant border-outline-variant'
            }`}
          >
            n8n: {result?.n8n?.ok ? 'Webhook Fired' : result ? 'Offline (npx n8n)' : 'Ready'}
          </span>
        </div>
      </footer>
    </section>
  )
}