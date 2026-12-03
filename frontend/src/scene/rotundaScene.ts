/** Three.js Stone-Pillar Round Courthouse Rotunda (Pro Se Edition v1). */
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import type { CaseDetail, LanguageCode, RoomId } from '../api/client';

interface DoorEntry {
  glowMat: THREE.MeshStandardMaterial;
  angle: number;
  group: THREE.Group;
  label: THREE.Sprite;
}

interface InnerPodiumEntry {
  pos: THREE.Vector3;
  angle: number;
  gemMat: THREE.MeshStandardMaterial;
  group: THREE.Group;
  label: THREE.Sprite;
}

const OUTER_DOORS: Array<{
  id: 'clerk' | 'judge' | 'jury' | 'courtroom' | 'library' | 'appeals';
  title: string;
  titleEs: string;
  sub: string;
  subEs: string;
  angle: number;
  color: number;
  hex: string;
}> = [
  { id: 'clerk', title: "CLERK'S OFFICE", titleEs: 'SECRETARÍA', sub: 'REQUIRED · FILINGS & E-FILE', subEs: 'REQUERIDO · ESCRITOS', angle: -Math.PI * 0.5, color: 0xd4a84f, hex: '#f0ca78' },
  { id: 'judge', title: "JUDGE'S CHAMBERS", titleEs: 'DESPACHO DEL JUEZ', sub: 'CAPTION · DECORUM & RULES', subEs: 'ENCABEZADO · REGLAS', angle: -Math.PI * 0.166, color: 0x58a6ff, hex: '#8cc4ff' },
  { id: 'jury', title: 'JURY CHAMBERS', titleEs: 'SALA DEL JURADO', sub: 'GATED · VOIR DIRE & TRACKING', subEs: 'BLOQUEADO · VOIR DIRE', angle: Math.PI * 0.166, color: 0x64748b, hex: '#94a3b8' },
  { id: 'courtroom', title: 'COURTROOM', titleEs: 'SALA DE AUDIENCIAS', sub: 'HEARING REHEARSAL & SCRIPT', subEs: 'AUDIENCIA Y PRUEBAS', angle: Math.PI * 0.5, color: 0x3fb950, hex: '#7ee787' },
  { id: 'library', title: 'LAW LIBRARY', titleEs: 'BIBLIOTECA LEGAL', sub: 'VERBATIM RULES · CASE LAW', subEs: 'REGLAS · JURISPRUDENCIA', angle: Math.PI * 0.833, color: 0x58a6ff, hex: '#8cc4ff' },
  { id: 'appeals', title: 'APPEALS & RECORDS', titleEs: 'APELACIONES', sub: 'GATED · PRE-JUDGMENT', subEs: 'BLOQUEADO · PRE-FALLO', angle: -Math.PI * 0.833, color: 0x64748b, hex: '#94a3b8' },
];

/* 4 Spacious Inner Prep Podiums — EACH opens ITS OWN dedicated view (ZERO teleports!) */
const INNER_PODIUMS: Array<{
  id: 'podium_vault' | 'podium_discovery' | 'podium_timeline' | 'podium_deadlines';
  label: string;
  labelEs: string;
  sub: string;
  subEs: string;
  angle: number;
  color: number;
  hex: string;
}> = [
  { id: 'podium_vault', label: 'My Case Vault', labelEs: 'Mi Bóveda', sub: 'DROP & SEAL FILES', subEs: 'SELLAR ARCHIVOS', angle: -Math.PI * 0.75, color: 0x3fb950, hex: '#7ee787' },
  { id: 'podium_timeline', label: 'Timeline & Facts', labelEs: 'Cronología', sub: 'CHRONOLOGY', subEs: 'HECHOS EN ORDEN', angle: -Math.PI * 0.25, color: 0x58a6ff, hex: '#8cc4ff' },
  { id: 'podium_discovery', label: 'Discovery & Conflicts', labelEs: 'Descubrimiento', sub: 'ACCEPT / REJECT', subEs: 'ACEPTAR / RECHAZAR', angle: Math.PI * 0.25, color: 0xd4a84f, hex: '#f0ca78' },
  { id: 'podium_deadlines', label: 'Deadlines & Next Step', labelEs: 'Plazos Legales', sub: 'CALENDAR CLOCK', subEs: 'RELOJ JUDICIAL', angle: Math.PI * 0.75, color: 0xf0ca78, hex: '#f0ca78' },
];

function makeLabelTexture(title: string, subtitle: string, accent: string): { tex: THREE.CanvasTexture; w: number; h: number } {
  const c = document.createElement('canvas');
  let ctx = c.getContext('2d')!;
  const pad = 26;
  ctx.font = 'bold 42px Georgia, serif';
  const w1 = ctx.measureText(title).width;
  ctx.font = 'bold 24px monospace';
  const w2 = subtitle ? ctx.measureText(subtitle).width : 0;
  c.width = Math.ceil(Math.max(w1, w2)) + pad * 2;
  c.height = subtitle ? 116 : 82;
  ctx = c.getContext('2d')!;

  ctx.fillStyle = 'rgba(13, 18, 26, 0.90)';
  ctx.beginPath();
  ctx.roundRect(3, 3, c.width - 6, c.height - 6, 16);
  ctx.fill();
  ctx.strokeStyle = accent;
  ctx.lineWidth = 4;
  ctx.stroke();

  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = 'bold 40px Georgia, serif';
  ctx.fillStyle = '#f0f4f8';
  ctx.fillText(title, c.width / 2, subtitle ? 42 : c.height / 2 + 1);

  if (subtitle) {
    ctx.font = 'bold 22px monospace';
    ctx.fillStyle = accent;
    ctx.fillText(subtitle, c.width / 2, 84);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.anisotropy = 4;
  return { tex, w: c.width, h: c.height };
}

function makeLabelSprite(title: string, subtitle: string, accent = '#d4a84f', scale = 0.01): THREE.Sprite {
  const { tex, w, h } = makeLabelTexture(title, subtitle, accent);
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false }));
  sp.scale.set(w * scale, h * scale, 1);
  return sp;
}

export class RotundaScene {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene: THREE.Scene;
  private readonly camera: THREE.PerspectiveCamera;
  private readonly controls: OrbitControls;
  private readonly clock = new THREE.Clock();
  private readonly pickables: THREE.Object3D[] = [];
  private readonly floatingGems: THREE.Mesh[] = [];
  private readonly doors: Record<string, DoorEntry> = {};
  private readonly innerPodiums: Record<string, InnerPodiumEntry> = {};
  private lang: LanguageCode = 'en';
  private lastCaseData: CaseDetail | null = null;
  private readonly binderMeshGrp: THREE.Group;
  private readonly halo: THREE.Mesh;
  private binderLabel: THREE.Sprite;
  private readonly podiumGrp: THREE.Group;
  private camGoalPos: THREE.Vector3 | null = null;
  private camGoalTarget: THREE.Vector3 | null = null;
  private onWizardFrame: ((t: number) => void) | null = null;

  constructor(container: HTMLElement, onSelectRoom: (room: RoomId) => void) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setSize(window.innerWidth, window.innerHeight);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.12;
    container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x0b0f15);
    this.scene.fog = new THREE.FogExp2(0x0b0f15, 0.0155);

    this.camera = new THREE.PerspectiveCamera(52, window.innerWidth / window.innerHeight, 0.1, 180);
    this.camera.position.set(0, 9.8, 16.8);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.target.set(0, 3.6, -2.0);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.06;
    this.controls.minDistance = 7.5;
    this.controls.maxDistance = 18.0;
    this.controls.maxPolarAngle = Math.PI * 0.47;
    this.controls.minPolarAngle = 0.25;

    // Balanced stone illumination + warm antique brass rotunda glow
    this.scene.add(new THREE.HemisphereLight(0xc2d5ec, 0x1b2433, 1.45));
    const keyLight = new THREE.DirectionalLight(0xfff4e0, 1.65);
    keyLight.position.set(16, 30, 18);
    this.scene.add(keyLight);

    const centerWarm = new THREE.PointLight(0xffd794, 95, 44, 1.45);
    centerWarm.position.set(0, 12.5, 0);
    this.scene.add(centerWarm);

    const coolFill = new THREE.DirectionalLight(0x78b7ff, 0.85);
    coolFill.position.set(-20, 16, -18);
    this.scene.add(coolFill);

    // Stone & Antique Brass Materials
    const stoneMat = new THREE.MeshStandardMaterial({ color: 0x414f63, roughness: 0.78, metalness: 0.08 });
    const stoneLightMat = new THREE.MeshStandardMaterial({ color: 0x56667c, roughness: 0.72, metalness: 0.12 });
    const stoneDarkMat = new THREE.MeshStandardMaterial({ color: 0x222b38, roughness: 0.86, metalness: 0.08 });
    const floorMat = new THREE.MeshStandardMaterial({ color: 0x18202c, roughness: 0.68, metalness: 0.18 });
    const brassMat = new THREE.MeshStandardMaterial({ color: 0xdcb25a, roughness: 0.30, metalness: 0.82 });
    const brassGlowMat = new THREE.MeshStandardMaterial({ color: 0xf4cf82, emissive: 0xd4a84f, emissiveIntensity: 0.55, roughness: 0.28, metalness: 0.72 });
    const doorWoodMat = new THREE.MeshStandardMaterial({ color: 0x2a3545, roughness: 0.6, metalness: 0.24 });

    // Circular Floor & Inlaid Brass Rings
    const floorDisk = new THREE.Mesh(new THREE.CylinderGeometry(23.5, 24.0, 0.6, 64), floorMat);
    floorDisk.position.y = -0.3;
    this.scene.add(floorDisk);

    [5.2, 10.8, 17.6, 21.8].forEach((r, idx) => {
      const ring = new THREE.Mesh(
        new THREE.RingGeometry(r - 0.09, r + 0.09, 72),
        new THREE.MeshBasicMaterial({ color: idx === 0 ? 0xd4a84f : 0x303c4d, side: THREE.DoubleSide }),
      );
      ring.rotation.x = -Math.PI / 2;
      ring.position.y = 0.02;
      this.scene.add(ring);
    });

    for (let i = 0; i < 6; i++) {
      const a = -Math.PI * 0.5 + i * (Math.PI / 3);
      const spoke = new THREE.Mesh(
        new THREE.PlaneGeometry(0.14, 13.5),
        new THREE.MeshBasicMaterial({ color: 0x263140, side: THREE.DoubleSide }),
      );
      spoke.rotation.x = -Math.PI / 2;
      spoke.rotation.z = -a + Math.PI / 2;
      spoke.position.set(Math.cos(a) * 11.8, 0.015, Math.sin(a) * 11.8);
      this.scene.add(spoke);
    }

    // Outer Circular Wall + Cornice + Brass Crown + Oculus
    const outerWall = new THREE.Mesh(
      new THREE.CylinderGeometry(22.6, 22.8, 13.5, 64, 1, true),
      new THREE.MeshStandardMaterial({ color: 0x232d3b, roughness: 0.88, side: THREE.BackSide }),
    );
    outerWall.position.y = 6.75;
    this.scene.add(outerWall);

    const cornice = new THREE.Mesh(new THREE.TorusGeometry(19.6, 0.55, 12, 72), stoneLightMat);
    cornice.rotation.x = Math.PI / 2;
    cornice.position.y = 12.2;
    this.scene.add(cornice);

    const brassCrown = new THREE.Mesh(new THREE.TorusGeometry(19.1, 0.11, 10, 72), brassMat);
    brassCrown.rotation.x = Math.PI / 2;
    brassCrown.position.y = 11.55;
    this.scene.add(brassCrown);

    const oculus = new THREE.Mesh(new THREE.TorusGeometry(9.2, 0.22, 12, 64), brassGlowMat);
    oculus.rotation.x = Math.PI / 2;
    oculus.position.y = 15.2;
    this.scene.add(oculus);

    // 12 Fluted Stone Pillars in Circular Colonnade
    const pillarRadius = 19.6;
    for (let i = 0; i < 12; i++) {
      const angle = -Math.PI * 0.5 + (i + 0.5) * ((Math.PI * 2) / 12);
      const pGrp = new THREE.Group();
      pGrp.position.set(Math.cos(angle) * pillarRadius, 0, Math.sin(angle) * pillarRadius);

      const plinth = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.9, 2.1), stoneDarkMat);
      plinth.position.y = 0.45;
      pGrp.add(plinth);

      const baseRing = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 1.05, 0.45, 16), stoneLightMat);
      baseRing.position.y = 1.1;
      pGrp.add(baseRing);

      const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.76, 0.88, 9.8, 16), stoneMat);
      shaft.position.y = 6.2;
      pGrp.add(shaft);

      const neckBrass = new THREE.Mesh(new THREE.TorusGeometry(0.8, 0.06, 8, 24), brassMat);
      neckBrass.rotation.x = Math.PI / 2;
      neckBrass.position.y = 10.9;
      pGrp.add(neckBrass);

      const capital = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.65, 2.2), stoneLightMat);
      capital.position.y = 11.45;
      pGrp.add(capital);

      const sconce = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.75, 0.24), new THREE.MeshBasicMaterial({ color: 0xf4cf84 }));
      sconce.position.set(-Math.cos(angle) * 0.9, 6.2, -Math.sin(angle) * 0.9);
      pGrp.add(sconce);

      this.scene.add(pGrp);
    }

    // Center Stone & Brass Podium: THE BINDER
    this.podiumGrp = new THREE.Group();
    const step1 = new THREE.Mesh(new THREE.CylinderGeometry(4.4, 4.8, 0.35, 48), stoneDarkMat);
    step1.position.y = 0.175;
    this.podiumGrp.add(step1);

    const step2 = new THREE.Mesh(new THREE.CylinderGeometry(3.4, 3.7, 0.35, 48), stoneMat);
    step2.position.y = 0.525;
    this.podiumGrp.add(step2);

    const daisRing = new THREE.Mesh(new THREE.TorusGeometry(3.55, 0.08, 10, 48), brassMat);
    daisRing.rotation.x = Math.PI / 2;
    daisRing.position.y = 0.72;
    this.podiumGrp.add(daisRing);

    const lectern = new THREE.Mesh(new THREE.CylinderGeometry(1.45, 1.85, 1.9, 32), stoneLightMat);
    lectern.position.y = 1.65;
    lectern.userData.room = 'binder';
    this.podiumGrp.add(lectern);
    this.pickables.push(lectern);

    const lecternRim = new THREE.Mesh(new THREE.TorusGeometry(1.52, 0.09, 10, 40), brassMat);
    lecternRim.rotation.x = Math.PI / 2;
    lecternRim.position.y = 2.6;
    this.podiumGrp.add(lecternRim);

    this.binderMeshGrp = new THREE.Group();
    this.binderMeshGrp.position.y = 3.55;

    const binderCover = new THREE.Mesh(
      new THREE.BoxGeometry(1.75, 0.38, 2.25),
      new THREE.MeshStandardMaterial({ color: 0x1d2b3f, roughness: 0.45, metalness: 0.25 }),
    );
    binderCover.rotation.x = 0.22;
    binderCover.userData.room = 'binder';
    this.binderMeshGrp.add(binderCover);
    this.pickables.push(binderCover);

    const binderSpine = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.42, 2.28), brassGlowMat);
    binderSpine.position.set(-0.88, 0, 0);
    binderSpine.rotation.x = 0.22;
    this.binderMeshGrp.add(binderSpine);

    const binderPages = new THREE.Mesh(
      new THREE.BoxGeometry(1.62, 0.26, 2.12),
      new THREE.MeshStandardMaterial({ color: 0xe9e1cf, roughness: 0.85 }),
    );
    binderPages.position.set(0.05, 0, 0);
    binderPages.rotation.x = 0.22;
    this.binderMeshGrp.add(binderPages);
    this.podiumGrp.add(this.binderMeshGrp);

    this.halo = new THREE.Mesh(
      new THREE.TorusGeometry(2.35, 0.05, 8, 56),
      new THREE.MeshBasicMaterial({ color: 0xd4a84f, transparent: true, opacity: 0.85 }),
    );
    this.halo.rotation.x = Math.PI / 2;
    this.halo.position.y = 3.55;
    this.podiumGrp.add(this.halo);

    this.binderLabel = makeLabelSprite('THE BINDER', 'LIVE CASE HUB', '#f0ca78', 0.0066);
    this.binderLabel.position.y = 5.05;
    this.podiumGrp.add(this.binderLabel);
    this.scene.add(this.podiumGrp);

    // Inner Ring: 4 Spacious Prep Podiums (Each opens its OWN dedicated drawer — zero teleports!)
    INNER_PODIUMS.forEach((st, i) => {
      const a = st.angle;
      const r = 9.4;
      const px = Math.cos(a) * r;
      const pz = Math.sin(a) * r;
      const g = new THREE.Group();
      g.position.set(px, 0, pz);

      const ped = new THREE.Mesh(new THREE.CylinderGeometry(0.76, 0.92, 1.55, 16), stoneMat);
      ped.position.y = 0.775;
      ped.userData.room = st.id;
      g.add(ped);
      this.pickables.push(ped);

      const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.84, 0.18, 16), brassMat);
      cap.position.y = 1.62;
      cap.userData.room = st.id;
      g.add(cap);
      this.pickables.push(cap);

      const gemMat = new THREE.MeshStandardMaterial({
        color: st.color,
        emissive: st.color,
        emissiveIntensity: 0.75,
        roughness: 0.25,
        metalness: 0.35,
      });
      const gem = new THREE.Mesh(new THREE.OctahedronGeometry(0.46), gemMat);
      gem.position.y = 2.6;
      gem.userData = { room: st.id, baseY: 2.6, phase: i * 1.4 };
      g.add(gem);
      this.pickables.push(gem);
      this.floatingGems.push(gem);

      const lbl = makeLabelSprite(st.label, st.sub, st.hex, 0.0074);
      lbl.position.y = 3.75;
      g.add(lbl);
      this.scene.add(g);

      this.innerPodiums[st.id] = { pos: new THREE.Vector3(px, 2.2, pz), angle: a, gemMat, group: g, label: lbl };
    });

    // Outer Ring: 6 Real Courthouse Stone Archway Doors
    const doorRadius = 20.6;
    OUTER_DOORS.forEach((d) => {
      const grp = new THREE.Group();
      grp.position.set(Math.cos(d.angle) * doorRadius, 0, Math.sin(d.angle) * doorRadius);
      grp.lookAt(0, 0, 0);

      const frameLeft = new THREE.Mesh(new THREE.BoxGeometry(0.7, 7.2, 0.9), stoneLightMat);
      frameLeft.position.set(-2.35, 3.6, 0);
      grp.add(frameLeft);
      const frameRight = frameLeft.clone();
      frameRight.position.x = 2.35;
      grp.add(frameRight);

      const lintel = new THREE.Mesh(new THREE.BoxGeometry(5.6, 0.9, 1.05), stoneLightMat);
      lintel.position.set(0, 7.55, 0);
      grp.add(lintel);

      const doorSlab = new THREE.Mesh(new THREE.BoxGeometry(4.0, 7.0, 0.45), doorWoodMat);
      doorSlab.position.set(0, 3.5, -0.15);
      doorSlab.userData.room = d.id;
      grp.add(doorSlab);
      this.pickables.push(doorSlab);

      [-0.25, 0.25].forEach((hx) => {
        const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.75, 10), brassMat);
        handle.position.set(hx, 3.2, 0.16);
        grp.add(handle);
      });

      const glowMat = new THREE.MeshStandardMaterial({
        color: d.color,
        emissive: d.color,
        emissiveIntensity: d.id === 'clerk' ? 1.35 : d.id === 'jury' ? 0.25 : 0.75,
        roughness: 0.3,
      });
      const glowBar = new THREE.Mesh(new THREE.BoxGeometry(4.3, 0.22, 0.3), glowMat);
      glowBar.position.set(0, 8.2, 0.22);
      grp.add(glowBar);

      const beacon = new THREE.Mesh(new THREE.OctahedronGeometry(0.45), glowMat);
      beacon.position.set(0, 9.25, 0.4);
      beacon.userData = { room: d.id, baseY: 9.25, phase: d.angle };
      grp.add(beacon);
      this.pickables.push(beacon);
      this.floatingGems.push(beacon);

      const lbl = makeLabelSprite(d.title, d.sub, d.hex, 0.0092);
      lbl.position.set(0, 6.2, 0.95);
      grp.add(lbl);

      this.scene.add(grp);
      this.doors[d.id] = { glowMat, angle: d.angle, group: grp, label: lbl };
    });

    // Raycasting pointer click handler
    const ray = new THREE.Raycaster();
    const ptr = new THREE.Vector2();
    let downX = 0;
    let downY = 0;
    this.renderer.domElement.addEventListener('pointerdown', (e) => {
      downX = e.clientX;
      downY = e.clientY;
      this.camGoalPos = null;
      this.camGoalTarget = null;
    });
    this.renderer.domElement.addEventListener('pointerup', (e) => {
      if (Math.hypot(e.clientX - downX, e.clientY - downY) > 7) return;
      ptr.x = (e.clientX / window.innerWidth) * 2 - 1;
      ptr.y = -(e.clientY / window.innerHeight) * 2 + 1;
      ray.setFromCamera(ptr, this.camera);
      const hit = ray.intersectObjects(this.pickables, false)[0];
      if (hit && hit.object.userData.room) {
        onSelectRoom(hit.object.userData.room as RoomId);
      }
    });

    window.addEventListener('resize', () => {
      this.camera.aspect = window.innerWidth / window.innerHeight;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(window.innerWidth, window.innerHeight);
    });

    this.animate();
  }

  public setWizardFrameCallback(cb: (t: number) => void): void {
    this.onWizardFrame = cb;
  }

  private replaceSprite(
    parent: THREE.Group,
    oldSprite: THREE.Sprite,
    title: string,
    sub: string,
    accent: string,
    scale: number,
  ): THREE.Sprite {
    const pos = oldSprite.position.clone();
    parent.remove(oldSprite);
    oldSprite.material.map?.dispose();
    oldSprite.material.dispose();
    const next = makeLabelSprite(title, sub, accent, scale);
    next.position.copy(pos);
    parent.add(next);
    return next;
  }

  public setLanguage(lang: LanguageCode): void {
    this.lang = lang;
    if (this.lastCaseData) {
      this.syncCaseVisuals(this.lastCaseData);
    }
  }

  public syncCaseVisuals(caseData: CaseDetail): void {
    this.lastCaseData = caseData;
    const es = this.lang === 'es';
    const proc = caseData.proceeding_profile;

    // Update Center Binder Readiness sprite
    this.binderLabel = this.replaceSprite(
      this.podiumGrp,
      this.binderLabel,
      es ? 'LA CARPETA' : 'THE BINDER',
      `${es ? 'CENTRO DEL CASO' : 'LIVE CASE HUB'} · ${caseData.truth.counts.readiness_score}/90`,
      '#f0ca78',
      0.0066,
    );

    // Update Inner Podium plaques (EN/ES + Discovery Gate state)
    INNER_PODIUMS.forEach((st) => {
      const pod = this.innerPodiums[st.id];
      if (!pod) return;
      let sub = es ? st.subEs : st.sub;
      let hex = st.hex;
      if (st.id === 'podium_discovery') {
        if (caseData.judgment_entered) {
          sub = es ? 'CERRADO · POST-FALLO' : 'CLOSED · POST-JUDGMENT';
          hex = '#94a3b8';
        } else if (!caseData.discovery_open) {
          sub = es ? 'BLOQUEADO · PRE-REQUISITO' : 'GATED · PREREQUISITE';
          hex = '#94a3b8';
        }
      }
      pod.label = this.replaceSprite(pod.group, pod.label, es ? st.labelEs : st.label, sub, hex, 0.0074);
    });

    // Update Outer Door plaques & ripeness lighting (EN/ES + Post-Judgment + Track Rules)
    OUTER_DOORS.forEach((d) => {
      const door = this.doors[d.id];
      if (!door) return;
      let col = d.color;
      let hex = d.hex;
      let sub = es ? d.subEs : d.sub;
      let intensity = 0.75;

      if (d.id === 'clerk') {
        if (caseData.judgment_entered) {
          col = 0x64748b;
          hex = '#94a3b8';
          sub = es ? 'CERRADO · POST-FALLO' : 'CLOSED · POST-JUDGMENT';
          intensity = 0.25;
        } else if (caseData.answer_filed) {
          col = 0x3fb950;
          hex = '#7ee787';
          sub = es ? 'PRESENTADO · ESCRITOS' : 'FILED · FILINGS & E-FILE';
          intensity = 0.85;
        } else {
          col = 0xd4a84f;
          hex = '#f0ca78';
          sub = es ? 'REQUERIDO · ESCRITOS' : 'REQUIRED · FILINGS & E-FILE';
          intensity = 1.35;
        }
      } else if (d.id === 'jury') {
        if (caseData.judgment_entered) {
          col = 0x64748b;
          hex = '#94a3b8';
          sub = es ? 'CERRADO · POST-FALLO' : 'CLOSED · POST-JUDGMENT';
          intensity = 0.25;
        } else if (!proc.jury_fee_applies) {
          col = 0x58a6ff;
          hex = '#8cc4ff';
          sub =
            proc.id === 'administrative'
              ? es ? 'ALJ · SIN JURADO' : 'ALJ · NO CIVIL JURY'
              : es ? '6ª ENMIENDA · PENAL' : '6TH AMEND. · CRIMINAL';
          intensity = 0.75;
        } else if (caseData.jury_demand_filed) {
          col = 0xd4a84f;
          hex = '#f0ca78';
          sub = es ? 'ACTIVO · VOIR DIRE' : 'UNLOCKED · VOIR DIRE';
          intensity = 1.2;
        } else {
          col = 0x64748b;
          hex = '#94a3b8';
          sub = es ? 'BLOQUEADO · SOLO JUEZ' : 'GATED · BENCH MODE';
          intensity = 0.25;
        }
      } else if (d.id === 'appeals') {
        if (caseData.judgment_entered) {
          col = 0xf85149;
          hex = '#ff8c82';
          sub = es ? 'ÚNICA OPCIÓN · APELACIÓN' : 'ONLY OPTION · APPEAL CLOCK';
          intensity = 1.35;
        } else {
          col = 0x64748b;
          hex = '#94a3b8';
          sub = es ? 'BLOQUEADO · PRE-FALLO' : 'GATED · PRE-JUDGMENT';
          intensity = 0.25;
        }
      }

      door.glowMat.color.setHex(col);
      door.glowMat.emissive.setHex(col);
      door.glowMat.emissiveIntensity = intensity;
      door.label = this.replaceSprite(door.group, door.label, es ? d.titleEs : d.title, sub, hex, 0.0092);
    });
  }

  public focusRoom(roomId: RoomId): void {
    if (roomId === 'binder') {
      this.camGoalPos = new THREE.Vector3(0, 8.8, 14.5);
      this.camGoalTarget = new THREE.Vector3(0, 3.2, 0);
      return;
    }
    const pod = this.innerPodiums[roomId];
    if (pod) {
      // Focus cleanly on THAT exact inner stone podium — ZERO teleporting to an outer door!
      const a = pod.angle;
      this.camGoalPos = new THREE.Vector3(Math.cos(a) * 15.8, 6.6, Math.sin(a) * 15.8);
      this.camGoalTarget = new THREE.Vector3(pod.pos.x, 2.2, pod.pos.z);
      return;
    }
    const d = this.doors[roomId];
    if (!d) return;
    const a = d.angle;
    this.camGoalPos = new THREE.Vector3(-Math.cos(a) * 12.2, 8.4, -Math.sin(a) * 12.2);
    this.camGoalTarget = new THREE.Vector3(Math.cos(a) * 14.5, 4.6, Math.sin(a) * 14.5);
  }

  public resetHeroView(): void {
    this.camGoalPos = new THREE.Vector3(0, 9.8, 16.8);
    this.camGoalTarget = new THREE.Vector3(0, 3.6, -2.0);
  }

  private animate = (): void => {
    requestAnimationFrame(this.animate);
    const t = this.clock.getElapsedTime();

    this.binderMeshGrp.position.y = 3.55 + Math.sin(t * 1.1) * 0.1;
    this.binderMeshGrp.rotation.y = Math.sin(t * 0.45) * 0.25;
    this.halo.rotation.z = t * 0.35;

    if (document.body.classList.contains('wizard-open')) {
      if (this.onWizardFrame) this.onWizardFrame(t);
      this.camera.position.x = Math.sin(t * 0.14) * 16.2;
      this.camera.position.z = Math.cos(t * 0.14) * 16.2;
      this.camera.position.y = 9.4;
      this.controls.target.set(0, 3.6, 0);
    } else if (this.camGoalPos && this.camGoalTarget) {
      this.camera.position.lerp(this.camGoalPos, 0.065);
      this.controls.target.lerp(this.camGoalTarget, 0.065);
      if (this.camera.position.distanceTo(this.camGoalPos) < 0.15) {
        this.camGoalPos = null;
        this.camGoalTarget = null;
      }
    }

    for (const g of this.floatingGems) {
      g.position.y = (g.userData.baseY as number) + Math.sin(t * 1.5 + (g.userData.phase as number)) * 0.14;
      g.rotation.y += 0.012;
    }

    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  };
}
