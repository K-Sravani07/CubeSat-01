import { Suspense, useRef, useState } from 'react'
import { Canvas, useThree } from '@react-three/fiber'
import { OrbitControls, Stars, Grid, ContactShadows } from '@react-three/drei'
import * as THREE from 'three'
import CubeSatModel from './CubeSatModel'

// MISSION 010-R2: spacecraft inspection visualization only.
// Does not read or modify ESP32, receiver, WebSocket, or telemetry state.
const VIEWS = {
  perspective: { label: 'ISOMETRIC', position: [5.5, 3.0, 7.8], description: 'Three-dimensional inspection' },
  front: { label: 'FRONT', position: [0, 0, 8.6], description: 'Payload-facing elevation' },
  rear: { label: 'REAR', position: [0, 0, -8.6], description: 'Rear elevation' },
  left: { label: 'PORT', position: [-8.6, 0, 0], description: 'Left-side elevation' },
  right: { label: 'STARBOARD', position: [8.6, 0, 0], description: 'Right-side elevation' },
  top: { label: 'TOP', position: [0, 8.6, 0.001], description: 'Top-down elevation' },
}

function CameraController({ apiRef, controlsRef }) {
  const { camera, invalidate } = useThree()
  apiRef.current = (view) => {
    const preset = VIEWS[view]
    if (!preset) return
    camera.position.set(...preset.position)
    camera.lookAt(0, 0, 0)
    if (controlsRef.current) {
      controlsRef.current.target.set(0, 0, 0)
      controlsRef.current.update()
    }
    invalidate()
  }
  return null
}

function Scene({ apiRef, controlsRef }) {
  return <>
    <color attach="background" args={['#020813']} />
    <ambientLight intensity={0.85} />
    <directionalLight position={[5, 8, 8]} intensity={3.1} color="#e8f4ff" castShadow shadow-mapSize={[1024, 1024]} />
    <directionalLight position={[-6, 2, -5]} intensity={1.65} color="#2385c8" />
    <directionalLight position={[3, -2, 5]} intensity={0.75} color="#f5bf73" />
    <pointLight position={[-4, 2, 4]} intensity={5} distance={15} color="#36b5ff" />
    <Suspense fallback={null}>
      <CubeSatModel />
      <Stars radius={95} depth={40} count={850} factor={1.4} saturation={0} fade />
      <Grid position={[0, -1.75, 0]} args={[18, 18]} cellSize={0.5} cellThickness={0.35} cellColor="#14364c" sectionSize={2} sectionThickness={0.75} sectionColor="#27799b" fadeDistance={20} infiniteGrid />
      <ContactShadows position={[0, -1.72, 0]} opacity={0.24} scale={10} blur={2.5} far={5} resolution={256} color="#000000" />
    </Suspense>
    <OrbitControls ref={controlsRef} makeDefault enableDamping dampingFactor={0.07} enablePan={false} minDistance={4.2} maxDistance={18} target={[0, 0, 0]} />
    <CameraController apiRef={apiRef} controlsRef={controlsRef} />
  </>
}

const css = `
.r2-inspector{position:relative;width:100%;height:100%;min-height:460px;overflow:hidden;background:#020813;color:#e7f5ff;font-family:inherit;isolation:isolate}
.r2-inspector canvas{display:block}
.r2-vignette{position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at 50% 44%,transparent 31%,rgba(1,7,17,.38) 85%,rgba(1,6,14,.78));z-index:1}
.r2-graticule{position:absolute;inset:0;pointer-events:none;z-index:2;background:linear-gradient(90deg,transparent calc(50% - .5px),rgba(82,166,206,.11) 50%,transparent calc(50% + .5px)),linear-gradient(transparent calc(50% - .5px),rgba(82,166,206,.09) 50%,transparent calc(50% + .5px))}
.r2-corner{position:absolute;width:24px;height:24px;z-index:3;pointer-events:none;border-color:rgba(95,205,247,.6);border-style:solid}
.r2-tl{left:18px;top:18px;border-width:1px 0 0 1px}.r2-tr{right:18px;top:18px;border-width:1px 1px 0 0}.r2-bl{left:18px;bottom:18px;border-width:0 0 1px 1px}.r2-br{right:18px;bottom:18px;border-width:0 1px 1px 0}
.r2-header{position:absolute;z-index:4;left:28px;top:94px;pointer-events:none;max-width:65%;text-shadow:0 2px 12px #000}
.r2-kicker{color:#72d8ff;font-size:10px;font-weight:800;letter-spacing:2.3px}.r2-title{font-size:20px;letter-spacing:1.1px;font-weight:750;margin-top:8px}.r2-sub{color:#8aaac4;font-size:10px;letter-spacing:1px;margin-top:7px}
.r2-right{position:absolute;right:28px;top:94px;z-index:4;text-align:right;pointer-events:none;font-size:10px;letter-spacing:1px;color:#9bb3c7;line-height:1.9;text-shadow:0 2px 12px #000}
.r2-right strong{display:block;color:#e8c17d;font-size:11px;letter-spacing:1.6px}
.r2-reticle{position:absolute;z-index:2;pointer-events:none;left:50%;top:50%;width:27px;height:27px;transform:translate(-50%,-50%);border:1px solid rgba(92,203,247,.18);border-radius:50%}
.r2-reticle:after{content:'';position:absolute;left:50%;top:50%;width:3px;height:3px;border-radius:50%;background:rgba(112,217,255,.5);transform:translate(-50%,-50%)}
.r2-bottom{position:absolute;left:22px;right:22px;bottom:24px;z-index:5;display:flex;gap:12px;align-items:end;justify-content:space-between}
.r2-readout{min-width:175px;max-width:260px;padding:13px 16px;background:rgba(4,18,32,.86);border:1px solid rgba(83,158,203,.32);border-left:2px solid #63d3ff;backdrop-filter:blur(9px)}
.r2-readout small{display:block;color:#80a5c1;font-size:9px;letter-spacing:1.5px}.r2-readout strong{display:block;color:#e8f6ff;font-size:14px;margin-top:6px;letter-spacing:1px}.r2-readout span{display:block;color:#8ba7be;font-size:10px;margin-top:5px}
.r2-controls{display:flex;flex-wrap:wrap;gap:5px;justify-content:flex-end;max-width:470px;padding:8px;background:rgba(4,17,30,.89);border:1px solid rgba(78,145,188,.4);border-radius:7px;backdrop-filter:blur(10px)}
.r2-controls button{font:inherit;cursor:pointer;color:#a6c4d9;font-size:9px;font-weight:750;letter-spacing:.8px;padding:10px 11px;border-radius:3px;border:1px solid transparent;background:rgba(17,42,63,.65)}
.r2-controls button:hover{color:#fff;border-color:rgba(91,197,244,.6)}.r2-controls button[aria-pressed=true]{background:rgba(33,122,165,.31);color:#8de1ff;border-color:#5bc9f6}
.r2-bottomnote{position:absolute;bottom:106px;right:30px;z-index:3;color:#658ba6;font-size:9px;letter-spacing:1px;pointer-events:none}
@media(max-width:850px){.r2-header{left:20px;top:90px}.r2-title{font-size:16px}.r2-right{right:20px;top:90px}.r2-bottom{flex-direction:column;align-items:stretch}.r2-readout{max-width:none;min-width:0}.r2-controls{max-width:none;justify-content:center}.r2-bottomnote{display:none}}
@media(max-width:1100px){.r2-right{display:none}.r2-header{max-width:90%}}
@media(max-width:520px){.r2-inspector{min-height:520px}.r2-right{display:none}.r2-header{max-width:90%}.r2-controls button{padding:9px 8px;font-size:8px}.r2-readout{padding:10px 12px}}
`

export default function SatelliteInspector() {
  const controlsRef = useRef(null)
  const cameraApiRef = useRef(null)
  const [selected, setSelected] = useState('perspective')
  const changeView = (key) => { cameraApiRef.current?.(key); setSelected(key) }
  return <div className="r2-inspector" aria-label="Interactive illustrative CubeSat spacecraft inspector">
    <style>{css}</style>
    <Canvas shadows camera={{ position: VIEWS.perspective.position, fov: 40, near: 0.1, far: 200 }} gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.15 }}>
      <Scene controlsRef={controlsRef} apiRef={cameraApiRef} />
    </Canvas>
    <div className="r2-vignette" /><div className="r2-graticule" /><div className="r2-reticle" />
    <div className="r2-corner r2-tl"/><div className="r2-corner r2-tr"/><div className="r2-corner r2-bl"/><div className="r2-corner r2-br"/>
    <div className="r2-header"><div className="r2-kicker">CUBESAT-01 / ENGINEERING VISUALIZATION</div><div className="r2-title">SPACECRAFT INSPECTOR</div><div className="r2-sub">INTERACTIVE MODEL · NOT A PHYSICAL SPACECRAFT SCAN</div></div>
    <div className="r2-right"><strong>REFERENCE CONFIGURATION</strong>GOLD BUS / DEPLOYABLE SOLAR ARRAYS<br/>DRAG TO ROTATE · SCROLL TO ZOOM<br/>ILLUSTRATIVE GEOMETRY</div>
    <div className="r2-bottomnote">MODEL COORDINATES · NOT FLIGHT TELEMETRY</div>
    <div className="r2-bottom"><div className="r2-readout"><small>ACTIVE CAMERA / INSPECTION</small><strong>{VIEWS[selected].label}</strong><span>{VIEWS[selected].description}</span></div><div className="r2-controls" aria-label="Camera presets">{Object.entries(VIEWS).map(([key, view]) => <button key={key} type="button" aria-pressed={selected === key} onClick={() => changeView(key)}>{view.label}</button>)}</div></div>
  </div>
}
