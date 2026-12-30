import CubeSatModel from './CubeSatModel'
import { Canvas, useFrame, useLoader } from '@react-three/fiber'
import { OrbitControls, Stars, Line } from '@react-three/drei'
import { useMemo, useRef } from 'react'
import * as THREE from 'three'

// MISSION 010-R1: visual-only scene. Orbital path, coordinates and spacecraft motion
// are illustrative and are not derived from ESP32 telemetry.
const R = 2.15
const ORBIT = 3.38
const INCLINATION = THREE.MathUtils.degToRad(51.6)
const atmosphereVertex = `varying vec3 n; varying vec3 p; void main(){vec4 w=modelMatrix*vec4(position,1.);p=w.xyz;n=normalize(mat3(modelMatrix)*normal);gl_Position=projectionMatrix*viewMatrix*w;}`
const atmosphereFragment = `varying vec3 n; varying vec3 p; void main(){vec3 v=normalize(cameraPosition-p);float f=pow(1.-abs(dot(normalize(n),v)),3.1);gl_FragColor=vec4(mix(vec3(.02,.17,.46),vec3(.16,.65,1.),clamp(f*1.7,0.,1.)),clamp(f*.8,0.,.72));}`

function Earth() {
  const earth = useRef()
  const clouds = useRef()
  const [day, ocean, cloud] = useLoader(THREE.TextureLoader, ['/textures/earth_day.jpg','/textures/earth_specular.jpg','/textures/earth_clouds.png'])
  useFrame((_, dt) => { if (earth.current) earth.current.rotation.y += dt * .012; if (clouds.current) clouds.current.rotation.y += dt * .015 })
  return <group>
    <mesh ref={earth}><sphereGeometry args={[R,96,96]}/><meshPhongMaterial map={day} specularMap={ocean} specular={new THREE.Color('#557b9a')} shininess={24}/></mesh>
    <mesh ref={clouds}><sphereGeometry args={[R*1.009,96,96]}/><meshBasicMaterial color="#d9efff" alphaMap={cloud} transparent opacity={.22} depthWrite={false}/></mesh>
    <mesh><sphereGeometry args={[R*1.052,96,96]}/><shaderMaterial vertexShader={atmosphereVertex} fragmentShader={atmosphereFragment} transparent depthWrite={false} side={THREE.BackSide} blending={THREE.AdditiveBlending}/></mesh>
  </group>
}
function GeographicGrid() {
  const lines = useMemo(() => {
    const out=[]; const radius=R*1.016
    for(let lat=-75;lat<=75;lat+=15){const phi=THREE.MathUtils.degToRad(lat);const pts=[];for(let j=0;j<=144;j++){const theta=j/144*Math.PI*2;pts.push([radius*Math.cos(phi)*Math.cos(theta),radius*Math.sin(phi),radius*Math.cos(phi)*Math.sin(theta)])}out.push({id:`lat${lat}`,pts,major:lat===0})}
    for(let lon=0;lon<360;lon+=15){const theta=THREE.MathUtils.degToRad(lon);const pts=[];for(let j=0;j<=96;j++){const phi=-Math.PI/2+j/96*Math.PI;pts.push([radius*Math.cos(phi)*Math.cos(theta),radius*Math.sin(phi),radius*Math.cos(phi)*Math.sin(theta)])}out.push({id:`lon${lon}`,pts,major:lon%90===0})}
    return out
  },[])
  return <group>{lines.map(l=><Line key={l.id} points={l.pts} color={l.major?'#8bcde9':'#6c9ab5'} transparent opacity={l.major?.27:.11} lineWidth={l.major?.9:.55} depthWrite={false}/>)}</group>
}
function OrbitRing(){
 const points=useMemo(()=>Array.from({length:257},(_,i)=>{const a=i/256*Math.PI*2;const z=ORBIT*Math.sin(a);return [ORBIT*Math.cos(a),-z*Math.sin(INCLINATION),z*Math.cos(INCLINATION)]}),[])
 return <><Line points={points} color="#5bb9e5" lineWidth={1.1} transparent opacity={.52}/><Line points={points} color="#b5edff" lineWidth={.4} transparent opacity={.2}/></>
}
function Satellite(){const ref=useRef();useFrame(({clock})=>{if(!ref.current)return;const a=clock.getElapsedTime()*.105;const z=ORBIT*Math.sin(a);ref.current.position.set(ORBIT*Math.cos(a),-z*Math.sin(INCLINATION),z*Math.cos(INCLINATION));ref.current.rotation.y=-a});return <group ref={ref}><group scale={.17}><CubeSatModel/></group><pointLight color="#69cfff" intensity={1.2} distance={2}/><mesh><sphereGeometry args={[.055,12,12]}/><meshBasicMaterial color="#9eeaff"/></mesh></group>}
function ReferenceAxes(){const pts=useMemo(()=>Array.from({length:97},(_,i)=>{const a=i/96*Math.PI*2;return [4.05*Math.cos(a),0,4.05*Math.sin(a)]}),[]);return <Line points={pts} color="#336c8c" transparent opacity={.14} lineWidth={.7}/>}
export default function OrbitalScene(){return <div className="r1-orbit-shell">
  <Canvas camera={{position:[.2,2.7,8.3],fov:44,near:.1,far:180}} gl={{antialias:true,alpha:false,powerPreference:'high-performance'}} dpr={[1,1.7]}>
    <color attach="background" args={['#02050a']}/><ambientLight intensity={.36}/><directionalLight position={[6,3,5]} intensity={2.5} color="#e9f5ff"/><directionalLight position={[-5,-2,-4]} intensity={.4} color="#3d8dcc"/>
    <Stars radius={95} depth={45} count={1600} factor={1.8} saturation={0} fade speed={.15}/><Earth/><GeographicGrid/><OrbitRing/><ReferenceAxes/><Satellite/>
    <OrbitControls enableDamping dampingFactor={.06} enablePan={false} minDistance={4.2} maxDistance={16}/>
  </Canvas>
  <div className="r1-orbit-top"><span className="r1-orbit-pulse"/> EARTH OBSERVATION / DIGITAL TWIN</div>
  <div className="r1-orbit-left"><span>VISUALIZATION MODE</span><strong>ORBITAL REFERENCE</strong><small>Illustrative geometry · Not position telemetry</small></div>
  <div className="r1-orbit-right"><span>SCENE LAYERS</span><div><i/> Earth surface</div><div><i/> Geographic mesh</div><div><i/> Illustrative trajectory</div><div><i/> CubeSat model</div></div>
  <div className="r1-orbit-bottom"><span>DRAG TO ROTATE</span><span>SCROLL TO ZOOM</span><span>NOT LIVE TRACKING</span></div>
</div>}
