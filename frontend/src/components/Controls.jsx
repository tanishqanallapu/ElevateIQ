import { MODE_DESCRIPTIONS, MODE_LABELS, fn, scenarioLabel } from '../engine.js'

export default function Controls({ sim, scenarios, onChange }) {
  const minF = sim.minFloor
  const maxF = sim.maxFloor
  const hasActive =
    sim.pax.some((p) => p.status === 'waiting' || p.status === 'riding') ||
    sim.pendingCount > 0 ||
    sim.completed
  const initFloor = sim.set.initialFloor ?? minF
  const initDir = sim.set.initialDirection ?? 'IDLE'

  const handleInitFloor = (floor) => {
    let dir = initDir
    if (floor === maxF && dir === 'UP') dir = 'IDLE'
    if (floor === minF && dir === 'DOWN') dir = 'IDLE'
    sim.setInitial(floor, dir)
    onChange?.()
  }

  const handleInitDir = (dir) => {
    sim.setInitial(initFloor, dir)
    onChange?.()
  }

  return (
    <section className="controls-bar" aria-label="Simulation controls">
      <div className="controls-fields">
        <label className="field">
          <span className="field-label">Scheduling Mode</span>
          <select
            value={sim.set.strat}
            onChange={(e) => { sim.setConfig({ strat: e.target.value }); onChange?.() }}
          >
            {sim.set.modes.map((m) => (
              <option key={m} value={m}>{MODE_LABELS[m] || m}</option>
            ))}
          </select>
        </label>

        <label className="field">
          <span className="field-label">Initial Floor</span>
          <select
            value={initFloor}
            disabled={hasActive}
            title={hasActive ? 'Reset simulation to change initial elevator floor' : 'Starting elevator floor'}
            onChange={(e) => handleInitFloor(+e.target.value)}
          >
            {Array.from({ length: sim.floors }, (_, i) => {
              const f = minF + i
              return <option key={f} value={f}>{fn(f)}</option>
            })}
          </select>
        </label>

        <label className="field">
          <span className="field-label">Initial Direction</span>
          <select
            value={initDir}
            disabled={hasActive}
            title={hasActive ? 'Reset simulation to change initial elevator direction' : 'Starting elevator direction'}
            onChange={(e) => handleInitDir(e.target.value)}
          >
            <option value="IDLE">Idle</option>
            <option value="UP" disabled={initFloor === maxF}>Up</option>
            <option value="DOWN" disabled={initFloor === minF}>Down</option>
          </select>
        </label>

        <label className="field">
          <span className="field-label">Simulation Speed</span>
          <select
            value={sim.set.spd}
            onChange={(e) => { sim.setConfig({ spd: +e.target.value }); onChange?.() }}
          >
            <option value={1}>1×</option>
            <option value={2}>2×</option>
            <option value={4}>4×</option>
            <option value={8}>8×</option>
          </select>
        </label>

        <label className="field">
          <span className="field-label">Choose Scenario</span>
          <select
            value=""
            onChange={(e) => {
              if (!e.target.value) return
              sim.loadScenario(e.target.value)
              onChange?.()
            }}
          >
            <option value="">Choose scenario…</option>
            {scenarios
              .filter((sc) => sc.name !== 'Empty Requests' && scenarioLabel(sc.name) !== 'No Passengers')
              .map((sc) => (
                <option key={sc.name} value={sc.name}>
                  {scenarioLabel(sc.name)}
                </option>
              ))}
          </select>
        </label>
      </div>

      {MODE_DESCRIPTIONS[sim.set.strat] && (
        <p className="mode-desc">
          <strong>{MODE_LABELS[sim.set.strat] || sim.set.strat}:</strong> {MODE_DESCRIPTIONS[sim.set.strat]}
        </p>
      )}
    </section>
  )
}
