import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { CSS2DObject, CSS2DRenderer } from "three/examples/jsm/renderers/CSS2DRenderer.js";
import { PLACES } from "./places.js";

const X = (x) => (x - 450) / 10, Z = (y) => (y - 300) / 7;

export default function Map3D({ sel, labels, onPick }) {
  const box = useRef(null), tags = useRef({}), mark = useRef(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const el = box.current, W = el.clientWidth, H = el.clientHeight;
    let gl;
    try { gl = new THREE.WebGLRenderer({ antialias: true }); } catch { setFailed(true); return; }
    gl.setSize(W, H); gl.setPixelRatio(Math.min(devicePixelRatio, 2)); el.appendChild(gl.domElement);
    const text = new CSS2DRenderer(); text.setSize(W, H); text.domElement.className = "labels3d"; el.appendChild(text.domElement);
    const scene = new THREE.Scene(); scene.background = new THREE.Color("#fdeedd");
    const cam = new THREE.PerspectiveCamera(42, W / H, 1, 600); cam.position.set(0, 62, 82);
    const controls = new OrbitControls(cam, gl.domElement);
    Object.assign(controls, { minDistance: 45, maxDistance: 140, maxPolarAngle: 1.3, enablePan: false });
    scene.add(new THREE.HemisphereLight("#ffffff", "#b7a58c", 2.2));
    const sun = new THREE.DirectionalLight("#fff2d8", 1.4); sun.position.set(30, 60, 20); scene.add(sun);
    const add = (geo, color, x, y, z) => {
      const m = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ color })); m.position.set(x, y, z); scene.add(m); return m;
    };
    const slab = (w, h, d, c, x, y, z) => add(new THREE.BoxGeometry(w, h, d), c, x, y, z);
    slab(96, 1, 82, "#c5dca6", 0, -0.5, 0);
    slab(2.4, 0.1, 62, "#f6ead0", 0, 0.05, 5);
    [181, 286, 391, 500].forEach((y) => slab(74, 0.1, 2, "#f6ead0", 0, 0.05, Z(y)));
    const clickable = [];
    PLACES.forEach((p) => {
      const x = X(p.x), z = Z(p.y - 25), w = p.w / 11, h = p.kind === "field" ? 0.3 : p.h / 9, d = p.kind === "field" ? 11 : 6;
      const body = slab(w, h, d, p.wall, x, h / 2, z); body.userData = p; clickable.push(body);
      if (p.kind !== "field") {
        slab(w + 0.8, 0.8, d + 0.8, p.roof, x, h + 0.4, z);
        for (let y = 1.6; y < h - 0.5; y += 2) slab(w * 0.86, 0.8, 0.15, "#5b8578", x, y, z + d / 2 + 0.05);
      }
      if (p.kind === "tower") { slab(3, 5, 3, p.wall, x, h + 3, z); add(new THREE.ConeGeometry(2.8, 3.5, 4), p.roof, x, h + 7.2, z).rotation.y = Math.PI / 4; }
      const tag = document.createElement("button"); tag.textContent = p.label; tag.onclick = () => onPick(p);
      const obj = new CSS2DObject(tag); obj.position.set(x, h + (p.kind === "tower" ? 10 : 3), z); scene.add(obj);
      tags.current[p.id] = { el: tag, obj };
    });
    [[-42, -28], [-36, 2], [-40, 30], [-18, 30], [16, 32], [42, 14], [42, -10], [40, -32], [-12, -30], [12, -32]].forEach(([x, z]) => {
      add(new THREE.CylinderGeometry(0.4, 0.4, 2), "#8a6242", x, 1, z); add(new THREE.IcosahedronGeometry(2, 1), "#6fa858", x, 3.4, z);
    });
    mark.current = add(new THREE.ConeGeometry(1.3, 2.6, 16), "#d9603b", 0, 0, 0); mark.current.rotation.x = Math.PI;
    let down;
    const ray = new THREE.Raycaster();
    gl.domElement.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY]; });
    gl.domElement.addEventListener("pointerup", (e) => {
      if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return;
      const r = gl.domElement.getBoundingClientRect();
      ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), cam);
      const hit = ray.intersectObjects(clickable)[0]; if (hit) onPick(hit.object.userData);
    });
    const size = new ResizeObserver(() => { const w = el.clientWidth, h = el.clientHeight; cam.aspect = w / h; cam.updateProjectionMatrix(); gl.setSize(w, h); text.setSize(w, h); });
    size.observe(el);
    gl.setAnimationLoop(() => { gl.render(scene, cam); text.render(scene, cam); });
    return () => { size.disconnect(); gl.setAnimationLoop(null); controls.dispose(); gl.dispose(); el.replaceChildren(); tags.current = {}; };
  }, [onPick]);
  useEffect(() => {
    Object.entries(tags.current).forEach(([id, t]) => { t.obj.visible = labels || id === sel.id; t.el.className = id === sel.id ? "on" : ""; });
    const t = tags.current[sel.id]; if (t && mark.current) mark.current.position.copy(t.obj.position).y -= 1;
  }, [sel, labels]);
  return failed ? <div className="mapbox muted center">3D view is browser mein support nahi hai. 2D map use karo.</div> : <div className="mapbox three" ref={box} />;
}
