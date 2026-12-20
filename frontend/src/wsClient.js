// WebSocket + REST client connecting Lift Control Room to IntelligentElevator.

function getWsUrl() {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}/ws`
}

export class BackendClient {
  constructor({ onSnapshot, onError, onStatus }) {
    this.onSnapshot = onSnapshot
    this.onError = onError
    this.onStatus = onStatus
    this.ws = null
    this.closed = false
    this.retryDelay = 500
    this.retryTimer = null
  }

  connect() {
    if (this.closed) return
    this.onStatus?.('connecting')
    let ws
    try {
      ws = new WebSocket(getWsUrl())
    } catch (err) {
      this.onStatus?.('reconnecting')
      this._scheduleReconnect()
      return
    }
    this.ws = ws

    ws.onopen = () => {
      this.retryDelay = 500
      this.onStatus?.('connected')
    }

    ws.onmessage = (event) => {
      let data
      try {
        data = JSON.parse(event.data)
      } catch {
        return
      }
      if (data.type === 'snapshot') {
        this.onSnapshot?.(data)
      } else if (data.type === 'error') {
        this.onError?.(data.message || 'Backend error')
      }
    }

    ws.onclose = () => {
      if (this.closed) return
      this.onStatus?.('reconnecting')
      this._scheduleReconnect()
    }

    ws.onerror = () => {
      // onclose handles reconnect cleanly
    }
  }

  _scheduleReconnect() {
    if (this.retryTimer) return
    const delay = this.retryDelay
    this.retryDelay = Math.min(5000, Math.round(this.retryDelay * 1.6))
    this.retryTimer = window.setTimeout(() => {
      this.retryTimer = null
      this.connect()
    }, delay)
  }

  send(payload) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload))
      return true
    }
    this.onError?.('Not connected to Python backend yet — retrying…')
    return false
  }

  close() {
    this.closed = true
    if (this.retryTimer) {
      window.clearTimeout(this.retryTimer)
      this.retryTimer = null
    }
    if (this.ws) {
      this.ws.close()
      this.ws = null
    }
  }
}

export async function fetchHealth() {
  const res = await fetch('/api/health')
  if (!res.ok) throw new Error(`Health check failed (${res.status})`)
  return res.json()
}

export async function fetchScenarios() {
  const res = await fetch('/api/scenarios')
  if (!res.ok) throw new Error(`Failed to load scenarios (${res.status})`)
  const data = await res.json()
  return data.scenarios || []
}

export async function runComparison(payload) {
  const res = await fetch('/api/compare', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) {
    let detail = `Comparison failed (${res.status})`
    try {
      const err = await res.json()
      if (err?.detail) detail = err.detail
    } catch {
      // ignore parse error
    }
    throw new Error(detail)
  }
  return res.json()
}
