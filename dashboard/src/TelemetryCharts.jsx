import {
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Area,
  ComposedChart,
} from 'recharts'

// Presentation only. The existing parent continues to supply ESP32-received history.
// Expected history fields: packetId, temperature, battery, voltage.
const PALETTE = {
  temperature: '#54CFFF',
  batteryNormal: '#39DDB1',
  batteryWarning: '#FFBC62',
  batteryCritical: '#FF637D',
  voltage: '#E8B7FF',
  muted: '#829DB5',
  grid: '#20364B',
}

const numberOrNull = (value) =>
  typeof value === 'number' && Number.isFinite(value) ? value : null

function TelemetryTooltip({ active, payload, label, title, unit, color }) {
  if (!active || !payload?.length) return null
  const point = payload.find((entry) => entry.dataKey !== undefined && entry.value != null)
  if (!point) return null
  const value = numberOrNull(point.value)
  if (value === null) return null

  return (
    <div style={{
      minWidth: 146,
      padding: '11px 13px',
      background: 'rgba(6, 17, 31, 0.97)',
      border: `1px solid ${color}66`,
      borderRadius: 9,
      boxShadow: '0 14px 35px rgba(0,0,0,.42)',
      color: '#EAF5FF',
      fontFamily: 'inherit',
    }}>
      <div style={{ color: PALETTE.muted, fontSize: 10, letterSpacing: '0.12em' }}>
        PACKET #{label ?? '—'}
      </div>
      <div style={{ marginTop: 7, color: PALETTE.muted, fontSize: 10, letterSpacing: '0.08em' }}>
        {title}
      </div>
      <div style={{ color, fontSize: 21, fontWeight: 700, marginTop: 2 }}>
        {value.toFixed(2)} <span style={{ fontSize: 12 }}>{unit}</span>
      </div>
    </div>
  )
}

function ChartPanel({ title, data, dataKey, color, unit, subtitle, gradientId, summary, isLive }) {
  const valid = data.filter((point) => numberOrNull(point?.[dataKey]) !== null)
  const last = valid.length ? valid[valid.length - 1] : null
  const latest = last ? numberOrNull(last[dataKey]) : null

  return (
    <div className="chart-panel" style={{
      position: 'relative',
      overflow: 'hidden',
      background: 'linear-gradient(160deg, rgba(19,39,59,.96), rgba(7,18,33,.98))',
      border: '1px solid rgba(93,152,190,.22)',
      borderRadius: 12,
      boxShadow: 'inset 0 1px 0 rgba(150,211,255,.06), 0 14px 30px rgba(0,0,0,.12)',
    }}>
      <div style={{
        position: 'absolute', inset: '0 0 auto 0', height: 2,
        background: `linear-gradient(90deg, transparent, ${color}a6, transparent)`,
        pointerEvents: 'none',
      }} />
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10, marginBottom: 7 }}>
        <div>
          <h3 style={{ margin: 0, fontSize: 11, fontWeight: 800, letterSpacing: '0.15em', color: '#B8D8EF' }}>
            {title}
          </h3>
          <div style={{ marginTop: 5, color: '#718EA8', fontSize: 10, letterSpacing: '0.04em' }}>
            {subtitle}
          </div>
        </div>
        <div style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
          <div style={{ color, fontSize: 19, fontWeight: 700, fontVariantNumeric: 'tabular-nums', lineHeight: 1.1 }}>
            {latest === null ? '—' : latest.toFixed(2)}
            <span style={{ fontSize: 11, marginLeft: 3 }}>{latest === null ? '' : unit}</span>
          </div>
          <div style={{ color: '#718EA8', fontSize: 9, marginTop: 5, letterSpacing: '0.08em' }}>
            {isLive === true ? 'LIVE READING' : isLive === false ? 'LAST RECEIVED · STALE' : 'LAST RECEIVED'}
          </div>
        </div>
      </div>
      <div className="chart-container" style={{ minHeight: 180 }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 13, right: 8, left: -8, bottom: 0 }}>
            <defs>
              <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={color} stopOpacity={0.21} />
                <stop offset="100%" stopColor={color} stopOpacity={0} />
              </linearGradient>
              <filter id={`${gradientId}-glow`} x="-30%" y="-100%" width="160%" height="300%">
                <feGaussianBlur stdDeviation="2.4" />
              </filter>
            </defs>
            <CartesianGrid stroke={PALETTE.grid} strokeDasharray="2 5" vertical={true} />
            <XAxis
              dataKey="packetId"
              stroke="#456078"
              tick={{ fill: '#809AB2', fontSize: 10 }}
              tickLine={false}
              axisLine={false}
              minTickGap={20}
            />
            <YAxis
              stroke="#456078"
              tick={{ fill: '#809AB2', fontSize: 10 }}
              tickLine={false}
              axisLine={false}
              width={49}
              domain={['auto', 'auto']}
              tickFormatter={(v) => Number(v).toFixed(2).replace(/\.?0+$/, '')}
            />
            <Tooltip
              content={<TelemetryTooltip title={title} unit={unit} color={color} />}
              cursor={{ stroke: `${color}88`, strokeDasharray: '3 4' }}
            />
            <Area
              type="monotone"
              dataKey={dataKey}
              fill={`url(#${gradientId})`}
              stroke="none"
              tooltipType="none"
              isAnimationActive={false}
              connectNulls={false}
              legendType="none"
            />
            <Line
              type="monotone"
              dataKey={dataKey}
              stroke={color}
              strokeWidth={5}
              strokeOpacity={0.16}
              dot={false}
              activeDot={false}
              isAnimationActive={false}
              tooltipType="none"
              style={{ filter: `url(#${gradientId}-glow)` }}
            />
            <Line
              type="monotone"
              dataKey={dataKey}
              stroke={color}
              strokeWidth={2.1}
              dot={false}
              activeDot={{ r: 4, fill: color, stroke: '#081625', strokeWidth: 2 }}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
       {summary && (
         <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginTop: 11, padding: '9px 0', borderTop: '1px solid rgba(99,151,183,.13)' }}>
           {summary.map(({ label, value, tone }) => (
             <div key={label} style={{ minWidth: 72, flex: '1 1 auto' }}>
               <div style={{ fontSize: 9, color: '#829DB5', letterSpacing: '0.08em' }}>{label}</div>
               <div style={{ fontSize: 12, fontWeight: 700, color: tone || '#EAF5FF', marginTop: 4, fontVariantNumeric: 'tabular-nums' }}>{value}</div>
             </div>
           ))}
         </div>
       )}
      <div style={{
        display: 'flex', justifyContent: 'space-between', gap: 8,
        borderTop: '1px solid rgba(99,151,183,.13)', paddingTop: 9, marginTop: 5,
        color: '#7995AD', fontSize: 9, letterSpacing: '0.08em',
      }}>
        <span>ESP32 TELEMETRY HISTORY</span>
        <span>{data.length} SAMPLES</span>
      </div>
    </div>
  )
}

export default function TelemetryCharts({ history, isLive }) {
  const data = Array.isArray(history) ? history : []
  const lastBattery = [...data].reverse().find((p) => numberOrNull(p?.battery) !== null)?.battery
  const batteryColor = typeof lastBattery !== 'number'
    ? PALETTE.batteryNormal
    : lastBattery < 20
      ? PALETTE.batteryCritical
      : lastBattery < 40
        ? PALETTE.batteryWarning
        : PALETTE.batteryNormal

  return (
    <section className="charts">
      <ChartPanel
        title="TEMPERATURE"
        subtitle="THERMAL PROFILE"
        data={data}
        dataKey="temperature"
        color={PALETTE.temperature}
        unit="°C"
        gradientId="mission010-thermal"
      />
      <ChartPanel
        title="BATTERY"
        subtitle="FIRMWARE-GENERATED ESTIMATE"
        data={data}
        dataKey="battery"
        color={batteryColor}
        unit="%"
        gradientId="mission010-battery"
      />
      <ChartPanel
        title="VOLTAGE"
        subtitle="FIRMWARE-GENERATED ESTIMATE"
        data={data}
        dataKey="voltage"
        color={PALETTE.voltage}
        unit="V"
        gradientId="mission010-voltage"
      />
    </section>
  )
}
