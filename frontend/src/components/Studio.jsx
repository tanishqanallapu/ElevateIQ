import { useEffect, useState } from 'react'

const rnd = (a, b) => a + Math.floor(Math.random() * (b - a + 1))

const validDestinations = (from, dir, minF, maxF) => {
  const floors = []
  if (dir > 0) {
    for (let f = from + 1; f <= maxF; f++) floors.push(f)
  } else {
    for (let f = from - 1; f >= minF; f--) floors.push(f)
  }
  return floors
}

const DEFAULT_ROWS = () => [
  { from: 5, dir: -1, dest: 0, delay: 0 },
  { from: 3, dir: -1, dest: 0, delay: 0 },
]

export default function Studio({ sim, resetKey = 0, onChange }) {
  const minF = sim.minFloor
  const maxF = sim.maxFloor
  const [rows, setRows] = useState(DEFAULT_ROWS)

  useEffect(() => {
    if (resetKey > 0) setRows(DEFAULT_ROWS())
  }, [resetKey])

  useEffect(() => {
    setRows((rs) =>
      rs.map((r) => {
        const clamped = Math.max(minF, Math.min(maxF, r.from))
        const dir = clamped === minF ? 1 : clamped === maxF ? -1 : r.dir
        const allowed = validDestinations(clamped, dir, minF, maxF)
        const dest = r.dest !== null && allowed.includes(r.dest) ? r.dest : null
        return clamped === r.from && dir === r.dir && dest === r.dest
          ? r
          : { ...r, from: clamped, dir, dest }
      }),
    )
  }, [minF, maxF])

  const patch = (i, p) => setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...p } : r)))
  const setFrom = (i, from) =>
    setRows((rs) =>
      rs.map((r, j) => {
        if (j !== i) return r
        const dir = from === minF ? 1 : from === maxF ? -1 : r.dir
        const allowed = validDestinations(from, dir, minF, maxF)
        const dest = r.dest !== null && allowed.includes(r.dest) ? r.dest : null
        return { ...r, from, dir, dest }
      }),
    )
  const setDir = (i, dir) =>
    setRows((rs) =>
      rs.map((r, j) => {
        if (j !== i) return r
        const allowed = validDestinations(r.from, dir, minF, maxF)
        const dest = r.dest !== null && allowed.includes(r.dest) ? r.dest : null
        return { ...r, dir, dest }
      }),
    )
  const add = () => {
    const from = rnd(minF, maxF)
    const dir = from === minF ? 1 : from === maxF ? -1 : Math.random() < 0.5 ? 1 : -1
    setRows((rs) => [...rs, { from, dir, dest: null, delay: 0 }])
  }
  const fire = () => {
    if (!rows.length) return
    sim.queue(rows, true)
    onChange?.()
  }
  const stagger = () => {
    if (!rows.length) return
    sim.queue(rows, false)
    onChange?.()
  }

  return (
    <section className="panel" aria-label="Passenger requests">
      <div className="panel-header">
        <div className="panel-title">
          <h2>Passenger Requests</h2>
          <p>Keep Destination as Automatic or pick a valid floor</p>
        </div>
        <button type="button" className="btn btn-sm" onClick={add}>+ Add Passenger</button>
      </div>

      <div className="panel-body">
        <div className="studio-cols">
          <span>ID</span>
          <span>From Floor</span>
          <span>Direction</span>
          <span>Destination</span>
          <span>Arrival Delay (s)</span>
          <span />
        </div>
        <div className="scroll studio-list">
          {rows.length === 0 && (
            <div className="empty-state">No rows configured. Click “+ Add Passenger” to create a request.</div>
          )}
          {rows.map((r, i) => {
            const edge = r.from === minF || r.from === maxF
            const destOptions = validDestinations(r.from, r.dir, minF, maxF)
            return (
              <div className="studio-row" key={i}>
                <span className="pid">P{String(i + 1).padStart(2, '0')}</span>
                <select
                  value={r.from}
                  aria-label={`Passenger ${i + 1} pickup floor`}
                  onChange={(e) => setFrom(i, +e.target.value)}
                >
                  {Array.from({ length: sim.floors }, (_, idx) => {
                    const f = minF + idx
                    return <option key={f} value={f}>{f === 0 ? 'Ground (G)' : `Floor ${f}`}</option>
                  })}
                </select>
                <select
                  value={r.dir}
                  disabled={edge}
                  aria-label={`Passenger ${i + 1} direction`}
                  onChange={(e) => setDir(i, +e.target.value)}
                >
                  <option value={1}>Up ↑</option>
                  <option value={-1}>Down ↓</option>
                </select>
                <select
                  value={r.dest === null || r.dest === undefined ? '' : r.dest}
                  aria-label={`Passenger ${i + 1} destination floor`}
                  onChange={(e) => patch(i, { dest: e.target.value === '' ? null : +e.target.value })}
                >
                  <option value="">Automatic</option>
                  {destOptions.map((f) => (
                    <option key={f} value={f}>{f === 0 ? 'Ground (G)' : `Floor ${f}`}</option>
                  ))}
                </select>
                <input
                  type="number"
                  min="0"
                  max="120"
                  step="0.5"
                  value={r.delay}
                  aria-label={`Passenger ${i + 1} delay in seconds`}
                  onChange={(e) => patch(i, { delay: Math.max(0, +e.target.value || 0) })}
                />
                <button
                  type="button"
                  className="icon-btn"
                  aria-label={`Remove passenger ${i + 1}`}
                  onClick={() => setRows((rs) => rs.filter((_, j) => j !== i))}
                >
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                    <line x1="18" y1="6" x2="6" y2="18" />
                    <line x1="6" y1="6" x2="18" y2="18" />
                  </svg>
                </button>
              </div>
            )
          })}
        </div>
      </div>

      <div className="panel-footer">
        <button type="button" className="btn btn-primary" onClick={fire} disabled={!rows.length}>
          Send All Now
        </button>
        <button type="button" className="btn" onClick={stagger} disabled={!rows.length}>
          Send with Delays
        </button>
      </div>
    </section>
  )
}
