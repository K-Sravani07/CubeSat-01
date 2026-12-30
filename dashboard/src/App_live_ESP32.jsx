
import { useEffect, useRef, useState } from 'react'
import OrbitalScene from './OrbitalScene'
import SatelliteInspector from './SatelliteInspector'
import TelemetryCharts from './TelemetryCharts'
import './App.css'

const WS_URL = 'ws://127.0.0.1:8765'
const STALE_AFTER_MS = 3500
const RECONNECT_AFTER_MS = 3000

function Metric({ label, value, unit, className = '' }) {
  return (
    <div className="metric">
      <span className="metric-label">{label}</span>
      <strong className={className}>
        {value}
        {unit && <small> {unit}</small>}
      </strong>
    </div>
  )
}

function parseTelemetry(raw) {
  const packet = JSON.parse(raw)

  if (
    !packet ||
    typeof packet !== 'object' ||
    Array.isArray(packet) ||
    !Number.isSafeInteger(packet.packet_id) ||
    packet.packet_id < 1 ||
    typeof packet.satellite_id !== 'string' ||
    !packet.satellite_id.trim() ||
    typeof packet.timestamp !== 'string' ||
    !/^uptime_ms:\d+$/.test(packet.timestamp) ||
    !Number.isFinite(packet.temperature_c) ||
    !Number.isFinite(packet.battery_percent) ||
    packet.battery_percent < 0 ||
    packet.battery_percent > 100 ||
    !Number.isFinite(packet.voltage_v) ||
    packet.voltage_v < 0 ||
    !['NORMAL', 'WARNING', 'CRITICAL'].includes(packet.status)
  ) {
    throw new Error('Invalid ESP32 telemetry packet')
  }

  return {
    sessionId: packet.session_id,
    packetId: packet.packet_id,
    satelliteId: packet.satellite_id,
    temperature: packet.temperature_c,
    battery: packet.battery_percent,
    voltage: packet.voltage_v,
    status: packet.status,
  }
}

export default function App() {
  const [viewMode, setViewMode] = useState('orbit')
  const [activeSection, setActiveSection] = useState('overview')
  const [connection, setConnection] = useState('CONNECTING')
  const [dashboard, setDashboard] = useState({
    telemetry: null,
    history: [],
  })

  const lastPacketAt = useRef(0)
  const socketRef = useRef(null)
  // UI-only observation. No changes to the WebSocket transport or packet validator.
  const [clock, setClock] = useState(Date.now())
  const [arrivalTimes, setArrivalTimes] = useState([])
  const [events, setEvents] = useState([])
  const observedPacketRef = useRef(null)
  const observedConnectionRef = useRef(null)
  const previousStatusRef = useRef(null)
  const previousSessionRef = useRef(null)

  useEffect(() => {
    const timer = setInterval(() => setClock(Date.now()), 500)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    const packet = dashboard.telemetry
    if (!packet) return
    const identity = `${packet.sessionId ?? 'unknown'}:${packet.packetId}`
    if (observedPacketRef.current === identity) return
    observedPacketRef.current = identity
    const now = Date.now()
    setArrivalTimes(previous => [...previous, now].filter(t => now - t <= 60000).slice(-60))
    const newEvents = []
    if (previousSessionRef.current !== null && previousSessionRef.current !== packet.sessionId) {
      newEvents.push({ at: now, type: 'SESSION CHANGE', level: 'info', detail: `ESP32 session changed to ${packet.sessionId ?? 'unknown'}` })
    }
    if (previousStatusRef.current !== null && previousStatusRef.current !== packet.status) {
      newEvents.push({ at: now, type: `SPACECRAFT ${packet.status}`, level: packet.status.toLowerCase(), detail: `Firmware-reported battery state · packet #${packet.packetId}` })
    }
    if (previousStatusRef.current === null) {
      newEvents.push({ at: now, type: 'TELEMETRY RECEIVED', level: 'success', detail: `First observed packet #${packet.packetId}` })
    }
    previousStatusRef.current = packet.status
    previousSessionRef.current = packet.sessionId
    if (newEvents.length) setEvents(previous => [...newEvents, ...previous].slice(0, 30))
  }, [dashboard.telemetry])

  useEffect(() => {
    if (observedConnectionRef.current === null) {
      observedConnectionRef.current = connection
      return
    }
    if (observedConnectionRef.current === connection) return
    const old = observedConnectionRef.current
    observedConnectionRef.current = connection
    const now = Date.now()
    const type = connection === 'LIVE' ? 'TELEMETRY RESTORED' :
      connection === 'STALE' ? 'TELEMETRY STALE' :
      connection === 'OFFLINE' ? 'GROUND LINK OFFLINE' : 'LINK CONNECTING'
    setEvents(previous => [{ at: now, type, level: connection === 'LIVE' ? 'success' : 'warning', detail: `${old} → ${connection}` }, ...previous].slice(0, 30))
  }, [connection])

  useEffect(() => {
    let disposed = false
    let reconnectTimer = null

    function connect() {
      if (disposed) return

      setConnection('CONNECTING')

      const socket = new WebSocket(WS_URL)
      socketRef.current = socket

      socket.onopen = () => {
        if (disposed) return
        // A socket connection alone does not prove telemetry is live.
        setConnection('CONNECTING')
      }

      socket.onmessage = (event) => {
        if (disposed) return

        let packet

        try {
          packet = parseTelemetry(event.data)
        } catch (error) {
          console.warn('Rejected telemetry:', error.message)
          return
        }

        lastPacketAt.current = Date.now()
        setConnection('LIVE')

        setDashboard((previous) => {
          // Ignore exact duplicate packets.
          if (
            previous.telemetry?.satelliteId === packet.satelliteId &&
            previous.telemetry?.sessionId === packet.sessionId &&
            previous.telemetry?.packetId === packet.packetId
          ) {
            return previous
          }

          return {
            telemetry: packet,
            history: [...previous.history, packet].slice(-60),
          }
        })
      }

      socket.onerror = () => {
        // onclose handles reconnection.
      }

      socket.onclose = () => {
        if (disposed) return

        socketRef.current = null
        setConnection('OFFLINE')

        reconnectTimer = setTimeout(
          connect,
          RECONNECT_AFTER_MS
        )
      }
    }

    connect()

    const watchdog = setInterval(() => {
      if (disposed) return

      const socket = socketRef.current

      if (
        socket?.readyState === WebSocket.OPEN &&
        lastPacketAt.current > 0 &&
        Date.now() - lastPacketAt.current > STALE_AFTER_MS
      ) {
        setConnection('STALE')
      }
    }, 500)

    return () => {
      disposed = true
      clearInterval(watchdog)
      clearTimeout(reconnectTimer)
      socketRef.current?.close()
    }
  }, [])

  const { telemetry, history } = dashboard
  const isLive = connection === 'LIVE'
  const display = isLive ? telemetry : null
  const statusClass = isLive ? (telemetry?.status?.toLowerCase() ?? '') : ''
  const lastKnown = telemetry
  const formatNumber = (value) => Number.isFinite(value) ? value.toFixed(2) : '--'
  const fmtPacket = (packet) => packet ? `#${packet.packetId}` : '--'
  const fmtSession = (session) => typeof session === 'string' && session.length ? session : '--'
  const severity = isLive ? (display?.status ?? 'UNKNOWN') : connection
  const ageMs = lastPacketAt.current ? Math.max(0, clock - lastPacketAt.current) : null
  const recentArrivals = arrivalTimes.filter(t => clock - t <= 30000)
  const observedHz = recentArrivals.length >= 2
    ? (recentArrivals.length - 1) / ((recentArrivals[recentArrivals.length - 1] - recentArrivals[0]) / 1000)
    : null
  const rateText = observedHz !== null && Number.isFinite(observedHz) ? `${observedHz.toFixed(2)} Hz` : '--'
  const ageText = ageMs === null ? '--' : `${(ageMs / 1000).toFixed(1)} s`
  const formatEventTime = (time) => new Date(time).toLocaleTimeString([], { hour12: false })

  function navigate(section) {
    setActiveSection(section)
    document.getElementById(section)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <div className="app ops-app">
      <aside className="sidebar ops-sidebar" aria-label="Mission navigation">
        <div className="brand"><div className="brand-symbol">C<span>01</span></div><div><strong>CUBESAT</strong><small>GROUND OPERATIONS</small></div></div>
        <div className="sidebar-group-label">MISSION WORKSPACE</div>
        <nav className="sidebar-nav">
          <button type="button" className={activeSection === 'overview' ? 'selected' : ''} onClick={() => navigate('overview')}><span>◈</span> Operations</button>
          <button type="button" className={activeSection === 'visualization' ? 'selected' : ''} onClick={() => navigate('visualization')}><span>◎</span> Spacecraft view</button>
          <button type="button" className={activeSection === 'diagnostics' ? 'selected' : ''} onClick={() => navigate('diagnostics')}><span>⌁</span> Link diagnostics</button>
          <button type="button" className={activeSection === 'analytics' ? 'selected' : ''} onClick={() => navigate('analytics')}><span>▥</span> Telemetry analysis</button>
        </nav>
        <div className="ops-sidebar-separator" />
        <div className="sidebar-group-label">SYSTEM CONFIGURATION</div>
        <div className="ops-side-spec"><span>SPACECRAFT</span><strong>CUBESAT-01</strong></div>
        <div className="ops-side-spec"><span>TRANSPORT</span><strong>Wi-Fi / TCP</strong></div>
        <div className="ops-side-spec"><span>GROUND PORT</span><strong>5000</strong></div>
        <div className="ops-side-spec"><span>DATA BRIDGE</span><strong>WS 8765</strong></div>
        <div className="sidebar-bottom"><div className="sidebar-group-label">LIVE SOURCE</div><div className="source-card"><span className="source-dot"/>ESP32 HARDWARE<small>Firmware-generated measurements</small></div><p>3D orbit is illustrative. No orbital tracking or physical sensor readings.</p></div>
      </aside>

      <div className="workspace ops-workspace" id="overview">
        <header className="header ops-header">
          <div><div className="eyebrow">GROUND SEGMENT / OPERATIONS CONSOLE / MISSION 010</div><h1>CubeSat-01 <span>Mission Operations</span></h1></div>
          <div className="header-right"><span className="mode-chip">ESP32 / Wi-Fi / TCP</span><span className={`ops-live-chip ${isLive ? 'online' : 'inactive'}`}><i/>{isLive ? 'TELEMETRY LIVE' : connection}</span></div>
        </header>
        <main className="main-content ops-main">
          <div className="ops-section-top"><div><div className="eyebrow">01 / MISSION STATUS</div><h2>Operations overview</h2><p>Live hardware-transmitted telemetry · Onboard measurements currently firmware-generated</p></div><div className="ops-identity">SPACECRAFT ID<strong>{display?.satelliteId ?? 'CUBESAT-01'}</strong></div></div>
          <div className="ops-alert-strip" data-level={severity.toLowerCase()}><div className="ops-alert-dot"/><div><strong>{isLive ? `SPACECRAFT ${severity}` : `GROUND LINK ${connection}`}</strong><span>{isLive ? (severity === 'CRITICAL' ? 'Battery estimate below 20% · Critical threshold' : severity === 'WARNING' ? 'Battery estimate below 40% · Warning threshold' : 'Valid telemetry stream · Nominal firmware-reported state') : 'No fresh telemetry · Current readings intentionally hidden'}</span></div><span className="ops-alert-source">ESP32 / RECEIVER VALIDATED</span></div>
          <div className="ops-kpi-grid">
            <div className="ops-kpi"><span>LINK STATE</span><strong className={isLive ? 'ops-green' : 'ops-amber'}>{connection}</strong><small>Fresh packet required for LIVE</small></div>
            <div className="ops-kpi"><span>LAST PACKET ID</span><strong>{fmtPacket(display)}</strong><small>Session {fmtSession(lastKnown?.sessionId)}</small></div>
            <div className="ops-kpi"><span>BATTERY ESTIMATE</span><strong className={statusClass ? `status ${statusClass}` : ''}>{formatNumber(display?.battery)}<em>%</em></strong><small>Firmware-generated · Not measured</small></div>
            <div className="ops-kpi"><span>TEMPERATURE ESTIMATE</span><strong>{formatNumber(display?.temperature)}<em>°C</em></strong><small>Firmware-generated · Not measured</small></div>
            <div className="ops-kpi"><span>VOLTAGE ESTIMATE</span><strong>{formatNumber(display?.voltage)}<em>V</em></strong><small>Firmware-generated · Not measured</small></div>
          </div>

          <section id="visualization" className="section-block ops-visual-section">
            <div className="section-heading"><div><div className="eyebrow">02 / SPACECRAFT & LINK</div><h2>Spacecraft monitoring</h2></div><span className="section-note">Interactive 3D visualization · Not orbital tracking</span></div>
            <div className="ops-visual-grid">
              <section className="ops-scene-card"><div className="ops-panel-top"><span>SPACECRAFT VISUALIZATION</span><span className="ops-panel-tag">ILLUSTRATIVE</span></div><div className="scene ops-scene">{viewMode === 'orbit' ? <OrbitalScene /> : <SatelliteInspector />}<div className="view-switcher"><button type="button" className={viewMode === 'orbit' ? 'active' : ''} onClick={() => setViewMode('orbit')}>EARTH ORBIT</button><button type="button" className={viewMode === 'inspect' ? 'active' : ''} onClick={() => setViewMode('inspect')}>INSPECT SATELLITE</button></div></div><div className="ops-scene-footer"><span>RENDER: THREE.JS</span><span>ORBIT: VISUAL REFERENCE ONLY</span></div></section>
              <aside className="ops-link-panel"><div className="ops-panel-top"><span>GROUND LINK DIAGNOSTICS</span><span className={`ops-panel-tag ${isLive ? 'ops-tag-green' : ''}`}>{connection}</span></div>
                <div className="ops-link-status"><span>TELEMETRY FEED</span><strong className={isLive ? 'ops-green' : 'ops-amber'}>{isLive ? 'RECEIVING' : connection}</strong><small>{isLive ? 'Fresh validated ESP32 packets' : 'Current values unavailable'}</small></div>
                <div className="ops-link-rows">
                  <div><span>SPACECRAFT</span><strong>CUBESAT-01</strong></div>
                  <div><span>DATA ORIGIN</span><strong>PHYSICAL ESP32</strong></div>
                  <div><span>TRANSPORT</span><strong>Wi-Fi / TCP</strong></div>
                  <div><span>RECEIVER PORT</span><strong>5000</strong></div>
                  <div><span>WEB SOCKET</span><strong>127.0.0.1:8765</strong></div>
                  <div><span>SESSION ID</span><strong>{fmtSession(lastKnown?.sessionId)}</strong></div>
                  <div><span>PACKET ID</span><strong>{fmtPacket(display)}</strong></div>
                  <div><span>DATA FRESHNESS</span><strong className={isLive ? 'ops-green' : 'ops-amber'}>{isLive ? 'CURRENT' : connection}</strong></div>
                  <div><span>SPACECRAFT STATE</span><strong className={statusClass ? `status ${statusClass}` : ''}>{display?.status ?? '--'}</strong></div>
                </div>
                <div className="ops-link-footnote">Packet CRC and schema are checked by the Python receiver. This UI does not independently measure radio RSSI, antenna pointing or orbital position.</div>
              </aside>
            </div>
          </section>

          <section id="diagnostics" className="section-block ops-diagnostics">
            <div className="section-heading"><div><div className="eyebrow">03 / LINK PERFORMANCE & EVENTS</div><h2>Ground station diagnostics</h2></div><span className="section-note">Observed by this browser · No additional ESP32 telemetry fields</span></div>
            <div className="ops-diagnostics-grid">
              <div className="ops-diagnostic-card"><span>PACKET FRESHNESS</span><strong className={isLive ? 'ops-green' : 'ops-amber'}>{ageText}</strong><small>Elapsed since last valid packet received by browser</small></div>
              <div className="ops-diagnostic-card"><span>OBSERVED RECEPTION RATE</span><strong>{rateText}</strong><small>Rolling 30-second browser arrival window</small></div>
              <div className="ops-diagnostic-card"><span>SESSION ID</span><strong className="ops-diagnostic-session">{fmtSession(lastKnown?.sessionId)}</strong><small>Latest ESP32 boot/session identifier</small></div>
              <div className="ops-diagnostic-card"><span>LAST PACKET</span><strong>{fmtPacket(lastKnown)}</strong><small>Last validated packet received by this browser</small></div>
            </div>
            <div className="ops-events-panel">
              <div className="ops-panel-top"><span>MISSION EVENT LOG</span><span className="ops-panel-tag">LOCAL SESSION</span></div>
              <div className="ops-event-list" aria-live="off">
                {events.length === 0 ? <div className="ops-event-empty">Waiting for telemetry or connection-state events…</div> : events.slice(0, 12).map((event, index) => (
                  <div className="ops-event-row" key={`${event.at}-${event.type}-${index}`}>
                    <span className={`ops-event-level level-${event.level}`}>{event.type}</span>
                    <span className="ops-event-detail">{event.detail}</span>
                    <time>{formatEventTime(event.at)}</time>
                  </div>
                ))}
              </div>
              <div className="ops-events-note">Events are observed in this browser tab only. They are not persisted or equivalent to receiver-side CRC, ACK, retransmission, or buffer counters. Reception rate may include buffered packet bursts.</div>
            </div>
          </section>

          <section id="analytics" className="section-block ops-analytics"><div className="section-heading"><div><div className="eyebrow">04 / ENGINEERING TELEMETRY</div><h2>Subsystem trends</h2></div><span className="section-note">Last 60 received samples · Packet sequence on X axis</span></div>
            {history.length > 0 ? <TelemetryCharts history={history} /> : <div className="ops-empty">Waiting for validated telemetry packets…</div>}
            {!isLive && history.length > 0 && <div className="ops-history-note">HISTORICAL DATA ONLY · Link {connection.toLowerCase()} · Charts do not represent current measurements.</div>}
          </section>
          <footer className="ops-footer"><span>CUBESAT-01 / MISSION CONTROL / LOCAL GROUND SEGMENT</span><span>ESP32 HARDWARE TELEMETRY · FIRMWARE-GENERATED MEASUREMENTS</span></footer>
        </main>
      </div>
    </div>
  )
}
