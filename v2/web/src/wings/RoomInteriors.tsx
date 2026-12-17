/**
 * Exact v1-faithful architectural room interiors for the 4 Iconic Courthouse Homes off the Grand Marble Hall:
 * - R1: User Office (ONE Front-and-Center Executive Desk w/ PC Monitor + Left Case Binder + Wall Clock & Calendar behind; NO SAFE)
 * - R2: Law Library (4 Book-Lined Walnut Walls, Front Projection Screen, Center Reading Table w/ DRAFT & FINAL Notebooks, 2 Filing Cabinets for 42 PDFs & Side-by-Side Pre-Flight)
 * - R3: Clerk's Office (ONE Front-and-Center Marble Teller Counter, Left Stepped File Divider, Mounted Wall Pegboard above Desk, Brass Stanchions)
 * - R4: The Grand Courtroom (Elevated Judge's Bench, Texas Seal, U.S. & Texas Flags, Counsel Tables, Witness Stand, Tiered Jury Box, Bar Rail & Gallery Pews)
 */

import { Html } from "@react-three/drei";
import type { HallTextures } from "./textures";

const WALNUT = "#4a2c17";
const DARK_OAK = "#362011";
const OAK = "#7d532d";
const BRASS = "#d4a843";
const MARBLE = "#ebe4d6";
const LEATHER = "#233349";
const BURGUNDY = "#5e2129";
const GREEN_FELT = "#1f5a3e";

export function BrassChandelier({ position }: { position: [number, number, number] }) {
  return (
    <group position={position}>
      <mesh position={[0, 0.55, 0]}>
        <cylinderGeometry args={[0.16, 0.2, 0.08, 16]} />
        <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.22} />
      </mesh>
      <mesh position={[0, 0.2, 0]}>
        <cylinderGeometry args={[0.025, 0.025, 0.7, 10]} />
        <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.22} />
      </mesh>
      <mesh position={[0, -0.18, 0]}>
        <torusGeometry args={[0.38, 0.03, 10, 24]} />
        <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.22} />
      </mesh>
      <mesh position={[0, -0.22, 0]}>
        <sphereGeometry args={[0.24, 16, 16]} />
        <meshStandardMaterial color="#fff6df" emissive="#ffd98a" emissiveIntensity={1.35} roughness={0.2} />
      </mesh>
    </group>
  );
}

export function ArchedWindow({
  position,
  rotY = 0,
  sunbeam = false,
}: {
  position: [number, number, number];
  rotY?: number;
  sunbeam?: boolean;
}) {
  return (
    <group position={position} rotation={[0, rotY, 0]}>
      <mesh>
        <boxGeometry args={[1.68, 2.7, 0.12]} />
        <meshStandardMaterial color={DARK_OAK} roughness={0.45} />
      </mesh>
      <mesh position={[0, 0, 0.05]}>
        <planeGeometry args={[1.44, 2.46]} />
        <meshStandardMaterial color="#f6f9ff" emissive="#ffe9b8" emissiveIntensity={0.82} roughness={0.12} />
      </mesh>
      <mesh position={[0, 0, 0.07]}>
        <boxGeometry args={[0.07, 2.48, 0.04]} />
        <meshStandardMaterial color={DARK_OAK} roughness={0.45} />
      </mesh>
      {[-0.6, 0.2, 0.85].map((my) => (
        <mesh key={my} position={[0, my, 0.07]}>
          <boxGeometry args={[1.48, 0.06, 0.04]} />
          <meshStandardMaterial color={DARK_OAK} roughness={0.45} />
        </mesh>
      ))}
      <mesh position={[0, -1.38, 0.1]}>
        <boxGeometry args={[1.82, 0.1, 0.22]} />
        <meshStandardMaterial color={MARBLE} roughness={0.28} metalness={0.05} />
      </mesh>
      {/* Warm volumetric sunbeam streaming inward onto the courtroom floor */}
      {sunbeam ? (
        <mesh position={[0, -0.95, 2.45]} rotation={[-0.48, 0, 0]}>
          <coneGeometry args={[1.65, 5.4, 18, 1, true]} />
          <meshBasicMaterial color="#fff0c4" transparent opacity={0.065} depthWrite={false} side={2} />
        </mesh>
      ) : null}
    </group>
  );
}

/** Architectural room interiors for R1 (Clerk's Office: Intake, 2 Doors & Rear Petition Wall) and R2 (Combined User Workspace & Law Library). */
export function SideWingFurniture({
  roomId,
  cx,
  z,
  side,
  tex,
  onOpenStation,
  onOpenOrientation,
}: {
  roomId: "R1" | "R2";
  cx: number;
  z: number;
  side: "left" | "right";
  tex?: HallTextures;
  onOpenStation?: (stationId: string) => void;
  onOpenOrientation?: () => void;
  onOpenKiosk?: () => void;
  onOpenGuide?: () => void;
  onLaunchTrack?: (role: "plaintiff" | "defendant") => void;
}) {
  const sign = side === "left" ? -1 : 1;
  const backX = sign * 15.85;
  const inwardRot = side === "left" ? Math.PI / 2 : -Math.PI / 2;

  return (
    <group>
      <BrassChandelier position={[cx, 4.85, z]} />

      {/* Woven Courthouse Wool Area Rug with Double Gold Border */}
      <mesh position={[cx - sign * 0.4, 0.015, z]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[6.8, 9.4]} />
        <meshStandardMaterial map={tex?.carpet} color={roomId === "R2" ? BURGUNDY : "#21364e"} roughness={0.88} />
      </mesh>

      {/* R1: PURE CLERK'S OFFICE — Detailed Wide 3-Bay Architectural Clerk's Teller Window (Zero Kiosk!) */}
      {roomId === "R1" ? (
        <group>
          {/* Wide 7.4m Walnut Teller Base & Polished Calacatta Marble Bullnose Counter */}
          <mesh position={[cx + sign * 1.15, 0.56, z]} castShadow receiveShadow>
            <boxGeometry args={[1.55, 1.12, 7.4]} />
            <meshStandardMaterial
              map={tex?.walnut}
              bumpMap={tex?.walnutBump}
              bumpScale={0.012}
              roughnessMap={tex?.walnutRoughness}
              color="#7a4c2a"
              roughness={0.34}
              envMapIntensity={1.25}
            />
          </mesh>
          {/* Brass Kickplate along Base of Wide Clerk Counter */}
          <mesh position={[cx + sign * 0.36, 0.08, z]}>
            <boxGeometry args={[0.04, 0.16, 7.44]} />
            <meshStandardMaterial color={BRASS} metalness={0.88} roughness={0.2} />
          </mesh>
          <mesh position={[cx + sign * 1.15, 1.16, z]} castShadow receiveShadow>
            <boxGeometry args={[1.82, 0.11, 7.65]} />
            <meshStandardMaterial
              map={tex?.marble}
              bumpMap={tex?.marbleBump}
              bumpScale={0.01}
              roughnessMap={tex?.marbleRoughness}
              color={MARBLE}
              roughness={0.16}
              metalness={0.06}
              envMapIntensity={1.4}
            />
          </mesh>

          {/* Tall Architectural Walnut & Brushed-Brass Wide 3-Bay Teller Window Superstructure */}
          <group position={[cx + sign * 1.35, 1.22, z]} rotation={[0, inwardRot, 0]}>
            {/* Upper Molded Cornice Beam Spanning Full 7.5m Window */}
            <mesh position={[0, 1.98, 0]} castShadow>
              <boxGeometry args={[7.55, 0.24, 0.38]} />
              <meshStandardMaterial map={tex?.walnut} roughnessMap={tex?.walnutRoughness} color="#5e391f" roughness={0.35} />
            </mesh>
            <mesh position={[0, 1.88, 0.2]}>
              <boxGeometry args={[7.62, 0.08, 0.06]} />
              <meshStandardMaterial color={BRASS} metalness={0.9} roughness={0.18} />
            </mesh>
            {/* Overhead Brass Clerk's Office Header Banner */}
            <Html position={[0, 2.28, 0.22]} center distanceFactor={9.5} zIndexRange={[10, 0]}>
              <div
                style={{
                  padding: "5px 16px",
                  borderRadius: 8,
                  background: "linear-gradient(90deg, #1b140d, #2c2013, #1b140d)",
                  border: "2px solid #d4a843",
                  boxShadow: "0 8px 22px rgba(0,0,0,0.65)",
                  color: "#fde68a",
                  fontSize: 11,
                  fontWeight: 900,
                  letterSpacing: 1.4,
                  whiteSpace: "nowrap",
                  userSelect: "none",
                }}
              >
                🏛️ COURT CLERK&apos;S OFFICE · eFILETEXAS, CITATIONS &amp; POST-SERVICE DOCKET
              </div>
            </Html>

            {/* 4 Carved Walnut Pilasters Dividing the 3 Wide Teller Bays */}
            {[-3.6, -1.2, 1.2, 3.6].map((px) => (
              <group key={px} position={[px, 0.94, 0]}>
                <mesh castShadow>
                  <boxGeometry args={[0.26, 1.88, 0.3]} />
                  <meshStandardMaterial map={tex?.walnut} roughnessMap={tex?.walnutRoughness} color="#6b4223" roughness={0.35} />
                </mesh>
                <mesh position={[0, 0.88, 0.16]}>
                  <boxGeometry args={[0.3, 0.1, 0.05]} />
                  <meshStandardMaterial color={BRASS} metalness={0.88} roughness={0.2} />
                </mesh>
              </group>
            ))}

            {/* 3 Clickable Wide Illuminated Clerk Service Windows: S08 (eFile/Scanner), S09 (Service), S10 (Answer/Default) */}
            {(
              [
                {
                  sid: "S08",
                  bx: -2.4,
                  badge: "WINDOW 1 · eFILE & 6-GATE SCANNER",
                  sub: "Inspect PDF · Attorney Handoff / Brief · Drop Receipt",
                  accent: "#f2c14e",
                },
                {
                  sid: "S09",
                  bx: 0,
                  badge: "WINDOW 2 · CITATIONS & SERVICE",
                  sub: "Registered Agent · Constable · Return (TRCP 107)",
                  accent: "#38bdf8",
                },
                {
                  sid: "S10",
                  bx: 2.4,
                  badge: "WINDOW 3 · ANSWER & DEFAULT DOCKET",
                  sub: "Fork A: Answer Filed · Fork B: Default & SCRA",
                  accent: "#34d399",
                },
              ] as const
            ).map((bay) => (
              <group
                key={bay.sid}
                position={[bay.bx, 0, 0]}
                onClick={(e) => {
                  e.stopPropagation();
                  onOpenStation?.(bay.sid);
                }}
                onPointerOver={(e) => {
                  e.stopPropagation();
                  document.body.style.cursor = "pointer";
                }}
                onPointerOut={() => (document.body.style.cursor = "auto")}
              >
                {/* Illuminated Teller Glass Backing */}
                <mesh position={[0, 0.96, -0.04]}>
                  <planeGeometry args={[2.12, 1.72]} />
                  <meshStandardMaterial color="#13263a" emissive="#21466b" emissiveIntensity={0.62} roughness={0.16} />
                </mesh>
                {/* Warm Frosted Glass Partition Pane */}
                <mesh position={[0, 1.05, 0.08]}>
                  <planeGeometry args={[2.1, 1.48]} />
                  <meshBasicMaterial color="#e0f2fe" transparent opacity={0.14} />
                </mesh>
                {/* Brass Deal-Tray Pass-Through Slot on Marble Counter */}
                <mesh position={[0, 0.03, 0.14]}>
                  <boxGeometry args={[0.92, 0.05, 0.34]} />
                  <meshStandardMaterial color="#1e293b" metalness={0.5} roughness={0.35} />
                </mesh>
                <mesh position={[0, 0.28, 0.12]}>
                  <boxGeometry args={[1.04, 0.05, 0.06]} />
                  <meshStandardMaterial color={BRASS} metalness={0.88} roughness={0.2} />
                </mesh>
                {/* Classic Vertical Brass Teller Window Bars */}
                {[-0.72, -0.36, 0, 0.36, 0.72].map((gx) => (
                  <mesh key={gx} position={[gx, 1.05, 0.12]}>
                    <cylinderGeometry args={[0.018, 0.018, 1.5, 10]} />
                    <meshStandardMaterial color="#e8c46b" metalness={0.9} roughness={0.18} />
                  </mesh>
                ))}
                {/* Clickable Brass Teller Bay Nameplate */}
                <Html position={[0, 1.52, 0.18]} center distanceFactor={8.8} zIndexRange={[10, 0]}>
                  <div
                    onClick={(e) => {
                      e.stopPropagation();
                      onOpenStation?.(bay.sid);
                    }}
                    style={{
                      padding: "5px 10px",
                      borderRadius: 7,
                      background: "rgba(13, 20, 34, 0.95)",
                      border: `1.5px solid ${bay.accent}`,
                      boxShadow: "0 6px 18px rgba(0,0,0,0.65)",
                      textAlign: "center",
                      cursor: "pointer",
                      whiteSpace: "nowrap",
                      userSelect: "none",
                    }}
                  >
                    <div style={{ fontSize: 9.8, fontWeight: 900, color: bay.accent, letterSpacing: 0.5 }}>{bay.badge}</div>
                    <div style={{ fontSize: 8.2, fontWeight: 600, color: "#cbd5e1", marginTop: 1 }}>{bay.sub}</div>
                  </div>
                </Html>
              </group>
            ))}
          </group>

          {/* Rear Clerk Archival Wall Plaques (Mission Left + Official Texas Rules Right — Zero Kiosk!) */}
          <group position={[backX, 2.95, z]} rotation={[0, inwardRot, 0]}>
            <group position={[-2.35, 0.15, 0.06]}>
              <mesh castShadow>
                <boxGeometry args={[2.15, 1.35, 0.08]} />
                <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.22} />
              </mesh>
              <mesh position={[0, 0, 0.03]}>
                <boxGeometry args={[2.0, 1.2, 0.06]} />
                <meshStandardMaterial color={WALNUT} roughness={0.42} />
              </mesh>
            </group>
            <group position={[2.35, 0.15, 0.06]}>
              <mesh castShadow>
                <boxGeometry args={[2.15, 1.35, 0.08]} />
                <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.22} />
              </mesh>
              <mesh position={[0, 0, 0.03]}>
                <boxGeometry args={[2.0, 1.2, 0.06]} />
                <meshStandardMaterial color={WALNUT} roughness={0.42} />
              </mesh>
            </group>
          </group>

          {/* Brass Queue Stanchions & Burgundy Velvet Rope in Front of Wide Clerk Window */}
          {[-2.8, 0, 2.8].map((dz) => (
            <group key={dz} position={[cx - sign * 2.2, 0, z + dz]}>
              <mesh position={[0, 0.05, 0]}>
                <cylinderGeometry args={[0.18, 0.2, 0.1, 16]} />
                <meshStandardMaterial color={BRASS} metalness={0.88} roughness={0.2} />
              </mesh>
              <mesh position={[0, 0.52, 0]}>
                <cylinderGeometry args={[0.035, 0.035, 0.96, 12]} />
                <meshStandardMaterial color={BRASS} metalness={0.88} roughness={0.2} />
              </mesh>
            </group>
          ))}
          <mesh position={[cx - sign * 2.2, 0.85, z]}>
            <boxGeometry args={[0.05, 0.05, 5.6]} />
            <meshStandardMaterial color={BURGUNDY} roughness={0.85} />
          </mesh>
        </group>
      ) : null}

      {/* R2: COMBINED USER WORKSPACE & LAW LIBRARY (Executive Desk + PC + Evidence Binder + Wall Clock/Calendar + Book-Lined Walls + Reading Table & 42-PDF Cabinets) */}
      {roomId === "R2" ? (
        <group>
          {/* Book-Lined Walnut Side Walls (North & South) */}
          {[-5.75, 5.75].map((dz) => (
            <group key={dz} position={[cx + sign * 0.4, 2.0, z + dz]}>
              <mesh castShadow>
                <boxGeometry args={[8.4, 4.0, 0.62]} />
                <meshStandardMaterial color={WALNUT} roughness={0.55} />
              </mesh>
              {[0.55, 1.35, 2.15, 2.95].map((by, ri) => (
                <mesh key={by} position={[0, by - 1.7, dz < 0 ? 0.34 : -0.34]}>
                  <boxGeometry args={[7.8, 0.44, 0.08]} />
                  <meshStandardMaterial
                    color={ri % 3 === 0 ? "#7a2424" : ri % 3 === 1 ? "#1f3e5a" : "#25523b"}
                    roughness={0.7}
                  />
                </mesh>
              ))}
            </group>
          ))}

          {/* Clickable Interactive Orientation / Video Projection Screen on Right Back Wall */}
          <group
            position={[backX, 2.85, z - 2.6]}
            rotation={[0, inwardRot, 0]}
            onClick={(e) => {
              e.stopPropagation();
              onOpenOrientation?.();
            }}
            onPointerOver={(e) => {
              e.stopPropagation();
              document.body.style.cursor = "pointer";
            }}
            onPointerOut={() => (document.body.style.cursor = "auto")}
          >
            <mesh>
              <boxGeometry args={[3.4, 2.0, 0.12]} />
              <meshStandardMaterial color={DARK_OAK} roughness={0.48} />
            </mesh>
            <mesh position={[0, 0, 0.07]}>
              <planeGeometry args={[3.12, 1.74]} />
              <meshStandardMaterial color="#18263b" emissive="#2a4a78" emissiveIntensity={0.45} roughness={0.35} />
            </mesh>
            <Html position={[0, 1.18, 0.1]} center distanceFactor={11} zIndexRange={[10, 0]}>
              <div
                className="wing-sign wing-door"
                onClick={(e) => {
                  e.stopPropagation();
                  onOpenOrientation?.();
                }}
              >
                🎬 LAW LIBRARY · DUE PROCESS PROJECTION SCREEN
              </div>
            </Html>
          </group>

          {/* Executive User Desk (Left Side of Combined Chambers — holds S02 PC Monitor & S04 Evidence Binder, NO SAFE) */}
          <mesh position={[cx + sign * 0.2, 0.42, z + 2.8]} castShadow receiveShadow>
            <boxGeometry args={[1.65, 0.84, 3.4]} />
            <meshStandardMaterial
              map={tex?.walnut}
              bumpMap={tex?.walnutBump}
              bumpScale={0.012}
              roughnessMap={tex?.walnutRoughness}
              color="#7a4c2a"
              roughness={0.35}
              envMapIntensity={1.2}
            />
          </mesh>
          <mesh position={[cx + sign * 0.2, 0.86, z + 2.8]} receiveShadow>
            <boxGeometry args={[1.8, 0.07, 3.56]} />
            <meshStandardMaterial
              map={tex?.walnut}
              roughnessMap={tex?.walnutRoughness}
              color="#59351c"
              roughness={0.26}
              envMapIntensity={1.3}
            />
          </mesh>
          {/* Executive Leather Desk Chair */}
          <mesh position={[cx + sign * 1.7, 0.55, z + 2.8]} castShadow>
            <boxGeometry args={[0.72, 0.14, 0.72]} />
            <meshStandardMaterial color={LEATHER} roughness={0.55} />
          </mesh>
          <mesh position={[cx + sign * 2.02, 1.1, z + 2.8]} castShadow>
            <boxGeometry args={[0.14, 1.05, 0.7]} />
            <meshStandardMaterial color={LEATHER} roughness={0.55} />
          </mesh>
          {/* Green Banker's Lamp + Law Library Desk Plaque on Executive Desk (Intake lives at Wing Entrance, NOT Law Library) */}
          <mesh position={[cx + sign * 0.05, 1.08, z + 4.15]}>
            <cylinderGeometry args={[0.14, 0.2, 0.28, 14]} />
            <meshStandardMaterial color={GREEN_FELT} emissive="#2a7a52" emissiveIntensity={0.5} />
          </mesh>
          <Html position={[cx + sign * 0.2, 1.48, z + 2.8]} center distanceFactor={10} zIndexRange={[10, 0]}>
            <div
              className="wing-sign wing-door"
              onClick={(e) => {
                e.stopPropagation();
                onOpenStation?.("S05");
              }}
            >
              📚 LAW LIBRARY DESK · RULES, FORMS &amp; STATUTES
            </div>
          </Html>
        </group>
      ) : null}
    </group>
  );
}

/** Full Grand Texas Courtroom Interior (Room 4: z = -34 to -48, matching v1 buildCourtroomStaticShell). */
export function GrandCourtroomInterior({ tex }: { tex?: HallTextures }) {
  return (
    <group>
      <BrassChandelier position={[-2.6, 5.5, -39.5]} />
      <BrassChandelier position={[2.6, 5.5, -39.5]} />

      {/* Courtroom Center Woven Wool Well Rug */}
      <mesh position={[0, 0.014, -40.8]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[8.6, 6.2]} />
        <meshStandardMaterial map={tex?.carpet} color="#1d324d" roughness={0.88} />
      </mesh>

      {/* Elevated Mahogany Judge's Bench & 2-Step Dais */}
      <mesh position={[0, 0.18, -45.6]} receiveShadow>
        <boxGeometry args={[6.8, 0.36, 3.2]} />
        <meshStandardMaterial map={tex?.walnut} roughnessMap={tex?.walnutRoughness} color="#58341b" roughness={0.38} envMapIntensity={1.15} />
      </mesh>
      <mesh position={[0, 0.92, -44.4]} castShadow receiveShadow>
        <boxGeometry args={[5.4, 1.25, 0.95]} />
        <meshStandardMaterial
          map={tex?.walnut}
          bumpMap={tex?.walnutBump}
          bumpScale={0.012}
          roughnessMap={tex?.walnutRoughness}
          color="#784a28"
          roughness={0.32}
          envMapIntensity={1.28}
        />
      </mesh>
      <mesh position={[0, 1.56, -44.4]} receiveShadow>
        <boxGeometry args={[5.62, 0.08, 1.08]} />
        <meshStandardMaterial map={tex?.marble} roughnessMap={tex?.marbleRoughness} color={MARBLE} roughness={0.2} envMapIntensity={1.35} />
      </mesh>
      <mesh position={[0, 0.98, -43.9]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.38, 0.38, 0.05, 5]} />
        <meshStandardMaterial color={BRASS} metalness={0.9} roughness={0.18} />
      </mesh>
      <mesh position={[0, 1.35, -45.8]} castShadow>
        <boxGeometry args={[0.92, 1.45, 0.62]} />
        <meshStandardMaterial color={LEATHER} roughness={0.55} />
      </mesh>

      {/* Large Brass Texas Lone Star Seal on Back Paneling */}
      <mesh position={[0, 3.6, -47.78]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.95, 0.95, 0.08, 32]} />
        <meshStandardMaterial color={DARK_OAK} roughness={0.4} />
      </mesh>
      <mesh position={[0, 3.6, -47.72]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.72, 0.72, 0.06, 5]} />
        <meshStandardMaterial color={BRASS} metalness={0.88} roughness={0.2} />
      </mesh>

      {/* U.S. & Texas Flag Standards Flanking the Judge's Bench */}
      {[
        { x: -3.7, color: "#1d3d73" },
        { x: 3.7, color: "#8c1d24" },
      ].map((flag) => (
        <group key={flag.x} position={[flag.x, 0, -46.4]}>
          <mesh position={[0, 0.1, 0]}>
            <cylinderGeometry args={[0.25, 0.28, 0.2, 16]} />
            <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.22} />
          </mesh>
          <mesh position={[0, 1.9, 0]}>
            <cylinderGeometry args={[0.035, 0.035, 3.6, 10]} />
            <meshStandardMaterial color={OAK} roughness={0.45} />
          </mesh>
          <mesh position={[0, 3.75, 0]}>
            <sphereGeometry args={[0.09, 12, 12]} />
            <meshStandardMaterial color={BRASS} metalness={0.9} roughness={0.18} />
          </mesh>
          <mesh position={[flag.x < 0 ? 0.35 : -0.35, 2.75, 0.08]} castShadow>
            <boxGeometry args={[0.68, 1.35, 0.08]} />
            <meshStandardMaterial color={flag.color} roughness={0.85} />
          </mesh>
        </group>
      ))}

      {/* Witness Stand & Tiered Jury Box */}
      <mesh position={[3.6, 0.72, -43.8]} castShadow>
        <boxGeometry args={[1.25, 1.05, 1.1]} />
        <meshStandardMaterial color={WALNUT} roughness={0.48} />
      </mesh>
      <group position={[-6.0, 0, -41.2]}>
        <mesh position={[0, 0.55, 0]} castShadow>
          <boxGeometry args={[1.45, 1.1, 5.2]} />
          <meshStandardMaterial color={WALNUT} roughness={0.48} />
        </mesh>
        <mesh position={[0.74, 1.12, 0]}>
          <boxGeometry args={[0.08, 0.08, 5.2]} />
          <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.2} />
        </mesh>
      </group>

      {/* Tall Daylight Windows along Right Courtroom Wall with Warm Sunbeams */}
      <ArchedWindow position={[6.82, 3.0, -38.8]} rotY={-Math.PI / 2} sunbeam />
      <ArchedWindow position={[6.82, 3.0, -43.2]} rotY={-Math.PI / 2} sunbeam />

      {/* Oak Bar Rail & Spectator Gallery Pews */}
      {[-4.2, 4.2].map((bx) => (
        <mesh key={bx} position={[bx, 0.55, -37.2]} castShadow receiveShadow>
          <boxGeometry args={[4.2, 1.05, 0.14]} />
          <meshStandardMaterial map={tex?.walnut} roughnessMap={tex?.walnutRoughness} color="#784a28" roughness={0.35} envMapIntensity={1.2} />
        </mesh>
      ))}
      {[-4.0, 4.0].map((px) => (
        <group key={`pew-${px}`} position={[px, 0, -35.6]}>
          <mesh position={[0, 0.45, 0]} castShadow receiveShadow>
            <boxGeometry args={[4.0, 0.12, 0.65]} />
            <meshStandardMaterial map={tex?.walnut} roughnessMap={tex?.walnutRoughness} color="#8c5c34" roughness={0.38} />
          </mesh>
          <mesh position={[0, 0.85, 0.28]} castShadow receiveShadow>
            <boxGeometry args={[4.0, 0.72, 0.1]} />
            <meshStandardMaterial map={tex?.walnut} roughnessMap={tex?.walnutRoughness} color="#704323" roughness={0.36} />
          </mesh>
        </group>
      ))}
    </group>
  );
}
