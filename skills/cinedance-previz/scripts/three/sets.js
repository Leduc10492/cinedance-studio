import * as T from 'three';
import { makeMannequin, pose as applyPose, POSE } from './props.js';
import { stage } from './stage.js';
const vec = (a) => new T.Vector3(...a),
  tr = ([x, y, z]) => [x, z, -y],
  sphere = new T.SphereGeometry(1, 36, 26),
  cube = new T.BoxGeometry(1, 1, 1);
const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
function ease(t, a, b) {
  const k = Math.min(1, Math.max(0, (t - a) / (b - a)));
  return k * k * (3 - 2 * k);
}
const perf = stage.performance;
// Evaluate only from time, including backwards scrubbing across a cut.
function interval(keys, t, time) {
  const n = keys.findIndex((item) => time(item) > t);
  if (n < 0) return [keys.at(-1), keys.at(-1), 0];
  if (n === 0) return [keys[0], keys[0], 0];
  const a = keys[n - 1],
    b = keys[n];
  return [a, b, (t - time(a)) / (time(b) - time(a))];
}
function curve(f, name, t, fallback = 0) {
  const keys = f.curves?.[name];
  if (!keys?.length) return fallback;
  const [a, b, u] = interval(keys, t, (l) => l[0]);
  return a[1] + (b[1] - a[1]) * ease(u, 0, 1);
}
function at(keys, t) {
  const [a, b, u] = interval(keys, t, (k) => k.t);
  return (key) => tr(mix(key ? a.joints[key] : a.center, key ? b.joints[key] : b.center, ease(u, 0, 1)));
}
const ink = {};
function color(v) {
  if (!ink[v]) {
    let rgb = new T.Color(Math.abs(v) * 0x010101);
    ink[v] =
      v < 0
        ? new T.MeshBasicMaterial({ color: rgb })
        : new T.MeshStandardMaterial({ color: rgb, roughness: 0.88 });
  }
  return ink[v];
}
function parent(g, name = '') {
  const a = new T.Group();
  a.name = name;
  g.add(a);
  return a;
}
function obj(g, geo, c, p = [0, 0, 0], s = [1, 1, 1]) {
  const m = new T.Mesh(geo, color(c));
  g.add(m);
  m.position.set(...p);
  m.scale.set(...s);
  return m;
}
const oval = (g, p, s, c) => obj(g, sphere, c, p, s),
  box = (g, p, s, c) => obj(g, cube, c, p, s);
const unitUp = vec([0, 1, 0]);
function span(mesh, A, B) {
  const d = vec(B).sub(vec(A));
  mesh.position.fromArray(mix(A, B, 0.5));
  mesh.scale.y = d.length();
  mesh.quaternion.setFromUnitVectors(unitUp, d.normalize());
  return mesh;
}
function rod(g, A, B, r, c, b = r) {
  return span(obj(g, new T.CylinderGeometry(b, r, 1, 22), c), A, B);
}
function line(g, arr, r, c) {
  const curve = new T.CatmullRomCurve3(arr.map(vec));
  return obj(g, new T.TubeGeometry(curve, Math.max(6, arr.length * 4), r, 7, false), c);
}
function patch(g, points, c) {
  const geom = new T.BufferGeometry();
  geom.setAttribute('position', new T.Float32BufferAttribute(points.flat(), 3));
  let ids = [];
  for (let i = 2; i < points.length; i++) ids.push(0, i - 1, i);
  geom.setIndex(ids);
  geom.computeVertexNormals();
  const m = obj(g, geom, c);
  m.material.side = T.DoubleSide;
  return m;
}
function environment(scene) {
  const room = parent(scene, 'room');
  const { center, half } = stage.mapView;
  if (!perf.customSet) {
    box(room, [center[0], -0.045, center[1]], [half * 6, 0.09, half * 6], 174);
    for (const [name, mark] of Object.entries(stage.marks)) {
      const [a, b] = mark.pts;
      if (!a || mark.exit) continue;
      const h = mark.low ? 0.75 : 1.24;
      let m;
      if (mark.kind === 'box' && b) {
        m = box(
          room,
          [(a[0] + b[0]) / 2, h / 2, -(a[1] + b[1]) / 2],
          [Math.max(0.04, Math.abs(a[0] - b[0])), h, Math.max(0.04, Math.abs(a[1] - b[1]))],
          133,
        );
      } else if (b) {
        const dx = b[0] - a[0],
          dy = b[1] - a[1];
        m = box(room, [a[0] + dx / 2, h / 2, -a[1] - dy / 2], [Math.hypot(dx, dy), h, 0.055], 134);
        m.rotation.y = Math.atan2(dy, dx);
      } else m = box(room, [a[0], h / 2, -a[1]], [0.2, h, 0.2], 158);
      m.name = name;
    }
    const grid = new T.GridHelper(Math.ceil(half * 6), Math.ceil(half * 12), 0x777777, 0xaaaaaa);
    grid.position.set(center[0], 0.002, center[1]);
    scene.add(grid);
  }
  for (const b of perf.boxes || []) {
    if (b.keys?.length) continue;
    let [w, d, h] = b.size;
    const m = box(room, tr(b.center), [w, h, d], Math.round((b.grey ?? 0.6) * 255));
    m.name = b.name;
    if (b.rotation) m.rotation.set(...b.rotation);
  }
  for (const r of perf.rods || []) rod(room, tr(r.a), tr(r.b), r.radius, r.tone);
  if (!perf.rain) return () => {};
  // Analytic streaks, behind the actors. Seeking a time never advances the simulation.
  const count = 4200,
    data = new Float32Array(6 * count),
    geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.BufferAttribute(data, 3));
  const rain = new T.LineSegments(
    geo,
    new T.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.52, depthWrite: false }),
  );
  rain.frustumCulled = false;
  scene.add(rain);
  let seed = 247;
  const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  const drops = Array.from({ length: count }, () => [
    center[0] + (rand() - 0.32) * 10,
    rand() * 4,
    -perf.rain - rand() * 4.8,
    0.05 + rand() * 0.15,
    2.1 + rand() * 1.4,
  ]);
  return (t) => {
    let a = 0;
    for (const [x, y, z, h, v] of drops) {
      const u = 4 - ((y + v * t) % 4),
        p = x + u * 0.21;
      data[a++] = p;
      data[a++] = u;
      data[a++] = z;
      data[a++] = p + 0.21 * h;
      data[a++] = u + h;
      data[a++] = z;
    }
    geo.attributes.position.needsUpdate = true;
  };
}
const skin = 201,
  hair = 37;
function face(g, female, f) {
  const h = parent(g, 'head');
  const base = new T.SphereGeometry(1, 64, 56),
    p = base.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i),
      y = p.getY(i),
      z = p.getZ(i),
      jaw = Math.max(0, -y);
    p.setXYZ(i, x * 0.087 * (1 - 0.235 * jaw ** 1.35), y * 0.119, z * 0.095 + 0.032 * jaw ** 2);
  }
  base.computeVertexNormals();
  obj(h, base, skin);
  const eyes = [];
  for (let side of [-1, 1]) {
    const eye = parent(h);
    eye.position.set(side * 0.034, -0.01, 0.0878);
    eye.rotation.y = side * 0.402;
    const open = parent(eye);
    oval(open, [0, 0, 0], [0.019, 0.0104, 0.0046], 235);
    oval(open, [-0.0015, 0.0006, 0.003], [0.0089, 0.00965, 0.0028], 46);
    oval(open, [-0.0015, 0.0008, 0.00445], [0.0055, 0.00695, 0.0023], 15);
    oval(open, [-0.005, 0.0046, 0.007], [0.00195, 0.0019, 0.0013], -255);
    const lid = line(
      eye,
      [
        [-side * 0.018, -0.001, 0.001],
        [-side * 0.009, 0.006, 0.0045],
        [side * 0.005, 0.009, 0.0042],
        [side * 0.016, 0.006, 0.002],
        [side * 0.022, 0.008, 0],
      ],
      0.00186,
      25,
    );
    const closed = line(
      eye,
      [
        [-side * 0.016, -0.001, 0.001],
        [0, -0.004, 0.003],
        [side * 0.013, -0.003, 0.0027],
        [side * 0.022, 0.001, 0],
      ],
      0.00165,
      23,
    );
    const brow = line(
      eye,
      [
        [-side * 0.018, 0.018, 0.001],
        [-side * 0.008, 0.02, 0.002],
        [side * 0.006, 0.022, 0.002],
        [side * 0.018, 0.019, -0.001],
      ],
      0.002,
      38,
    );
    eyes.push({ open, lid, closed, brow });
    oval(h, [side * (female ? 0.099 : 0.085), -0.016, 0.021], [0.011, 0.022, 0.016], 185);
    oval(h, [side * (female ? 0.107 : 0.093), -0.016, 0.021], [0.004, 0.014, 0.01], 132);
    if (female) {
      rod(h, [side * 0.099, -0.033, 0.02], [side * 0.1, -0.047, 0.024], 0.0016, 210);
      oval(h, [side * 0.1, -0.047, 0.024], [0.005, 0.005, 0.005], -243);
    }
  }
  oval(h, [0, -0.022, 0.091], [0.0063, 0.02, 0.0072], skin).rotation.x = -0.245;
  oval(h, [0, -0.037, 0.098], [0.008, 0.0057, 0.0062], skin);
  for (let side of [-1, 1]) oval(h, [side * 0.005, -0.041, 0.101], [0.0025, 0.0012, 0.002], 99);
  const mouth = oval(h, [0, -0.062, 0.0913], [0.016, 0.0014, 0.002], 21);
  const lower = oval(h, [0, -0.064, 0.0901], [0.013, 0.0018, 0.0024], 133);
  const lips = oval(h, [0, -0.063, 0.0931], [0.01, 0.001, 0.00058], 198);
  line(
    h,
    [
      [-0.016, -0.062, 0.0896],
      [-0.004, -0.061, 0.0916],
      [0.003, -0.0617, 0.0918],
      [0.015, -0.062, 0.09],
    ],
    0.00095,
    79,
  );
  // Short bob with an offset part, clipped above the visible ear.
  oval(h, [0, 0.041, -0.022], [0.099, 0.102, 0.112], hair);
  oval(h, [0, female ? -0.014 : 0.01, -0.05], [0.101, female ? 0.114 : 0.101, 0.069], hair);
  for (let s of [-1, 1]) {
    oval(
      h,
      [s * 0.078, female ? -0.012 : 0.045, -0.027],
      [0.023, female ? 0.115 : 0.062, female ? 0.083 : 0.067],
      hair,
    ).rotation.z = s * 0.058;
    if (female) {
      let locks = oval(h, [s * 0.079, -0.02, 0.044], [0.013, 0.099, 0.024], hair);
      locks.rotation.z = s * 0.127;
      for (let i = 0; i < 6; i++) {
        const k = i / 6;
        const strand = oval(
          h,
          [s * (0.09 - 0.012 * k), -0.047, 0.014 - 0.102 * k],
          [0.012, 0.081 + 0.014 * Math.sin(1.7 * i), 0.019],
          32 + i,
        );
        strand.rotation.z = s * (0.11 + 0.12 * k);
        strand.rotation.x = 0.12;
      }
    }
  }
  for (let n = 0; n < 12; n++) {
    let k = (n - 5.5) / 5.5,
      m = k < 0.15 ? -1 : 1;
    const strand = oval(
      h,
      [k * 0.059, 0.077, 0.073 - 0.018 * k * k],
      [0.018, 0.052 + 0.008 * Math.sin(n * 2.5), 0.021],
      hair + ((n * 3) % 7) - 3,
    );
    strand.rotation.z = m * (0.21 + 0.45 * Math.abs(k));
    strand.rotation.x = -0.42;
  }
  if (female) {
    for (let j = 0; j < 2; j++)
      line(
        h,
        [
          [0.067, 0.04 - j * 0.008, 0.077],
          [0.081, 0.034 - j * 0.008, 0.061],
          [0.092, 0.026 - j * 0.008, 0.039],
        ],
        0.0022,
        -239,
      );
  }
  return {
    h,
    pose(t) {
      const look = curve(f, 'eyes', t, 1),
        speak = curve(f, 'mouth', t);
      h.rotation.order = 'YXZ';
      h.rotation.y = curve(f, 'yaw', t, (f.side * Math.PI) / 2);
      h.rotation.x = curve(f, 'pitch', t);
      h.rotation.z = curve(f, 'roll', t);
      for (const e of eyes) {
        let k = look;
        e.open.visible = k > 0.04;
        e.open.scale.y = Math.max(0.001, k);
        e.closed.visible = k <= 0.2;
        e.lid.visible = k > 0.2;
        e.lid.scale.y = Math.max(k, 0.1);
        e.brow.position.y = k * 0.003;
      }
      mouth.scale.y = 0.0011 + 0.0037 * speak;
      mouth.position.y = -0.062 - 0.0029 * speak;
      lower.position.y = -0.0633 - 0.0068 * speak;
      lips.visible = speak > 0.4;
      lips.scale.x = 0.009 * speak;
    },
  };
}
function hand(g, side, f) {
  const w = parent(g, 'hand');
  w.scale.x = side;
  const palm = oval(w, [0.031, -0.002, -0.016], [0.044, 0.034, 0.016], skin);
  const digits = [];
  for (let i = 0; i < 4; i++) {
    const y = 0.021 - i * 0.015,
      d = parent(w);
    d.position.set(0.05, y, -0.02);
    const L = [0.061, 0.066, 0.059, 0.047][i],
      r = 0.0088 - i * 0.00055;
    rod(d, [0, 0, 0], [L * 0.54, 0, 0], r, skin, r * 0.93);
    oval(d, [L * 0.54, 0, 0], [r * 0.94, r * 0.94, r * 0.94], skin);
    rod(d, [L * 0.54, 0, 0], [L, 0, 0.005], r * 0.94, skin, r * 0.8);
    oval(d, [L, 0, 0.005], [r * 0.82, r * 0.81, r * 0.81], skin);
    digits.push(d);
  }
  const thumb = parent(w);
  thumb.position.set(0.018, 0.006, 0.004);
  rod(thumb, [0, 0, 0], [0.027, 0.018, 0.011], 0.015, skin, 0.012);
  oval(thumb, [0.027, 0.018, 0.011], [0.012, 0.012, 0.012], skin);
  rod(thumb, [0.027, 0.018, 0.011], [0.056, 0.017, 0.0115], 0.012, skin, 0.0102);
  oval(thumb, [0.056, 0.017, 0.0115], [0.011, 0.0102, 0.0102], skin);
  oval(thumb, [0.052, 0.017, 0.0214], [0.009, 0.006, 0.00165], 222).rotation.y = 0.12;
  return (t, pos) => {
    w.position.fromArray(pos);
    w.position.z += curve(f, 'depth', t);
    const opened = curve(f, 'open', t);
    w.rotation.z = side * (-0.05 + opened * (side === 1 ? -0.08 : 0.15));
    thumb.rotation.z = 0.49 * opened;
    thumb.rotation.y = -0.26 * opened;
    for (let i = 0; i < 4; i++) {
      digits[i].rotation.z = (1.25 - i) * (0.063 + 0.208 * opened);
      // Let the four fingers pass behind the far side of the sheet as the thumb comes forward.
      const enter = curve(f, 'reach', t);
      digits[i].position.z = -0.02 - 0.015 * enter;
      digits[i].rotation.y = -0.065 * opened + 0.18 * enter;
      palm.position.z = -0.016 - 0.011 * enter;
    }
  };
}
function actor(scene, f) {
  const g = parent(scene, f.name),
    female = f.bob,
    coat = f.coat ?? (female ? 188 : 47),
    under = female ? 47 : 67;
  const q = at(f.keys, 0),
    center = q('hip')[0],
    y = q('neck')[1],
    sign = f.side;
  const { h, pose } = face(g, female, f);
  g.userData.j = { head: h };
  oval(g, [center, y - 0.38, 0], [0.138, 0.432, 0.203], coat);
  oval(g, [center, y - 0.143, 0], [0.116, 0.105, 0.238], coat);
  oval(g, [center + 0.023 * sign, y - 0.049, 0], [0.054, 0.095, 0.054], skin);
  rod(g, [center, y - 0.123, 0], [center + 0.021 * sign, y + 0.035, 0], 0.106, under, 0.069);
  const bib = parent(g);
  bib.position.set(center, y, 0);
  bib.rotation.y = (sign * Math.PI) / 2;
  patch(
    bib,
    [
      [-0.08, -0.065, 0.125],
      [0, -0.036, 0.106],
      [0.08, -0.065, 0.125],
      [0, -0.295, 0.142],
    ],
    under,
  );
  for (let m of [-1, 1]) {
    const pts = [
      [0.067 * m, 0.014, 0.055],
      [0.142 * m, -0.064, 0.097],
      [0.111 * m, -0.086, 0.125],
      [0.155 * m, -0.108, 0.112],
      [0.006 * m, -0.325, 0.147],
      [0.066 * m, -0.091, 0.137],
    ];
    patch(bib, pts, coat + 10);
    line(bib, [pts[0], pts[1], pts[2], pts[3], pts[4]], 0.002, coat - 25);
  }
  if (female)
    line(
      bib,
      [
        [0.175, -0.5, 0.093],
        [0.165, -0.17, 0.106],
        [0.164, -0.068, 0.034],
        [0.162, -0.074, -0.056],
        [0.16, -0.22, -0.15],
      ],
      0.016,
      46,
    );
  const arms = [];
  for (let s of ['L', 'R']) {
    const active = s === (f.hand || (sign === 1 ? 'R' : 'L'));
    let a = q('sh' + s),
      b = q('el' + s),
      c = q('ha' + s);
    const top = rod(g, a, b, 0.068, coat, 0.058),
      sleeve = rod(g, b, c, 0.06, coat, 0.045);
    oval(g, a, [0.068, 0.063, 0.068], coat);
    oval(g, [a[0], a[1] - 0.021, a[2] * 0.6], [0.091, 0.077, 0.12], coat).rotation.x = a[2] > 0 ? 0.24 : -0.24;
    const elbow = oval(g, b, [0.059, 0.059, 0.059], coat),
      wrist = oval(g, c, [0.031, 0.03, 0.028], skin);
    const cuff = rod(g, b, c, 0.051, coat + 14, 0.049),
      seam = rod(g, b, c, 0.0515, coat - 26, 0.051);
    const push = active ? hand(g, sign, f) : null;
    arms.push((j) => {
      const e = j('el' + s),
        w = j('ha' + s);
      span(top, a, e);
      span(sleeve, e, mix(w, e, 0.088));
      elbow.position.fromArray(e);
      span(cuff, mix(w, e, 0.222), mix(w, e, 0.062));
      span(seam, mix(w, e, 0.085), mix(w, e, 0.073));
      wrist.position.fromArray(w);
      if (push) push(j.time, w);
    });
    const k = q('kn' + s),
      foot = q('ft' + s);
    rod(g, [center, 0.898, k[2]], k, 0.086, 43, 0.071);
    rod(g, k, foot, 0.071, 43, 0.05);
    oval(g, foot, [0.12, 0.06, 0.058], 33);
  }
  return {
    g,
    update(t) {
      const j = at(f.keys, t);
      j.time = t;
      h.position.fromArray(j('head'));
      pose(t);
      for (const arm of arms) arm(j);
    },
  };
}
function prop(scene, def) {
  const g = parent(scene, def.name);
  if (def.shape === 'envelope') {
    const X = 0.1175,
      Y = 0.0655;
    box(g, [0, 0, 0], [2 * X, 2 * Y, 0.003], -224);
    for (let i of [-1, 1]) {
      line(
        g,
        [
          [i * X, -Y, 0.0017],
          [i * 0.037, -0.001, 0.0017],
          [0, 0.022, 0.0017],
        ],
        0.0006,
        -162,
      );
      line(
        g,
        [
          [i * X, Y, 0.0022],
          [i * 0.009, -0.017, 0.0022],
          [0, -0.02, 0.0022],
        ],
        0.0011,
        -94,
      );
      rod(g, [i * X, -Y, 0.0016], [i * X, Y, 0.0016], 0.00066, -98);
    }
    patch(
      g,
      [
        [-X, Y, 0.0026],
        [0, -0.02, 0.0026],
        [X, Y, 0.0026],
      ],
      -245,
    );
    g.scale.set(def.size[0] / 0.235, def.size[2] / 0.131, def.size[1] / 0.003);
  } else {
    const [w, d, h] = def.size;
    box(g, [0, 0, 0], [w, h, d], Math.round(255 * (def.grey ?? 0.7)));
  }
  return {
    g,
    update(t) {
      g.position.fromArray(at(def.keys, t)());
      g.rotation.set(curve(def, 'pitch', t), curve(def, 'yaw', t), curve(def, 'roll', t));
    },
  };
}

// A full body follows the compiled metric blocking. Local joint poses are an optional layer.
function performer(scene, name, keys, index) {
  const f = { ...perf.actors?.[name], name };
  const rig = f.keys ? actor(scene, f) : null;
  const g =
    rig?.g ||
    makeMannequin({
      name,
      top: [0x333333, 0xcacaca, 0x858585, 0x646464][index % 4],
      pants: 0x444444,
      skin: 0xb0b0b0,
    });
  if (!rig) scene.add(g);
  return {
    g,
    update(t) {
      const [a, b, u] = interval(keys, t, (k) => k[0]);
      g.visible = a[4];
      if (!g.visible) return;
      const [, x, y] = mix(a.slice(0, 3), b.slice(0, 3), u);
      const yaw = (-a[3] * Math.PI) / 180;
      if (rig) {
        g.position.set(x, 0, -y);
        g.rotation.y = yaw + (f.side * Math.PI) / 2;
        rig.update(t);
      } else {
        const stride = Math.hypot(b[1] - a[1], b[2] - a[2]);
        const walk = stride > 0.002 ? Math.sin(u * Math.PI * Math.max(2, Math.round(stride / 0.58))) * 0.48 : 0;
        g.position.set(x, 0.95 + Math.abs(walk) * 0.042 - 0.42 * curve(f, 'sit', t), -y);
        g.rotation.y = yaw;
        applyPose(
          g,
          Object.keys(POSE).map((p) => [p, curve(f, p, t)]),
        );
        const j = g.userData.j;
        j.hipL.rotation.x += walk;
        j.hipR.rotation.x -= walk;
        j.kneeL.rotation.x -= Math.max(0, walk);
        j.kneeR.rotation.x -= Math.max(0, -walk);
        j.shoulderL.rotation.x -= walk * 0.75;
        j.shoulderR.rotation.x += walk * 0.75;
        j.head.rotation.x -= curve(f, 'pitch', t);
        j.head.rotation.y += curve(f, 'yaw', t);
      }
    },
  };
}
export function buildSet() {
  const scene = new T.Scene();
  scene.background = new T.Color(0xe8e8e8);
  scene.fog = new T.Fog(0xe8e8e8, 1.56, 14);
  scene.add(new T.HemisphereLight(0xffffff, 0x999999, 1.57));
  for (const [p, k] of [
    [[-3, 4, 3], 1.62],
    [[2, 3, -3], 2.84],
  ]) {
    const l = new T.DirectionalLight(0xffffff, k);
    l.position.set(...p);
    scene.add(l);
  }
  const rain = environment(scene),
    cast = Object.entries(stage.actors).map(([tag, k], i) => performer(scene, tag, k, i));
  const props = (perf.boxes || []).filter((b) => b.keys?.length).map((b) => prop(scene, b));
  const all = cast.concat(props),
    o = Object.create(null);
  scene.traverse((m) => {
    if (m.name) o[m.name] = m;
  });
  for (const item of all) o[item.g.name] = item.g;
  return {
    scene,
    o,
    mapView: stage.mapView,
    reset() {},
    update(t) {
      rain(t);
      for (const a of all) a.update(t);
    },
  };
}
