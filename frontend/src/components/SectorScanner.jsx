import React, { useState, useEffect } from 'react'
import { RefreshCw } from 'lucide-react'
import { api } from '../api'

export default function SectorScanner({ onSelectSymbol }) {
  const [lookback, setLookback] = useState(63)
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const runScan = async (bars = lookback) => {
    setLoading(true)
    setError('')
    try {
      const res = await api.scanSectors(bars)
      setData(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    runScan(lookback)
  }, [])

  const sectors = data?.sectors_ranked || []
  const maxAbsNav = Math.max(
    5,
    ...sectors.map((s) => Math.abs(Number(s.equal_weight_nav_return_pct) || 0))
  )

  return (
    <div className="max-w-[1440px] w-full mx-auto px-gutter-lg py-gutter-lg flex flex-col gap-gutter-lg">
      {/* Top Control Banner */}
      <section className="rounded-md bg-surface-container border border-outline-variant p-gutter-lg flex flex-wrap items-center justify-between gap-gutter-md">
        <div className="flex flex-col gap-gutter-xs">
          <h1 className="font-headline text-headline-lg text-on-surface">
            Equal-Weighted NSE Sector Rotation Scanner
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Eliminates market-cap skew using Equal-Weighted Sector NAVs (Wagner &amp; Pedicelli Method).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-gutter-sm">
          <label className="flex items-center gap-gutter-sm rounded-sm bg-surface-container-high border border-outline-variant px-gutter-sm py-gutter-xs focus-within:border-primary">
            <span className="font-label text-label-sm text-on-surface-variant">Lookback</span>
            <select
              value={lookback}
              onChange={(e) => {
                const next = Number(e.target.value)
                setLookback(next)
                runScan(next)
              }}
              className="bg-transparent border-0 py-0.5 font-mono text-mono-sm text-on-surface focus:outline-none"
            >
              <option value={21} className="bg-surface-container text-on-surface">
                1 Month / 21 Bars
              </option>
              <option value={63} className="bg-surface-container text-on-surface">
                3 Months / 63 Bars
              </option>
              <option value={126} className="bg-surface-container text-on-surface">
                6 Months / 126 Bars
              </option>
            </select>
          </label>

          <button
            type="button"
            onClick={() => runScan(lookback)}
            disabled={loading}
            className="inline-flex items-center justify-center gap-gutter-sm px-gutter-md py-gutter-sm rounded-sm bg-primary text-on-primary font-label text-label-lg transition-colors duration-state-change hover:opacity-90 disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            <span>{loading ? 'Scanning NSE...' : 'Run Sector Scan'}</span>
          </button>
        </div>
      </section>

      {error && (
        <div className="rounded-sm bg-error-container border border-error/40 px-gutter-md py-gutter-sm font-body text-body-sm text-on-error-container">
          {error}
        </div>
      )}

      {loading && sectors.length === 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-md">
          {[1, 2, 3, 4].map((n) => (
            <div
              key={n}
              className="h-40 rounded bg-surface-container border border-outline-variant p-gutter-md animate-pulse"
            />
          ))}
        </div>
      )}

      {/* 2-Column Ranked Grid */}
      {sectors.length > 0 && (
        <section className="grid grid-cols-1 md:grid-cols-2 gap-gutter-md items-stretch">
          {sectors.map((sec, idx) => {
            const nav = Number(sec.equal_weight_nav_return_pct) || 0
            const positive = nav >= 0
            const barWidth = Math.min(100, Math.max(12, Math.round((Math.abs(nav) / maxAbsNav) * 100)))

            return (
              <article
                key={sec.sector}
                className="h-full rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col justify-between gap-gutter-md"
              >
                <header className="flex flex-col gap-gutter-sm">
                  <div className="flex items-center justify-between gap-gutter-sm">
                    <div className="flex items-center gap-gutter-sm">
                      <span
                        className={`px-gutter-sm py-gutter-xs rounded-sm border font-mono text-mono-sm tabular-nums ${
                          idx === 0
                            ? 'bg-primary-container text-on-primary-container border-primary/30'
                            : 'bg-surface-container-high text-on-surface border-outline-variant'
                        }`}
                      >
                        #{idx + 1}
                      </span>
                      <h2 className="font-headline text-headline-md text-on-surface">
                        {sec.sector.replace(/_/g, ' ')}
                      </h2>
                    </div>
                    <span
                      className={`px-gutter-sm py-gutter-xs rounded-full border font-mono text-mono-md tabular-nums ${
                        positive
                          ? 'bg-success-container text-on-success-container border-success/30'
                          : 'bg-error-container text-on-error-container border-error/30'
                      }`}
                    >
                      {positive ? '+' : ''}
                      {nav}% NAV
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-surface-container-high overflow-hidden">
                    <div
                      className={`h-full rounded-full ${positive ? 'bg-success' : 'bg-error'}`}
                      style={{ width: `${barWidth}%` }}
                    />
                  </div>
                </header>

                <div className="flex flex-col gap-gutter-sm pt-gutter-xs border-t border-outline-variant">
                  <span className="font-label text-label-sm text-on-surface-variant">
                    Top Leaders Outperforming Sector NAV (Click to Launch 5-Gate Analysis)
                  </span>
                  <div className="flex flex-wrap items-center gap-gutter-xs">
                    {(sec.top_leaders || []).map((leader) => {
                      const alpha = Number(leader.alpha_vs_nav_pct) || 0
                      return (
                        <button
                          key={leader.symbol}
                          type="button"
                          onClick={() => onSelectSymbol(leader.symbol)}
                          className="px-gutter-sm py-gutter-xs rounded-full bg-surface-container-high border border-outline-variant text-on-surface font-mono text-mono-sm tabular-nums transition-colors duration-state-change hover:border-primary hover:text-primary"
                        >
                          {leader.symbol}{' '}
                          <span className={alpha >= 0 ? 'text-success' : 'text-on-error-container'}>
                            {alpha >= 0 ? '+' : ''}
                            {alpha}%
                          </span>{' '}
                          ↗
                        </button>
                      )
                    })}
                  </div>
                </div>
              </article>
            )
          })}
        </section>
      )}
    </div>
  )
}