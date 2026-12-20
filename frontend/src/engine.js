import { BackendClient } from './wsClient.js'

export const fn = (f) => (f === 0 || f === '0' ? 'G' : String(f))

export const floorName = (f) => (f === 0 ? 'Ground Floor' : `Floor ${f}`)

export const MODE_LABELS = {
  FIXED: 'Fixed LOOK (Baseline)',
  ADAPTIVE: 'Adaptive Scheduling',
  RULE_BASED: 'Rule-Based Scheduling',
  AI: 'AI-Assisted Scheduling',
}

export const MODE_DESCRIPTIONS = {
  FIXED: 'Moves in one direction serving requests in order, then reverses at the last request.',
  ADAPTIVE: 'Plans the best route by balancing wait time, travel distance, and fairness.',
  RULE_BASED: 'Automatically adjusts priorities based on current traffic and waiting conditions.',
  AI: 'Uses an AI model with safety checks to pick the best priority profile for complex traffic.',
}

export const SCENARIO_LABELS = {
  'Single Passenger': 'Single Passenger',
  'Simultaneous Requests': 'Requests at the Same Time',
  'Mixed Directions': 'Mixed Directions',
  'Dynamic Arrivals': 'New Requests During Travel',
  'Morning Rush': 'Morning Rush',
  'Evening Rush': 'Evening Rush',
  'Long Waiting': 'Long-Waiting Passengers',
  'Heavy Traffic': 'Heavy Traffic',
  'Current Floor Requests': 'Requests at Current Floor',
  'Delayed Arrivals': 'Delayed Requests',
  'Empty Requests': 'No Passengers',
  'Early Reversal': 'Early Direction Change',
}

export const scenarioLabel = (name) => SCENARIO_LABELS[name] || name

export const PROFILE_LABELS = {
  NORMAL: 'Normal Traffic',
  LOW_TRAFFIC: 'Low Traffic',
  PEAK_TRAFFIC: 'Heavy Traffic',
  LONG_WAITING: 'Long-Wait Priority',
  BASELINE: 'Baseline',
  NOT_APPLICABLE: 'Standard',
}

export const formatProfile = (profile) => {
  if (!profile || profile === 'NOT_APPLICABLE') return null
  return PROFILE_LABELS[profile] || profile
}

export const SOURCE_LABELS = {
  IDLE: 'Waiting',
  OPENAI: 'Decision Assisted by AI',
  GUARDRAIL: 'Decision Based on System Rules',
  RULE_BASED: 'Decision Based on System Rules',
  RULE_BASED_FALLBACK: 'Decision Based on System Rules',
  UNKNOWN: 'Decision Based on System Rules',
}

export const formatSource = (source) => SOURCE_LABELS[source] || source

export const formatReason = (reason) => {
  if (!reason) return 'Waiting for requests.'
  return reason
    .replace(/LOW_TRAFFIC/g, 'Low Traffic')
    .replace(/PEAK_TRAFFIC/g, 'Heavy Traffic')
    .replace(/LONG_WAITING/g, 'Long-Wait Priority')
    .replace(/Invalid Request/gi, 'Please Check Passenger Details')
}

export const formatError = (msg) => {
  if (!msg) return 'Please Check Passenger Details'
  if (/invalid|must be|cannot|unknown|same|match/i.test(msg)) {
    return `Please Check Passenger Details (${msg})`
  }
  return msg
}

const LOG_SOURCE_LABELS = {
  RULE_BASED: 'Rule-Based',
  RULE_BASED_FALLBACK: 'Rule-Based',
  GUARDRAIL: 'Rule-Based',
  OPENAI: 'AI-Assisted',
  ADAPTIVE: 'Adaptive',
  FIXED: 'Fixed LOOK',
  IDLE: 'Idle',
  UNKNOWN: 'System',
}

export const formatLogMsg = (msg) => {
  if (!msg) return ''
  return msg
    .replace(/^Ack\s+(P\d+)\s*·\s*request\s+#\d+\s+queued$/i, '$1 request added to queue')
    .replace(
      /^(P\d+)\s+pressed\s+(up|down)\s+on\s+floor\s+([^\s(]+)(?:\s*\([^)]*\))?$/i,
      (_, pid, dir, fl) => {
        const capDir = dir.charAt(0).toUpperCase() + dir.slice(1).toLowerCase()
        const floorStr = fl === '0' ? 'G' : fl
        return `${pid} requested ${capDir} from Floor ${floorStr}`
      },
    )
    .replace(
      /^\[([A-Z_]+)\]\s+(.+?)\s+\(([A-Z_]+)\)(.*)$/,
      (_, src, strat, prof, rest) => {
        const srcLabel = LOG_SOURCE_LABELS[src] || src
        const profLabel = PROFILE_LABELS[prof] || prof
        return `${srcLabel} · ${strat} · ${profLabel}${rest}`
      },
    )
    .replace(/^Destination mode set to auto$/i, 'Automatic destination selection enabled')
    .replace(/\s*\(studio\)/gi, '')
    .replace(/\s*·?\s*request\s+#\d+/gi, '')
    .replace(/\bfloor 0\b/gi, 'floor G')
    .replace(/LOW_TRAFFIC/g, 'Low Traffic')
    .replace(/PEAK_TRAFFIC/g, 'Heavy Traffic')
    .replace(/LONG_WAITING/g, 'Long-Wait Priority')
    .replace(/AI Intervention/gi, 'AI Assistance')
    .replace(/Fallback Activated/gi, 'Using System Rules')
    .replace(/Deterministic Profile Selection/gi, 'Decision Based on System Rules')
    .replace(/Invalid Request/gi, 'Please Check Passenger Details')
    .replace(/Projected Route/gi, 'Planned Route')
}

export class Sim {
  constructor(onUpdate) {
    this._onUpdate = onUpdate
    this.connState = 'connecting' // connecting | connected | reconnecting
    this.lastError = null
    this.t = 0
    this.scenario = null
    this.completed = false
    this.travelledRoute = [0]
    this.pendingCount = 0
    this.set = {
      strat: 'RULE_BASED',
      dmode: 'auto',
      noEntryTimeout: 10,
      spd: 1,
      minFloor: 0,
      maxFloor: 5,
      floors: 6,
      travelTimePerFloor: 3,
      doorTime: 5,
      maxWaitTime: 60,
      initialFloor: 0,
      initialDirection: 'IDLE',
      modes: ['FIXED', 'ADAPTIVE', 'RULE_BASED', 'AI'],
      aiConfigured: false,
      modelName: 'gpt-5.4-mini',
    }
    this.traffic = null
    this.rushFlow = null
    this.paused = false
    this.car = {
      y: 0,
      targetY: 0,
      dir: 0,
      state: 'idle',
      door: 0,
      doorTarget: 0,
      target: null,
      plannedTarget: null,
      held: 0,
    }
    this.decision = {
      strategy: 'Idle',
      profile: 'NORMAL',
      reason: 'Waiting for requests',
      cost: null,
      projected_route: [],
      decision_source: 'IDLE',
      ai_used: false,
      fallback: false,
      replanned: false,
      floor: null,
      direction: 'IDLE',
      updated_at: 0,
      thinking: false,
    }
    this.pax = []
    this.log = []
    this._metrics = {
      served: 0,
      no_shows: 0,
      waiting: 0,
      onboard: 0,
      avg: 0,
      max: 0,
      dist: 0,
      direction_changes: 0,
      violations: 0,
      api_calls: 0,
      ai_interventions: 0,
      replans: 0,
    }
    this._seq = 0
    this.client = new BackendClient({
      onSnapshot: (snap) => this._applySnapshot(snap),
      onError: (msg) => {
        const friendly = formatError(msg)
        this.lastError = friendly
        this.log.unshift({ seq: --this._seq, t: this.t, kind: 'error', msg: friendly })
        if (this.log.length > 140) this.log.pop()
        this._notify()
      },
      onStatus: (status) => {
        this.connState = status
        if (status === 'connected') {
          this.lastError = null
          // Always use automatic destination mode for direct hall calls so demos never stall waiting for cab input.
          this.client.send({ type: 'set_config', dmode: 'auto' })
        }
        this._notify()
      },
    })
  }

  connect() {
    this.client.connect()
  }

  disconnect() {
    this.client.close()
  }

  _notify() {
    this._onUpdate?.()
  }

  _applySnapshot(snap) {
    this.t = snap.t ?? 0
    this.scenario = snap.scenario ?? null
    this.completed = Boolean(snap.completed)
    if (Array.isArray(snap.travelled_route)) this.travelledRoute = snap.travelled_route
    this.pendingCount = snap.pending_count ?? 0

    if (snap.config) {
      const c = snap.config
      this.set = {
        strat: c.strat ?? this.set.strat,
        dmode: c.dmode ?? this.set.dmode,
        noEntryTimeout: c.no_entry_timeout ?? this.set.noEntryTimeout,
        spd: c.spd ?? this.set.spd,
        minFloor: c.min_floor ?? 0,
        maxFloor: c.max_floor ?? 5,
        floors: c.floors ?? 6,
        travelTimePerFloor: c.travel_time_per_floor ?? 3,
        doorTime: c.door_time ?? 5,
        maxWaitTime: c.max_wait_time ?? 60,
        initialFloor: c.initial_floor ?? this.set.initialFloor,
        initialDirection: c.initial_direction ?? this.set.initialDirection,
        modes: c.modes ?? this.set.modes,
        aiConfigured: Boolean(c.ai_configured),
        modelName: c.model_name ?? this.set.modelName,
      }
      this.traffic = c.traffic ?? null
      this.rushFlow = c.rush_flow ?? null
      this.paused = Boolean(c.paused)
    }

    if (snap.car) {
      const prevGap = Math.abs(snap.car.y - this.car.y)
      this.car.targetY = snap.car.y
      // Snap immediately on reset/scenario jump or first sync; smooth otherwise.
      if (prevGap > 1.5 || this.car.state === 'idle' && snap.car.state === 'idle') {
        this.car.y = snap.car.y
      }
      this.car.dir = snap.car.dir
      this.car.state = snap.car.state
      this.car.doorTarget = snap.car.state === 'doors' ? 1 : 0
      this.car.target = snap.car.target ?? null
      this.car.plannedTarget = snap.car.planned_target ?? null
      this.car.held = snap.car.held ?? 0
    }

    if (snap.decision) this.decision = snap.decision
    if (Array.isArray(snap.pax)) this.pax = snap.pax
    if (Array.isArray(snap.log)) this.log = snap.log
    if (snap.metrics) this._metrics = snap.metrics

    this._notify()
  }

  /* ---- getters ---- */
  get floors() {
    return this.set.floors
  }

  get minFloor() {
    return this.set.minFloor
  }

  get maxFloor() {
    return this.set.maxFloor
  }

  get metrics() {
    return this._metrics
  }

  riders() {
    return this.pax.filter((p) => p.status === 'riding')
  }

  waitAt(f) {
    return this.pax.filter((p) => p.status === 'waiting' && p.from === f)
  }

  /* ---- public actions sent to Python backend over WebSocket ---- */
  create(from, dir, src = 'manual', dest = null) {
    return this.client.send({ type: 'call', from, dir, dest, source: src })
  }

  queue(rows, immediate = false) {
    const passengers = rows.map((r) => ({
      from: r.from,
      dir: r.dir,
      dest: r.dest !== null && r.dest !== undefined && r.dest !== '' ? Number(r.dest) : null,
      delay: immediate ? 0 : Math.max(0, Number(r.delay) || 0),
    }))
    return this.client.send({ type: 'call_batch', passengers, source: 'studio' })
  }

  setDest(id, floor) {
    return this.client.send({ type: 'set_dest', id, floor })
  }

  markNoShow(id) {
    return this.client.send({ type: 'no_show', id })
  }

  setConfig(patch) {
    return this.client.send({ type: 'set_config', ...patch })
  }

  setInitial(floor, direction) {
    return this.client.send({ type: 'set_initial', floor, direction })
  }

  setTraffic(traffic) {
    return this.client.send({ type: 'set_traffic', traffic })
  }

  loadScenario(name) {
    return this.client.send({ type: 'load_scenario', name })
  }

  setPaused(paused) {
    return this.client.send({ type: 'pause', paused })
  }

  reset() {
    return this.client.send({ type: 'reset', keep_settings: true })
  }

  /** Smooth 60 fps visual interpolation between 10 Hz server snapshots. */
  advance(realDt) {
    const c = this.car
    const alpha = Math.min(1, realDt * 12)
    c.y += (c.targetY - c.y) * alpha
    if (Math.abs(c.targetY - c.y) < 0.001) c.y = c.targetY
    c.door += (c.doorTarget - c.door) * Math.min(1, realDt * 7)
  }
}
