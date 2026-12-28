import { stage } from './stage.js';
import { fovFromMM } from './camera.js';
const { w, h, fps } = stage.frame;
export const FILM = {
  title: stage.performance.title || stage.id,
  fps,
  bpm: 60,
  aspect: w / h,
  export: { width: w, height: h },
  duration: stage.dur,
  audio: null,
};
export const BEAT = 1;
const pose = ({ p, t, mm }) => ({ p, t, fov: fovFromMM(mm, FILM.aspect), roll: 0 });
export const SHOTS = stage.shots.map((s) => ({
  ...s,
  cam: s.cam.a.mm ? { ...s.cam, a: pose(s.cam.a), b: pose(s.cam.b) } : s.cam,
}));
export function BLOCKING(set, t) {
  set.update(t);
}
