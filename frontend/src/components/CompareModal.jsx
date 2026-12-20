import { useEffect, useRef, useState } from 'react'
import { MODE_LABELS, fn, scenarioLabel } from '../engine.js'
import { runComparison } from '../wsClient.js'

export default function CompareModal({ scenarios, activeScenario, onClose, onLoadScenario }) {
  const defaultName =
    activeScenario ||
    scenarios.find((s) => s.name === 'Mixed Directions')?.name ||
    scenarios[0]?.name ||
    ''
  const [selected, setSelected] = useState(defaultName)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [data, setData] = useState(null)
  const dialogRef = useRef(null)

  useEffect(() => {
    const dlg = dialogRef.current
    if (!dlg) return
    if (!dlg.open) dlg.showModal()

    const onCloseEvent = () => onClose?.()
    dlg.addEventListener('close', onCloseEvent)

    // Light-dismiss fallback for browsers without <dialog closedby="any"> (e.g. Safari)
    let cleanup = () => {}
    if (!('closedBy' in HTMLDialogElement.prototype)) {
      const outside = (e) => {
        const r = dlg.getBoundingClientRect()
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom
      }
      let pressedOutside = false
      const onDown = (e) => { pressedOutside = outside(e) }
      const onUp = (e) => { if (pressedOutside && outside(e)) dlg.close() }
      dlg.addEventListener('pointerdown', onDown)
      dlg.addEventListener('pointerup', onUp)
      cleanup = () => {
        dlg.removeEventListener('pointerdown', onDown)
        dlg.removeEventListener('pointerup', onUp)
      }
    }

    return () => {
      dlg.removeEventListener('close', onCloseEvent)
      cleanup()
    }
  }, [onClose])

  const execute = async (name = selected) => {
    if (!name) return
    setLoading(true)
    setError(null)
    try {
      const res = await runComparison({ scenario: name })
      setData(res)
    } catch (err) {
      setError(err.message || 'Failed to run comparison')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (defaultName) execute(defaultName)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const fmtDelta = (v) => {
    if (v === null || v === undefined || v === 0) return null
    const better = v > 0
    return (
      <div className={`delta ${better ? 'pos' : 'neg'}`}>
        {better ? '↓ ' : '↑ '}{Math.abs(v).toFixed(1)}%
      </div>
    )
  }

  return (
    <dialog
      ref={dialogRef}
      className="modal wide"
      closedby="any"
      aria-labelledby="compare-modal-title"
    >
      <div className="modal-header">
        <div>
          <h1 id="compare-modal-title">Compare Modes</h1>
          <p>Compares all 4 scheduling modes side by side on any scenario.</p>
        </div>
        <button type="button" className="btn btn-sm" onClick={() => dialogRef.current?.close()}>
          Close
        </button>
      </div>

      <div className="modal-body">
        <div className="cmp-toolbar">
          <select
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
            aria-label="Select benchmark scenario"
            autoFocus
          >
            {scenarios.map((sc) => (
              <option key={sc.name} value={sc.name}>
                {scenarioLabel(sc.name)} ({sc.passenger_count} pax · start {fn(sc.current_floor)})
              </option>
            ))}
          </select>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => execute(selected)}
            disabled={loading || !selected}
          >
            {loading ? 'Running…' : 'Run Comparison'}
          </button>
          <button
            type="button"
            className="btn"
            onClick={() => onLoadScenario(selected)}
            disabled={!selected}
          >
            Run Simulation
          </button>
        </div>

        {error && <div className="cmp-alert" role="alert">{error}</div>}

        {loading && !data && (
          <div className="empty-state">Running comparison across all 4 scheduling modes…</div>
        )}

        {data && (
          <div
            tabIndex={0}
            role="region"
            aria-label="Scheduling mode comparison results"
            className="table-wrapper"
          >
            <table className="cmp-table">
              <thead>
                <tr>
                  <th scope="col">Mode</th>
                  <th scope="col" className="num">Average Wait</th>
                  <th scope="col" className="num">Longest Wait</th>
                  <th scope="col" className="num">Journey</th>
                  <th scope="col" className="num">Floors Travelled</th>
                  <th scope="col" className="num">Direction Changes</th>
                  <th scope="col" className="num">Total Time</th>
                  <th scope="col" className="num">Waited Over 60s</th>
                  <th scope="col" className="num">AI Calls</th>
                  <th scope="col">Planned Route</th>
                </tr>
              </thead>
              <tbody>
                {data.results.map((r) => {
                  const m = r.metrics
                  const imp = data.improvements_vs_fixed?.[r.mode]
                  return (
                    <tr key={r.mode}>
                      <th scope="row">
                        <div className="cmp-mode">
                          <strong>{MODE_LABELS[r.mode] || r.mode}</strong>
                          <small>{r.mode}</small>
                        </div>
                      </th>
                      <td className="num" data-label="Average Wait">
                        {m.average_waiting_time}s
                        {imp && fmtDelta(imp.average_waiting_time)}
                      </td>
                      <td className="num" data-label="Longest Wait">
                        {m.maximum_waiting_time}s
                        {imp && fmtDelta(imp.maximum_waiting_time)}
                      </td>
                      <td className="num" data-label="Journey">{m.average_journey_time}s</td>
                      <td className="num" data-label="Floors Travelled">{m.travel_distance}</td>
                      <td className="num" data-label="Direction Changes">{m.direction_changes}</td>
                      <td className="num" data-label="Total Time">{m.total_time}s</td>
                      <td className="num" data-label="Waited Over 60s">{m.threshold_violations}</td>
                      <td className="num" data-label="AI Calls">{m.api_calls}</td>
                      <td data-label="Planned Route">
                        <span className="route-mono">{(r.route || []).map(fn).join(' → ')}</span>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </dialog>
  )
}
