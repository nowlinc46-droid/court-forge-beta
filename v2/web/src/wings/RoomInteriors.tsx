/**
 * Exact v1-faithful architectural room interiors for the 4 Iconic Courthouse Homes off the Grand Marble Hall:
 * - R1: User Office (ONE Front-and-Center Executive Desk w/ PC Monitor + Left Case Binder + Wall Clock & Calendar behind; NO SAFE)
 * - R2: Law Library (4 Book-Lined Walnut Walls, Front Projection Screen, Center Reading Table w/ DRAFT & FINAL Notebooks, 2 Filing Cabinets for 42 PDFs & Side-by-Side Pre-Flight)
 * - R3: Clerk's Office (ONE Front-and-Center Marble Teller Counter, Left Stepped File Divider, Mounted Wall Pegboard above Desk, Brass Stanchions)
 * - R4: The Grand Courtroom (Elevated Judge's Bench, Texas Seal, U.S. & Texas Flags, Counsel Tables, Witness Stand, Tiered Jury Box, Bar Rail & Gallery Pews)
 */

import { Html } from "@react-three/drei";
import { useMemo, useState } from "react";
import { api } from "../api";
import { useUi } from "../store";
import { createPetitionBoardTexture } from "./textures";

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
}: {
  position: [number, number, number];
  rotY?: number;
}) {
  return (
    <group position={position} rotation={[0, rotY, 0]}>
      <mesh>
        <boxGeometry args={[1.68, 2.7, 0.12]} />
        <meshStandardMaterial color={DARK_OAK} roughness={0.5} />
      </mesh>
      <mesh position={[0, 0, 0.05]}>
        <planeGeometry args={[1.44, 2.46]} />
        <meshStandardMaterial color="#eef5ff" emissive="#dbe9ff" emissiveIntensity={0.65} roughness={0.15} />
      </mesh>
      <mesh position={[0, 0, 0.07]}>
        <boxGeometry args={[0.07, 2.48, 0.04]} />
        <meshStandardMaterial color={DARK_OAK} roughness={0.5} />
      </mesh>
      {[-0.6, 0.2, 0.85].map((my) => (
        <mesh key={my} position={[0, my, 0.07]}>
          <boxGeometry args={[1.48, 0.06, 0.04]} />
          <meshStandardMaterial color={DARK_OAK} roughness={0.5} />
        </mesh>
      ))}
      <mesh position={[0, -1.38, 0.1]}>
        <boxGeometry args={[1.82, 0.1, 0.22]} />
        <meshStandardMaterial color={MARBLE} roughness={0.35} />
      </mesh>
    </group>
  );
}

/** Architectural room interiors for R1 (Clerk's Office: Intake, 2 Doors & Rear Petition Wall) and R2 (Combined User Workspace & Law Library). */
export function SideWingFurniture({
  roomId,
  cx,
  z,
  side,
  onOpenStation,
  onOpenOrientation,
  onOpenKiosk,
  onLaunchTrack,
}: {
  roomId: "R1" | "R2";
  cx: number;
  z: number;
  side: "left" | "right";
  onOpenStation?: (stationId: string) => void;
  onOpenOrientation?: () => void;
  onOpenKiosk?: () => void;
  onLaunchTrack?: (role: "plaintiff" | "defendant") => void;
}) {
  const [boardHover, setBoardHover] = useState<"petition" | "answer" | null>(null);
  const { caseData, setCase, bumpGate } = useUi();
  const petitionTex = useMemo(() => (roomId === "R1" ? createPetitionBoardTexture("petition") : null), [roomId]);
  const answerTex = useMemo(() => (roomId === "R1" ? createPetitionBoardTexture("answer") : null), [roomId]);
  const sign = side === "left" ? -1 : 1;
  const backX = sign * 15.85;
  const inwardRot = side === "left" ? Math.PI / 2 : -Math.PI / 2;

  const chooseTrack = async (role: "plaintiff" | "defendant") => {
    if (caseData && (!caseData.role || caseData.current_station === "S01")) {
      const s01Payload: { role: string; court_tier?: string; posture: string; unlock_prep: boolean } = {
        role,
        posture: caseData.posture || (role === "defendant" ? "served" : "pre_suit"),
        unlock_prep: true,
      };
      if (caseData.court_tier) s01Payload.court_tier = caseData.court_tier;
      let updated = await api.saveS01(caseData.id, s01Payload);
      if (!updated.edu_heard.includes("S01")) {
        updated = await api.hear(caseData.id, "S01").catch(() => updated);
      }
      if (updated.current_station === "S01") {
        updated = await api.advance(caseData.id).catch(() => updated);
      }
      setCase(updated);
      bumpGate();
      onLaunchTrack?.(role);
      return;
    }
    onOpenStation?.(role === "plaintiff" ? "S08" : "S10");
  };
  const role = caseData?.role || "";

  return (
    <group>
      <BrassChandelier position={[cx, 4.85, z]} />

      {/* Room Area Rug */}
      <mesh position={[cx - sign * 0.4, 0.015, z]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[6.8, 9.4]} />
        <meshStandardMaterial color={roomId === "R2" ? BURGUNDY : "#21364e"} roughness={0.92} />
      </mesh>

      {/* R1: CLERK'S OFFICE — Marble Teller Counter, Brass Stanchions, and Rear Wall (Left: Plaintiff Petition, Center: Blank Pegboard, Right: Defendant Answer) */}
      {roomId === "R1" ? (
        <group>
          {/* Main Clerk Marble Teller Counter (Front & Center) */}
          <mesh position={[cx + sign * 0.8, 0.56, z]} castShadow>
            <boxGeometry args={[1.45, 1.12, 6.2]} />
            <meshStandardMaterial color={WALNUT} roughness={0.5} />
          </mesh>
          <mesh position={[cx + sign * 0.8, 1.16, z]} castShadow>
            <boxGeometry args={[1.65, 0.1, 6.4]} />
            <meshStandardMaterial color={MARBLE} roughness={0.32} />
          </mesh>

          {/* Rear Wall Ensemble: Left Big Petition Square + Center "MY CLERK" Kiosk + Right Big Answer Square */}
          <group position={[backX, 2.75, z]} rotation={[0, inwardRot, 0]}>
            {/* CENTER (In Place of Cork Board): "MY CLERK" Touchscreen Kiosk */}
            <group
              position={[0, -0.35, 0.25]}
              onClick={(e) => {
                e.stopPropagation();
                onOpenKiosk?.();
              }}
              onPointerOver={(e) => {
                e.stopPropagation();
                document.body.style.cursor = "pointer";
              }}
              onPointerOut={() => (document.body.style.cursor = "auto")}
            >
              {/* Recessed Walnut & Brass Kiosk Surround */}
              <mesh castShadow>
                <boxGeometry args={[2.55, 2.85, 0.42]} />
                <meshStandardMaterial color={WALNUT} roughness={0.46} />
              </mesh>
              <mesh position={[0, 1.46, 0.04]}>
                <boxGeometry args={[2.72, 0.14, 0.48]} />
                <meshStandardMaterial color={BRASS} metalness={0.88} roughness={0.2} />
              </mesh>
              {/* Dark Bezel + Glowing Touchscreen */}
              <mesh position={[0, 0.35, 0.22]}>
                <boxGeometry args={[2.08, 1.42, 0.08]} />
                <meshStandardMaterial color="#141a24" roughness={0.3} />
              </mesh>
              <mesh position={[0, 0.35, 0.27]}>
                <planeGeometry args={[1.92, 1.26]} />
                <meshStandardMaterial color="#dceeff" emissive="#4d90d6" emissiveIntensity={0.62} roughness={0.2} />
              </mesh>
              {/* Kiosk Shelf / Receipt Tray */}
              <mesh position={[0, -0.58, 0.34]}>
                <boxGeometry args={[1.85, 0.08, 0.38]} />
                <meshStandardMaterial color={MARBLE} roughness={0.3} />
              </mesh>
              <Html position={[0, 1.72, 0.28]} center distanceFactor={11} zIndexRange={[10, 0]}>
                <div
                  className="wing-sign wing-door"
                  onClick={(e) => {
                    e.stopPropagation();
                    onOpenKiosk?.();
                  }}
                >
                  🖥️ MY CLERK · KIOSK
                </div>
              </Html>
            </group>

            {/* LEFT BIGGER SQUARE: Readable Plaintiff Original Petition (Replaces Plaintiff Door) */}
            {petitionTex ? (
              <group
                position={[-3.55, 0, 0]}
                onClick={(e) => {
                  e.stopPropagation();
                  void chooseTrack("plaintiff");
                }}
                onPointerOver={(e) => {
                  e.stopPropagation();
                  setBoardHover("petition");
                  document.body.style.cursor = "pointer";
                }}
                onPointerOut={() => {
                  setBoardHover(null);
                  document.body.style.cursor = "auto";
                }}
              >
                <mesh>
                  <boxGeometry args={[3.1, 2.55, 0.12]} />
                  <meshStandardMaterial
                    color={role === "plaintiff" ? BRASS : DARK_OAK}
                    roughness={0.45}
                    emissive={boardHover === "petition" || role === "plaintiff" ? BRASS : "#000000"}
                    emissiveIntensity={boardHover === "petition" || role === "plaintiff" ? 0.42 : 0}
                  />
                </mesh>
                <mesh position={[0, 0, 0.07]}>
                  <planeGeometry args={[2.86, 2.34]} />
                  <meshStandardMaterial
                    map={petitionTex}
                    roughness={0.45}
                    emissive={boardHover === "petition" || role === "plaintiff" ? "#fff6dc" : "#ffffff"}
                    emissiveIntensity={boardHover === "petition" || role === "plaintiff" ? 0.24 : 0.08}
                  />
                </mesh>
                <Html position={[0, 1.44, 0.1]} center distanceFactor={11} zIndexRange={[10, 0]}>
                  <div
                    className={"wing-sign wing-door" + (role === "plaintiff" && caseData?.cause_number ? " door-picked" : "")}
                    onClick={(e) => {
                      e.stopPropagation();
                      void chooseTrack("plaintiff");
                    }}
                  >
                    {role === "plaintiff" ? (caseData?.cause_number ? "✓ " : "● ") : "📄 "}PLAINTIFF · ORIGINAL PETITION
                  </div>
                </Html>
              </group>
            ) : null}

            {/* RIGHT BIGGER SQUARE: Readable Defendant Original Answer (Replaces Defendant Door) */}
            {answerTex ? (
              <group
                position={[3.55, 0, 0]}
                onClick={(e) => {
                  e.stopPropagation();
                  void chooseTrack("defendant");
                }}
                onPointerOver={(e) => {
                  e.stopPropagation();
                  setBoardHover("answer");
                  document.body.style.cursor = "pointer";
                }}
                onPointerOut={() => {
                  setBoardHover(null);
                  document.body.style.cursor = "auto";
                }}
              >
                <mesh>
                  <boxGeometry args={[3.1, 2.55, 0.12]} />
                  <meshStandardMaterial
                    color={role === "defendant" ? BRASS : DARK_OAK}
                    roughness={0.45}
                    emissive={boardHover === "answer" || role === "defendant" ? BRASS : "#000000"}
                    emissiveIntensity={boardHover === "answer" || role === "defendant" ? 0.42 : 0}
                  />
                </mesh>
                <mesh position={[0, 0, 0.07]}>
                  <planeGeometry args={[2.86, 2.34]} />
                  <meshStandardMaterial
                    map={answerTex}
                    roughness={0.45}
                    emissive={boardHover === "answer" || role === "defendant" ? "#fff6dc" : "#ffffff"}
                    emissiveIntensity={boardHover === "answer" || role === "defendant" ? 0.24 : 0.08}
                  />
                </mesh>
                <Html position={[0, 1.44, 0.1]} center distanceFactor={11} zIndexRange={[10, 0]}>
                  <div
                    className={"wing-sign wing-door" + (role === "defendant" && caseData?.cause_number ? " door-picked" : "")}
                    onClick={(e) => {
                      e.stopPropagation();
                      void chooseTrack("defendant");
                    }}
                  >
                    {role === "defendant" ? (caseData?.cause_number ? "✓ " : "● ") : "📄 "}DEFENDANT · ORIGINAL ANSWER
                  </div>
                </Html>
              </group>
            ) : null}
          </group>

          {/* Brass Queue Stanchions & Burgundy Velvet Rope */}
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
                🎬 ORIENTATION &amp; VIDEO SCREEN
              </div>
            </Html>
          </group>

          {/* Executive User Desk (Left Side of Combined Chambers — holds S02 PC Monitor & S04 Evidence Binder, NO SAFE) */}
          <mesh position={[cx + sign * 0.2, 0.42, z + 2.8]} castShadow>
            <boxGeometry args={[1.65, 0.84, 3.4]} />
            <meshStandardMaterial color={WALNUT} roughness={0.48} />
          </mesh>
          <mesh position={[cx + sign * 0.2, 0.86, z + 2.8]}>
            <boxGeometry args={[1.8, 0.07, 3.56]} />
            <meshStandardMaterial color={DARK_OAK} roughness={0.42} />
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
          {/* Green Banker's Lamp on Executive Desk */}
          <mesh position={[cx + sign * 0.05, 1.08, z + 4.15]}>
            <cylinderGeometry args={[0.14, 0.2, 0.28, 14]} />
            <meshStandardMaterial color={GREEN_FELT} emissive="#2a7a52" emissiveIntensity={0.5} />
          </mesh>
        </group>
      ) : null}
    </group>
  );
}

/** Full Grand Texas Courtroom Interior (Room 4: z = -34 to -48, matching v1 buildCourtroomStaticShell). */
export function GrandCourtroomInterior() {
  return (
    <group>
      <BrassChandelier position={[-2.6, 5.5, -39.5]} />
      <BrassChandelier position={[2.6, 5.5, -39.5]} />

      {/* Elevated Mahogany Judge's Bench & 2-Step Dais */}
      <mesh position={[0, 0.18, -45.6]} receiveShadow>
        <boxGeometry args={[6.8, 0.36, 3.2]} />
        <meshStandardMaterial color={DARK_OAK} roughness={0.5} />
      </mesh>
      <mesh position={[0, 0.92, -44.4]} castShadow>
        <boxGeometry args={[5.4, 1.25, 0.95]} />
        <meshStandardMaterial color={WALNUT} roughness={0.42} />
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

      {/* Tall Daylight Windows along Right Courtroom Wall */}
      <ArchedWindow position={[6.82, 3.0, -38.8]} rotY={-Math.PI / 2} />
      <ArchedWindow position={[6.82, 3.0, -43.2]} rotY={-Math.PI / 2} />

      {/* Oak Bar Rail & Spectator Gallery Pews */}
      {[-4.2, 4.2].map((bx) => (
        <mesh key={bx} position={[bx, 0.55, -37.2]} castShadow>
          <boxGeometry args={[4.2, 1.05, 0.14]} />
          <meshStandardMaterial color={WALNUT} roughness={0.48} />
        </mesh>
      ))}
      {[-4.0, 4.0].map((px) => (
        <group key={`pew-${px}`} position={[px, 0, -35.6]}>
          <mesh position={[0, 0.45, 0]} castShadow>
            <boxGeometry args={[4.0, 0.12, 0.65]} />
            <meshStandardMaterial color={OAK} roughness={0.5} />
          </mesh>
          <mesh position={[0, 0.85, 0.28]} castShadow>
            <boxGeometry args={[4.0, 0.72, 0.1]} />
            <meshStandardMaterial color={WALNUT} roughness={0.5} />
          </mesh>
        </group>
      ))}
    </group>
  );
}
