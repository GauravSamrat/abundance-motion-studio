import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const select = s => document.querySelector(s);
const info = select('#info'), play = select('#play'), time = select('[type=range]');
const clips = select('#clips'), frame = select('#frame'), file = select('#file');
const renderer = new T.WebGLRenderer({canvas: select('canvas'), antialias:true});
renderer.setSize(800, 450, false);
const scene = new T.Scene(), camera = new T.PerspectiveCamera(36, 16/9, .01, 100);
const controls = new OrbitControls(camera, renderer.domElement);
const render = () => renderer.render(scene, camera);
controls.addEventListener('change', render);
scene.background = new T.Color(0x243640);
const sun = new T.DirectionalLight(0xffe1c0, 2);
sun.position.set(3, 5, 2);
scene.add(sun, new T.HemisphereLight(0xffffff, 0xc4cddd, 2));
render();

let asset, mixer, action, bounds, request, last;

function pause() {
  cancelAnimationFrame(request);
  request = null;
  play.textContent = 'Play';
}

function release() {
  pause();
  play.disabled = time.disabled = frame.disabled = clips.disabled = true;
  clips.replaceChildren(new Option('No animation'));
  time.value = 0;
  if (!asset) return;
  mixer?.stopAllAction();
  mixer?.uncacheRoot(asset.scene);
  scene.remove(asset.scene);
  const resources = new Set(), images = new Set();
  for (const root of asset.scenes) root.traverse(o => {
    if (o.geometry) resources.add(o.geometry);
    if (o.skeleton) resources.add(o.skeleton);
    for (const m of [o.material].flat().filter(Boolean)) {
      resources.add(m);
      for (const t of Object.values(m)) {
        if (!t?.isTexture) continue;
        resources.add(t);
        if (t.image?.close) images.add(t.image);
      }
    }
  });
  for (const resource of resources) resource.dispose();
  for (const image of images) image.close();
  asset = mixer = action = bounds = null;
  renderer.renderLists.dispose();
  render();
}

function reframe() {
  const {center, radius} = bounds.getBoundingSphere(new T.Sphere());
  const size = Math.max(.001, radius);
  const distance = 1.08 * size / Math.sin(T.MathUtils.degToRad(camera.fov / 2));
  camera.near = size / 100;
  camera.far = size * 120;
  camera.updateProjectionMatrix();
  controls.minDistance = size * .08;
  controls.maxDistance = size * 50;
  controls.target.copy(center);
  camera.position.copy(center).addScaledVector(new T.Vector3(-.74, .27, 1).normalize(), distance);
  controls.update();
  render();
}

function seek(t) {
  if (action) {
    action.paused = false;
    mixer.setTime(t);
    time.value = t;
  }
  render();
}

function chooseClip() {
  pause();
  mixer.stopAllAction();
  action = null;
  const clip = asset.animations[clips.selectedIndex];
  const animated = Boolean(clip?.duration > 0);
  time.disabled = play.disabled = !animated;
  time.max = clip?.duration || 1;
  if (clip) {
    action = mixer.clipAction(clip).reset().setLoop(T.LoopOnce, 1).play();
    action.clampWhenFinished = true;
  }
  bounds = new T.Box3();
  for (const t of animated ? [0, clip.duration / 2, clip.duration * .999] : [0]) {
    if (action) mixer.setTime(t);
    asset.scene.updateMatrixWorld(true);
    bounds.expandByObject(asset.scene, true);
  }
  if (bounds.isEmpty() || !Number.isFinite(bounds.min.lengthSq() + bounds.max.lengthSq()))
    throw Error('No finite mesh bounds');
  seek(0);
  reframe();
}

file.onchange = async () => {
  const source = file.files[0];
  if (!source) return;
  file.disabled = true;
  release();
  info.textContent = 'Loading…';
  try {
    const manager = new T.LoadingManager();
    manager.setURLModifier(url => {
      if (!/^(blob:|data:)/.test(url)) throw Error('Choose a self-contained GLB');
      return url;
    });
    asset = await new GLTFLoader(manager).parseAsync(await source.arrayBuffer(), '');
    let triangles = 0, meshes = 0;
    const bones = new Set(), names = new Set(), maps = new Set();
    asset.scene.traverse(o => {
      if (!o.isMesh) return;
      meshes++;
      triangles += (o.geometry.index || o.geometry.attributes.position).count / 3;
      o.skeleton?.bones.forEach(b => bones.add(b));
      for (const m of [o.material].flat()) {
        if (m.name) names.add(m.name);
        if (m.map?.image) maps.add(m.map.image.width + '×' + m.map.image.height);
      }
    });
    if (!meshes) throw Error('No mesh in the active scene');
    scene.add(asset.scene);
    mixer = new T.AnimationMixer(asset.scene);
    if (asset.animations.length) {
      clips.replaceChildren(...asset.animations.map((clip, i) => new Option(clip.name || 'Clip ' + (i+1), i)));
      clips.selectedIndex = Math.max(0, asset.animations.findIndex(c => c.name === 'Idle'));
    }
    chooseClip();
    frame.disabled = false;
    clips.disabled = asset.animations.length <= 1;
    info.textContent = [triangles + ' triangles', bones.size + ' bones', ...names, ...maps,
      meshes + ' meshes', asset.animations.length + ' clips'].join(' · ');
  } catch (error) {
    release();
    info.textContent = error.message;
  } finally {
    file.disabled = false;
    file.value = '';
  }
};

function tick(now) {
  seek((Number(time.value) + (now - last) / 1000) % Number(time.max));
  last = now;
  request = requestAnimationFrame(tick);
}
play.onclick = () => {
  if (request) return pause();
  play.textContent = 'Pause';
  last = performance.now();
  request = requestAnimationFrame(tick);
};
time.oninput = () => { pause(); seek(Number(time.value)); };
frame.onclick = reframe;
clips.onchange = chooseClip;
