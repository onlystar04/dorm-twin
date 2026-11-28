import * as THREE from 'https://cdn.jsdelivr.net/npm/three@0.160.1/build/three.module.js';

const poseTopic = 'mpu6050/lab/imu';
const ledTopic = poseTopic + '/led';
const byId = id => document.getElementById(id);
const status = byId('status');
const position = byId('position');

function makeScene(container) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x111c26);
  const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 40);
  camera.position.set(3.2, 3.0, 5.8);
  camera.lookAt(0, 0, 0);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  container.appendChild(renderer.domElement);
  scene.add(new THREE.HemisphereLight(0xddeeff, 0x3b4f60, 2));
  const light = new THREE.DirectionalLight(0xffffff, 2);
  light.position.set(3, 4, 5);
  scene.add(light);
  const grid = new THREE.GridHelper(6, 12, 0x517087, 0x294050);
  grid.position.y = -0.95;
  scene.add(grid);
  const materials = [0x217ca3, 0x217ca3, 0x46c8ad, 0x1d4357, 0xf8bd69, 0x217ca3]
    .map(color => new THREE.MeshStandardMaterial({ color }));
  const object = new THREE.Mesh(new THREE.BoxGeometry(1.45, 0.28, 0.87), materials);
  scene.add(object);
  const draw = () => renderer.render(scene, camera);
  new ResizeObserver(() => {
    const { clientWidth: width, clientHeight: height } = container;
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height);
    draw();
  }).observe(container);
  return { object, draw };
}

const pose = makeScene(byId('pose'));
const control = makeScene(byId('control'));
let client;
let expiry;

function renderPosition() {
  const ratio = Number(position.value) / 100;
  control.object.position.x = (ratio - 0.5) * 3;
  const rgb = { r: Math.round(255 * ratio), g: 0, b: Math.round(255 * (1 - ratio)) };
  const css = `rgb(${rgb.r}, ${rgb.g}, ${rgb.b})`;
  control.object.material[2].color.setStyle(css);
  byId('swatch').style.backgroundColor = css;
  byId('color').textContent = css;
  control.draw();
  return rgb;
}

// Twin position → RGB command. Only user changes send a command.
function publishLed() {
  const rgb = renderPosition();
  if (client?.connected) {
    client.publish(ledTopic, JSON.stringify(rgb), { qos: 1 }, error => {
      if (error) status.textContent = 'LED 명령 발행 오류 · ' + error.message;
    });
  }
}
position.addEventListener('input', renderPosition);
position.addEventListener('change', publishLed);
renderPosition();

byId('connection').addEventListener('submit', event => {
  event.preventDefault();
  const host = byId('host').value.trim().toLowerCase();
  if (!/^[a-z0-9-]+(?:\.[a-z0-9-]+)*\.emqxsl\.com$/.test(host)) {
    status.textContent = 'Serverless 배포 호스트(…emqxsl.com)를 입력하세요.';
    return;
  }
  if (typeof mqtt === 'undefined') {
    status.textContent = 'MQTT 라이브러리를 불러오지 못했습니다.';
    return;
  }
  const previous = client;
  position.disabled = true;
  clearTimeout(expiry);
  byId('angles').textContent = '센서 데이터 대기';
  const active = mqtt.connect(`wss://${host}:8084/mqtt`, {
    username: byId('username').value.trim(),
    password: byId('password').value,
    connectTimeout: 8000,
    reconnectPeriod: 2000,
    queueQoSZero: false
  });
  client = active;
  previous?.end(true);
  status.textContent = 'EMQX Cloud 연결 중';
  active.on('connect', () => {
    active.subscribe(poseTopic, (error, grants) => {
      if (client !== active) return;
      if (error || grants?.[0]?.qos === 128) {
        status.textContent = '센서 토픽 구독 실패';
        return;
      }
      position.disabled = false;
      status.textContent = 'EMQX Cloud 연결됨 · 센서 토픽 구독 중';
    });
  });
  active.on('message', (topic, payload) => {
    if (client !== active || topic !== poseTopic) return;
    let data;
    try { data = JSON.parse(payload.toString()); } catch { return; }
    if (!Number.isFinite(data?.roll) || !Number.isFinite(data?.pitch)) return;
    const { roll, pitch } = data;
    pose.object.rotation.set(THREE.MathUtils.degToRad(pitch), 0, -THREE.MathUtils.degToRad(roll));
    pose.draw();
    byId('angles').textContent = `롤 ${roll.toFixed(1)}° · 피치 ${pitch.toFixed(1)}°`;
    clearTimeout(expiry);
    expiry = setTimeout(() => { byId('angles').textContent = '센서 데이터 수신 중단'; }, 2500);
  });
  active.on('error', error => {
    if (client === active) status.textContent = 'MQTT 오류 · ' + error.message;
  });
  active.on('close', () => {
    if (client !== active) return;
    position.disabled = true;
    if (!status.textContent.startsWith('MQTT 오류')) status.textContent = 'EMQX Cloud 연결 끊김';
  });
});
