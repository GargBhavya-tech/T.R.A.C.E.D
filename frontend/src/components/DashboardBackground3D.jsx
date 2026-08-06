import { useEffect, useRef } from 'react';
import * as THREE from 'three';

/* ─────────────────────────────────────────────
   TRACEGUARD 3D SCENE
   - Rotating wireframe globe with icosahedron
   - 500 floating star particles
   - Glowing camera-node markers with pulse rings
   - Animated arc connections between nodes
   - Atmospheric outer glow
   - Deep-space fog + ambient colours
   ───────────────────────────────────────────── */

const NODE_LATLNG = [
  [28.6, 77.2],   // Delhi
  [19.0, 72.8],   // Mumbai
  [13.0, 80.3],   // Chennai
  [22.5, 88.3],   // Kolkata
  [12.9, 77.6],   // Bangalore
  [17.4, 78.5],   // Hyderabad
  [23.0, 72.6],   // Ahmedabad
  [26.9, 75.8],   // Jaipur
];

function latLngToVec3(lat, lng, r) {
  const phi = (90 - lat) * (Math.PI / 180);
  const theta = (lng + 180) * (Math.PI / 180);
  return new THREE.Vector3(
    -r * Math.sin(phi) * Math.cos(theta),
    r * Math.cos(phi),
    r * Math.sin(phi) * Math.sin(theta),
  );
}

function makeCurvedLine(a, b, radius, segments = 60) {
  const mid = new THREE.Vector3().addVectors(a, b).multiplyScalar(0.5);
  const len = a.distanceTo(b);
  mid.normalize().multiplyScalar(radius + len * 0.4);
  const curve = new THREE.QuadraticBezierCurve3(a, mid, b);
  const pts = curve.getPoints(segments);
  const geo = new THREE.BufferGeometry().setFromPoints(pts);
  return geo;
}

export default function DashboardBackground3D() {
  const mountRef = useRef(null);

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;

    /* ── Renderer ── */
    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch (err) {
      console.error("WebGL not supported:", err);
      return;
    }
    
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setClearColor(0x000000, 0);
    mount.appendChild(renderer.domElement);

    /* ── Scene + Camera ── */
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(55, window.innerWidth / window.innerHeight, 0.1, 1000);
    camera.position.set(0, 0, 28);

    /* ── Globe ── */
    const GLOBE_R = 8;
    const globeGeo = new THREE.IcosahedronGeometry(GLOBE_R, 6);
    const globeMat = new THREE.MeshBasicMaterial({
      color: 0x00ffff,
      wireframe: true,
      transparent: true,
      opacity: 0.35, /* Increased for high visibility */
    });
    const globe = new THREE.Mesh(globeGeo, globeMat);
    scene.add(globe);

    /* Inner solid globe (darker fill so lines pop) */
    const innerGeo = new THREE.SphereGeometry(GLOBE_R - 0.05, 64, 64);
    const innerMat = new THREE.MeshBasicMaterial({ color: 0x05101a, transparent: true, opacity: 0.95 });
    const innerGlobe = new THREE.Mesh(innerGeo, innerMat);
    scene.add(innerGlobe);

    /* Atmospheric shell */
    const atmGeo = new THREE.SphereGeometry(GLOBE_R + 0.6, 64, 64);
    const atmMat = new THREE.MeshBasicMaterial({
      color: 0x00ffff,
      transparent: true,
      opacity: 0.1,
      side: THREE.BackSide,
    });
    scene.add(new THREE.Mesh(atmGeo, atmMat));

    /* Outer glow shell */
    const glowGeo = new THREE.SphereGeometry(GLOBE_R + 2.2, 64, 64);
    const glowMat = new THREE.MeshBasicMaterial({
      color: 0x0088ff,
      transparent: true,
      opacity: 0.05,
      side: THREE.BackSide,
    });
    scene.add(new THREE.Mesh(glowGeo, glowMat));

    /* ── Stars ── */
    const starGeo = new THREE.BufferGeometry();
    const starPositions = new Float32Array(1800);
    for (let i = 0; i < starPositions.length; i++) {
      starPositions[i] = (Math.random() - 0.5) * 300;
    }
    starGeo.setAttribute('position', new THREE.BufferAttribute(starPositions, 3));
    const starMat = new THREE.PointsMaterial({ color: 0xaaddff, size: 0.15, transparent: true, opacity: 0.9 });
    scene.add(new THREE.Points(starGeo, starMat));

    /* ── Camera Node Markers ── */
    const nodeGroup = new THREE.Group();
    const nodePositions = NODE_LATLNG.map(([lat, lng]) => latLngToVec3(lat, lng, GLOBE_R));
    const dotMat = new THREE.MeshBasicMaterial({ color: 0x00ffcc });
    const ringMats = [];

    nodePositions.forEach((pos) => {
      /* Glowing dot */
      const dot = new THREE.Mesh(new THREE.SphereGeometry(0.15, 8, 8), dotMat);
      dot.position.copy(pos);
      nodeGroup.add(dot);

      /* Pulse ring */
      const ringGeo = new THREE.RingGeometry(0.2, 0.35, 32);
      const ringMat = new THREE.MeshBasicMaterial({
        color: 0x00ffcc,
        transparent: true,
        opacity: 0.9,
        side: THREE.DoubleSide,
      });
      const ring = new THREE.Mesh(ringGeo, ringMat);
      ring.position.copy(pos);
      ring.lookAt(new THREE.Vector3(0, 0, 0));
      nodeGroup.add(ring);
      ringMats.push({ mat: ringMat, mesh: ring, baseScale: 1 });
    });

    /* ── Arc connections ── */
    const arcGroup = new THREE.Group();
    for (let i = 0; i < nodePositions.length; i++) {
      for (let j = i + 1; j < nodePositions.length; j++) {
        if (Math.random() < 0.55) {
          const geo = makeCurvedLine(nodePositions[i], nodePositions[j], GLOBE_R);
          const mat = new THREE.LineBasicMaterial({
            color: 0x00ffcc,
            transparent: true,
            opacity: 0.4, /* Increased visibility */
          });
          arcGroup.add(new THREE.Line(geo, mat));
        }
      }
    }

    /* ── Floating particles (dust field) ── */
    const dustGeo = new THREE.BufferGeometry();
    const dustPos = new Float32Array(900);
    for (let i = 0; i < dustPos.length; i++) {
      dustPos[i] = (Math.random() - 0.5) * 40;
    }
    dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
    const dustMat = new THREE.PointsMaterial({ color: 0x00aaff, size: 0.06, transparent: true, opacity: 0.5 });
    const dustField = new THREE.Points(dustGeo, dustMat);
    scene.add(dustField);

    /* Assemble */
    scene.add(nodeGroup);
    scene.add(arcGroup);

    /* ── Resize handler ── */
    const onResize = () => {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
    };
    window.addEventListener('resize', onResize);

    /* ── Mouse parallax ── */
    let mouseX = 0, mouseY = 0;
    const onMouse = (e) => {
      mouseX = (e.clientX / window.innerWidth - 0.5) * 2;
      mouseY = (e.clientY / window.innerHeight - 0.5) * 2;
    };
    window.addEventListener('mousemove', onMouse);

    /* ── Animation loop ── */
    let frame = 0;
    let animId;
    const clock = new THREE.Clock();

    function animate() {
      animId = requestAnimationFrame(animate);
      const elapsed = clock.getElapsedTime();
      frame++;

      /* Globe rotation */
      globe.rotation.y = elapsed * 0.06;
      innerGlobe.rotation.y = elapsed * 0.06;
      nodeGroup.rotation.y = elapsed * 0.06;
      arcGroup.rotation.y = elapsed * 0.06;

      /* Slight tilt oscillation */
      const tilt = Math.sin(elapsed * 0.15) * 0.15;
      globe.rotation.x = tilt;
      innerGlobe.rotation.x = tilt;
      nodeGroup.rotation.x = tilt;
      arcGroup.rotation.x = tilt;

      /* Camera parallax */
      camera.position.x += (mouseX * 3 - camera.position.x) * 0.04;
      camera.position.y += (-mouseY * 2 - camera.position.y) * 0.04;
      camera.lookAt(scene.position);

      /* Dust drift */
      dustField.rotation.y = elapsed * 0.02;
      dustField.rotation.x = elapsed * 0.01;

      /* Node pulse rings */
      ringMats.forEach(({ mat, mesh }, i) => {
        const phase = elapsed * 1.4 + i * 1.1;
        const t = (phase % 2) / 2; // 0..1 loop
        mat.opacity = (1 - t) * 0.8;
        const s = 1 + t * 2.5;
        mesh.scale.setScalar(s);
      });

      /* Arc colour breathe */
      arcGroup.children.forEach((line, i) => {
        line.material.opacity = 0.08 + 0.14 * Math.abs(Math.sin(elapsed * 0.6 + i * 0.4));
      });

      renderer.render(scene, camera);
    }
    animate();

    /* ── Cleanup ── */
    return () => {
      cancelAnimationFrame(animId);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('mousemove', onMouse);
      renderer.dispose();
      if (mount.contains(renderer.domElement)) mount.removeChild(renderer.domElement);
    };
  }, []);

  return (
    <div
      ref={mountRef}
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 0,
        background: 'radial-gradient(ellipse at 50% 60%, #040f1a 0%, #020608 60%, #010305 100%)',
        pointerEvents: 'none',
        overflow: 'hidden',
      }}
    />
  );
}
