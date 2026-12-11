import { Html, Line, OrbitControls } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import * as THREE from "three";
import { MAP, stationsInWing, type Station } from "../map";
import { STATUS_COLOR, statusOf, useUi, type StationStatus } from "../store";

const ROOM = 12;
/** U-shaped one-way walk: front row W1→W4, back row W5→W8. */
export function wingCenter(wingId: string): [number, number, number] {
  const i = MAP.wings.findIndex((w) => w.id === wingId);
  const xs = [-21, -7, 7, 21];
  return i < 4 ? [xs[i], 0, 0] : [xs[7 - i], 0, -18];
}

function stationPos(s: Station): [number, number, number] {
  const peers = stationsInWing(s.wing);
  const k = peers.findIndex((p) => p.id === s.id);
  const spread = peers.length === 1 ? [0] : peers.length === 2 ? [-2.6, 2.6] : [-3.8, 0, 3.8];
  const [cx, , cz] = wingCenter(s.wing);
  return [cx + spread[k], 0, cz];
}

function Mat({ status, hovered }: { status: StationStatus; hovered: boolean }) {
  const c = STATUS_COLOR[status];
  return (
    <meshStandardMaterial
      color={c}
      emissive={status === "current" || hovered ? c : "#000000"}
      emissiveIntensity={status === "current" ? 0.45 : hovered ? 0.25 : 0}
      roughness={0.6}
    />
  );
}

/** One physical element per station (greybox stand-ins for the final models). */
function Shape({ id, m }: { id: string; m: ReactNode }) {
  const box = (p: [number, number, number], s: [number, number, number], key?: string) => (
    <mesh key={key} position={p} castShadow>
      <boxGeometry args={s} />
      {m}
    </mesh>
  );
  const cyl = (p: [number, number, number], r: number, h: number, key?: string, rot?: [number, number, number]) => (
    <mesh key={key} position={p} rotation={rot} castShadow>
      <cylinderGeometry args={[r, r, h, 28]} />
      {m}
    </mesh>
  );
  switch (id) {
    case "S01": // two benches + court seal
      return (
        <>
          {box([-0.9, 0.35, 0], [1.2, 0.7, 0.5])}
          {box([0.9, 0.35, 0], [1.2, 0.7, 0.5])}
          {cyl([0, 0.03, 1.1], 0.8, 0.05)}
        </>
      );
    case "S02": // mic podium + confirm wall
      return (
        <>
          {cyl([0, 0.6, 0], 0.35, 1.2)}
          {cyl([0, 1.35, 0], 0.05, 0.4)}
          {box([0, 1.1, -1.2], [2, 1.6, 0.1])}
        </>
      );
    case "S03": // wall clock + mail box
      return (
        <>
          {cyl([0, 1.6, -0.5], 0.8, 0.12, "c", [Math.PI / 2, 0, 0])}
          {box([1.3, 0.45, 0], [0.5, 0.9, 0.5])}
        </>
      );
    case "S04": // lockers + stamp desk
      return (
        <>
          {[0, 1, 2].flatMap((r) => [0, 1, 2, 3].map((c) => box([-1.05 + c * 0.7, 0.35 + r * 0.7, -0.6], [0.62, 0.62, 0.5], `l${r}${c}`)))}
          {box([0, 0.4, 0.9], [1.4, 0.8, 0.7])}
        </>
      );
    case "S05": // lectern + rule shelf
      return (
        <>
          {box([0, 0.6, 0.4], [0.6, 1.2, 0.5])}
          {box([0, 1.1, -0.8], [2.2, 2.2, 0.35])}
        </>
      );
    case "S06": // drafting table + notebooks + cabinet
      return (
        <>
          {box([0, 0.45, 0], [2, 0.1, 1])}
          {box([-0.4, 0.53, 0], [0.5, 0.06, 0.7])}
          {box([0.4, 0.53, 0], [0.5, 0.06, 0.7])}
          {box([0, 0.75, -1], [0.8, 1.5, 0.6])}
        </>
      );
    case "S07": // balance scale
      return (
        <>
          {cyl([0, 0.7, 0], 0.06, 1.4)}
          {box([0, 1.4, 0], [1.6, 0.06, 0.06])}
          {cyl([-0.75, 1.1, 0], 0.3, 0.04)}
          {cyl([0.75, 1.1, 0], 0.3, 0.04)}
        </>
      );
    case "S08":
    case "S09":
    case "S10": // clerk windows 1–3
      return (
        <>
          {box([0, 0.5, 0], [1.8, 1, 0.6])}
          {box([0, 1.6, -0.25], [1.8, 1.2, 0.08])}
        </>
      );
    case "S11": // discovery exchange table
      return box([0, 0.45, 0], [3, 0.12, 1.1]);
    case "S12": // round mediation table + MSJ stand
      return (
        <>
          {cyl([-0.5, 0.45, 0], 0.9, 0.1)}
          {box([1.3, 0.6, 0], [0.4, 1.2, 0.4])}
        </>
      );
    case "S13": // trial-prep cart
      return (
        <>
          {box([0, 0.55, 0], [1.4, 0.7, 0.7])}
          {cyl([-0.5, 0.12, 0.3], 0.12, 0.08, "w1", [Math.PI / 2, 0, 0])}
          {cyl([0.5, 0.12, 0.3], 0.12, 0.08, "w2", [Math.PI / 2, 0, 0])}
        </>
      );
    case "S14": // jury box, podium, witness stand, bench
      return (
        <>
          {box([-1.8, 0.4, 0], [0.8, 0.8, 2])}
          {box([-0.4, 0.55, 0.8], [0.5, 1.1, 0.4])}
          {box([0.8, 0.5, -0.4], [0.7, 1, 0.7])}
          {box([1.9, 0.75, -0.9], [1.2, 1.5, 0.7])}
        </>
      );
    case "S15": // judgment pedestal + three doors
      return (
        <>
          {cyl([0, 0.5, 0.9], 0.35, 1)}
          {[-1.4, 0, 1.4].map((x, i) => box([x, 1.1, -1], [0.9, 2.2, 0.12], `d${i}`))}
        </>
      );
    default:
      return box([0, 0.5, 0], [1, 1, 1]);
  }
}

function StationObject({ s }: { s: Station }) {
  const { caseData, viewing, view, clockBadge, vaultBadge, draftBadge, feeBadge, clerkBadge, serviceBadge, appealBadge } = useUi();
  const status = statusOf(caseData, s.id);
  const [hovered, setHovered] = useState(false);
  const pos = stationPos(s);
  const m = <Mat status={status} hovered={hovered || viewing === s.id} />;
  return (
    <group
      position={pos}
      onClick={(e) => {
        e.stopPropagation();
        view(s.id);
      }}
      onPointerOver={(e) => {
        e.stopPropagation();
        setHovered(true);
        document.body.style.cursor = "pointer";
      }}
      onPointerOut={() => {
        setHovered(false);
        document.body.style.cursor = "auto";
      }}
    >
      <Shape id={s.id} m={m} />
      {s.id === "S03" && clockBadge ? (
        <Html position={[0, 2.7, -0.5]} center distanceFactor={14} zIndexRange={[10, 0]}>
          <div className="clock-badge">⏰ {clockBadge}</div>
        </Html>
      ) : null}
      {s.id === "S04" && vaultBadge ? (
        <Html position={[0, 2.7, -0.6]} center distanceFactor={14} zIndexRange={[10, 0]}>
          <div className="vault-badge">🔒 {vaultBadge}</div>
        </Html>
      ) : null}
      {s.id === "S06" && draftBadge ? (
        <Html position={[0, 2.2, 0]} center distanceFactor={14} zIndexRange={[10, 0]}>
          <div className="draft-badge">📄 {draftBadge}</div>
        </Html>
      ) : null}
      {s.id === "S07" && feeBadge ? (
        <Html position={[0, 2.2, 0]} center distanceFactor={14} zIndexRange={[10, 0]}>
          <div className="fee-badge">⚖️ {feeBadge}</div>
        </Html>
      ) : null}
      {s.id === "S08" && clerkBadge ? (
        <Html position={[0, 2.5, 0]} center distanceFactor={14} zIndexRange={[10, 0]}>
          <div className="vault-badge">🏛️ {clerkBadge}</div>
        </Html>
      ) : null}
      {s.id === "S09" && serviceBadge ? (
        <Html position={[0, 2.5, 0]} center distanceFactor={14} zIndexRange={[10, 0]}>
          <div className="draft-badge">📬 {serviceBadge}</div>
        </Html>
      ) : null}
      {s.id === "S15" && appealBadge ? (
        <Html position={[0, 2.7, -1]} center distanceFactor={14} zIndexRange={[10, 0]}>
          <div className="clock-badge">⚖️ {appealBadge}</div>
        </Html>
      ) : null}
      <Html position={[0, -0.05, 1.7]} center distanceFactor={14} zIndexRange={[10, 0]}>
        <div className={"tag tag-" + status + (viewing === s.id ? " tag-sel" : "")} onClick={() => view(s.id)}>
          <b>{s.n}</b> {s.stage}
        </div>
      </Html>
    </group>
  );
}

function WingRoom({ wingId }: { wingId: string }) {
  const w = MAP.wings.find((x) => x.id === wingId)!;
  const [x, , z] = wingCenter(wingId);
  return (
    <group position={[x, 0, z]}>
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[ROOM, ROOM]} />
        <meshStandardMaterial color={w.color} roughness={0.9} />
      </mesh>
      <mesh position={[0, 1.5, -ROOM / 2]}>
        <boxGeometry args={[ROOM, 3, 0.2]} />
        <meshStandardMaterial color={w.color} transparent opacity={0.55} />
      </mesh>
      <Html position={[0, 3.4, -ROOM / 2]} center distanceFactor={18}>
        <div className="wing-sign">
          Wing {MAP.wings.indexOf(w) + 1} · {w.name}
        </div>
      </Html>
    </group>
  );
}

function WalkPath() {
  // Dashed walkway along the front of each room, in procedural order.
  const pts = useMemo(
    () =>
      MAP.wings.map((w) => {
        const [x, , z] = wingCenter(w.id);
        return new THREE.Vector3(x, 0.05, z + 4.5);
      }),
    [],
  );
  return <Line points={pts} color="#f2c14e" lineWidth={2} dashed dashSize={0.6} gapSize={0.4} />;
}

/** Flies the camera to the selected station's wing, then hands control back to the user. */
function CameraRig({ overview }: { overview: boolean }) {
  const viewing = useUi((s) => s.viewing);
  const { camera } = useThree();
  const controls = useThree((s) => s.controls) as unknown as { target: THREE.Vector3; update: () => void } | null;
  const until = useRef(0);
  const goal = useRef({ pos: new THREE.Vector3(), target: new THREE.Vector3() });

  useEffect(() => {
    const s = MAP.stations.find((x) => x.id === viewing);
    if (overview || !s) {
      goal.current.target.set(0, 0, -9);
      goal.current.pos.set(0, 60, 40);
    } else {
      const [x, , z] = wingCenter(s.wing);
      goal.current.target.set(x, 0.5, z);
      goal.current.pos.set(x, 9, z + 12);
    }
    until.current = performance.now() + 1100;
  }, [viewing, overview]);

  useFrame(() => {
    if (performance.now() > until.current) return;
    camera.position.lerp(goal.current.pos, 0.09);
    if (controls) {
      controls.target.lerp(goal.current.target, 0.09);
      controls.update();
    } else {
      camera.lookAt(goal.current.target);
    }
  });
  return null;
}

export function Courthouse({ overview }: { overview: boolean }) {
  return (
    <Canvas shadows camera={{ position: [0, 60, 40], fov: 45 }}>
      <color attach="background" args={["#1d2230"]} />
      <hemisphereLight args={["#fff6e5", "#30343f", 0.7]} />
      <directionalLight position={[15, 30, 15]} intensity={1.1} castShadow />
      {MAP.wings.map((w) => (
        <WingRoom key={w.id} wingId={w.id} />
      ))}
      {MAP.stations.map((s) => (
        <StationObject key={s.id} s={s} />
      ))}
      <WalkPath />
      <OrbitControls makeDefault maxPolarAngle={Math.PI / 2.2} minDistance={6} maxDistance={110} />
      <CameraRig overview={overview} />
    </Canvas>
  );
}
