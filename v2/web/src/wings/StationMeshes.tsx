/**
 * Stylized low-poly architectural 3D props for all 15 courthouse stations.
 * Each station keeps realistic wood, brass, marble, leather, and steel materials,
 * while a glowing floor status ring communicates current / done / review / locked.
 */
import type { StationStatus } from "../store";

const WOOD = "#5c3a21";
const DARK_WOOD = "#3b2313";
const OAK = "#8b5e34";
const BRASS = "#d4a843";
const MARBLE = "#e9e2d2";
const STEEL = "#6f7a88";
const LEATHER_DRAFT = "#a86b32";
const LEATHER_FINAL = "#1f3a5f";
const GREEN_LAMP = "#1f6f4a";
const GLASS = "#b9d4e8";

export function StationMesh({ id, status, hovered }: { id: string; status: StationStatus; hovered: boolean }) {
  const glow = status === "current" || hovered ? 0.22 : 0;

  return (
    <group>
      {(() => {
        switch (id) {
          case "S01": // Track Choice now lives directly on the Clerk's Office Rear Wall (Plaintiff Original Petition vs. Defendant Original Answer — no 3D oak doors)
            return <group />;

          case "S02": // v1 Desk PC Monitor & Voice Mic sitting directly on the Executive Desk
            return (
              <group>
                {/* Wide Computer Monitor on Desk */}
                <mesh position={[0, 1.28, 0]} castShadow>
                  <boxGeometry args={[1.18, 0.68, 0.06]} />
                  <meshStandardMaterial color="#1a212d" roughness={0.35} />
                </mesh>
                <mesh position={[0, 1.28, 0.04]}>
                  <planeGeometry args={[1.08, 0.58]} />
                  <meshStandardMaterial color="#e4f1ff" emissive="#6ab0f3" emissiveIntensity={0.5 + glow} roughness={0.2} />
                </mesh>
                <mesh position={[0, 0.94, 0]}>
                  <cylinderGeometry args={[0.045, 0.13, 0.16, 12]} />
                  <meshStandardMaterial color={STEEL} metalness={0.7} roughness={0.3} />
                </mesh>
                {/* Keyboard & Mouse */}
                <mesh position={[0, 0.91, 0.38]}>
                  <boxGeometry args={[0.74, 0.03, 0.24]} />
                  <meshStandardMaterial color="#2a313d" roughness={0.5} />
                </mesh>
                <mesh position={[0.52, 0.91, 0.38]}>
                  <boxGeometry args={[0.12, 0.03, 0.18]} />
                  <meshStandardMaterial color="#2a313d" roughness={0.5} />
                </mesh>
                {/* Brass Desk Voice Mic */}
                <mesh position={[0.72, 1.08, 0.18]}>
                  <cylinderGeometry args={[0.022, 0.04, 0.36, 12]} />
                  <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.2} />
                </mesh>
                <mesh position={[0.72, 1.28, 0.2]}>
                  <sphereGeometry args={[0.065, 16, 16]} />
                  <meshStandardMaterial color={BRASS} metalness={0.9} roughness={0.18} emissive={BRASS} emissiveIntensity={glow + 0.2} />
                </mesh>
              </group>
            );

          case "S03": // Framed Monthly Texas Deadline Wall Calendar (Covers Dates, Limitations & Timelines — Clock Cut)
            return (
              <group>
                {/* Framed Monthly Texas Deadline Wall Calendar (Centered cleanly on back wall behind Desk) */}
                <group position={[0, 2.58, 0]}>
                  <mesh>
                    <boxGeometry args={[2.35, 1.85, 0.1]} />
                    <meshStandardMaterial color={DARK_WOOD} roughness={0.48} emissive={BRASS} emissiveIntensity={glow * 0.4} />
                  </mesh>
                  <mesh position={[0, 0, 0.06]}>
                    <planeGeometry args={[2.1, 1.6]} />
                    <meshStandardMaterial color="#fbf7eb" roughness={0.85} />
                  </mesh>
                  <mesh position={[0, 0.62, 0.07]}>
                    <planeGeometry args={[2.1, 0.34]} />
                    <meshStandardMaterial color="#9b2c2c" roughness={0.6} />
                  </mesh>
                  {[-0.68, -0.34, 0, 0.34, 0.68].flatMap((gx, ci) =>
                    [-0.48, -0.16, 0.16].map((gy, ri) => (
                      <mesh key={`${ci}-${ri}`} position={[gx, gy, 0.075]}>
                        <planeGeometry args={[0.26, 0.23]} />
                        <meshStandardMaterial
                          color={ci === 3 && ri === 1 ? "#d4a843" : "#e8e0cf"}
                          emissive={ci === 3 && ri === 1 ? "#d4a843" : "#000"}
                          emissiveIntensity={ci === 3 && ri === 1 ? 0.55 + glow : 0}
                        />
                      </mesh>
                    )),
                  )}
                </group>
              </group>
            );

          case "S04": // v1 Case Evidence Binder & Stamp sitting on the Left Side of the Executive Desk (NO SAFE)
            return (
              <group>
                {/* Leather 3-Ring Case Binder on Left Side of Desk */}
                <mesh position={[0, 0.98, 0]} castShadow>
                  <boxGeometry args={[0.72, 0.16, 0.92]} />
                  <meshStandardMaterial color={LEATHER_FINAL} roughness={0.5} emissive={BRASS} emissiveIntensity={glow * 0.4} />
                </mesh>
                {/* Brass Spine Plate */}
                <mesh position={[-0.36, 0.98, 0]}>
                  <boxGeometry args={[0.04, 0.17, 0.9]} />
                  <meshStandardMaterial color={BRASS} metalness={0.88} roughness={0.2} />
                </mesh>
                {/* Exhibit Divider Tabs */}
                {[-0.25, 0, 0.25].map((dz, i) => (
                  <mesh key={dz} position={[0.37, 0.98, dz]}>
                    <boxGeometry args={[0.08, 0.04, 0.18]} />
                    <meshStandardMaterial color={i === 0 ? "#e5b84b" : i === 1 ? "#4ade80" : "#60a5fa"} />
                  </mesh>
                ))}
                {/* Brass Affidavit Stamp beside Binder */}
                <mesh position={[0.05, 1.0, 0.62]}>
                  <cylinderGeometry args={[0.06, 0.09, 0.18, 16]} />
                  <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.2} />
                </mesh>
              </group>
            );

          case "S05": // Illuminated Rule Bookshelves + Spoken Lectern
            return (
              <group>
                {/* Tall Walnut Bookshelf */}
                <mesh position={[0, 1.25, -0.82]} castShadow>
                  <boxGeometry args={[2.5, 2.5, 0.42]} />
                  <meshStandardMaterial color={DARK_WOOD} roughness={0.55} />
                </mesh>
                {/* Colorful leather-bound Texas rule books */}
                {[0.55, 1.15, 1.75].flatMap((y, ry) =>
                  [-0.9, -0.55, -0.2, 0.15, 0.5, 0.85].map((x, ix) => {
                    const colors = ["#7a2323", "#1e3a5f", "#27593a", "#8a5a1e", "#5b2c5c", "#304a6e"];
                    const lit = (ry + ix) % 3 === 0;
                    return (
                      <mesh key={`${ry}-${ix}`} position={[x, y, -0.6]}>
                        <boxGeometry args={[0.26, 0.42, 0.26]} />
                        <meshStandardMaterial
                          color={colors[(ry + ix) % colors.length]}
                          emissive={lit ? BRASS : "#000"}
                          emissiveIntensity={lit ? 0.35 + glow : 0}
                          roughness={0.55}
                        />
                      </mesh>
                    );
                  }),
                )}
                {/* Spoken Reference Lectern */}
                <mesh position={[0, 0.58, 0.45]} castShadow>
                  <boxGeometry args={[0.68, 1.16, 0.5]} />
                  <meshStandardMaterial color={WOOD} roughness={0.5} />
                </mesh>
                <mesh position={[0, 1.2, 0.48]} rotation={[0.25, 0, 0]}>
                  <boxGeometry args={[0.62, 0.06, 0.44]} />
                  <meshStandardMaterial color="#fbf5e6" emissive="#f2c14e" emissiveIntensity={0.2 + glow} />
                </mesh>
              </group>
            );

          case "S06": // Drafting Table (Twin Draft/Final Notebooks) + 2 Motion Filing Cabinets
            return (
              <group>
                {/* Wide Oak Drafting Table */}
                <mesh position={[0, 0.72, 0.32]} castShadow>
                  <boxGeometry args={[2.2, 0.1, 1.05]} />
                  <meshStandardMaterial color={OAK} roughness={0.48} />
                </mesh>
                {[-0.95, 0.95].flatMap((lx) =>
                  [-0.1, 0.74].map((lz) => (
                    <mesh key={`${lx}-${lz}`} position={[lx, 0.36, lz]} castShadow>
                      <boxGeometry args={[0.1, 0.72, 0.1]} />
                      <meshStandardMaterial color={DARK_WOOD} />
                    </mesh>
                  )),
                )}
                {/* Twin Leather Notebooks: DRAFT (left) & FINAL (right) */}
                <mesh position={[-0.48, 0.8, 0.38]} castShadow>
                  <boxGeometry args={[0.58, 0.07, 0.72]} />
                  <meshStandardMaterial color={LEATHER_DRAFT} roughness={0.5} />
                </mesh>
                <mesh position={[0.48, 0.8, 0.38]} castShadow>
                  <boxGeometry args={[0.58, 0.07, 0.72]} />
                  <meshStandardMaterial color={LEATHER_FINAL} roughness={0.45} emissive="#2b558c" emissiveIntensity={glow} />
                </mesh>
                {/* Classic Green Banker's Lamp */}
                <mesh position={[0, 0.95, 0.05]}>
                  <cylinderGeometry args={[0.04, 0.08, 0.38, 12]} />
                  <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.2} />
                </mesh>
                <mesh position={[0, 1.15, 0.08]} rotation={[0, 0, Math.PI / 2]}>
                  <cylinderGeometry args={[0.12, 0.12, 0.34, 16, 1, false, 0, Math.PI]} />
                  <meshStandardMaterial color={GREEN_LAMP} emissive="#2fb872" emissiveIntensity={0.4} roughness={0.25} />
                </mesh>
                {/* 2 Four-Drawer Motion Filing Cabinets behind table */}
                {[-0.52, 0.52].map((cx) => (
                  <group key={cx} position={[cx, 0, -0.95]}>
                    <mesh position={[0, 0.82, 0]} castShadow>
                      <boxGeometry args={[0.88, 1.64, 0.62]} />
                      <meshStandardMaterial color={STEEL} metalness={0.55} roughness={0.4} />
                    </mesh>
                    {[0.25, 0.63, 1.01, 1.39].map((dy) => (
                      <mesh key={dy} position={[0, dy, 0.32]}>
                        <boxGeometry args={[0.26, 0.05, 0.04]} />
                        <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.2} />
                      </mesh>
                    ))}
                  </group>
                ))}
                {/* Lowered Brass Motion Templates Plaque */}
                <mesh position={[0, 1.88, -0.95]}>
                  <boxGeometry args={[1.5, 0.24, 0.05]} />
                  <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.22} />
                </mesh>
              </group>
            );

          case "S07": // Court Costs Balance Scale on Side Desk
            return (
              <group>
                <mesh position={[0, 0.42, 0]} castShadow>
                  <boxGeometry args={[1.35, 0.84, 0.82]} />
                  <meshStandardMaterial color={WOOD} roughness={0.5} />
                </mesh>
                {/* Brass Scales of Justice */}
                <mesh position={[0, 0.88, 0]}>
                  <cylinderGeometry args={[0.24, 0.28, 0.08, 24]} />
                  <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.2} />
                </mesh>
                <mesh position={[0, 1.35, 0]}>
                  <cylinderGeometry args={[0.04, 0.05, 0.9, 16]} />
                  <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.2} />
                </mesh>
                <mesh position={[0, 1.78, 0]}>
                  <boxGeometry args={[1.25, 0.05, 0.05]} />
                  <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.2} />
                </mesh>
                {[-0.56, 0.56].map((px) => (
                  <group key={px} position={[px, 1.38, 0]}>
                    <mesh position={[0, 0.2, 0]}>
                      <cylinderGeometry args={[0.012, 0.012, 0.4, 8]} />
                      <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.2} />
                    </mesh>
                    <mesh position={[0, 0, 0]}>
                      <cylinderGeometry args={[0.24, 0.16, 0.06, 24]} />
                      <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.22} />
                    </mesh>
                  </group>
                ))}
              </group>
            );

          case "S08":
          case "S09":
          case "S10": // Clerk's Hall — Marble & Brass-Grille Teller Windows
            return (
              <group>
                {/* Marble & Oak Teller Counter */}
                <mesh position={[0, 0.52, 0.1]} castShadow>
                  <boxGeometry args={[2.1, 1.04, 0.72]} />
                  <meshStandardMaterial color={WOOD} roughness={0.5} />
                </mesh>
                <mesh position={[0, 1.07, 0.12]} castShadow>
                  <boxGeometry args={[2.2, 0.08, 0.84]} />
                  <meshStandardMaterial color={MARBLE} roughness={0.25} />
                </mesh>
                {/* Glass Partition & Vertical Brass Teller Bars */}
                <mesh position={[0, 1.72, -0.18]}>
                  <boxGeometry args={[2.0, 1.24, 0.06]} />
                  <meshStandardMaterial color={GLASS} transparent opacity={0.32} roughness={0.15} />
                </mesh>
                {[-0.8, -0.4, 0, 0.4, 0.8].map((bx) => (
                  <mesh key={bx} position={[bx, 1.72, -0.14]}>
                    <cylinderGeometry args={[0.025, 0.025, 1.24, 10]} />
                    <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.2} />
                  </mesh>
                ))}
                {/* Top brass header bar */}
                <mesh position={[0, 2.34, -0.16]}>
                  <boxGeometry args={[2.1, 0.12, 0.12]} />
                  <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.22} />
                </mesh>
              </group>
            );

          case "S11": // Discovery Exchange Conference Table + Binder Trays
            return (
              <group>
                <mesh position={[0, 0.72, 0]} castShadow>
                  <boxGeometry args={[2.9, 0.1, 1.25]} />
                  <meshStandardMaterial color={WOOD} roughness={0.45} />
                </mesh>
                {[-1.1, 1.1].map((lx) => (
                  <mesh key={lx} position={[lx, 0.36, 0]} castShadow>
                    <boxGeometry args={[0.18, 0.72, 0.75]} />
                    <meshStandardMaterial color={DARK_WOOD} />
                  </mesh>
                ))}
                {[-0.8, 0, 0.8].map((bx, i) => (
                  <mesh key={bx} position={[bx, 0.82, 0]} castShadow>
                    <boxGeometry args={[0.48, 0.12, 0.62]} />
                    <meshStandardMaterial color={["#2b4f7c", "#7a3b2e", "#2b6e3f"][i]} roughness={0.5} />
                  </mesh>
                ))}
              </group>
            );

          case "S12": // Round Mediation Table + Summary Judgment Stand
            return (
              <group>
                <mesh position={[-0.45, 0.72, 0]} castShadow>
                  <cylinderGeometry args={[1.05, 1.05, 0.1, 32]} />
                  <meshStandardMaterial color={OAK} roughness={0.45} />
                </mesh>
                <mesh position={[-0.45, 0.36, 0]} castShadow>
                  <cylinderGeometry args={[0.18, 0.32, 0.72, 16]} />
                  <meshStandardMaterial color={DARK_WOOD} />
                </mesh>
                {/* MSJ Brief Stand */}
                <mesh position={[1.15, 0.62, 0]} castShadow>
                  <boxGeometry args={[0.52, 1.24, 0.46]} />
                  <meshStandardMaterial color={DARK_WOOD} roughness={0.5} />
                </mesh>
                <mesh position={[1.15, 1.28, 0.04]} rotation={[0.25, 0, 0]}>
                  <boxGeometry args={[0.48, 0.06, 0.38]} />
                  <meshStandardMaterial color={MARBLE} />
                </mesh>
              </group>
            );

          case "S13": // Rolling Counsel Trial-Prep Cart
            return (
              <group>
                <mesh position={[0, 0.68, 0]} castShadow>
                  <boxGeometry args={[1.55, 0.58, 0.78]} />
                  <meshStandardMaterial color={WOOD} roughness={0.5} />
                </mesh>
                {/* Trial Binders lined up */}
                {[-0.48, -0.16, 0.16, 0.48].map((bx, i) => (
                  <mesh key={bx} position={[bx, 1.08, 0]} castShadow>
                    <boxGeometry args={[0.24, 0.28, 0.52]} />
                    <meshStandardMaterial color={i % 2 === 0 ? LEATHER_FINAL : "#6e2626"} roughness={0.45} />
                  </mesh>
                ))}
                {/* Brass wheels */}
                {[-0.58, 0.58].flatMap((wx) =>
                  [-0.28, 0.28].map((wz) => (
                    <mesh key={`${wx}-${wz}`} position={[wx, 0.14, wz]} rotation={[Math.PI / 2, 0, 0]}>
                      <cylinderGeometry args={[0.14, 0.14, 0.08, 16]} />
                      <meshStandardMaterial color={BRASS} metalness={0.8} roughness={0.25} />
                    </mesh>
                  )),
                )}
              </group>
            );

          case "S14": // The Courtroom Floor (Jury Box, Podium, Witness Stand, Judge's Bench)
            return (
              <group>
                {/* Jury Box (left) */}
                <mesh position={[-1.7, 0.45, 0.1]} castShadow>
                  <boxGeometry args={[0.92, 0.9, 2.1]} />
                  <meshStandardMaterial color={WOOD} roughness={0.55} />
                </mesh>
                {/* Counsel Podium (front center) */}
                <mesh position={[-0.25, 0.58, 0.85]} castShadow>
                  <boxGeometry args={[0.52, 1.16, 0.44]} />
                  <meshStandardMaterial color={OAK} roughness={0.5} />
                </mesh>
                {/* Witness Stand */}
                <mesh position={[0.55, 0.55, -0.35]} castShadow>
                  <boxGeometry args={[0.8, 1.1, 0.78]} />
                  <meshStandardMaterial color={WOOD} roughness={0.5} />
                </mesh>
                {/* Elevated Judge's Bench */}
                <mesh position={[1.7, 0.78, -0.72]} castShadow>
                  <boxGeometry args={[1.38, 1.56, 0.85]} />
                  <meshStandardMaterial color={DARK_WOOD} roughness={0.45} />
                </mesh>
                <mesh position={[1.7, 1.6, -0.72]}>
                  <boxGeometry args={[1.45, 0.08, 0.92]} />
                  <meshStandardMaterial color={BRASS} metalness={0.75} roughness={0.28} />
                </mesh>
              </group>
            );

          case "S15": // Judgment Pedestal + 3 Arched Oak Exit Doors
            return (
              <group>
                {/* Fluted Marble Judgment Pedestal */}
                <mesh position={[0, 0.55, 0.92]} castShadow>
                  <cylinderGeometry args={[0.32, 0.4, 1.1, 20]} />
                  <meshStandardMaterial color={MARBLE} roughness={0.28} />
                </mesh>
                <mesh position={[0, 1.14, 0.92]}>
                  <boxGeometry args={[0.54, 0.06, 0.42]} />
                  <meshStandardMaterial color={BRASS} metalness={0.85} roughness={0.2} />
                </mesh>
                {/* Three Labeled Exit Doors (New Trial, Appeal, Enforcement) */}
                {[-1.35, 0, 1.35].map((dx, i) => (
                  <group key={dx} position={[dx, 0, -0.92]}>
                    <mesh position={[0, 1.18, 0]} castShadow>
                      <boxGeometry args={[1.04, 2.36, 0.16]} />
                      <meshStandardMaterial color={MARBLE} roughness={0.35} />
                    </mesh>
                    <mesh position={[0, 1.12, 0.04]} castShadow>
                      <boxGeometry args={[0.84, 2.16, 0.12]} />
                      <meshStandardMaterial color={i === 1 ? LEATHER_FINAL : WOOD} roughness={0.5} />
                    </mesh>
                    <mesh position={[0.28, 1.05, 0.12]}>
                      <sphereGeometry args={[0.055, 12, 12]} />
                      <meshStandardMaterial color={BRASS} metalness={0.9} roughness={0.18} />
                    </mesh>
                  </group>
                ))}
              </group>
            );

          default:
            return null;
        }
      })()}
    </group>
  );
}
