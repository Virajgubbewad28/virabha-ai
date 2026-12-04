import React, { useEffect, useRef } from 'react'
import { createChart, CrosshairMode } from 'lightweight-charts'

export default function CandlestickChart({
  series,
  symbol,
  entryPrice,
  stopLoss,
  target12,
  enable3H,
}) {
  const containerRef = useRef(null)

  useEffect(() => {
    const el = containerRef.current
    if (!el || !series || series.length === 0) return

    const chart = createChart(el, {
      width: el.clientWidth,
      height: 360,
      layout: {
        background: { color: '#070B14' },
        textColor: '#94A3B8',
        fontFamily: 'JetBrains Mono, monospace',
      },
      grid: {
        vertLines: { color: '#1E293B' },
        horzLines: { color: '#1E293B' },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: {
        borderColor: '#1E293B',
        scaleMargins: { top: 0.12, bottom: 0.12 },
      },
      timeScale: { borderColor: '#1E293B', timeVisible: true },
    })

    const candleSeries = chart.addCandlestickSeries({
      upColor: '#10B981',
      downColor: '#F43F5E',
      borderUpColor: '#10B981',
      borderDownColor: '#F43F5E',
      wickUpColor: '#10B981',
      wickDownColor: '#F43F5E',
    })

    candleSeries.setData(
      series.map((d) => ({
        time: d.time,
        open: d.open,
        high: d.high,
        low: d.low,
        close: d.close,
      }))
    )

    const addOverlay = (key, color, lineWidth = 1.5, lineStyle = 0, ignoreScale = false) => {
      const points = series
        .filter((d) => d[key] !== null && d[key] !== undefined && !Number.isNaN(d[key]))
        .map((d) => ({ time: d.time, value: d[key] }))
      if (points.length === 0) return
      const line = chart.addLineSeries({
        color,
        lineWidth,
        lineStyle,
        priceLineVisible: false,
        lastValueVisible: false, // Keeps right axis clean for Price, ENTRY, SL, T1
        ...(ignoreScale ? { autoscaleInfoProvider: () => null } : {}),
      })
      line.setData(points)
    }

    addOverlay('sma20', '#38BDF8', 1.8)
    addOverlay('sma44', '#F59E0B', 1.8)
    addOverlay('sma200', '#A855F7', 1.5, 0, true) // Excluded from auto-scale so candles stay centered
    addOverlay('supertrend', '#10B981', 1.5, 2)

    if (entryPrice) {
      candleSeries.createPriceLine({
        price: entryPrice,
        color: '#38BDF8',
        lineWidth: 1,
        lineStyle: 2,
        axisLabelVisible: true,
        title: 'ENTRY',
      })
    }
    if (stopLoss) {
      candleSeries.createPriceLine({
        price: stopLoss,
        color: '#F43F5E',
        lineWidth: 1.5,
        lineStyle: 0,
        axisLabelVisible: true,
        title: 'SL',
      })
    }
    if (target12) {
      candleSeries.createPriceLine({
        price: target12,
        color: '#10B981',
        lineWidth: 1,
        lineStyle: 2,
        axisLabelVisible: true,
        title: 'T1 (1:2)',
      })
    }

    chart.timeScale().fitContent()

    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        if (entry.contentRect.width > 0) {
          chart.applyOptions({ width: entry.contentRect.width })
        }
      }
    })
    observer.observe(el)

    return () => {
      observer.disconnect()
      chart.remove()
    }
  }, [series, entryPrice, stopLoss, target12])

  return (
    <section className="rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col gap-gutter-sm">
      <header className="flex flex-wrap items-center justify-between gap-gutter-sm">
        <div className="flex items-center gap-gutter-sm">
          <h2 className="font-title text-title-sm text-on-surface">
            {symbol} • NSE Price Action &amp; Overlay Engine
          </h2>
          <span className="font-mono text-mono-sm text-on-surface-variant">
            {enable3H ? 'Daily + 3H HA Active' : 'Daily OHLCV'}
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-gutter-md font-mono text-mono-sm text-on-surface-variant">
          <span className="inline-flex items-center gap-gutter-xs">
            <span className="w-2.5 h-2.5 rounded-full bg-primary" /> 20 SMA
          </span>
          <span className="inline-flex items-center gap-gutter-xs">
            <span className="w-2.5 h-2.5 rounded-full bg-warning" /> 44 SMA
          </span>
          <span className="inline-flex items-center gap-gutter-xs">
            <span className="w-2.5 h-2.5 rounded-full bg-sma-purple" /> 200 SMA
          </span>
          <span className="inline-flex items-center gap-gutter-xs">
            <span className="w-2.5 h-2.5 rounded-full bg-success" /> Supertrend
          </span>
        </div>
      </header>
      <div
        ref={containerRef}
        className="w-full h-[360px] rounded-sm bg-surface border border-outline-variant overflow-hidden"
      />
    </section>
  )
}