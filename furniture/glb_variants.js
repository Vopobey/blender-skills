/* glb_variants.js — загрузка лёгких .glb мебели, подгонка под размеры и смена текстур.
   Используется в planner/index.html и test_variants.html (three 0.163).

   Соглашения модели (см. scripts/lib/common.py):
   - начало координат — центр основания на полу, перед = +Z, вверх = +Y, 1 unit = 1 м;
   - node.extras.fit  = {x:[A0,A1], y:[..], z:[..]} — растягиваемая деталь (габарит);
     node.extras.pos  = {x:A, y:A, z:A}             — фиксированная деталь fix_* (только перенос);
     привязка A = [off, k]: координата = off + k * размер (x: W, y: H, z: D);
   - frame:"slot" — детали секции (x от центра ячейки, k * ширина ячейки),
     variant:"d1"/"d2" — набор дверей, role:"partition" — перегородка между секциями,
     repeat:{axis,from,to,pitch,t} — повтор по высоте (полки);
   - материалы-слоты: mat_body, mat_front, mat_top, mat_edge, mat_metal, mat_fabric, mat_glass.
*/
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {DRACOLoader} from 'three/addons/loaders/DRACOLoader.js';

export const GLB = {
  base: 'models/', texBase: 'textures/',
  dracoPath: 'https://cdn.jsdelivr.net/npm/three@0.163.0/examples/jsm/libs/draco/gltf/',
  margin: 0.012,            // зона у края детали, которая не растягивается (фаски)
};
const tplCache = new Map();   // id -> Promise<{scene, meta}>
const texCache = new Map();   // file -> THREE.Texture
let catPromise = null, loader = null;

function getLoader() {
  if (!loader) {
    const draco = new DRACOLoader();
    draco.setDecoderPath(GLB.dracoPath);
    loader = new GLTFLoader();
    loader.setDRACOLoader(draco);
  }
  return loader;
}
const parse = v => (typeof v === 'string' && /^[\[{]/.test(v)) ? JSON.parse(v) : v;

/** Загрузить шаблон типа (лениво, один раз). Возвращает null, если файла нет. */
export function loadTemplate(id, file) {
  if (tplCache.has(id)) return tplCache.get(id);
  const p = (async () => {
    const [gltf, meta] = await Promise.all([
      getLoader().loadAsync(GLB.base + (file || id + '.glb')),
      fetch(GLB.base + id + '.json').then(r => r.ok ? r.json() : {}).catch(() => ({})),
    ]);
    const scene = gltf.scene;
    scene.traverse(o => {
      for (const k of ['fit', 'pos', 'repeat', 'knots']) if (o.userData[k] !== undefined) o.userData[k] = parse(o.userData[k]);
      if (o.isMesh) {
        o.castShadow = o.receiveShadow = true;
        const pa = o.geometry.attributes.position;
        o.geometry.userData.orig = Float32Array.from({length: pa.count * 3}, (_, i) => pa.getComponent(Math.floor(i / 3), i % 3));
      }
    });
    return {scene, meta};
  })();
  tplCache.set(id, p);
  p.catch(() => tplCache.delete(id));
  return p;
}

/* ---------------- вычисление привязок ---------------- */
function evA(a, axis, S, slot) {
  if (axis === 'x' && slot) return slot.c + a[0] + a[1] * slot.w;
  return a[0] + a[1] * S[axis];
}
function remap(c, p0, p1, q0, q1, m) {
  m = Math.min(m, (p1 - p0) * 0.49);
  if (c <= p0 + m) return q0 + (c - p0);
  if (c >= p1 - m) return q1 - (p1 - c);
  const t = (c - (p0 + m)) / ((p1 - m) - (p0 + m));
  return (q0 + m) + t * ((q1 - m) - (q0 + m));
}

/** UV в метрах: V вдоль волокон (вертикально; у столешницы — вдоль длинной стороны). */
function uvMeters(geo, slot, topLongX) {
  const p = geo.attributes.position, n = geo.attributes.normal;
  let uv = geo.attributes.uv;
  if (!uv) { uv = new THREE.BufferAttribute(new Float32Array(p.count * 2), 2); geo.setAttribute('uv', uv); }
  else if (!(uv.array instanceof Float32Array)) { uv = new THREE.BufferAttribute(new Float32Array(p.count * 2), 2); geo.setAttribute('uv', uv); }
  for (let i = 0; i < p.count; i++) {
    const nx = Math.abs(n.getX(i)), ny = Math.abs(n.getY(i)), nz = Math.abs(n.getZ(i));
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    let u, v;
    if (ny >= nx && ny >= nz) { if (slot === 'top' && !topLongX) { u = x; v = z; } else { u = z; v = x; } }
    else if (nx >= nz) { u = z; v = y; }
    else { u = x; v = y; }
    uv.setXY(i, u, v);
  }
  uv.needsUpdate = true;
}

function remapKnots(c, K, axis, S, slot) {
  const e = i => evA(K[i][1], axis, S, slot);
  if (c <= K[0][0]) return e(0) + (c - K[0][0]);
  for (let i = 0; i < K.length - 1; i++) {
    if (c <= K[i + 1][0]) {
      const t = (c - K[i][0]) / ((K[i + 1][0] - K[i][0]) || 1);
      return e(i) + t * (e(i + 1) - e(i));
    }
  }
  return e(K.length - 1) + (c - K[K.length - 1][0]);
}

function fitMeshes(node, S, slot, yOverride) {
  const f = node.userData.fit;
  const q = {};
  for (const a of 'xyz') q[a] = [evA(f[a][0], a, S, slot), evA(f[a][1], a, S, slot)];
  if (yOverride) q.y = yOverride;
  node.traverse(o => {
    if (!o.isMesh) return;
    const orig = o.geometry.userData.orig;
    const g = o.geometry.clone();
    g.userData = {orig};
    // fit задан в координатах модели; узел растягиваемой детали стоит в начале координат
    const box = node.userData._origBox || (node.userData._origBox = boxOfNode(node));
    const pa = new THREE.BufferAttribute(new Float32Array(orig.length), 3);
    for (let i = 0; i < orig.length; i += 3) {
      const mg = node.userData.m || GLB.margin, K = node.userData.knots || {};
      pa.array[i] = K.x ? remapKnots(orig[i], K.x, 'x', S, slot) : remap(orig[i], box.min.x, box.max.x, q.x[0], q.x[1], mg);
      pa.array[i + 1] = K.y ? remapKnots(orig[i + 1], K.y, 'y', S, slot) : remap(orig[i + 1], box.min.y, box.max.y, q.y[0], q.y[1], mg);
      pa.array[i + 2] = K.z ? remapKnots(orig[i + 2], K.z, 'z', S, slot) : remap(orig[i + 2], box.min.z, box.max.z, q.z[0], q.z[1], mg);
    }
    g.setAttribute('position', pa);
    if (!(g.attributes.normal.array instanceof Float32Array)) g.setAttribute('normal', new THREE.BufferAttribute(Float32Array.from({length: g.attributes.normal.count * 3}, (_, i) => g.attributes.normal.getComponent(Math.floor(i / 3), i % 3)), 3));
    const slotName = (o.material.name || '').replace(/^mat_/, '');
    uvMeters(g, slotName, S.x >= S.z);
    g.computeBoundingBox(); g.computeBoundingSphere();
    o.geometry = g;
  });
}
function boxOfNode(node) {
  const b = new THREE.Box3();
  node.traverse(o => {
    if (!o.isMesh) return;
    const a = o.geometry.userData.orig;
    for (let i = 0; i < a.length; i += 3) b.expandByPoint(new THREE.Vector3(a[i], a[i + 1], a[i + 2]));
  });
  return b;
}

/* ---------------- секции ---------------- */
function sectionsFor(meta, S) {
  const r = meta.rules || {};
  if (!r.sections || !r.slot) return null;
  const n = (r.sections.find(s => S.x <= s.maxW) || r.sections[r.sections.length - 1]).n;
  const x0 = evA(r.slot.x0, 'x', S), x1 = evA(r.slot.x1, 'x', S), t = r.slot.partitionT || 0;
  const w = (x1 - x0 - (n - 1) * t) / n;
  const variant = (r.doorsPerSection || []).find(v => w <= v.maxSlotW)?.variant;
  const slots = [], walls = [];
  for (let i = 0; i < n; i++) {
    const c = x0 + w / 2 + i * (w + t);
    slots.push({c, w});
    if (i) walls.push({c: c - w / 2 - t / 2, w: 0});
  }
  return {n, slots, walls, variant};
}

/**
 * Новый экземпляр модели под размер it.w, it.d, it.h.
 * Геометрия фиксированных деталей общая с шаблоном, растягиваемые — свои копии.
 */
export function instantiate(tpl, it) {
  const {scene, meta} = tpl;
  const fixed = meta.fixed;
  const S = fixed ? {x: meta.size.w, y: meta.size.h, z: meta.size.d} : {x: it.w, y: it.h, z: it.d};
  if (meta.rules && meta.rules.square) S.z = S.x;          // круглый стол: диаметр по ширине
  const root = new THREE.Group();
  root.name = scene.name || meta.id;
  // свои материалы на экземпляр (для перекраски), геометрия общая
  const mats = new Map();
  const cloneMat = m => { if (!mats.has(m.name)) mats.set(m.name, m.clone()); return mats.get(m.name); };
  const sec = sectionsFor(meta, S);
  const src = scene.children.length === 1 && !scene.children[0].isMesh ? scene.children[0].children : scene.children;

  for (const node of src) {
    const ud = node.userData;
    let copies = [{slot: null}];
    if (ud.role === 'partition') copies = sec ? sec.walls.map(w => ({slot: w})) : [];
    else if (ud.frame === 'slot') {
      if (!sec || (ud.variant && ud.variant !== sec.variant)) copies = [];
      else copies = sec.slots.map(s => ({slot: s}));
    }
    // повторы (полки): несколько позиций по высоте
    if (ud.repeat && copies.length) {
      const r = ud.repeat, a = evA(r.from, 'y', S), b = evA(r.to, 'y', S);
      if (r.mode === 'cells') {
        // ящики: ярус делится на n равных ячеек (n = round(высота / шаг), не меньше min)
        const n = Math.max(r.min || 1, Math.round((b - a) / r.pitch)), ch = (b - a) / n, g = (r.gap || 0) / 2;
        copies = copies.flatMap(c => Array.from({length: n}, (_, i) =>
          ({...c, y: [a + i * ch + g, a + (i + 1) * ch - g], cellTop: a + (i + 1) * ch})));
      } else {
        const n = Math.max(0, Math.round((b - a) / r.pitch) - 1);
        const ys = Array.from({length: n}, (_, i) => a + (b - a) * (i + 1) / (n + 1));
        copies = copies.flatMap(c => ys.map(y => ({...c, y: [y - r.t / 2, y + r.t / 2]})));
      }
    }
    for (const c of copies) {
      const k = node.clone(true);
      k.traverse(o => { if (o.isMesh) { o.material = cloneMat(o.material); o.castShadow = o.receiveShadow = true; } });
      if (ud.fit && !fixed) {
        k.userData._origBox = node.userData._origBox || (node.userData._origBox = boxOfNode(node));
        fitMeshes(k, S, c.slot, c.y);
      } else if (ud.pos && !fixed) {
        const sl = (ud.frame === 'slot' || ud.role === 'partition') ? c.slot : null;
        const y = (c.cellTop !== undefined && ud.repeat && ud.repeat.cellY !== undefined)
          ? c.cellTop + ud.repeat.cellY : evA(ud.pos.y, 'y', S);
        k.position.set(evA(ud.pos.x, 'x', S, sl), y, evA(ud.pos.z, 'z', S));
      }
      root.add(k);
    }
  }
  // зеркальный вариант (эргономичный «правый» и т. п.): rules.flip = "mirrorX"
  if (meta.rules && meta.rules.flip === 'mirrorX' && it.flip) root.scale.x = -1;
  root.userData = {type: meta.id, meta, materials: mats, size: {...S}};
  return root;
}

/* ---------------- текстуры ---------------- */
export function textureCatalog() {
  if (!catPromise) catPromise = fetch(GLB.texBase + 'catalog.json').then(r => r.json())
    .then(j => Object.fromEntries(j.textures.map(t => [t.id, t])));
  return catPromise;
}
function loadTex(file, srgb, tileMm) {
  const key = file + '|' + tileMm;
  if (!texCache.has(key)) {
    const t = new THREE.TextureLoader().load(GLB.texBase + file);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    const rep = 1000 / (tileMm || 1000);   // UV в метрах
    t.repeat.set(rep, rep);
    t.anisotropy = 4;
    texCache.set(key, t);
  }
  return texCache.get(key);
}

/**
 * Применить текстуру каталога к слоту (body|front|top|fabric...).
 * Кромка (mat_edge) подбирается автоматически по корпусу (body); у столешницы кромка
 * того же декора, что и она сама (входит в mat_top). Пока нет пар кромок, цвет = edgeHex (оценка).
 */
export async function setMaterialTexture(root, slot, textureId, opts = {}) {
  const cat = await textureCatalog();
  const e = cat[textureId];
  if (!e) throw new Error('нет текстуры ' + textureId);
  const mats = root.userData.materials;
  const m = mats.get('mat_' + slot);
  if (!m) return false;
  if (e.base) { m.map = loadTex(e.base, true, e.tileMm); m.color.set(0xffffff); }
  if (e.normal) { m.normalMap = loadTex(e.normal, false, e.tileMm); m.normalScale.set(0.6, 0.6); }
  if (opts.color && !e.base) m.color.set(opts.color);
  m.needsUpdate = true;
  const edge = mats.get('mat_edge');
  const edgeFollows = 'body';
  if (edge && slot === edgeFollows) {
    const ed = e.edge && cat[e.edge];
    if (ed && ed.base) { edge.map = loadTex(ed.base, true, ed.tileMm); edge.color.set(0xffffff); }
    else { edge.map = null; edge.color.set(e.edgeHex || '#888888'); }
    edge.needsUpdate = true;
  }
  (root.userData.tex ||= {})[slot] = textureId;
  return true;
}

/** Старая окраска it.color (hex): красит mat_body, mat_front и mat_top (у мягкой мебели — mat_fabric).
 *  Столешница тоже — в старых проектах планировщика предмет красился целиком. */
export function setColor(root, hex) {
  const mats = root.userData.materials;
  const targets = ['mat_body', 'mat_front', 'mat_top'].filter(n => mats.has(n));
  if (!targets.length && mats.has('mat_fabric')) targets.push('mat_fabric');
  for (const n of targets) {
    const m = mats.get(n);
    if (n !== 'mat_fabric') m.map = null;
    m.color.set(hex);
    m.needsUpdate = true;
  }
}

/** Применить значения по умолчанию из json (defaults). */
export async function applyDefaults(root) {
  const d = root.userData.meta.defaults || {};
  for (const [slot, v] of Object.entries(d)) {
    if (typeof v === 'string') await setMaterialTexture(root, slot, v);
    else if (v && v.normal) await setMaterialTexture(root, slot, v.normal, {color: v.color});
  }
}
