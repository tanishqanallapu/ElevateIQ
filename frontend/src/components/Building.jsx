import { useEffect, useRef } from 'react'
import { floorName, fn } from '../engine.js'

export default function Building({ sim, onChange }) {
  const slot = useRef(null)
  const dl = useRef(null)
  const dr = useRef(null)

  useEffect(() => {
    let raf
    const draw = () => {
      const c = sim.car
      if (slot.current) {
        slot.current.style.transform = `translateY(${(sim.maxFloor - c.y) * 100}%)`
        const scale = `scaleX(${1 - c.door * 0.92})`
        if (dl.current) dl.current.style.transform = scale
        if (dr.current) dr.current.style.transform = scale
      }
      raf = requestAnimationFrame(draw)
    }
    raf = requestAnimationFrame(draw)
    return () => cancelAnimationFrame(raf)
  }, [sim])

  const c = sim.car
  const minF = sim.minFloor
  const maxF = sim.maxFloor
  const floors = Array.from({ length: sim.floors }, (_, i) => maxF - i)
  const riding = sim.riders()
  const waiting = sim.pax.filter((p) => p.status === 'waiting')
  const count = (f, d) => waiting.filter((p) => p.from === f && p.dir === d).length
  const press = (f, d) => {
    sim.create(f, d, 'manual')
    onChange?.()
  }

  const stateLabel = sim.decision?.thinking
    ? 'Updating the planned route'
    : c.state === 'doors'
      ? 'Doors Open'
      : c.state === 'moving'
        ? c.dir > 0
          ? `Moving up${c.target !== null ? ` to ${floorName(c.target)}` : ''}`
          : `Moving down${c.target !== null ? ` to ${floorName(c.target)}` : ''}`
        : sim.paused
          ? 'Paused'
          : waiting.length === 0 && riding.length === 0 && sim.pendingCount === 0
            ? sim.pax.length > 0
              ? 'All passengers have reached their destinations'
              : 'Waiting for requests'
            : 'Doors Closed'

  const dirGlyph = c.state === 'moving' ? (c.dir > 0 ? '↑' : '↓') : c.state === 'doors' ? '↔' : '•'

  return (
    <section className="shaft-panel" aria-label="Elevator shaft monitor">
      <div className="readout">
        <div className={`floor-badge ${c.state}`} aria-live="polite">
          {fn(Math.round(c.y))}
        </div>
        <div className="readout-meta">
          <div className="readout-state">
            <span>{stateLabel}</span>
            <span className="dir-chip" aria-hidden="true">{dirGlyph}</span>
          </div>
          <div className="readout-sub">
            <span><strong>{riding.length}</strong> inside elevator</span>
            <span><strong>{waiting.length}</strong> waiting</span>
            {sim.pendingCount > 0 && <span><strong>{sim.pendingCount}</strong> delayed</span>}
          </div>
        </div>
      </div>

      <div className="tower-wrap" style={{ '--floors': sim.floors }}>
        <div className="floors">
          {floors.map((f) => {
            const isTarget = c.target === f
            return (
              <div className={`floor${isTarget ? ' target' : ''}`} key={f}>
                <div className="floor-index">
                  <span className="flabel">{fn(f)}</span>
                  {isTarget && <span className="target-tag">Next</span>}
                </div>
                <span aria-hidden="true" />
                <div className="hall">
                  {[1, -1].map((d) => {
                    const n = count(f, d)
                    const off = (d > 0 && f === maxF) || (d < 0 && f === minF)
                    return (
                      <button
                        type="button"
                        key={d}
                        disabled={off}
                        className={`hall-btn${n ? ' lit' : ''}`}
                        aria-label={`Call ${d > 0 ? 'up' : 'down'} from floor ${fn(f)}`}
                        onClick={() => press(f, d)}
                      >
                        <span aria-hidden="true">{d > 0 ? '▲' : '▼'}</span>
                        {n > 0 && <span>{n}</span>}
                      </button>
                    )
                  })}
                </div>
              </div>
            )
          })}
        </div>

        <div className="shaft" aria-hidden="true">
          <div className="slot" ref={slot}>
            <div className={`car${c.state === 'doors' ? ' doors-open' : ''}`} title="Passengers Inside Elevator">
              <div className="occ" title="Passengers Inside Elevator">
                <svg
                  className="occ-icon"
                  width="15"
                  height="15"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.1"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                  <circle cx="12" cy="7" r="4" />
                </svg>
                <b>{riding.length}</b>
              </div>
              <i className="door l" ref={dl} />
              <i className="door r" ref={dr} />
            </div>
          </div>
        </div>
      </div>

      <div className="shaft-legend" aria-hidden="true">
        <span><i className="dot blue" /> Elevator / Next floor</span>
        <span><i className="dot green" /> Doors open</span>
        <span><i className="dot amber" /> Active call</span>
      </div>
    </section>
  )
}
