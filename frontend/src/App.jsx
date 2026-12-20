import { useEffect, useRef, useState } from 'react'
import { Sim, scenarioLabel } from './engine.js'
import { fetchScenarios } from './wsClient.js'
import Building from './components/Building.jsx'
import Studio from './components/Studio.jsx'
import Controls from './components/Controls.jsx'
import CompareModal from './components/CompareModal.jsx'
import { DecisionBanner, Metrics, TripsLog } from './components/Panels.jsx'

const clock = (t) => `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(Math.floor(t % 60)).padStart(2, '0')}`

const CONN_LABELS = {
  connected: 'System Connected',
  connecting: 'Connecting…',
  reconnecting: 'Reconnecting…',
}

export default function App() {
  const [, setFrame] = useState(0)
  const refresh = () => setFrame((n) => n + 1)
  const sim = useRef(null)
  if (!sim.current) sim.current = new Sim(refresh)
  const s = sim.current

  const [scenarios, setScenarios] = useState([])
  const [compareOpen, setCompareOpen] = useState(false)
  const [resetKey, setResetKey] = useState(0)

  useEffect(() => {
    s.connect()
    fetchScenarios()
      .then(setScenarios)
      .catch(() => {})
    const hasActiveWork =
    s.car.state !== 'idle' ||
    s.pax.some((p) => p.status === 'waiting' || p.status === 'riding') ||
    s.pendingCount > 0 ||
    Boolean(s.traffic) ||
    Boolean(s.decision?.thinking)
  const canTogglePause = s.paused || (hasActiveWork && !s.completed)

  const paxById = new Map(s.pax.map((p) => [p.id, p]))
  const stopIndices = new Set()
  let routeCursor = 0
  const route = s.travelledRoute || []
  const parseFloor = (raw) => (raw.toUpperCase() === 'G' ? 0 : Number(raw))
  const advanceToFloor = (fl) => {
    if (route[routeCursor] === fl) return routeCursor
    for (let i = routeCursor + 1; i < route.length; i++) {
      if (route[i] === fl) {
        routeCursor = i
        return i
      }
    }
    return -1
  }

  for (let i = s.log.length - 1; i >= 0; i--) {
    const msg = s.log[i]?.msg || ''
    let floor = null
    let isStopEvent = false

    const doorMatch = /^Doors open at floor (\S+)/i.exec(msg)
    if (doorMatch) {
      floor = parseFloor(doorMatch[1])
    } else {
      const offMatch = /^(P\d+)\s+got off at floor (\S+)/i.exec(msg)
      if (offMatch) {
        floor = parseFloor(offMatch[2])
        isStopEvent = true
      } else {
        const boardMatch = /^(P\d+)\s+boarded\b/i.exec(msg)
        if (boardMatch) {
          const pax = paxById.get(boardMatch[1])
          if (pax) {
            floor = pax.from
            isStopEvent = true
          }
        } else {
          const arriveMatch = /^(P\d+)\s+arrived at cab on floor (\S+)/i.exec(msg)
          if (arriveMatch) {
            floor = parseFloor(arriveMatch[2])
            isStopEvent = true
          }
        }
      }
    }

    if (floor !== null && !Number.isNaN(floor)) {
      const idx = advanceToFloor(floor)
      if (isStopEvent && idx !== -1) {
        stopIndices.add(idx)
      }
    }
  }

  return () => s.disconnect()
  }, [s])

  useEffect(() => {
    let last = performance.now()
    let raf
    const loop = (now) => {
      const dt = Math.min(0.1, (now - last) / 1000)
      last = now
      s.advance(dt)
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    const hasActiveWork =
    s.car.state !== 'idle' ||
    s.pax.some((p) => p.status === 'waiting' || p.status === 'riding') ||
    s.pendingCount > 0 ||
    Boolean(s.traffic) ||
    Boolean(s.decision?.thinking)
  const canTogglePause = s.paused || (hasActiveWork && !s.completed)

  const paxById = new Map(s.pax.map((p) => [p.id, p]))
  const stopIndices = new Set()
  let routeCursor = 0
  const route = s.travelledRoute || []
  const parseFloor = (raw) => (raw.toUpperCase() === 'G' ? 0 : Number(raw))
  const advanceToFloor = (fl) => {
    if (route[routeCursor] === fl) return routeCursor
    for (let i = routeCursor + 1; i < route.length; i++) {
      if (route[i] === fl) {
        routeCursor = i
        return i
      }
    }
    return -1
  }

  for (let i = s.log.length - 1; i >= 0; i--) {
    const msg = s.log[i]?.msg || ''
    let floor = null
    let isStopEvent = false

    const doorMatch = /^Doors open at floor (\S+)/i.exec(msg)
    if (doorMatch) {
      floor = parseFloor(doorMatch[1])
    } else {
      const offMatch = /^(P\d+)\s+got off at floor (\S+)/i.exec(msg)
      if (offMatch) {
        floor = parseFloor(offMatch[2])
        isStopEvent = true
      } else {
        const boardMatch = /^(P\d+)\s+boarded\b/i.exec(msg)
        if (boardMatch) {
          const pax = paxById.get(boardMatch[1])
          if (pax) {
            floor = pax.from
            isStopEvent = true
          }
        } else {
          const arriveMatch = /^(P\d+)\s+arrived at cab on floor (\S+)/i.exec(msg)
          if (arriveMatch) {
            floor = parseFloor(arriveMatch[2])
            isStopEvent = true
          }
        }
      }
    }

    if (floor !== null && !Number.isNaN(floor)) {
      const idx = advanceToFloor(floor)
      if (isStopEvent && idx !== -1) {
        stopIndices.add(idx)
      }
    }
  }

  return () => cancelAnimationFrame(raf)
  }, [s])

  const hasActiveWork =
    s.car.state !== 'idle' ||
    s.pax.some((p) => p.status === 'waiting' || p.status === 'riding') ||
    s.pendingCount > 0 ||
    Boolean(s.traffic) ||
    Boolean(s.decision?.thinking)
  const canTogglePause = s.paused || (hasActiveWork && !s.completed)

  const paxById = new Map(s.pax.map((p) => [p.id, p]))
  const stopIndices = new Set()
  let routeCursor = 0
  const route = s.travelledRoute || []
  const parseFloor = (raw) => (raw.toUpperCase() === 'G' ? 0 : Number(raw))
  const advanceToFloor = (fl) => {
    if (route[routeCursor] === fl) return routeCursor
    for (let i = routeCursor + 1; i < route.length; i++) {
      if (route[i] === fl) {
        routeCursor = i
        return i
      }
    }
    return -1
  }

  for (let i = s.log.length - 1; i >= 0; i--) {
    const msg = s.log[i]?.msg || ''
    let floor = null
    let isStopEvent = false

    const doorMatch = /^Doors open at floor (\S+)/i.exec(msg)
    if (doorMatch) {
      floor = parseFloor(doorMatch[1])
    } else {
      const offMatch = /^(P\d+)\s+got off at floor (\S+)/i.exec(msg)
      if (offMatch) {
        floor = parseFloor(offMatch[2])
        isStopEvent = true
      } else {
        const boardMatch = /^(P\d+)\s+boarded\b/i.exec(msg)
        if (boardMatch) {
          const pax = paxById.get(boardMatch[1])
          if (pax) {
            floor = pax.from
            isStopEvent = true
          }
        } else {
          const arriveMatch = /^(P\d+)\s+arrived at cab on floor (\S+)/i.exec(msg)
          if (arriveMatch) {
            floor = parseFloor(arriveMatch[2])
            isStopEvent = true
          }
        }
      }
    }

    if (floor !== null && !Number.isNaN(floor)) {
      const idx = advanceToFloor(floor)
      if (isStopEvent && idx !== -1) {
        stopIndices.add(idx)
      }
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="4" y="3" width="16" height="18" rx="2" />
              <line x1="12" y1="3" x2="12" y2="21" />
              <polyline points="7 10 9 8 11 10" />
              <polyline points="13 14 15 16 17 14" />
            </svg>
          </div>
          <div className="brand-copy">
            <h1>Elevate<span className="brand-iq">IQ</span></h1>
            <span>Intelligent Elevator Scheduling &amp; Optimization</span>
          </div>
          <span className={`status-pill ${s.connState}`} title={s.lastError || CONN_LABELS[s.connState]}>
            <i aria-hidden="true" />
            {CONN_LABELS[s.connState] || s.connState}
          </span>
          {s.scenario && <span className="scenario-pill">{scenarioLabel(s.scenario)}</span>}
        </div>

        <div className="topbar-right">
          <a
            href="/elevateiq-user-guide.pdf"
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-guide"
            title="Learn how to use ElevateIQ."
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <circle cx="12" cy="12" r="10" />
              <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3" />
              <line x1="12" y1="17" x2="12.01" y2="17" />
            </svg>
            Quick Guide
          </a>
          <div className="clock-box" aria-label="Simulation time">
            <span>Simulation Time</span>
            <b>{clock(s.t)}</b>
          </div>
          <span className="divider-v" aria-hidden="true" />
          <button
            type="button"
            className="btn btn-ghost"
            disabled={!canTogglePause}
            onClick={() => { s.setPaused(!s.paused); refresh() }}
          >
            {s.paused ? 'Resume' : 'Pause'}
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-danger-ghost"
            onClick={() => {
              s.reset()
              setResetKey((k) => k + 1)
              refresh()
            }}
          >
            Reset
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => setCompareOpen(true)}
          >
            Compare Modes
          </button>
        </div>
      </header>

      <main className="workspace">
        <Building sim={s} onChange={refresh} />

        <div className="right-col">
          <Metrics sim={s} />
          <Controls sim={s} scenarios={scenarios} onChange={refresh} />
          <DecisionBanner
            d={s.decision}
            modelName={s.set.modelName}
            strat={s.set.strat}
            travelledRoute={s.travelledRoute}
            stopIndices={stopIndices}
            completed={s.completed}
          />

          <div className="bottom-grid">
            <Studio sim={s} resetKey={resetKey} onChange={refresh} />
            <TripsLog sim={s} />
          </div>
        </div>
      </main>

      {compareOpen && (
        <CompareModal
          scenarios={scenarios}
          activeScenario={s.scenario}
          onClose={() => setCompareOpen(false)}
          onLoadScenario={(name) => {
            s.loadScenario(name)
            setCompareOpen(false)
            refresh()
          }}
        />
      )}
    </div>
  )
}
