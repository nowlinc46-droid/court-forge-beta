import { ContactShadows, Environment, Html, Lightformer, OrbitControls } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { COURTHOUSE_ROOMS, MAP, stationsInRoom, type CourthouseRoom, type Station } from "../map";
import { statusOf, useUi } from "../store";
import { GrandCourtroomInterior, SideWingFurniture } from "./RoomInteriors";
import { StationMesh } from "./StationMeshes";
import { createHallTextures, type HallTextures } from "./textures";

interface Placement {
  pos: [number, number, number];
  rotY: number;
  scale?: number;
  side: "left" | "right" | "end";
  hallZ: number;
}

const STATUS_COLOR_FALLBACK = "#d4a843";

/** Flat architectural walnut-and-brass docket nameplate mounted flush on the wall beside a courthouse door (zero glow, zero HTML pills). */
function DocketWallPlaque({
  position,
  rotation = [0, 0, 0],
  kicker,
  title,
  sub,
  hovered = false,
  width = 1.05,
  height = 0.54,
}: {
  position: [number, number, number];
  rotation?: [number, number, number];
  kicker: string;
  title: string;
  sub: string;
  hovered?: boolean;
  width?: number;
  height?: number;
}) {
  const faceTex = useMemo(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 512;
    canvas.height = 256;
    const ctx = canvas.getContext("2d");
    if (ctx) {
      // Brushed dark walnut / bronze engraved background
      const grad = ctx.createLinearGradient(0, 0, 512, 256);
      grad.addColorStop(0, "#1c1712");
      grad.addColorStop(1, "#2a2219");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, 512, 256);

      // Double engraved brass border
      ctx.strokeStyle = "#d4a843";
      ctx.lineWidth = 10;
      ctx.strokeRect(12, 12, 488, 232);
      ctx.strokeStyle = "rgba(212,168,67,0.45)";
      ctx.lineWidth = 2;
      ctx.strokeRect(24, 24, 464, 208);

      // Corner brass rivets
      ctx.fillStyle = "#e5c168";
      for (const [rx, ry] of [[34, 34], [478, 34], [34, 222], [478, 222]]) {
        ctx.beginPath();
        ctx.arc(rx, ry, 5, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.textAlign = "center";
      ctx.textBaseline = "middle";

      // Kicker (e.g. "HOUSING WING" / "ROOM 1")
      ctx.fillStyle = "#d4a843";
      ctx.font = "700 24px Georgia, serif";
      ctx.fillText(kicker.toUpperCase(), 256, 68);

      // Horizontal hairline divider
      ctx.strokeStyle = "rgba(212,168,67,0.5)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(96, 94);
      ctx.lineTo(416, 94);
      ctx.stroke();

      // Main engraved room/wing title
      ctx.fillStyle = "#f8eed6";
      ctx.font = "700 36px Georgia, serif";
      ctx.fillText(title.toUpperCase(), 256, 142);

      // Subtitle
      ctx.fillStyle = "#cfc3a8";
      ctx.font = "600 20px system-ui, -apple-system, sans-serif";
      ctx.fillText(sub, 256, 196);
    }
    const t = new THREE.CanvasTexture(canvas);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 4;
    return t;
  }, [kicker, title, sub]);

  useEffect(() => () => faceTex.dispose(), [faceTex]);

  return (
    <group position={position} rotation={rotation}>
      {/* Walnut & Brass Backing Frame */}
      <mesh castShadow>
        <boxGeometry args={[width + 0.06, height + 0.06, 0.036]} />
        <meshStandardMaterial
          color={hovered ? "#c89b3c" : "#3a2515"}
          metalness={hovered ? 0.65 : 0.15}
          roughness={hovered ? 0.28 : 0.55}
        />
      </mesh>
      {/* Flat Engraved Nameplate Face */}
      <mesh position={[0, 0, 0.02]}>
        <planeGeometry args={[width, height]} />
        <meshStandardMaterial map={faceTex} roughness={0.42} metalness={0.18} />
      </mesh>
    </group>
  );
}

/** 3 Iconic Courthouse Homes off the Grand Hall: R1 Pure Clerk's Office (Wide 3-Bay Teller Window: S08, S09, S10), R2 Texas Civil Prep & Library Wing (S01-S07), R3 Grand Courtroom & Mediation (S11-S15). */
const PLACEMENTS: Record<string, Placement> = {
  // ROOM 1 (Left Front · z = -10): Clerk's Office — Wide 3-Bay Clerk's Teller Window (S08 eFile & Scanner, S09 Citations & Service, S10 Answer & Default)
  S08: { pos: [-11.4, 0, -7.8], rotY: Math.PI / 2, side: "left", hallZ: -3.5 },
  S09: { pos: [-11.4, 0, -10.0], rotY: Math.PI / 2, side: "left", hallZ: -3.5 },
  S10: { pos: [-11.4, 0, -12.2], rotY: Math.PI / 2, side: "left", hallZ: -3.5 },

  // ROOM 2 (Right Front · z = -10): Texas Civil Prep & Law Library Wing — Civil Prep Desk (S01-S02) + Case Binder (S04) + Wall Clock & Calendar (S03) + Rule Bookshelves (S05) + 42-PDF/Drafting Table (S06) + Fee Scale (S07)
  S01: { pos: [14.2, 0, -10.0], rotY: -Math.PI / 2, side: "right", hallZ: -3.5 },
  S02: { pos: [10.8, 0, -7.2], rotY: -Math.PI / 2, side: "right", hallZ: -3.5 },
  S03: { pos: [15.82, 0, -7.2], rotY: -Math.PI / 2, side: "right", hallZ: -3.5 },
  S04: { pos: [10.8, 0, -5.85], rotY: -Math.PI / 2, side: "right", hallZ: -3.5 },
  S05: { pos: [14.5, 0, -13.0], rotY: -Math.PI / 2, side: "right", hallZ: -3.5 },
  S06: { pos: [10.6, 0, -11.3], rotY: -Math.PI / 2, side: "right", hallZ: -3.5 },
  S07: { pos: [10.6, 0, -14.1], rotY: -Math.PI / 2, side: "right", hallZ: -3.5 },

  // ROOM 3 (Far End Archway): The Grand Courtroom — Discovery (S11), Mediation/MSJ (S12), Trial Prep (S13), Trial Floor (S14), Appeals (S15)
  S11: { pos: [-3.4, 0, -39.2], rotY: 0, side: "end", hallZ: -26.5 },
  S12: { pos: [3.4, 0, -39.2], rotY: 0, side: "end", hallZ: -26.5 },
  S13: { pos: [-2.6, 0, -41.5], rotY: 0, side: "end", hallZ: -26.5 },
  S14: { pos: [0.0, 0, -42.2], rotY: 0, side: "end", hallZ: -26.5 },
  S15: { pos: [2.8, 0, -41.8], rotY: 0, side: "end", hallZ: -26.5 },
};

const SIDE_ROOMS: { id: "R1" | "R2"; side: "left" | "right"; z: number; woodFloor?: boolean; wallColor: string; trimColor: string }[] = [
  { id: "R1", side: "left", z: -10, wallColor: "#ece3d3", trimColor: "#5a3d24" },
  { id: "R2", side: "right", z: -10, woodFloor: true, wallColor: "#dfd3be", trimColor: "#462a16" },
];

function StationObject({ s, onOpen }: { s: Station; onOpen: () => void }) {
  const { caseData, viewing, view, clockBadge, clockTone, vaultBadge, draftBadge, feeBadge, clerkBadge, serviceBadge, appealBadge } = useUi();
  const status = statusOf(caseData, s.id);
  const [hovered, setHovered] = useState(false);
  const p = PLACEMENTS[s.id];

  const select = () => {
    view(s.id);
    onOpen();
  };

  return (
    <group
      position={p.pos}
      rotation={[0, p.rotY, 0]}
      scale={p.scale ?? 1}
      onClick={(e) => {
        e.stopPropagation();
        select();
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
      <StationMesh id={s.id} status={status} hovered={hovered || viewing === s.id} />
      {s.id === "S03" && clockBadge ? (
        <Html position={[0, 2.75, -0.2]} center distanceFactor={11} zIndexRange={[10, 0]}>
          <div className={"clock-badge clock-badge-" + clockTone}>⏰ {clockBadge}</div>
        </Html>
      ) : null}
      {s.id === "S04" && vaultBadge ? (
        <Html position={[0, 2.45, -0.2]} center distanceFactor={11} zIndexRange={[10, 0]}>
          <div className="vault-badge">💻 {vaultBadge}</div>
        </Html>
      ) : null}
      {s.id === "S06" && draftBadge ? (
        <Html position={[0, 2.35, 0]} center distanceFactor={11} zIndexRange={[10, 0]}>
          <div className="draft-badge">📄 {draftBadge}</div>
        </Html>
      ) : null}
      {s.id === "S07" && feeBadge ? (
        <Html position={[0, 2.25, 0]} center distanceFactor={11} zIndexRange={[10, 0]}>
          <div className="fee-badge">⚖️ {feeBadge}</div>
        </Html>
      ) : null}
      {s.id === "S08" && clerkBadge ? (
        <Html position={[0, 2.65, 0]} center distanceFactor={11} zIndexRange={[10, 0]}>
          <div className="vault-badge">🏛️ {clerkBadge}</div>
        </Html>
      ) : null}
      {s.id === "S09" && serviceBadge ? (
        <Html position={[0, 2.65, 0]} center distanceFactor={11} zIndexRange={[10, 0]}>
          <div className="draft-badge">📬 {serviceBadge}</div>
        </Html>
      ) : null}
      {s.id === "S15" && appealBadge ? (
        <Html position={[0, 2.75, -0.7]} center distanceFactor={11} zIndexRange={[10, 0]}>
          <div className="clock-badge">⚖️ {appealBadge}</div>
        </Html>
      ) : null}
      {s.id !== "S01" ? (
        <Html position={[0, 0.08, 1.55]} center distanceFactor={10} zIndexRange={[10, 0]}>
          <div className={"tag tag-" + status + (viewing === s.id ? " tag-sel" : "")} onClick={select}>
            <b>{s.n}</b> {s.stage}
          </div>
        </Html>
      ) : null}
    </group>
  );
}

/** Iconic Side Room branching off the Grand Marble Hall with brass plaque, lantern & full interior. */
function HomeRoom({
  cfg,
  tex,
  inLobby: _inLobby,
  onEnterRoomId,
  onOpenStation,
  onOpenOrientation,
  onOpenKiosk,
  onOpenGuide,
  onLaunchTrack,
}: {
  cfg: (typeof SIDE_ROOMS)[number];
  tex: HallTextures;
  inLobby: boolean;
  onEnterRoomId: (roomId: CourthouseRoom["id"]) => void;
  onOpenStation: (stationId: string) => void;
  onOpenOrientation?: () => void;
  onOpenKiosk?: () => void;
  onOpenGuide?: () => void;
  onLaunchTrack?: (role: "plaintiff" | "defendant") => void;
}) {
  const [hovered, setHovered] = useState(false);
  const room = COURTHOUSE_ROOMS.find((x) => x.id === cfg.id)!;
  const idx = COURTHOUSE_ROOMS.indexOf(room);
  const sign = cfg.side === "left" ? -1 : 1;
  const cx = sign * 10.6;
  const roomW = 11.2;
  const roomD = 12.6;
  const doorX = sign * 5.0;

  return (
    <group>
      <mesh position={[cx, 0, cfg.z]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[roomW, roomD]} />
        {cfg.woodFloor ? (
          <meshStandardMaterial
            map={tex.walnut}
            bumpMap={tex.walnutBump}
            bumpScale={0.015}
            roughnessMap={tex.walnutRoughness}
            roughness={0.32}
            metalness={0.05}
            envMapIntensity={1.25}
          />
        ) : (
          <meshStandardMaterial
            map={tex.marble}
            bumpMap={tex.marbleBump}
            bumpScale={0.014}
            roughnessMap={tex.marbleRoughness}
            color={cfg.wallColor}
            roughness={0.18}
            metalness={0.06}
            envMapIntensity={1.35}
          />
        )}
      </mesh>
      <mesh position={[cx, 5.4, cfg.z]} rotation={[Math.PI / 2, 0, 0]}>
        <planeGeometry args={[roomW, roomD]} />
        <meshStandardMaterial map={tex.coffered} color="#ebe3d4" roughness={0.82} />
      </mesh>
      <mesh position={[sign * 16.1, 2.7, cfg.z]} receiveShadow>
        <boxGeometry args={[0.3, 5.4, roomD]} />
        <meshStandardMaterial map={tex.limestone} color={cfg.wallColor} roughness={0.82} />
      </mesh>
      <mesh position={[sign * 15.9, 0.65, cfg.z]}>
        <boxGeometry args={[0.1, 1.3, roomD - 0.2]} />
        <meshStandardMaterial color={cfg.trimColor} roughness={0.55} />
      </mesh>
      <mesh position={[sign * 15.88, 5.26, cfg.z]}>
        <boxGeometry args={[0.16, 0.24, roomD - 0.1]} />
        <meshStandardMaterial color="#4a2e19" roughness={0.5} />
      </mesh>
      {[-roomD / 2, roomD / 2].map((dz) => (
        <group key={dz}>
          <mesh position={[cx, 2.7, cfg.z + dz]}>
            <boxGeometry args={[roomW, 5.4, 0.24]} />
            <meshStandardMaterial map={tex.limestone} color={cfg.wallColor} roughness={0.85} />
          </mesh>
          <mesh position={[cx, 0.65, cfg.z + dz + (dz < 0 ? 0.14 : -0.14)]}>
            <boxGeometry args={[roomW - 0.2, 1.3, 0.08]} />
            <meshStandardMaterial color={cfg.trimColor} roughness={0.55} />
          </mesh>
          <mesh position={[cx, 5.26, cfg.z + dz + (dz < 0 ? 0.16 : -0.16)]}>
            <boxGeometry args={[roomW - 0.1, 0.24, 0.14]} />
            <meshStandardMaterial color="#4a2e19" roughness={0.5} />
          </mesh>
        </group>
      ))}

      <SideWingFurniture
        roomId={cfg.id}
        cx={cx}
        z={cfg.z}
        side={cfg.side}
        tex={tex}
        onOpenStation={onOpenStation}
        onOpenOrientation={onOpenOrientation}
        onOpenKiosk={onOpenKiosk}
        onOpenGuide={onOpenGuide}
        onLaunchTrack={onLaunchTrack}
      />
      <pointLight position={[cx, 4.4, cfg.z]} intensity={11} distance={16} decay={2} color="#fff1d6" />

      {/* Arched Doorway Frame Facing the Grand Hall */}
      <group
        position={[doorX, 0, cfg.z]}
        onClick={(e) => {
          e.stopPropagation();
          onEnterRoomId(cfg.id);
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
        {[-2.35, 2.35].map((dz) => (
          <mesh key={dz} position={[0, 2.0, dz]} castShadow>
            <boxGeometry args={[0.38, 4.0, 0.34]} />
            <meshStandardMaterial color="#4a2e19" roughness={0.5} />
          </mesh>
        ))}
        <mesh position={[0, 4.18, 0]} castShadow>
          <boxGeometry args={[0.46, 0.42, 5.2]} />
          <meshStandardMaterial color="#4a2e19" roughness={0.48} />
        </mesh>
        {/* Classic Brass Lintel Trim (No Glow) */}
        <mesh position={[-sign * 0.24, 4.18, 0]}>
          <boxGeometry args={[0.04, 0.14, 4.9]} />
          <meshStandardMaterial color={STATUS_COLOR_FALLBACK} metalness={0.82} roughness={0.28} />
        </mesh>
        {/* Flat Docket Wall Plaque Beside Door at Eye Level */}
        <DocketWallPlaque
          position={[-sign * 0.24, 1.65, 3.15]}
          rotation={[0, sign > 0 ? -Math.PI / 2 : Math.PI / 2, 0]}
          kicker={`ROOM ${idx + 1}`}
          title={room.name}
          sub={cfg.id === "R1" ? "eFile · Citations · Service" : "Intake · Vault · Law Library"}
          hovered={hovered}
        />
      </group>
    </group>
  );
}

/** Grand Texas Courthouse Hallway + Entry Lobby + 4 Iconic Homes. */
function GrandHallArchitecture({
  tex,
  inLobby: _inLobby,
  onEnterRoomId,
  onOpenStation,
  onOpenOrientation,
  onOpenKiosk,
  onOpenGuide,
  onLaunchTrack,
}: {
  tex: HallTextures;
  inLobby: boolean;
  onEnterRoomId: (roomId: CourthouseRoom["id"]) => void;
  onOpenStation: (stationId: string) => void;
  onOpenOrientation?: () => void;
  onOpenKiosk?: () => void;
  onOpenGuide?: () => void;
  onLaunchTrack?: (role: "plaintiff" | "defendant") => void;
}) {
  const [r3Hovered, setR3Hovered] = useState(false);

  return (
    <group>
      {/* Grand Marble Corridor & Entry Lobby Floor (z = +16 down to -34) */}
      <mesh position={[0, 0, -9]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[10.2, 50]} />
        <meshStandardMaterial
          map={tex.marble}
          bumpMap={tex.marbleBump}
          bumpScale={0.016}
          roughnessMap={tex.marbleRoughness}
          roughness={0.16}
          metalness={0.08}
          envMapIntensity={1.4}
        />
      </mesh>
      {/* Deep-Navy & Gold Courthouse Runner Carpet */}
      <mesh position={[0, 0.012, -14]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[3.3, 38]} />
        <meshStandardMaterial map={tex.runner} roughness={0.85} />
      </mesh>

      {/* Coffered Hall & Lobby Ceiling + Skylight Panels */}
      <mesh position={[0, 6.2, -9]} rotation={[Math.PI / 2, 0, 0]}>
        <planeGeometry args={[10.4, 50]} />
        <meshStandardMaterial map={tex.coffered} color="#ebe3d4" roughness={0.82} />
      </mesh>
      {[-28, -18, -8, 2, 11].map((z) => (
        <group key={z}>
          <mesh position={[0, 5.95, z]}>
            <boxGeometry args={[10.2, 0.45, 0.48]} />
            <meshStandardMaterial map={tex.walnut} roughnessMap={tex.walnutRoughness} color="#5e391f" roughness={0.4} envMapIntensity={1.2} />
          </mesh>
          <mesh position={[0, 6.14, z - 5]} rotation={[Math.PI / 2, 0, 0]}>
            <planeGeometry args={[4.4, 5.2]} />
            <meshStandardMaterial color="#fff9eb" emissive="#fff0c8" emissiveIntensity={0.9} />
          </mesh>
        </group>
      ))}

      {/* Classical Veined Marble Columns with Pedestal Bases, Molded Capitals & Warm Brass Sconces */}
      {[-32, -17.5, -3.5, 9.5].map((z) =>
        [-4.85, 4.85].map((x) => (
          <group key={`${z}-${x}`} position={[x, 0, z]}>
            <mesh position={[0, 0.22, 0]} castShadow receiveShadow>
              <boxGeometry args={[0.76, 0.44, 0.76]} />
              <meshStandardMaterial map={tex.marble} roughnessMap={tex.marbleRoughness} color="#e8dfd0" roughness={0.25} envMapIntensity={1.25} />
            </mesh>
            <mesh position={[0, 3.05, 0]} castShadow receiveShadow>
              <cylinderGeometry args={[0.26, 0.31, 5.5, 24]} />
              <meshStandardMaterial map={tex.marble} roughnessMap={tex.marbleRoughness} color="#f5efe4" roughness={0.22} metalness={0.05} envMapIntensity={1.35} />
            </mesh>
            <mesh position={[0, 5.92, 0]}>
              <boxGeometry args={[0.74, 0.26, 0.74]} />
              <meshStandardMaterial color="#d4a843" metalness={0.86} roughness={0.2} envMapIntensity={1.4} />
            </mesh>
            <mesh position={[x < 0 ? 0.34 : -0.34, 3.3, 0]}>
              <sphereGeometry args={[0.14, 16, 16]} />
              <meshStandardMaterial color="#ffe8b0" emissive="#ffcb66" emissiveIntensity={1.35} />
            </mesh>
          </group>
        )),
      )}

      {/* Corridor Wall Segments & Right-Mid Decorative Texas Courthouse Gallery Wall (opposite Clerk's Office) */}
      {[9.5, -3.5, -17.5, -31.5].map((z) =>
        [-5.05, 5.05].map((x) => (
          <group key={`w-${z}-${x}`} position={[x, 0, z]}>
            <mesh position={[0, 3.1, 0]}>
              <boxGeometry args={[0.24, 6.2, 2.8]} />
              <meshStandardMaterial map={tex.limestone} roughness={0.85} />
            </mesh>
            <mesh position={[x < 0 ? 0.14 : -0.14, 0.65, 0]}>
              <boxGeometry args={[0.08, 1.3, 2.8]} />
              <meshStandardMaterial color="#4e301a" roughness={0.55} />
            </mesh>
          </group>
        )),
      )}
      {/* Mid-Hall Limestone Gallery Walls (z = -24.5) on both Left & Right leading to The Courtroom */}
      {[-5.05, 5.05].map((gx) => (
        <group key={`gal-${gx}`} position={[gx, 0, -24.5]}>
          <mesh position={[0, 3.1, 0]}>
            <boxGeometry args={[0.24, 6.2, 12.6]} />
            <meshStandardMaterial map={tex.limestone} roughness={0.85} />
          </mesh>
          <mesh position={[gx < 0 ? 0.14 : -0.14, 0.65, 0]}>
            <boxGeometry args={[0.08, 1.3, 12.6]} />
            <meshStandardMaterial color="#4e301a" roughness={0.55} />
          </mesh>
        </group>
      ))}

      {/* Entry Lobby Back & Side Walls */}
      <mesh position={[0, 3.1, 16.0]}>
        <boxGeometry args={[10.4, 6.2, 0.3]} />
        <meshStandardMaterial map={tex.limestone} roughness={0.85} />
      </mesh>
      {[-5.05, 5.05].map((x) => (
        <mesh key={`lobby-${x}`} position={[x, 3.1, 11.5]}>
          <boxGeometry args={[0.24, 6.2, 9.2]} />
          <meshStandardMaterial map={tex.limestone} roughness={0.85} />
        </mesh>
      ))}
      <Html position={[0, 4.9, 6.8]} center distanceFactor={13} zIndexRange={[6, 0]}>
        <div className="wing-sign">GRAND TEXAS COURTHOUSE · CIVIL WING · CLERK&apos;S WINDOW · TRAFFIC WINDOW</div>
      </Html>

      {/* 2 Side Rooms: R1 Clerk's Office (Left) & R2 Combined Workspace & Library (Right) */}
      {SIDE_ROOMS.map((cfg) => (
        <HomeRoom
          key={cfg.id}
          cfg={cfg}
          tex={tex}
          inLobby={_inLobby}
          onEnterRoomId={onEnterRoomId}
          onOpenStation={onOpenStation}
          onOpenOrientation={onOpenOrientation}
          onOpenKiosk={onOpenKiosk}
          onOpenGuide={onOpenGuide}
          onLaunchTrack={onLaunchTrack}
        />
      ))}

      {/* Far-End Focal Point: ROOM 3 — THE GRAND COURTROOM (z = -34 to -48) */}
      <group
        onClick={(e) => {
          e.stopPropagation();
          onEnterRoomId("R3");
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          setR3Hovered(true);
          document.body.style.cursor = "pointer";
        }}
        onPointerOut={() => {
          setR3Hovered(false);
          document.body.style.cursor = "auto";
        }}
      >
        {[-3.4, 3.4].map((x) => (
          <mesh key={x} position={[x, 2.4, -34]} castShadow>
            <boxGeometry args={[0.6, 4.8, 0.5]} />
            <meshStandardMaterial color="#3f2412" roughness={0.48} />
          </mesh>
        ))}
        <mesh position={[0, 5.0, -34]} castShadow>
          <boxGeometry args={[7.6, 0.65, 0.6]} />
          <meshStandardMaterial color="#3f2412" roughness={0.48} />
        </mesh>
        {/* Flat Docket Wall Plaque Beside Courtroom Entrance at Eye Level */}
        <DocketWallPlaque
          position={[-4.25, 1.68, -33.68]}
          rotation={[0, 0, 0]}
          kicker="ROOM 3"
          title="THE COURTROOM"
          sub="Discovery · Trial · Appeals"
          hovered={r3Hovered}
        />

        <mesh position={[0, 0, -41]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
          <planeGeometry args={[14, 14]} />
          <meshStandardMaterial
            map={tex.walnut}
            bumpMap={tex.walnutBump}
            bumpScale={0.016}
            roughnessMap={tex.walnutRoughness}
            roughness={0.3}
            metalness={0.05}
            envMapIntensity={1.28}
          />
        </mesh>
        <mesh position={[0, 6.2, -41]} rotation={[Math.PI / 2, 0, 0]}>
          <planeGeometry args={[14, 14]} />
          <meshStandardMaterial map={tex.coffered} color="#e6ddcc" roughness={0.82} />
        </mesh>
        <mesh position={[0, 3.1, -48]}>
          <boxGeometry args={[14, 6.2, 0.3]} />
          <meshStandardMaterial map={tex.walnut} roughnessMap={tex.walnutRoughness} color="#6b4223" roughness={0.38} envMapIntensity={1.15} />
        </mesh>
        {[-7, 7].map((x) => (
          <mesh key={x} position={[x, 3.1, -41]}>
            <boxGeometry args={[0.3, 6.2, 14]} />
            <meshStandardMaterial map={tex.limestone} color="#dfd2bc" roughness={0.85} />
          </mesh>
        ))}
        <pointLight position={[0, 5.0, -41]} intensity={14} distance={20} decay={2} color="#ffefc8" />
        <GrandCourtroomInterior tex={tex} />
      </group>
    </group>
  );
}

/** Eye-level camera rig gliding smoothly between the Grand Marble Hall and inside each of the 4 Homes. */
function CameraRig({ hallView, panelOpen, focusScreen }: { hallView: boolean; panelOpen: boolean; focusScreen?: boolean }) {
  const viewing = useUi((s) => s.viewing);
  const { camera } = useThree();
  const controls = useThree((s) => s.controls) as unknown as {
    target: THREE.Vector3;
    minAzimuthAngle: number;
    maxAzimuthAngle: number;
    update: () => void;
  } | null;
  const active = useRef(true);
  const goal = useRef({ pos: new THREE.Vector3(), target: new THREE.Vector3(), az: 0 });

  useEffect(() => {
    const p = PLACEMENTS[viewing] ?? PLACEMENTS.S01;
    const shift = panelOpen ? 1.45 : 0;
    const EYE_Y = 1.68; // True human standing eye level (~5'6")
    let baseAz = 0;
    if (focusScreen) {
      // Crisp front-on introduction of Room 2's back-wall Projection Screen before expanding to full screen
      goal.current.pos.set(10.6, 2.35, -12.6);
      goal.current.target.set(15.85, 2.75, -12.6);
      baseAz = -Math.PI / 2;
    } else if (hallView) {
      // Standing at true eye level in the Grand Marble Hall looking straight down toward the Courtroom
      const z = Math.min(4.8, Math.max(-24, p.hallZ));
      goal.current.pos.set(0, EYE_Y, z);
      goal.current.target.set(0, 1.72, z - 18);
      baseAz = 0;
    } else if (p.side === "left") {
      // Center Room 1 (Clerk's Office at z=-10) at eye level facing the Marble Counter & Rear Petition / Blank Pegboard / Answer Wall
      goal.current.pos.set(-6.2, EYE_Y, -10.0 - shift);
      goal.current.target.set(-13.8, 1.85, -10.0 - shift);
      baseAz = Math.PI / 2;
    } else if (p.side === "right") {
      // Center Room 2 (Combined User Workspace & Law Library at z=-10) at eye level
      goal.current.pos.set(6.2, EYE_Y, -10.0 + shift);
      goal.current.target.set(13.2, 1.58, -10.0 + shift);
      baseAz = -Math.PI / 2;
    } else {
      // Standing eye level in the Grand Courtroom well facing the Judge's Bench, Texas Seal & Flags
      goal.current.pos.set(0 + shift, EYE_Y, -35.8);
      goal.current.target.set(0 + shift, 1.65, -45.5);
      baseAz = 0;
    }
    goal.current.az = baseAz;
    if (controls) {
      controls.minAzimuthAngle = -Infinity;
      controls.maxAzimuthAngle = Infinity;
    }
    active.current = true;
  }, [viewing, hallView, panelOpen, focusScreen, controls]);

  useFrame((_state, delta) => {
    if (!active.current) return;
    const t = 1 - Math.exp(-5.5 * Math.min(delta, 0.1));
    camera.position.lerp(goal.current.pos, t);
    if (controls) {
      controls.target.lerp(goal.current.target, t);
      controls.update();
    } else {
      camera.lookAt(goal.current.target);
    }
    if (camera.position.distanceTo(goal.current.pos) < 0.06) {
      active.current = false;
      if (controls) {
        controls.minAzimuthAngle = goal.current.az - 0.48;
        controls.maxAzimuthAngle = goal.current.az + 0.48;
        controls.update();
      }
    }
  });
  return null;
}

export function Courthouse({
  overview: hallView,
  panelOpen,
  focusScreen,
  backdropOnly = false,
  onOpenPanel,
  onEnterRoom,
  onOpenOrientation,
  onOpenKiosk,
  onOpenGuide,
  onOpenTrafficWindow,
  onOpenLockedWing,
  familyEnabled = false,
  criminalEnabled = false,
  evictionEnabled = false,
  onLaunchTrack,
}: {
  overview: boolean;
  panelOpen: boolean;
  focusScreen?: boolean;
  backdropOnly?: boolean;
  onOpenPanel: () => void;
  onEnterRoom?: () => void;
  onOpenOrientation?: () => void;
  onOpenKiosk?: () => void;
  onOpenGuide?: () => void;
  onOpenTrafficWindow?: () => void;
  onOpenLockedWing?: (wingId: "family" | "criminal" | "eviction" | "probate") => void;
  familyEnabled?: boolean;
  criminalEnabled?: boolean;
  evictionEnabled?: boolean;
  onLaunchTrack?: (role: "plaintiff" | "defendant") => void;
}) {
  const { caseData, view, viewing } = useUi();
  const [hoveredDoor, setHoveredDoor] = useState<string | null>(null);
  const inLobby = viewing === "S01" && !hallView;
  const tex = useMemo(() => createHallTextures(), []);

  const enterRoomId = (roomId: CourthouseRoom["id"]) => {
    if (backdropOnly) return;
    const list = stationsInRoom(roomId);
    const nonIntake = roomId === "R2" ? list.filter((s) => s.id !== "S01" && s.id !== "S02") : list;
    const pool = nonIntake.length ? nonIntake : list;
    const target =
      pool.find((s) => statusOf(caseData, s.id) === "current") ??
      (roomId === "R2" ? pool.find((s) => s.id === "S05") : undefined) ??
      pool[0];
    if (target) {
      view(target.id);
      onEnterRoom?.();
    }
  };

  const openStation = (stationId: string) => {
    if (backdropOnly) return;
    view(stationId);
    onEnterRoom?.();
    onOpenPanel();
  };

  return (
    <Canvas
      shadows
      dpr={[1, 2]}
      gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.06 }}
      camera={{ position: [0, 1.68, 10.2], fov: 60 }}
    >
      <color attach="background" args={["#151922"]} />
      <fog attach="fog" args={["#151922", 38, 76]} />

      {/* High-resolution procedural HDR studio reflection rig for realistic brass, marble & walnut speculars */}
      <Environment resolution={512} frames={1}>
        <Lightformer intensity={2.45} color="#fff3da" position={[0, 8, 4]} scale={[18, 12, 1]} rotation={[Math.PI / 2, 0, 0]} />
        <Lightformer intensity={2.1} color="#ffeec4" position={[0, 8, -20]} scale={[14, 16, 1]} rotation={[Math.PI / 2, 0, 0]} />
        <Lightformer intensity={1.5} color="#ffe4b5" position={[-12, 4, -10]} scale={[8, 6, 1]} rotation={[0, Math.PI / 2, 0]} />
        <Lightformer intensity={1.5} color="#ffe4b5" position={[12, 4, -10]} scale={[8, 6, 1]} rotation={[0, -Math.PI / 2, 0]} />
        <Lightformer intensity={1.1} color="#bfd8ff" position={[0, 6, -36]} scale={[14, 6, 1]} />
      </Environment>

      {/* Soft grounded ambient occlusion contact shadows across the Grand Hall & Chambers */}
      <ContactShadows position={[0, 0.006, -15]} opacity={0.42} scale={60} blur={2.2} far={5.5} resolution={512} frames={1} color="#1a120b" />

      <ambientLight intensity={0.34} color="#fff5e4" />
      <hemisphereLight args={["#fff4dc", "#2d241b", 0.68]} />
      <directionalLight position={[6, 18, 12]} intensity={1.1} color="#ffefc8" castShadow shadow-mapSize-width={1024} shadow-mapSize-height={1024} />
      {[11, 4, -10, -24].map((z) => (
        <pointLight key={z} position={[0, 4.9, z]} intensity={11} distance={22} decay={2} color="#ffebb8" />
      ))}
      {/* Warm architectural pools inside Clerk's Office (R1) & Workspace/Library (R2) */}
      <pointLight position={[-12.2, 4.1, -10]} intensity={12} distance={16} decay={2} color="#ffebc2" />
      <pointLight position={[12.2, 4.1, -10]} intensity={12} distance={16} decay={2} color="#ffebc2" />
      <ContactShadows position={[0, 0.015, -14]} opacity={0.38} scale={44} blur={2.1} far={8} resolution={256} color="#090c12" />

      <GrandHallArchitecture
        tex={tex}
        inLobby={inLobby}
        onEnterRoomId={enterRoomId}
        onOpenStation={openStation}
        onOpenOrientation={onOpenOrientation}
        onOpenKiosk={onOpenKiosk}
        onOpenGuide={onOpenGuide}
        onLaunchTrack={onLaunchTrack}
      />

      {/* LEFT END OF HALL WALK-UP WINDOW: Home of the Free City Ticket Resolution (keeps center runner clear to Courtroom) */}
      <group
        position={[-4.65, 0, -29.2]}
        rotation={[0, Math.PI / 2, 0]}
        onClick={(e) => {
          e.stopPropagation();
          onOpenTrafficWindow?.();
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          setHoveredDoor("ticket");
          document.body.style.cursor = "pointer";
        }}
        onPointerOut={() => {
          setHoveredDoor((cur) => (cur === "ticket" ? null : cur));
          document.body.style.cursor = "auto";
        }}
      >
        {/* Walnut Walk-Up Booth Base */}
        <mesh position={[0, 0.56, 0.18]} castShadow>
          <boxGeometry args={[2.9, 1.12, 0.72]} />
          <meshStandardMaterial color="#4a2c17" roughness={0.48} />
        </mesh>
        {/* Marble Walk-Up Counter Ledge */}
        <mesh position={[0, 1.16, 0.28]} castShadow>
          <boxGeometry args={[3.15, 0.1, 0.92]} />
          <meshStandardMaterial color="#ebe4d6" roughness={0.3} />
        </mesh>
        {/* Walnut Corner Pillars + Brass Canopy */}
        <mesh position={[-1.34, 2.02, 0.24]}>
          <boxGeometry args={[0.2, 1.72, 0.22]} />
          <meshStandardMaterial color="#4a2c17" roughness={0.46} />
        </mesh>
        <mesh position={[1.34, 2.02, 0.24]}>
          <boxGeometry args={[0.2, 1.72, 0.22]} />
          <meshStandardMaterial color="#4a2c17" roughness={0.46} />
        </mesh>
        <mesh position={[0, 2.94, 0.24]}>
          <boxGeometry args={[3.2, 0.2, 0.78]} />
          <meshStandardMaterial color="#d4a843" metalness={0.86} roughness={0.22} />
        </mesh>
        {/* Illuminated Service Window Backing */}
        <mesh position={[0, 2.02, 0.18]}>
          <planeGeometry args={[2.48, 1.62]} />
          <meshStandardMaterial color="#0f2537" emissive="#154259" emissiveIntensity={0.62} roughness={0.25} />
        </mesh>
        {/* Classic Brass Teller Window Bars */}
        {[-0.86, -0.43, 0, 0.43, 0.86].map((bx) => (
          <mesh key={bx} position={[bx, 2.02, 0.26]}>
            <cylinderGeometry args={[0.02, 0.02, 1.58, 10]} />
            <meshStandardMaterial color="#e8c46b" metalness={0.88} roughness={0.2} />
          </mesh>
        ))}
        {/* Flat Docket Wall Plaque Beside Walk-Up Ticket Window at Eye Level */}
        <DocketWallPlaque
          position={[2.05, 1.65, 0.14]}
          rotation={[0, 0, 0]}
          kicker="WALK-UP WINDOW"
          title="CITY TICKETS"
          sub="CCP Ch. 45A · $0 Roadmap"
          hovered={hoveredDoor === "ticket"}
        />
      </group>

      {/* OPEN TEXAS CIVIL COURT WING PORTAL (Right Mid-Hall — Replaces Former Mediation Gate) */}
      <group
        position={[4.88, 0, -24.4]}
        rotation={[0, -Math.PI / 2, 0]}
        onClick={(e) => {
          e.stopPropagation();
          enterRoomId("R2");
          onOpenKiosk?.();
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          setHoveredDoor("civil");
          document.body.style.cursor = "pointer";
        }}
        onPointerOut={() => {
          setHoveredDoor((cur) => (cur === "civil" ? null : cur));
          document.body.style.cursor = "auto";
        }}
      >
        {/* Open Walnut & Brass Architectural Portal */}
        {[-1.25, 1.25].map((px) => (
          <mesh key={px} position={[px, 1.7, 0.08]} castShadow>
            <boxGeometry args={[0.26, 3.4, 0.24]} />
            <meshStandardMaterial map={tex.walnut} roughnessMap={tex.walnutRoughness} color="#6b4223" roughness={0.35} />
          </mesh>
        ))}
        <mesh position={[0, 3.45, 0.14]}>
          <boxGeometry args={[2.95, 0.22, 0.32]} />
          <meshStandardMaterial color="#d4a843" metalness={0.88} roughness={0.2} />
        </mesh>
        {/* Subtle Recessed Interior Backdrop (No Neon Glow) */}
        <mesh position={[0, 1.65, 0.03]}>
          <planeGeometry args={[2.24, 3.24]} />
          <meshStandardMaterial color="#1a2636" roughness={0.6} />
        </mesh>
        {/* Flat Docket Wall Plaque Beside Civil Door at Eye Level */}
        <DocketWallPlaque
          position={[-1.92, 1.65, 0.08]}
          rotation={[0, 0, 0]}
          kicker="CIVIL WING"
          title="CIVIL COURT"
          sub="JP · County · District · Ch. 25A"
          hovered={hoveredDoor === "civil"}
        />
      </group>

      {/* LOCKED FUTURE SUBJECT-MATTER WINGS (Family, Probate, Criminal) */}
      {(
        [
          {
      id: "family" as const,
      x: -4.88,
      z: -20.2,
      rotY: Math.PI / 2,
      title: familyEnabled ? "👨‍👩‍👧 FAMILY & CUSTODY" : "🔒 FAMILY & CUSTODY",
      sub: familyEnabled ? "Divorce · SAPCR · TRO · LIVE →" : "Divorce · SAPCR · Opening Next",
    },
          {
            id: "criminal" as const,
            x: 4.88,
            z: -20.2,
            rotY: -Math.PI / 2,
            title: criminalEnabled ? "⚖️ CRIMINAL & SEALING" : "🔒 CRIMINAL WING",
            sub: criminalEnabled ? "Expunction · Nondisclosure · LIVE →" : "Expunction · Defense Prep · Soon",
          },
          ...(evictionEnabled
            ? [
                {
                  id: "eviction" as const,
                  x: -4.88,
                  z: -24.4,
                  rotY: Math.PI / 2,
                  title: "🏠 HOUSING & EVICTIONS",
                  sub: "Landlord · Tenant · 5-Day Appeal · LIVE →",
                },
              ]
            : []),
        ]
      ).map((wing) => {
        const isLiveWing =
          (wing.id === "family" && familyEnabled) ||
          (wing.id === "criminal" && criminalEnabled) ||
          (wing.id === "eviction" && evictionEnabled);
        return (
        <group
          key={wing.id}
          position={[wing.x, 0, wing.z]}
          rotation={[0, wing.rotY, 0]}
          onClick={(e) => {
            e.stopPropagation();
            onOpenLockedWing?.(wing.id);
          }}
          onPointerOver={(e) => {
            e.stopPropagation();
            setHoveredDoor(wing.id);
            document.body.style.cursor = "pointer";
          }}
          onPointerOut={() => {
            setHoveredDoor((cur) => (cur === wing.id ? null : cur));
            document.body.style.cursor = "auto";
          }}
        >
          {/* Recessed Walnut Double-Door Frame */}
          <mesh position={[0, 1.65, 0.06]}>
            <boxGeometry args={[2.55, 3.3, 0.14]} />
            <meshStandardMaterial color="#3b2313" roughness={0.5} />
          </mesh>
          {/* Brass Archway Cornice */}
          <mesh position={[0, 3.38, 0.14]}>
            <boxGeometry args={[2.8, 0.18, 0.28]} />
            <meshStandardMaterial color={isLiveWing ? "#10b981" : "#d4a843"} metalness={0.82} roughness={0.22} />
          </mesh>
          {/* Locked Gate Bars & Stanchion Rope (hidden once wing is LIVE) */}
          {!isLiveWing ? (
            <>
              {[-0.9, -0.45, 0, 0.45, 0.9].map((gx) => (
                <mesh key={gx} position={[gx, 1.6, 0.18]}>
                  <cylinderGeometry args={[0.025, 0.025, 3.05, 10]} />
                  <meshStandardMaterial color="#e8c46b" metalness={0.88} roughness={0.22} />
                </mesh>
              ))}
              <mesh position={[0, 1.55, 0.2]}>
                <boxGeometry args={[2.3, 0.1, 0.06]} />
                <meshStandardMaterial color="#d4a843" metalness={0.88} roughness={0.22} />
              </mesh>
              <mesh position={[-1.1, 0.45, 0.48]}>
                <cylinderGeometry args={[0.04, 0.05, 0.9, 10]} />
                <meshStandardMaterial color="#d4a843" metalness={0.86} roughness={0.2} />
              </mesh>
              <mesh position={[1.1, 0.45, 0.48]}>
                <cylinderGeometry args={[0.04, 0.05, 0.9, 10]} />
                <meshStandardMaterial color="#d4a843" metalness={0.86} roughness={0.2} />
              </mesh>
              <mesh position={[0, 0.78, 0.48]} rotation={[0, 0, Math.PI / 2]}>
                <cylinderGeometry args={[0.028, 0.028, 2.2, 10]} />
                <meshStandardMaterial color="#7f1d1d" roughness={0.8} />
              </mesh>
            </>
          ) : null}
          {/* Flat Docket Wall Plaque Beside Wing Door at Eye Level (Zero Glow, Zero HTML Pill) */}
          <DocketWallPlaque
            position={[wing.x < 0 ? 1.88 : -1.88, 1.65, 0.08]}
            rotation={[0, 0, 0]}
            kicker={wing.id === "family" ? "FAMILY WING" : wing.id === "eviction" ? "HOUSING WING" : "CRIMINAL WING"}
            title={wing.id === "family" ? "FAMILY COURT" : wing.id === "eviction" ? "EVICTIONS" : "CRIMINAL"}
            sub={
              wing.id === "family"
                ? "Divorce · SAPCR · TRO"
                : wing.id === "eviction"
                  ? "TRCP 510 · Landlord & Tenant"
                  : isLiveWing
                    ? "Expunction · Nondisclosure"
                    : "Coming Soon"
            }
            hovered={hoveredDoor === wing.id}
          />
        </group>
        );
      })}

      {MAP.stations
        .filter((s) => !["S01", "S05", "S06", "S07", "S08", "S09", "S10"].includes(s.id))
        .map((s) => (
          <StationObject
            key={s.id}
            s={s}
            onOpen={() => {
              onEnterRoom?.();
              onOpenPanel();
            }}
          />
        ))}

      <OrbitControls
        makeDefault
        enablePan={false}
        minPolarAngle={Math.PI / 2 - 0.14}
        maxPolarAngle={Math.PI / 2 + 0.08}
        minDistance={5.0}
        maxDistance={9.5}
        rotateSpeed={0.55}
        zoomSpeed={0.6}
      />
      <CameraRig hallView={hallView} panelOpen={panelOpen} focusScreen={focusScreen} />
    </Canvas>
  );
}
