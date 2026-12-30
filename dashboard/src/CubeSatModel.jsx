import { useMemo } from 'react'
import * as THREE from 'three'

// Reference-inspired spacecraft for CubeSat-01's illustrative 3D views.
// Dimensions are scene units, not a flight-qualified 6U mechanical design.
// No telemetry, networking, or application state is modified here.

const M = {
  gold: new THREE.MeshStandardMaterial({ color: '#c79b40', metalness: 0.73, roughness: 0.38, side: THREE.DoubleSide }),
  goldBright: new THREE.MeshStandardMaterial({ color: '#f1c66c', metalness: 0.7, roughness: 0.31 }),
  foil: new THREE.MeshStandardMaterial({ color: '#b7852d', metalness: 0.6, roughness: 0.55, side: THREE.DoubleSide }),
  aluminum: new THREE.MeshStandardMaterial({ color: '#c5cbd0', metalness: 0.85, roughness: 0.27 }),
  titanium: new THREE.MeshStandardMaterial({ color: '#65717d', metalness: 0.78, roughness: 0.33 }),
  black: new THREE.MeshStandardMaterial({ color: '#101722', metalness: 0.35, roughness: 0.57 }),
  solar: new THREE.MeshPhysicalMaterial({ color: '#151c2c', metalness: 0.42, roughness: 0.32, clearcoat: 0.45, clearcoatRoughness: 0.24, side: THREE.DoubleSide }),
  solarCell: new THREE.MeshPhysicalMaterial({ color: '#202b42', metalness: 0.4, roughness: 0.29, clearcoat: 0.52 }),
  lens: new THREE.MeshPhysicalMaterial({ color: '#233f58', metalness: 0.28, roughness: 0.13, clearcoat: 1, clearcoatRoughness: 0.07 }),
  lensCore: new THREE.MeshStandardMaterial({ color: '#07121c', metalness: 0.3, roughness: 0.12 }),
  copper: new THREE.MeshStandardMaterial({ color: '#996334', metalness: 0.7, roughness: 0.36 }),
}

function Block({ size, position = [0, 0, 0], rotation = [0, 0, 0], material = M.aluminum }) {
  return <mesh position={position} rotation={rotation} material={material} castShadow receiveShadow><boxGeometry args={size} /></mesh>
}

function Rod({ from, to, radius = 0.012, material = M.aluminum, segments = 10 }) {
  const start = new THREE.Vector3(...from)
  const end = new THREE.Vector3(...to)
  const delta = end.clone().sub(start)
  const mid = start.clone().add(end).multiplyScalar(0.5)
  const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), delta.clone().normalize())
  return <mesh position={mid.toArray()} quaternion={q} material={material} castShadow><cylinderGeometry args={[radius, radius, delta.length(), segments]} /></mesh>
}

function Ring({ radius, tube = 0.017, position = [0, 0, 0], rotation = [0, 0, 0], material = M.aluminum }) {
  return <mesh position={position} rotation={rotation} material={material} castShadow><torusGeometry args={[radius, tube, 8, 40]} /></mesh>
}

function SolarWing({ side }) {
  // Three distinct solar-panel sections per wing, as in the reference image.
  const panelW = 0.88
  const panelH = 1.36
  const gap = 0.035
  const nearEdge = 0.83
  const centers = [0, 1, 2].map(i => side * (nearEdge + panelW / 2 + i * (panelW + gap)))
  const cellPositions = useMemo(() => {
    const result = []
    for (let r = 0; r < 6; r++) for (let c = 0; c < 4; c++) {
      result.push([(c - 1.5) * 0.199, (r - 2.5) * 0.204])
    }
    return result
  }, [])
  return (
    <group>
      {centers.map((x, i) => (
        <group key={i} position={[x, 0.06, 0]}>
          <Block size={[panelW, panelH, 0.055]} material={M.titanium} />
          <Block size={[panelW - 0.055, panelH - 0.055, 0.061]} material={M.solar} />
          {cellPositions.map(([cx, cy], j) => (
            <Block key={j} position={[cx, cy, 0.034]} size={[0.189, 0.193, 0.004]} material={M.solarCell} />
          ))}
          {[-1, 1].map(k => <Block key={`v${k}`} position={[k * (panelW / 2 - 0.018), 0, 0.005]} size={[0.022, panelH, 0.079]} material={M.aluminum} />)}
          {[-1, 1].map(k => <Block key={`h${k}`} position={[0, k * (panelH / 2 - 0.015), 0.005]} size={[panelW, 0.023, 0.079]} material={M.aluminum} />)}
          <Block position={[0, 0, -0.043]} size={[panelW - 0.06, 0.022, 0.026]} material={M.titanium} />
          {i > 0 && <Block position={[-side * (panelW / 2 + gap / 2), 0, -0.016]} size={[gap + 0.06, 0.2, 0.085]} material={M.aluminum} />}
        </group>
      ))}
      {/* Lightweight triangular deployment truss from the bus to each wing. */}
      <Rod from={[side * 0.44, 0.29, -0.17]} to={[side * 0.86, 0.38, -0.16]} radius={0.023} material={M.titanium} />
      <Rod from={[side * 0.44, -0.28, -0.17]} to={[side * 0.86, -0.36, -0.16]} radius={0.023} material={M.titanium} />
      <Rod from={[side * 0.44, 0.29, -0.17]} to={[side * 0.86, -0.36, -0.16]} radius={0.012} material={M.aluminum} />
      <Rod from={[side * 0.44, -0.28, -0.17]} to={[side * 0.86, 0.38, -0.16]} radius={0.012} material={M.aluminum} />
      <Block position={[side * 0.78, 0.04, -0.13]} size={[0.12, 0.64, 0.10]} material={M.titanium} />
      <Block position={[side * 0.50, 0.04, -0.13]} size={[0.09, 0.56, 0.12]} material={M.gold} />
    </group>
  )
}

function OpticalInstrument({ position, radius = 0.17, length = 0.16 }) {
  // Cylinders rotate from their default Y axis to the spacecraft's forward Z axis.
  return (
    <group position={position}>
      <mesh rotation={[Math.PI / 2, 0, 0]} material={M.titanium} castShadow><cylinderGeometry args={[radius * 1.08, radius * 1.08, length, 32]} /></mesh>
      <mesh position={[0, 0, length / 2 + 0.008]} rotation={[Math.PI / 2, 0, 0]} material={M.aluminum}><cylinderGeometry args={[radius, radius, 0.026, 32]} /></mesh>
      <mesh position={[0, 0, length / 2 + 0.025]} material={M.lens}><circleGeometry args={[radius * 0.79, 40]} /></mesh>
      <mesh position={[0, 0, length / 2 + 0.029]} material={M.lensCore}><circleGeometry args={[radius * 0.42, 40]} /></mesh>
      <Ring radius={radius * 0.84} position={[0, 0, length / 2 + 0.031]} tube={0.013} material={M.aluminum} />
      <Ring radius={radius * 0.47} position={[0, 0, length / 2 + 0.034]} tube={0.009} material={M.copper} />
    </group>
  )
}

function SpacecraftBus() {
  const corners = [-0.44, 0.44]
  const studs = [-0.33, 0, 0.33]
  return (
    <group rotation={[0, -0.10, 0]}>
      <Block size={[0.85, 1.08, 0.72]} material={M.gold} />
      <Block position={[0, 0, 0.375]} size={[0.75, 0.96, 0.022]} material={M.foil} />
      <Block position={[0, 0, -0.375]} size={[0.77, 0.97, 0.025]} material={M.foil} />
      {corners.flatMap(x => corners.map(z => <Block key={`${x}-${z}`} position={[x, 0, z]} size={[0.063, 1.19, 0.063]} material={M.goldBright} />))}
      {[-0.56, 0.56].map(y => <group key={y}>
        <Block position={[0, y, 0]} size={[0.99, 0.055, 0.86]} material={M.goldBright} />
        {corners.map(z => <Block key={z} position={[0, y, z]} size={[0.99, 0.06, 0.063]} material={M.aluminum} />)}
      </group>)}
      {/* Gold blanket seams and small metallic fasteners. */}
      {[-0.40, -0.20, 0, 0.20, 0.40].map(y => <Block key={y} position={[0, y, -0.395]} size={[0.75, 0.012, 0.006]} material={M.goldBright} />)}
      {studs.flatMap(x => [-0.45, 0.45].map(y => <mesh key={`${x}-${y}`} position={[x, y, 0.399]} material={M.aluminum}><sphereGeometry args={[0.021, 10, 8]} /></mesh>))}
      {/* Forward optical payload plate and three differently sized instruments. */}
      <Block position={[0, -0.07, 0.401]} size={[0.76, 0.83, 0.045]} material={M.titanium} />
      <OpticalInstrument position={[-0.17, 0.13, 0.47]} radius={0.185} length={0.18} />
      <OpticalInstrument position={[0.21, -0.18, 0.47]} radius={0.135} length={0.13} />
      <OpticalInstrument position={[0.23, 0.26, 0.47]} radius={0.095} length={0.09} />
      <Block position={[-0.24, -0.35, 0.455]} size={[0.15, 0.095, 0.09]} material={M.goldBright} />
      {/* Side service panels and structural brackets. */}
      {[-1, 1].map(side => <group key={side}>
        <Block position={[side * 0.449, 0, 0]} size={[0.03, 0.94, 0.59]} material={M.titanium} />
        <Block position={[side * 0.468, 0.06, 0.05]} size={[0.012, 0.35, 0.31]} material={M.black} />
        <Block position={[side * 0.49, -0.31, 0.08]} size={[0.035, 0.11, 0.16]} material={M.goldBright} />
      </group>)}
      {/* Top avionics deck, antenna pedestal, and lower support feet. */}
      <Block position={[0, 0.60, 0]} size={[0.86, 0.08, 0.74]} material={M.goldBright} />
      <Block position={[0, 0.66, -0.05]} size={[0.37, 0.13, 0.38]} material={M.gold} />
      {[-0.29, 0.29].map(x => <group key={x}>
        <Rod from={[x, -0.58, -0.27]} to={[x * 1.15, -0.78, -0.30]} radius={0.015} />
        <Block position={[x * 1.15, -0.79, -0.30]} size={[0.16, 0.025, 0.10]} material={M.aluminum} />
      </group>)}
    </group>
  )
}

function DishAntenna() {
  // Shallow parabolic-like dish, mounted above the gold bus.
  const dishProfile = useMemo(() => [
    new THREE.Vector2(0, 0),
    new THREE.Vector2(0.075, 0.014),
    new THREE.Vector2(0.16, 0.052),
    new THREE.Vector2(0.24, 0.12),
    new THREE.Vector2(0.29, 0.18),
  ], [])
  return (
    <group position={[0.10, 0.73, -0.06]} rotation={[0, 0, -0.27]}>
      <Rod from={[0, 0, 0]} to={[0, 0.41, 0]} radius={0.027} material={M.titanium} />
      <group position={[0, 0.48, 0]} rotation={[0.18, 0, 0.08]}>
        <mesh material={M.gold} castShadow><latheGeometry args={[dishProfile, 40]} /></mesh>
        <mesh rotation={[Math.PI, 0, 0]} material={M.goldBright}><latheGeometry args={[dishProfile, 40]} /></mesh>
        <Rod from={[0, 0.08, 0]} to={[0, 0.31, 0]} radius={0.009} material={M.titanium} />
        <mesh position={[0, 0.33, 0]} material={M.black}><sphereGeometry args={[0.034, 10, 8]} /></mesh>
      </group>
      <Rod from={[-0.23, 0.06, -0.16]} to={[-0.33, 0.42, -0.15]} radius={0.012} material={M.aluminum} />
      <Rod from={[0.20, 0.08, -0.14]} to={[0.27, 0.37, -0.13]} radius={0.012} material={M.aluminum} />
      <mesh position={[-0.33, 0.45, -0.15]} material={M.titanium}><sphereGeometry args={[0.023, 10, 8]} /></mesh>
      <mesh position={[0.27, 0.40, -0.13]} material={M.titanium}><sphereGeometry args={[0.023, 10, 8]} /></mesh>
    </group>
  )
}

export default function CubeSatModel() {
  return (
    <group>
      <SpacecraftBus />
      <SolarWing side={-1} />
      <SolarWing side={1} />
      <DishAntenna />
    </group>
  )
}
