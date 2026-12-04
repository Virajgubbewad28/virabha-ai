const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

async function request(path, options = {}) {
  const startedAt = performance.now()
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`)
  }
  return { ...data, _latencyMs: Math.round(performance.now() - startedAt) }
}

export const fetchJournal = (limit = 30) => request(`/api/journal?limit=${limit}`)

export const deleteJournalPlan = (planId) =>
  request(`/api/journal/${planId}`, { method: 'DELETE' })

export const api = {
  health: () => request('/api/health'),
  analyze: (payload) =>
    request('/api/analyze', { method: 'POST', body: JSON.stringify(payload) }),
  chat: (payload) =>
    request('/api/chat', { method: 'POST', body: JSON.stringify(payload) }),
  scanSectors: (lookbackBars = 63) =>
    request(`/api/sectors/scan?lookback_bars=${lookbackBars}`),
  dispatchPlan: (payload) =>
    request('/api/dispatch', { method: 'POST', body: JSON.stringify(payload) }),
  fetchJournal,
  deleteJournalPlan,
}
