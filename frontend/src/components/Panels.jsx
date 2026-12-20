import { useEffect, useRef, useState } from 'react'
import { fn, formatLogMsg, formatProfile, formatReason, formatSource } from '../engine.js'

const fmtClock = (t) => `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(Math.floor(t % 60)).padStart(2, '0')}`

function attachLightDismissFallback(dialog) {
  if (!dialog || 'closedBy' in HTMLDialogElement.prototype) return () => {}
  const outside = (e) => {
    const r = dialog.getBoundingClientRect()
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom
  }
  let pressedOutside = false
  const onDown = (e) => { pressedOutside = outside(e) }
  const onUp = (e) => { if (pressedOutside && outside(e)) dialog.close() }
  dialog.addEventListener('pointerdown', onDown)
  dialog.addEventListener('pointerup', onUp)
  return () => {
    dialog.removeEventListener('pointerdown', onDown)
    dialog.removeEventListener('pointerup', onUp)
  }
}

const plural = (n, singular, pluralWord) => `${n} ${n === 1 ? singular : pluralWord}`

export function Metrics({ sim }) {
  const m = sim.metrics
  const pickedUpWaits = sim.pax
    .filter((p) => p.tb !== null && p.tb !== undefined)
    .map((p) => Math.max(0, p.tb - p.tc))
  const avgWait = pickedUpWaits.length > 0 ? pickedUpWaits.reduce((sum, w) => sum + w, 0) / pickedUpWaits.length : 0
  const maxWait = pickedUpWaits.length > 0 ? Math.max(...pickedUpWaits) : 0
  const dirChanges = m.direction_changes || 0
  const replans = m.replans || 0
  const aiCalls = m.api_calls || 0
  const violations = m.violations || 0
  const items = [
    {
      label: 'Passengers Served',
      value: m.served,
      sub: plural(dirChanges, 'Direction Change', 'Direction Changes'),
      warn: false,
    },
    {
      label: 'Waiting Passengers',
      value: m.waiting,
      sub: (
        <>
          {m.onboard || 0} Inside Elevator ·{' '}
          <span className="nowrap">{violations} Waited Over {sim.set.maxWaitTime}s</span>
        </>
      ),
      warn: violations > 0,
    },
    {
      label: 'Average Wait',
      value: `${avgWait.toFixed(1)}s`,
      sub: `Target Wait: ${sim.set.maxWaitTime}s`,
      warn: avgWait > sim.set.maxWaitTime,
    },
    {
      label: 'Longest Wait',
      value: `${maxWait.toFixed(1)}s`,
      sub: plural(replans, 'Route Change', 'Route Changes'),
      warn: maxWait > sim.set.maxWaitTime,
    },
    {
      label: 'Floors Travelled',
      value: m.dist.toFixed(0),
      sub: plural(aiCalls, 'AI Call', 'AI Calls'),
      warn: false,
    },
  ]
  return (
    <section className="kpi-grid" aria-label="Live performance metrics">
      {items.map((item) => (
        <div className="kpi-card" key={item.label}>
          <span className="kpi-label">{item.label}</span>
          <b className="kpi-value">{item.value}</b>
          <span className={`kpi-sub${item.warn ? ' warn' : ''}`}>{item.sub}</span>
        </div>
      ))}
    </section>
  )
}

export function DecisionBanner({ d, modelName, strat, travelledRoute = [], stopIndices, completed = false }) {
  const srcClass =
    d.decision_source === 'OPENAI'
      ? 'ok'
      : d.decision_source === 'GUARDRAIL' || d.decision_source === 'RULE_BASED_FALLBACK'
        ? 'warn'
        : d.decision_source === 'IDLE'
          ? ''
          : 'accent'

  const isIdle = completed || d.decision_source === 'IDLE' || d.strategy === 'Idle'
  const showSourceBadge = !isIdle && Boolean(d.decision_source)

  const routeList = (d.projected_route || []).slice(1)
  const profileLabel = formatProfile(d.profile)
  const reasonText = formatReason(d.reason)
  const hasCost = routeList.length > 0 && d.cost !== null && d.cost !== undefined

  return (
    <section
      className={`decision-banner${d.thinking ? ' thinking' : ''}`}
      aria-label="Active scheduler decision"
    >
      <div className="decision-main">
        <div className="decision-head">
          <strong>{d.thinking ? 'Updating the planned route…' : d.strategy}</strong>
          {showSourceBadge && (
            <span className={`badge ${srcClass}`}>{formatSource(d.decision_source)}</span>
          )}
          {profileLabel && <span className="badge">{profileLabel}</span>}
          {d.replanned && <span className="badge warn">Route Updated</span>}
          {strat === 'AI' && d.ai_used && <span className="badge accent">{modelName}</span>}
        </div>
        <p className="decision-reason" title={reasonText}>
          {reasonText}
        </p>
      </div>

      <div className="decision-side">
        <div className="dstat">
          <span>Planned Route</span>
          {routeList.length > 0 ? (
            <div className="route-chips">
              {routeList.map((f, idx) => (
                <span key={`p-${f}-${idx}`} style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                  {idx > 0 && <span className="route-sep">→</span>}
                  <span className="route-chip">{fn(f)}</span>
                </span>
              ))}
            </div>
          ) : (
            <b className="muted-dash">
  {strat === 'FIXED' && !isIdle
    ? 'Direction-based scheduling'
    : 'No pending stops'}
</b>
          )}
        </div>
        <div className="dstat">
          <span>Travelled Route</span>
          {travelledRoute.length > 0 ? (
            <div className="route-chips">
              {travelledRoute.map((f, idx) => {
                const isInitial = idx === 0
                const isStop = stopIndices?.has(idx)
                const chipCls = isInitial
                  ? 'route-chip travelled initial'
                  : isStop
                    ? 'route-chip travelled stop'
                    : 'route-chip travelled'
                const chipTitle = isInitial
                  ? isStop
                    ? 'Initial floor (pickup / drop-off)'
                    : 'Initial floor'
                  : isStop
                    ? 'Stopped for pickup / drop-off'
                    : 'Passed without stopping'
                return (
                  <span key={`t-${f}-${idx}`} style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                    {idx > 0 && <span className="route-sep">→</span>}
                    <span className={chipCls} title={chipTitle}>
                      {fn(f)}
                    </span>
                  </span>
                )
              })}
            </div>
          ) : (
            <b>—</b>
          )}
        </div>
        <div className="dstat">
          <span>Route Cost</span>
          <b>{hasCost ? d.cost.toFixed(3) : '—'}</b>
        </div>
      </div>
    </section>
  )
}

const routeText = (p) =>
  p.status === 'no_show'
    ? `${fn(p.from)} → —`
    : `${fn(p.from)} → ${p.dest !== null ? fn(p.dest) : '?'}`

function TripRow({ p, timeText }) {
  const statusMap = {
    waiting: { cls: 'warn', label: 'Waiting' },
    riding: { cls: 'accent', label: 'Inside Elevator' },
    done: { cls: 'ok', label: 'Reached Destination' },
    no_show: { cls: 'danger', label: 'Missed Pickup' },
  }
  const st = statusMap[p.status] || { cls: '', label: p.status }
  return (
    <div className="trip-row">
      <b>{p.id}</b>
      <span className="trip-route">{routeText(p)}</span>
      <span className={`badge ${st.cls}`}>{st.label}</span>
      <span className="trip-time">{timeText}</span>
    </div>
  )
}

const formatLogKind = (ev) => {
  if (ev.kind === 'car') return 'ELEVATOR'
  if (ev.kind === 'ack') return 'REQUEST'
  if (ev.kind === 'dest') return /boarded/i.test(ev.msg || '') ? 'BOARDING' : 'DEST'
  if (ev.kind === 'call') return 'CALL'
  if (ev.kind === 'no_show') return 'missed pickup'
  return ev.kind
}

const formatOngoingWait = (p, t) => {
  const wait = p.status === 'riding' && p.tb !== null && p.tb !== undefined ? p.tb - p.tc : t - p.tc
  return `Wait ${Math.max(0, wait).toFixed(1)}s`
}

export function TripsLog({ sim }) {
  const [tab, setTab] = useState('trips')
  const [drawerOpen, setDrawerOpen] = useState(false)
  const dialogRef = useRef(null)

  useEffect(() => {
    const dlg = dialogRef.current
    if (!dlg) return
    if (drawerOpen && !dlg.open) dlg.showModal()
    else if (!drawerOpen && dlg.open) dlg.close()
  }, [drawerOpen])

  useEffect(() => {
    const dlg = dialogRef.current
    if (!dlg) return
    const onClose = () => setDrawerOpen(false)
    dlg.addEventListener('close', onClose)
    const cleanupFallback = attachLightDismissFallback(dlg)
    return () => {
      dlg.removeEventListener('close', onClose)
      cleanupFallback()
    }
  }, [])

  const open = sim.pax.filter((p) => p.status === 'waiting' || p.status === 'riding')
  const done = sim.pax.filter((p) => p.status === 'done' || p.status === 'no_show').slice().reverse()

  return (
    <section className="panel" aria-label="Passenger journeys and activity log">
      <div className="panel-header">
        <div className="tablist" role="tablist" aria-label="Activity views">
          <button
            type="button"
            id="tab-trips"
            role="tab"
            className="tab-btn"
            aria-selected={tab === 'trips'}
            onClick={() => setTab('trips')}
          >
            Passenger Journeys
            <span className="tab-count">{open.length + done.length}</span>
          </button>
          <button
            type="button"
            id="tab-log"
            role="tab"
            className="tab-btn"
            aria-selected={tab === 'log'}
            onClick={() => setTab('log')}
          >
            Activity Log
            <span className="tab-count">{sim.log.length}</span>
          </button>
        </div>
        <button type="button" className="btn btn-sm" onClick={() => setDrawerOpen(true)}>
          View All
        </button>
      </div>

      <div className="panel-body">
        <div
          role="tabpanel"
          aria-labelledby="tab-trips"
          hidden={tab !== 'trips'}
          className="scroll"
          style={tab === 'trips' ? { flex: 1 } : undefined}
        >
          <div className="section-label">
            <span>Ongoing Journeys</span>
            <span>{open.length}</span>
          </div>
          <div className="trip-list">
            {open.length === 0 && <div className="empty-state">No ongoing journeys right now.</div>}
            {open.slice(0, 6).map((p) => (
              <TripRow key={p.id} p={p} timeText={formatOngoingWait(p, sim.t)} />
            ))}
          </div>

          <div className="section-label">
            <span>Completed Journeys</span>
            <span>{done.length}</span>
          </div>
          <div className="trip-list">
            {done.length === 0 && <div className="empty-state">Completed journeys will appear here.</div>}
            {done.slice(0, 6).map((p) => (
              <TripRow key={p.id} p={p} timeText={p.td !== null ? `Total ${(p.td - p.tc).toFixed(1)}s` : '—'} />
            ))}
          </div>
        </div>

        <div
          role="tabpanel"
          aria-labelledby="tab-log"
          hidden={tab !== 'log'}
          className="scroll"
          style={tab === 'log' ? { flex: 1 } : undefined}
        >
          <div className="log-list" role="log" aria-live="polite">
            {sim.log.length === 0 && <div className="empty-state">No activity yet.</div>}
            {sim.log.slice(0, 60).map((ev) => (
              <div className="log-row" key={ev.seq}>
                <span className="log-time">{fmtClock(ev.t)}</span>
                <span className={`log-kind ${ev.kind}`}>{formatLogKind(ev)}</span>
                <span className="log-msg">{formatLogMsg(ev.msg)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <dialog
        ref={dialogRef}
        className="modal"
        closedby="any"
        aria-labelledby="activity-modal-title"
      >
        <div className="modal-header">
          <div>
            <h1 id="activity-modal-title">
              {tab === 'trips' ? 'All Passenger Journeys' : 'Full Activity Log'}
            </h1>
            <p>
              {tab === 'trips'
                ? 'Elapsed wait for ongoing journeys, and total duration for completed journeys.'
                : 'Live updates for passenger requests, route changes, and AI assistance.'}
            </p>
          </div>
          <button type="button" className="btn btn-sm" onClick={() => dialogRef.current?.close()}>
            Close
          </button>
        </div>
        <div className="modal-body scroll">
          {tab === 'trips' ? (
            <>
              <div className="section-label"><span>Ongoing Journeys</span><span>{open.length}</span></div>
              <div className="trip-list">
                {open.length === 0 && <div className="empty-state">No ongoing journeys.</div>}
                {open.map((p) => (
                  <TripRow key={p.id} p={p} timeText={formatOngoingWait(p, sim.t)} />
                ))}
              </div>
              <div className="section-label"><span>Completed Journeys</span><span>{done.length}</span></div>
              <div className="trip-list">
                {done.length === 0 && <div className="empty-state">No completed journeys yet.</div>}
                {done.map((p) => (
                  <TripRow key={p.id} p={p} timeText={p.td !== null ? `Total ${(p.td - p.tc).toFixed(1)}s` : '—'} />
                ))}
              </div>
            </>
          ) : (
            <div className="log-list">
              {sim.log.map((ev) => (
                <div className="log-row" key={ev.seq}>
                  <span className="log-time">{fmtClock(ev.t)}</span>
                  <span className={`log-kind ${ev.kind}`}>{formatLogKind(ev)}</span>
                  <span className="log-msg">{formatLogMsg(ev.msg)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </dialog>
    </section>
  )
}
