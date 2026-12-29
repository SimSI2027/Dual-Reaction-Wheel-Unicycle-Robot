// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The robot's model (model/build_robot.py) on a floor. Axes of the glTF: x to the robot's front, y up, z to its right; the origin is where the wheel touches the floor.
import * as THREE from './three/three.module.js';
import { GLTFLoader } from './three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from './three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from './three/addons/environments/RoomEnvironment.js';

const DEG = Math.PI / 180;
const WHEEL = 0.033;             // the drive wheel's radius, m: measured
const CELL = 0.1;                // the floor's grid, m
const GHOSTS = 10;               // a fast wheel's marks are drawn this often, along the way they went in one picture
const SHARP = 5 * DEG;
const PULLEYS = 2;               // the motor's pulley turns twice for one turn of the wheel

/** Leans up to 10 degrees four times larger, larger ones never smaller than that: as in the app (LeanDrawing). */
export const drawn = lean => Math.sign(lean) * Math.min(90, Math.abs(lean) <= 10 ? 4 * Math.abs(lean) : Math.max(40, Math.abs(lean)));

export class Scene {
  constructor(canvas) {
    this.canvas = canvas;
    this.drawn = drawn;            // how large a lean is drawn: the algorithm's page can draw it as it is
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.shadowMap.enabled = true;
    this.scene = new THREE.Scene();
    const rooms = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = rooms.fromScene(new RoomEnvironment(), 0.04).texture;
    this.camera = new THREE.PerspectiveCamera(30, 1, 0.05, 20);
    this.controls = new OrbitControls(this.camera, canvas);
    Object.assign(this.controls, { enablePan: false, enableZoom: false, minPolarAngle: 0.5, maxPolarAngle: 1.5 });
    this.controls.target.set(0, 0.092, 0);
    this.look(true);

    const sun = new THREE.DirectionalLight(0xffffff, 1.6);
    sun.position.set(0.6, 1.4, -0.5);
    sun.castShadow = true;
    sun.shadow.mapSize.set(1024, 1024);
    Object.assign(sun.shadow.camera, { left: -0.4, right: 0.4, top: 0.4, bottom: -0.4, near: 0.5, far: 3 });
    this.scene.add(sun);

    this.floor = new THREE.Group();
    const shadow = new THREE.Mesh(new THREE.PlaneGeometry(6, 6), new THREE.ShadowMaterial({ opacity: 0.35 }));
    shadow.rotation.x = -Math.PI / 2;
    shadow.receiveShadow = true;
    this.body = new THREE.Group();
    this.scene.add(shadow, this.floor, this.body);
    this.colours();
    matchMedia('(prefers-color-scheme: light)').addEventListener('change', () => this.colours());
    new ResizeObserver(() => this.resize()).observe(canvas.parentElement);
    this.resize();
  }

  /** The floor's lines take the page's colours. */
  colours() {
    const css = getComputedStyle(document.documentElement);
    const colour = name => new THREE.Color(css.getPropertyValue(name).trim());
    this.scene.fog = new THREE.Fog(colour('--card'), 0.75, 1.7);
    this.floor.clear();
    this.grid = new THREE.GridHelper(4, Math.round(4 / CELL), colour('--edge'), colour('--edge'));
    const line = (from, to, name) => new THREE.Line(new THREE.BufferGeometry().setFromPoints([from, to]), new THREE.LineBasicMaterial({ color: colour(name) }));
    this.axes = new THREE.Group();
    this.axes.add(
      line(new THREE.Vector3(-0.15, 0.001, 0), new THREE.Vector3(0.15, 0.001, 0), '--pitch'),
      line(new THREE.Vector3(0, 0.001, -0.15), new THREE.Vector3(0, 0.001, 0.15), '--roll'));
    const nose = new THREE.Mesh(new THREE.ConeGeometry(0.007, 0.02, 16), new THREE.MeshBasicMaterial({ color: colour('--pitch') })); // which way is its front
    nose.position.set(0.158, 0.002, 0);
    nose.rotation.z = -Math.PI / 2;
    this.axes.add(nose);
    this.floor.add(this.grid, this.axes);
    this.edge = colour('--edge');
    this.setRoom(this.room);
  }

  /** A room round the floor, or none: four cushions, as high as the drive wheel. middle: m ahead of where the robot began. */
  setRoom(room) {
    this.room = room ?? null;
    if (this.walls) this.floor.remove(this.walls);
    this.walls = null;
    if (!room) return;
    const { long, wide, middle } = room, thick = 0.06, high = 2 * WHEEL;
    const look = new THREE.MeshStandardMaterial({ color: this.edge, roughness: 0.9 });
    this.walls = new THREE.Group();
    for (const [x, z, sx, sz] of [[long / 2 + thick / 2, 0, thick, wide + 2 * thick], [-long / 2 - thick / 2, 0, thick, wide + 2 * thick], [0, wide / 2 + thick / 2, long, thick], [0, -wide / 2 - thick / 2, long, thick]]) {
      const cushion = new THREE.Mesh(new THREE.BoxGeometry(sx, high, sz), look);
      cushion.position.set(middle + x, high / 2, z);
      cushion.receiveShadow = true;
      this.walls.add(cushion);
    }
    this.floor.add(this.walls);
  }

  async load(url) {
    const { scene } = await new GLTFLoader().loadAsync(url);
    scene.traverse(part => {
      if (part.isMesh) {
        const clear = part.material.name === 'Clear plastic';
        part.castShadow = !clear;
        if (clear) Object.assign(part.material, { depthWrite: false, side: THREE.DoubleSide, opacity: 0.3 });
      }
    });
    const part = name => scene.getObjectByName(THREE.PropertyBinding.sanitizeNodeName(name));
    this.wheels = ['Reaction wheel A', 'Reaction wheel B'].map(name => this.reactionWheel(part(name), part(`${name} marks`)));
    this.drive = this.turning(part('Drive wheel'));
    this.pulley = this.turning(part('Drive pulley'));
    this.body.add(scene);
  }

  /** Every turning part has its axle as its own y here: the exporter turns Blender's z up into glTF's y up. */
  turning(node) {
    const rest = node.quaternion.clone(), turn = new THREE.Quaternion(), axle = new THREE.Vector3(0, 1, 0);
    return angle => node.quaternion.copy(rest).multiply(turn.setFromAxisAngle(axle, angle));
  }

  /**
   * A wheel and copies of what shows its turning (its three arms, the tape, the screws): together they are the smear a camera would see.
   * The copy where the wheel is now is the strongest and the ones behind it fade, so the smear has a head: it shows which way the wheel turns.
   */
  reactionWheel(node, marks) {
    const ghosts = [marks], axle = new THREE.Vector3(0, 1, 0);
    for (let i = 1; i < GHOSTS; i++) {
      ghosts.push(marks.clone());
      node.add(ghosts[i]);
    }
    const looks = ghosts.map(ghost => {  // each copy has materials of its own: it fades by itself
      const own = new Map();
      ghost.traverse(part => {
        if (part.isMesh) {
          if (!own.has(part.material)) {
            const { opacity, transparent } = part.material;
            own.set(part.material, Object.assign(part.material.clone(), { userData: { opacity, clear: transparent } }));
          }
          part.material = own.get(part.material);
        }
      });
      return [...own.values()];
    });
    const rest = marks.quaternion.clone(), turn = this.turning(node);
    return (angle, way) => {
      const count = Math.min(GHOSTS, Math.max(1, Math.ceil(Math.abs(way) / SHARP)));
      turn(angle);
      ghosts.forEach((ghost, i) => {
        ghost.visible = i < count;
        ghost.quaternion.setFromAxisAngle(axle, -way * i / count).multiply(rest);
        const share = count ** 0.3 * 2 * (count - i) / (count * (count + 1)); // 1 for one copy; together a little stronger than one
        for (const material of looks[i]) {
          const transparent = material.userData.clear || count > 1;
          if (material.transparent !== transparent) material.needsUpdate = true;
          Object.assign(material, { opacity: material.userData.opacity * share, transparent, depthWrite: !transparent });
        }
      });
    };
  }
  /** The robot at a moment. lean: degrees; turns: of wheel A, B and the drive wheel; before: those of the last picture; place: m from where it began. */
  show({ lean, heading, turns, before, place }) {
    if (!this.wheels) return;
    this.body.rotation.set(-this.drawn(lean[0]) * DEG, heading * DEG, -this.drawn(lean[1]) * DEG, 'YZX');
    this.axes.rotation.y = heading * DEG;
    const whole = 2 * Math.PI;
    this.wheels.forEach((wheel, i) => wheel((turns[i] % 1) * whole, Math.max(-whole, Math.min(whole, (turns[i] - before[i]) * whole))));
    this.drive((turns[2] % 1) * whole);
    this.pulley((turns[2] * PULLEYS % 1) * whole);
    this.grid.position.set(-(place[0] % CELL), 0, -(place[1] % CELL)); // the robot stays in the middle and the floor goes past
    this.walls?.position.set(-place[0], 0, -place[1]);
  }

  /** From behind, its left is on the left. */
  look(behind) {
    this.behind = behind;
    this.camera.position.copy(this.controls.target).add(new THREE.Vector3(behind ? -0.52 : 0.52, 0.2, behind ? -0.3 : -0.38)); // from its left, the belt's side
    this.controls.update();
  }

  resize() {
    const { clientWidth: width, clientHeight: height } = this.canvas.parentElement;
    if (width && height) {
      this.renderer.setSize(width, height, false);
      this.camera.aspect = width / height;
      this.camera.fov = Math.min(60, 30 * Math.max(1, 1.05 / this.camera.aspect));
      this.camera.updateProjectionMatrix();
    }
  }

  render() { this.renderer.render(this.scene, this.camera); }
}

/** The way rolled by a part of a turn of the drive wheel, along a heading in degrees, as x and z. */
export const rolled = (turns, heading) => {
  const metres = turns * 2 * Math.PI * WHEEL;
  return [metres * Math.cos(heading * DEG), -metres * Math.sin(heading * DEG)];
};
