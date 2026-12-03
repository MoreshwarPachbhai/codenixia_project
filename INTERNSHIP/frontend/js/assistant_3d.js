// Agentic 3D wireframe orb for the Codenixia AI Assistant
const container = document.getElementById('canvas-container');

let orbSpeedMultiplier = 1;
let orbPulse = false;

window.setAssistantOrbState = function setAssistantOrbState(state) {
    if (state === 'thinking') {
        orbSpeedMultiplier = 4.2;
        orbPulse = true;
    } else {
        orbSpeedMultiplier = 1;
        orbPulse = false;
    }
};

if (container && typeof THREE !== 'undefined') {
    const scene = new THREE.Scene();
    const width = container.clientWidth || 68;
    const height = container.clientHeight || 54;
    const camera = new THREE.PerspectiveCamera(48, width / height, 0.1, 100);
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    container.appendChild(renderer.domElement);

    const geometry = new THREE.IcosahedronGeometry(0.95, 1);
    const material = new THREE.MeshBasicMaterial({
        color: 0x2f6bff,
        wireframe: true,
        transparent: true,
        opacity: 0.72,
    });
    const aiOrb = new THREE.Mesh(geometry, material);
    scene.add(aiOrb);

    const innerGeo = new THREE.SphereGeometry(0.42, 24, 24);
    const innerMat = new THREE.MeshBasicMaterial({
        color: 0x101828,
        transparent: true,
        opacity: 0.65,
    });
    const innerSphere = new THREE.Mesh(innerGeo, innerMat);
    scene.add(innerSphere);

    camera.position.z = 2.45;

    function updateSize() {
        if (!container) return;
        const w = container.clientWidth;
        const h = container.clientHeight;
        if (w > 0 && h > 0) {
            camera.aspect = w / h;
            camera.updateProjectionMatrix();
            renderer.setSize(w, h);
        }
    }

    let phase = 0;
    function animate() {
        requestAnimationFrame(animate);
        aiOrb.rotation.x += 0.005 * orbSpeedMultiplier;
        aiOrb.rotation.y += 0.008 * orbSpeedMultiplier;
        innerSphere.rotation.y -= 0.01 * orbSpeedMultiplier;

        if (orbPulse) {
            phase += 0.14;
            const scale = 1 + Math.sin(phase) * 0.08;
            aiOrb.scale.set(scale, scale, scale);
        } else {
            aiOrb.scale.set(1, 1, 1);
        }

        renderer.render(scene, camera);
    }
    animate();

    if (typeof ResizeObserver !== 'undefined') {
        new ResizeObserver(updateSize).observe(container);
    } else {
        window.addEventListener('resize', updateSize);
    }
}
