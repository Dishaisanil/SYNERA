import * as THREE from "three";

/**
 * Build a sculpted anatomical 3D human body with interactive internal organs
 * for the SYNERA BodyTwin viewer. Total height is normalized to `H` with feet at y = 0.
 */
export function createHumanBody(H = 3.6) {
    const root = new THREE.Group();
    const parts = [];
    const systemMeshes = {
        heart: [],
        lungs: [],
        brain: [],
        spine: [],
        muscles: [],
        gut: []
    };

    let heartGroup = null;

    // ------------------------------------------------------------
    // Shared materials
    // ------------------------------------------------------------

    const glassSkin = new THREE.MeshPhysicalMaterial({
        color: 0x9be7f0,
        emissive: 0x0b2d3c,
        emissiveIntensity: 0.55,
        transparent: true,
        opacity: 0.22,
        roughness: 0.16,
        metalness: 0.05,
        clearcoat: 1.0,
        clearcoatRoughness: 0.12,
        depthWrite: false
    });

    const fresnelMaterial = new THREE.ShaderMaterial({
        uniforms: {
            uColor: { value: new THREE.Color(0x36dbc1) },
            uPower: { value: 2.6 },
            uIntensity: { value: 0.68 }
        },
        vertexShader: `
            varying vec3 vNormalWorld;
            varying vec3 vViewDir;
            void main() {
                vec4 worldPos = modelMatrix * vec4(position, 1.0);
                vNormalWorld = normalize(mat3(modelMatrix) * normal);
                vViewDir = normalize(cameraPosition - worldPos.xyz);
                gl_Position = projectionMatrix * viewMatrix * worldPos;
            }
        `,
        fragmentShader: `
            uniform vec3 uColor;
            uniform float uPower;
            uniform float uIntensity;
            varying vec3 vNormalWorld;
            varying vec3 vViewDir;
            void main() {
                float ndotv = clamp(abs(dot(normalize(vNormalWorld), normalize(vViewDir))), 0.0, 1.0);
                float fresnel = pow(1.0 - ndotv, uPower) * uIntensity;
                gl_FragColor = vec4(uColor, fresnel);
            }
        `,
        transparent: true,
        blending: THREE.AdditiveBlending,
        depthWrite: false
    });

    const skeletonMaterial = new THREE.MeshStandardMaterial({
        color: 0xbfe7f2,
        emissive: 0x164a5c,
        emissiveIntensity: 0.35,
        transparent: true,
        opacity: 0.28,
        roughness: 0.35,
        depthWrite: false
    });

    function makeOrganMaterial(opacity = 0.92) {
        return new THREE.MeshPhysicalMaterial({
            color: 0x3f9d78,
            emissive: 0x0d2d22,
            emissiveIntensity: 0.3,
            roughness: 0.32,
            metalness: 0.05,
            clearcoat: 0.35,
            clearcoatRoughness: 0.25,
            transparent: opacity < 1,
            opacity
        });
    }

    const systemMaterials = {
        heart: makeOrganMaterial(0.96),
        lungs: makeOrganMaterial(0.84),
        brain: makeOrganMaterial(0.94),
        spine: makeOrganMaterial(0.92),
        muscles: makeOrganMaterial(0.62),
        gut: makeOrganMaterial(0.88)
    };

    function registerOrganMesh(mesh, system, targetParent = root) {
        mesh.userData.system = system;
        mesh.material = systemMaterials[system];
        targetParent.add(mesh);
        parts.push(mesh);
        systemMeshes[system].push(mesh);
        return mesh;
    }

    // ------------------------------------------------------------
    // Geometry helpers
    // ------------------------------------------------------------

    /**
     * Create a smooth lofted mesh from an array of cross-sectional rings.
     * Each ring: { y, cx=0, cz=0, rx, rz, frontScale=1, backScale=1, power=2 }
     */
    function buildLoftedGeometry(rings, radialSegments = 40, closeEnds = true) {
        const positions = [];
        const indices = [];
        const ringCount = rings.length;
        const stride = radialSegments + 1;

        for (let r = 0; r < ringCount; r++) {
            const ring = rings[r];
            const cx = ring.cx || 0;
            const cz = ring.cz || 0;
            const frontScale = ring.frontScale ?? 1;
            const backScale = ring.backScale ?? 1;
            const p = ring.power ?? 2;

            for (let s = 0; s <= radialSegments; s++) {
                const theta = (s / radialSegments) * Math.PI * 2;
                const cosT = Math.cos(theta);
                const sinT = Math.sin(theta);

                const sx = Math.sign(cosT) * Math.pow(Math.abs(cosT), 2 / p);
                const szRaw = Math.sign(sinT) * Math.pow(Math.abs(sinT), 2 / p);
                const sz = szRaw >= 0 ? szRaw * frontScale : szRaw * backScale;

                const x = cx + sx * ring.rx;
                const y = ring.y;
                const z = cz + sz * ring.rz;

                positions.push(x, y, z);
            }
        }

        for (let r = 0; r < ringCount - 1; r++) {
            for (let s = 0; s < radialSegments; s++) {
                const a = r * stride + s;
                const b = (r + 1) * stride + s;
                const c = (r + 1) * stride + (s + 1);
                const d = r * stride + (s + 1);
                indices.push(a, d, b);
                indices.push(b, d, c);
            }
        }

        if (closeEnds && ringCount >= 2) {
            const bottomCenterIdx = positions.length / 3;
            positions.push(rings[0].cx || 0, rings[0].y, rings[0].cz || 0);
            for (let s = 0; s < radialSegments; s++) {
                indices.push(bottomCenterIdx, s, s + 1);
            }

            const topRingOffset = (ringCount - 1) * stride;
            const topCenterIdx = positions.length / 3;
            const last = rings[ringCount - 1];
            positions.push(last.cx || 0, last.y, last.cz || 0);
            for (let s = 0; s < radialSegments; s++) {
                indices.push(topCenterIdx, topRingOffset + s + 1, topRingOffset + s);
            }
        }

        const geo = new THREE.BufferGeometry();
        geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
        geo.setIndex(indices);
        geo.computeVertexNormals();
        return geo;
    }

    /**
     * Add both glass skin and fresnel rim shell for an outer body mesh.
     */
    function addBodyShell(geometry, parent = root) {
        const glassMesh = new THREE.Mesh(geometry, glassSkin);
        glassMesh.renderOrder = 2;
        parent.add(glassMesh);

        const rimMesh = new THREE.Mesh(geometry, fresnelMaterial);
        rimMesh.renderOrder = 3;
        parent.add(rimMesh);

        return { glassMesh, rimMesh };
    }

    // ------------------------------------------------------------
    // 1. OUTER HUMAN ANATOMICAL SILHOUETTE
    // ------------------------------------------------------------

    const torsoGroup = new THREE.Group();
    root.add(torsoGroup);

    // Head, Face & Neck (sculpted vertical profile)
    const headNeckRings = [
        { y: 0.785 * H, cz: -0.005 * H, rx: 0.088 * H, rz: 0.062 * H, frontScale: 1.0, backScale: 1.0 },
        { y: 0.808 * H, cz: -0.004 * H, rx: 0.056 * H, rz: 0.044 * H, frontScale: 0.95, backScale: 1.0 },
        { y: 0.832 * H, cz: -0.002 * H, rx: 0.036 * H, rz: 0.036 * H, frontScale: 0.96, backScale: 1.02 },
        { y: 0.858 * H, cz: 0.002 * H, rx: 0.033 * H, rz: 0.035 * H, frontScale: 1.0, backScale: 1.0 },
        { y: 0.875 * H, cz: 0.012 * H, rx: 0.038 * H, rz: 0.046 * H, frontScale: 1.25, backScale: 0.88 }, // Chin & jawline
        { y: 0.895 * H, cz: 0.010 * H, rx: 0.050 * H, rz: 0.058 * H, frontScale: 1.18, backScale: 0.95 }, // Lower face
        { y: 0.918 * H, cz: 0.006 * H, rx: 0.055 * H, rz: 0.064 * H, frontScale: 1.14, backScale: 1.02 }, // Cheekbones
        { y: 0.942 * H, cz: 0.001 * H, rx: 0.057 * H, rz: 0.066 * H, frontScale: 1.06, backScale: 1.06 }, // Forehead / temples
        { y: 0.966 * H, cz: -0.003 * H, rx: 0.053 * H, rz: 0.061 * H, frontScale: 1.0, backScale: 1.06 }, // Upper cranium
        { y: 0.986 * H, cz: -0.005 * H, rx: 0.040 * H, rz: 0.047 * H, frontScale: 1.0, backScale: 1.02 },
        { y: 0.997 * H, cz: -0.005 * H, rx: 0.018 * H, rz: 0.022 * H, frontScale: 1.0, backScale: 1.0 },
        { y: 1.000 * H, cz: -0.005 * H, rx: 0.003 * H, rz: 0.003 * H }
    ];
    addBodyShell(buildLoftedGeometry(headNeckRings, 44), torsoGroup);

    // Subtle facial nose & ear contours
    const noseGeo = new THREE.ConeGeometry(0.009 * H, 0.024 * H, 12);
    noseGeo.rotateX(Math.PI * 0.42);
    const noseMesh = new THREE.Mesh(noseGeo, glassSkin);
    noseMesh.position.set(0, 0.920 * H, 0.077 * H);
    torsoGroup.add(noseMesh);

    [-1, 1].forEach(side => {
        const earGeo = new THREE.SphereGeometry(0.013 * H, 12, 12);
        earGeo.scale(0.45, 1.35, 0.85);
        const ear = new THREE.Mesh(earGeo, glassSkin);
        ear.position.set(side * 0.057 * H, 0.922 * H, -0.004 * H);
        torsoGroup.add(ear);
    });

    // Torso (Pelvis -> Waist -> Ribcage -> Pectorals -> Shoulders)
    const torsoRings = [
        { y: 0.465 * H, cz: 0.000 * H, rx: 0.062 * H, rz: 0.052 * H, frontScale: 0.92, backScale: 1.08, power: 2.2 }, // Pelvic floor
        { y: 0.495 * H, cz: 0.000 * H, rx: 0.104 * H, rz: 0.072 * H, frontScale: 0.95, backScale: 1.14, power: 2.3 }, // Hips / glutes
        { y: 0.535 * H, cz: 0.002 * H, rx: 0.102 * H, rz: 0.069 * H, frontScale: 1.02, backScale: 1.04, power: 2.3 }, // Iliac crest
        { y: 0.585 * H, cz: 0.006 * H, rx: 0.090 * H, rz: 0.063 * H, frontScale: 1.04, backScale: 0.96, power: 2.2 }, // Waist
        { y: 0.635 * H, cz: 0.007 * H, rx: 0.097 * H, rz: 0.067 * H, frontScale: 1.06, backScale: 0.98, power: 2.3 }, // Lower ribs
        { y: 0.688 * H, cz: 0.006 * H, rx: 0.112 * H, rz: 0.076 * H, frontScale: 1.08, backScale: 1.04, power: 2.4 }, // Mid chest
        { y: 0.742 * H, cz: 0.004 * H, rx: 0.125 * H, rz: 0.079 * H, frontScale: 1.10, backScale: 1.06, power: 2.4 }, // Upper pectorals / lats
        { y: 0.788 * H, cz: -0.002 * H, rx: 0.128 * H, rz: 0.068 * H, frontScale: 1.02, backScale: 1.04, power: 2.3 }, // Clavicle / shoulder line
        { y: 0.812 * H, cz: -0.004 * H, rx: 0.072 * H, rz: 0.050 * H, frontScale: 0.98, backScale: 1.02, power: 2.0 } // Trapezius transition
    ];
    addBodyShell(buildLoftedGeometry(torsoRings, 48), torsoGroup);

    // Sculpted Left & Right Arms (Deltoid -> Bicep -> Forearm -> Wrist -> Hand)
    [-1, 1].forEach(side => {
        const armRings = [
            { y: 0.796 * H, cx: side * 0.120 * H, cz: -0.004 * H, rx: 0.036 * H, rz: 0.036 * H }, // Shoulder joint
            { y: 0.768 * H, cx: side * 0.144 * H, cz: -0.004 * H, rx: 0.036 * H, rz: 0.036 * H }, // Deltoid cap
            { y: 0.715 * H, cx: side * 0.156 * H, cz: -0.006 * H, rx: 0.030 * H, rz: 0.031 * H }, // Upper arm / bicep
            { y: 0.655 * H, cx: side * 0.165 * H, cz: -0.007 * H, rx: 0.025 * H, rz: 0.026 * H }, // Elbow
            { y: 0.595 * H, cx: side * 0.175 * H, cz: 0.006 * H, rx: 0.024 * H, rz: 0.025 * H }, // Upper forearm
            { y: 0.538 * H, cx: side * 0.184 * H, cz: 0.020 * H, rx: 0.017 * H, rz: 0.018 * H }, // Wrist
            { y: 0.498 * H, cx: side * 0.188 * H, cz: 0.028 * H, rx: 0.014 * H, rz: 0.024 * H, power: 2.4 }, // Palm
            { y: 0.460 * H, cx: side * 0.189 * H, cz: 0.031 * H, rx: 0.010 * H, rz: 0.017 * H, power: 2.2 }, // Fingers
            { y: 0.445 * H, cx: side * 0.189 * H, cz: 0.031 * H, rx: 0.004 * H, rz: 0.007 * H }
        ];
        addBodyShell(buildLoftedGeometry(armRings, 28), root);

        // Subtle thumb
        const thumbGeo = new THREE.CapsuleGeometry(0.006 * H, 0.022 * H, 6, 12);
        thumbGeo.rotateZ(side * -0.35);
        thumbGeo.rotateX(0.35);
        const thumb = new THREE.Mesh(thumbGeo, glassSkin);
        thumb.position.set(side * 0.177 * H, 0.495 * H, 0.044 * H);
        root.add(thumb);
    });

    // Sculpted Left & Right Legs (Hip -> Thigh -> Knee -> Calf -> Ankle -> Foot)
    [-1, 1].forEach(side => {
        const legRings = [
            { y: 0.495 * H, cx: side * 0.058 * H, cz: 0.000 * H, rx: 0.052 * H, rz: 0.056 * H, backScale: 1.12 }, // Hip socket
            { y: 0.435 * H, cx: side * 0.058 * H, cz: 0.004 * H, rx: 0.049 * H, rz: 0.053 * H, frontScale: 1.06 }, // Upper quad
            { y: 0.355 * H, cx: side * 0.055 * H, cz: 0.004 * H, rx: 0.040 * H, rz: 0.043 * H }, // Lower thigh
            { y: 0.280 * H, cx: side * 0.053 * H, cz: 0.002 * H, rx: 0.033 * H, rz: 0.035 * H }, // Knee
            { y: 0.205 * H, cx: side * 0.052 * H, cz: -0.006 * H, rx: 0.034 * H, rz: 0.038 * H, backScale: 1.22 }, // Calf gastrocnemius
            { y: 0.115 * H, cx: side * 0.051 * H, cz: -0.005 * H, rx: 0.024 * H, rz: 0.027 * H }, // Lower shin
            { y: 0.048 * H, cx: side * 0.051 * H, cz: -0.004 * H, rx: 0.020 * H, rz: 0.023 * H }, // Ankle
            { y: 0.020 * H, cx: side * 0.052 * H, cz: 0.022 * H, rx: 0.025 * H, rz: 0.056 * H, frontScale: 1.25, backScale: 0.72, power: 2.3 }, // Foot top
            { y: 0.002 * H, cx: side * 0.052 * H, cz: 0.025 * H, rx: 0.024 * H, rz: 0.058 * H, frontScale: 1.25, backScale: 0.70, power: 2.4 } // Sole
        ];
        addBodyShell(buildLoftedGeometry(legRings, 30), root);
    });

    // ------------------------------------------------------------
    // 2. TRANSLUCENT RIBCAGE & CLAVICLE FRAME
    // ------------------------------------------------------------

    const ribcage = new THREE.Group();
    root.add(ribcage);

    // Sternum
    const sternumGeo = new THREE.CapsuleGeometry(0.007 * H, 0.085 * H, 6, 12);
    const sternum = new THREE.Mesh(sternumGeo, skeletonMaterial);
    sternum.position.set(0, 0.725 * H, 0.072 * H);
    sternum.rotation.x = -0.08;
    ribcage.add(sternum);

    // 6 pairs of anatomical ribs wrapping around the thoracic cavity
    for (let i = 0; i < 6; i++) {
        const t = i / 5;
        const yBack = (0.768 - t * 0.115) * H;
        const yFront = yBack - 0.014 * H;
        const width = (0.076 + Math.sin(t * Math.PI * 0.75) * 0.026) * H;
        const depthF = (0.066 + Math.sin(t * Math.PI * 0.7) * 0.012) * H;
        const depthB = -0.042 * H;

        [-1, 1].forEach(side => {
            const curve = new THREE.CatmullRomCurve3([
                new THREE.Vector3(side * 0.012 * H, yBack, depthB),
                new THREE.Vector3(side * width * 0.72, yBack - 0.004 * H, -0.015 * H),
                new THREE.Vector3(side * width, (yBack + yFront) * 0.5, 0.016 * H),
                new THREE.Vector3(side * width * 0.65, yFront, depthF * 0.88),
                new THREE.Vector3(side * (i < 4 ? 0.012 * H : 0.028 * H), yFront + 0.003 * H, depthF * 0.96)
            ]);
            const ribGeo = new THREE.TubeGeometry(curve, 22, 0.0036 * H, 8, false);
            const ribMesh = new THREE.Mesh(ribGeo, skeletonMaterial);
            ribcage.add(ribMesh);
        });
    }

    // Clavicles
    [-1, 1].forEach(side => {
        const clavCurve = new THREE.CatmullRomCurve3([
            new THREE.Vector3(side * 0.012 * H, 0.790 * H, 0.056 * H),
            new THREE.Vector3(side * 0.058 * H, 0.798 * H, 0.042 * H),
            new THREE.Vector3(side * 0.112 * H, 0.796 * H, -0.002 * H)
        ]);
        const clavMesh = new THREE.Mesh(
            new THREE.TubeGeometry(clavCurve, 14, 0.0048 * H, 8, false),
            skeletonMaterial
        );
        ribcage.add(clavMesh);
    });

    // Subtle holographic floor scan ring under feet
    const ringGeo = new THREE.RingGeometry(0.14 * H, 0.155 * H, 64);
    ringGeo.rotateX(-Math.PI / 2);
    const floorRing = new THREE.Mesh(
        ringGeo,
        new THREE.MeshBasicMaterial({
            color: 0x36dbc1,
            transparent: true,
            opacity: 0.35,
            side: THREE.DoubleSide
        })
    );
    floorRing.position.y = 0.003 * H;
    root.add(floorRing);

    // ------------------------------------------------------------
    // 3. SCULPTED INTERNAL ORGANS (6 CLICKABLE BODY SYSTEMS)
    // ------------------------------------------------------------

    // --- BRAIN ---
    const brainGroup = new THREE.Group();
    root.add(brainGroup);

    [-1, 1].forEach(side => {
        const hemiGeo = new THREE.SphereGeometry(0.036 * H, 28, 24);
        const pos = hemiGeo.attributes.position;
        for (let i = 0; i < pos.count; i++) {
            let vx = pos.getX(i);
            let vy = pos.getY(i);
            let vz = pos.getZ(i);

            // Flatten medial plane facing the longitudinal fissure
            if (side * vx < 0) {
                vx *= 0.25;
            }
            // Gyri & sulci cortical folds
            const fold = 1 + 0.065 * Math.sin(vx * 36 + vy * 24) * Math.cos(vz * 32 - vy * 18);
            vx *= 0.76 * fold;
            vy *= 0.88 * fold;
            vz *= 1.18 * fold;

            pos.setXYZ(i, vx, vy, vz);
        }
        hemiGeo.computeVertexNormals();

        const hemi = new THREE.Mesh(hemiGeo, systemMaterials.brain);
        hemi.position.set(side * 0.014 * H, 0.946 * H, -0.002 * H);
        registerOrganMesh(hemi, "brain", brainGroup);
    });

    // Cerebellum & brainstem
    [-1, 1].forEach(side => {
        const cerebGeo = new THREE.SphereGeometry(0.015 * H, 16, 14);
        cerebGeo.scale(1.05, 0.78, 0.95);
        const cereb = new THREE.Mesh(cerebGeo, systemMaterials.brain);
        cereb.position.set(side * 0.012 * H, 0.916 * H, -0.025 * H);
        registerOrganMesh(cereb, "brain", brainGroup);
    });

    const stemGeo = new THREE.CylinderGeometry(0.006 * H, 0.005 * H, 0.032 * H, 12);
    const stem = new THREE.Mesh(stemGeo, systemMaterials.brain);
    stem.position.set(0, 0.902 * H, -0.016 * H);
    stem.rotation.x = 0.18;
    registerOrganMesh(stem, "brain", brainGroup);

    // --- LUNGS + TRACHEA ---
    const lungsGroup = new THREE.Group();
    root.add(lungsGroup);

    // Trachea & primary bronchi
    const tracheaCurve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(0, 0.840 * H, 0.005 * H),
        new THREE.Vector3(0, 0.790 * H, 0.008 * H),
        new THREE.Vector3(0, 0.758 * H, 0.006 * H)
    ]);
    const trachea = new THREE.Mesh(
        new THREE.TubeGeometry(tracheaCurve, 12, 0.0065 * H, 10, false),
        systemMaterials.lungs
    );
    registerOrganMesh(trachea, "lungs", lungsGroup);

    [-1, 1].forEach(side => {
        const bronchus = new THREE.Mesh(
            new THREE.TubeGeometry(
                new THREE.CatmullRomCurve3([
                    new THREE.Vector3(0, 0.758 * H, 0.006 * H),
                    new THREE.Vector3(side * 0.028 * H, 0.742 * H, 0.005 * H)
                ]),
                8,
                0.0045 * H,
                8,
                false
            ),
            systemMaterials.lungs
        );
        registerOrganMesh(bronchus, "lungs", lungsGroup);

        // Sculpted lung lobe (wider diaphragm base, narrower apex, cardiac notch on +x anatomical left)
        const lungRings = [
            { y: 0.672 * H, cx: side * 0.048 * H, cz: 0.004 * H, rx: 0.034 * H, rz: 0.036 * H, frontScale: 0.95, backScale: 1.1 },
            { y: 0.692 * H, cx: side * (side > 0 ? 0.052 : 0.046) * H, cz: 0.006 * H, rx: (side > 0 ? 0.030 : 0.035) * H, rz: 0.038 * H },
            { y: 0.725 * H, cx: side * 0.047 * H, cz: 0.006 * H, rx: 0.032 * H, rz: 0.035 * H },
            { y: 0.758 * H, cx: side * 0.040 * H, cz: 0.004 * H, rx: 0.025 * H, rz: 0.028 * H },
            { y: 0.782 * H, cx: side * 0.032 * H, cz: 0.002 * H, rx: 0.015 * H, rz: 0.017 * H }
        ];
        const lungGeo = buildLoftedGeometry(lungRings, 26);
        const lungMesh = new THREE.Mesh(lungGeo, systemMaterials.lungs);
        registerOrganMesh(lungMesh, "lungs", lungsGroup);
    });

    // --- HEART (centered at its anatomical origin for smooth beating pulse) ---
    heartGroup = new THREE.Group();
    heartGroup.position.set(0.017 * H, 0.715 * H, 0.026 * H);
    root.add(heartGroup);

    const heartBodyGeo = new THREE.SphereGeometry(0.026 * H, 24, 22);
    const hPos = heartBodyGeo.attributes.position;
    for (let i = 0; i < hPos.count; i++) {
        let vx = hPos.getX(i);
        let vy = hPos.getY(i);
        let vz = hPos.getZ(i);
        // Taper downward into cardiac apex pointing slightly left (+x) and forward (+z)
        const t = (0.026 * H - vy) / (0.052 * H); // 0 at top, 1 at bottom
        const taper = 1.0 - t * 0.55;
        vx = vx * taper * 0.88 + t * 0.008 * H;
        vy = vy * 1.18;
        vz = vz * taper * 0.92 + t * 0.006 * H;
        hPos.setXYZ(i, vx, vy, vz);
    }
    heartBodyGeo.computeVertexNormals();
    const heartCore = new THREE.Mesh(heartBodyGeo, systemMaterials.heart);
    registerOrganMesh(heartCore, "heart", heartGroup);

    // Ascending aorta arch
    const aortaCurve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(-0.003 * H, 0.018 * H, 0.002 * H),
        new THREE.Vector3(-0.006 * H, 0.038 * H, 0.004 * H),
        new THREE.Vector3(0.006 * H, 0.044 * H, -0.006 * H),
        new THREE.Vector3(0.008 * H, 0.026 * H, -0.016 * H)
    ]);
    const aorta = new THREE.Mesh(
        new THREE.TubeGeometry(aortaCurve, 16, 0.0055 * H, 10, false),
        systemMaterials.heart
    );
    registerOrganMesh(aorta, "heart", heartGroup);

    // --- SPINE (18 vertebrae along anatomical S-curve) ---
    const spineGroup = new THREE.Group();
    root.add(spineGroup);

    const vertebraeCount = 18;
    for (let i = 0; i < vertebraeCount; i++) {
        const t = i / (vertebraeCount - 1); // 0 bottom lumbar -> 1 top cervical
        const y = (0.505 + t * 0.365) * H;
        // S-curve: lumbar forward (+z), thoracic back (-z), cervical forward (+z)
        const sCurveZ = -0.032 * H + Math.sin(t * Math.PI * 1.65 - 0.5) * 0.010 * H;
        const sizeScale = 1.18 - t * 0.45;

        const bodyGeo = new THREE.CylinderGeometry(
            0.013 * H * sizeScale,
            0.014 * H * sizeScale,
            0.013 * H,
            14
        );
        const vertebra = new THREE.Mesh(bodyGeo, systemMaterials.spine);
        vertebra.position.set(0, y, sCurveZ);
        registerOrganMesh(vertebra, "spine", spineGroup);

        // Posterior spinous process
        const procGeo = new THREE.BoxGeometry(
            0.006 * H * sizeScale,
            0.007 * H,
            0.015 * H * sizeScale
        );
        const proc = new THREE.Mesh(procGeo, systemMaterials.spine);
        proc.position.set(0, y - 0.002 * H, sCurveZ - 0.013 * H * sizeScale);
        proc.rotation.x = 0.25;
        registerOrganMesh(proc, "spine", spineGroup);
    }

    // --- DIGESTION (STOMACH + INTESTINAL TRACT) ---
    const gutGroup = new THREE.Group();
    root.add(gutGroup);

    // J-shaped stomach tucked under left diaphragm
    const stomachCurve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(0.004 * H, 0.680 * H, 0.012 * H),
        new THREE.Vector3(0.028 * H, 0.658 * H, 0.022 * H),
        new THREE.Vector3(0.032 * H, 0.630 * H, 0.028 * H),
        new THREE.Vector3(0.012 * H, 0.620 * H, 0.024 * H),
        new THREE.Vector3(-0.012 * H, 0.626 * H, 0.018 * H)
    ]);
    const stomachMesh = new THREE.Mesh(
        new THREE.TubeGeometry(stomachCurve, 24, 0.019 * H, 14, false),
        systemMaterials.gut
    );
    registerOrganMesh(stomachMesh, "gut", gutGroup);

    // Coiled intestinal tract
    const bowelPoints = [];
    const bowelLoops = 42;
    for (let i = 0; i <= bowelLoops; i++) {
        const u = i / bowelLoops;
        const x = Math.sin(u * Math.PI * 5.0) * 0.042 * H * (1 - u * 0.15);
        const y = (0.605 - u * 0.088) * H;
        const z = 0.020 * H + Math.cos(u * Math.PI * 6.0) * 0.013 * H;
        bowelPoints.push(new THREE.Vector3(x, y, z));
    }
    const bowelMesh = new THREE.Mesh(
        new THREE.TubeGeometry(new THREE.CatmullRomCurve3(bowelPoints), 64, 0.0115 * H, 10, false),
        systemMaterials.gut
    );
    registerOrganMesh(bowelMesh, "gut", gutGroup);

    // --- MUSCLES (PECTORALS, DELTOIDS/BICEPS, QUADRICEPS, CALVES) ---
    const musclesGroup = new THREE.Group();
    root.add(musclesGroup);

    [-1, 1].forEach(side => {
        // Pectoral muscle plate
        const pecGeo = new THREE.SphereGeometry(0.040 * H, 18, 16);
        pecGeo.scale(1.15, 0.72, 0.42);
        const pec = new THREE.Mesh(pecGeo, systemMaterials.muscles);
        pec.position.set(side * 0.046 * H, 0.735 * H, 0.062 * H);
        pec.rotation.y = side * -0.22;
        registerOrganMesh(pec, "muscles", musclesGroup);

        // Deltoid + Bicep
        const deltGeo = new THREE.CapsuleGeometry(0.022 * H, 0.042 * H, 8, 14);
        const delt = new THREE.Mesh(deltGeo, systemMaterials.muscles);
        delt.position.set(side * 0.140 * H, 0.752 * H, -0.002 * H);
        delt.rotation.z = side * 0.25;
        registerOrganMesh(delt, "muscles", musclesGroup);

        const bicepGeo = new THREE.CapsuleGeometry(0.017 * H, 0.056 * H, 8, 14);
        const bicep = new THREE.Mesh(bicepGeo, systemMaterials.muscles);
        bicep.position.set(side * 0.156 * H, 0.695 * H, 0.002 * H);
        bicep.rotation.z = side * 0.12;
        registerOrganMesh(bicep, "muscles", musclesGroup);

        // Quadriceps bundle
        const quadGeo = new THREE.CapsuleGeometry(0.030 * H, 0.125 * H, 10, 16);
        const quad = new THREE.Mesh(quadGeo, systemMaterials.muscles);
        quad.position.set(side * 0.056 * H, 0.378 * H, 0.012 * H);
        quad.rotation.z = side * -0.03;
        registerOrganMesh(quad, "muscles", musclesGroup);

        // Gastrocnemius calf muscle
        const calfGeo = new THREE.CapsuleGeometry(0.022 * H, 0.095 * H, 10, 16);
        const calf = new THREE.Mesh(calfGeo, systemMaterials.muscles);
        calf.position.set(side * 0.052 * H, 0.185 * H, -0.014 * H);
        registerOrganMesh(calf, "muscles", musclesGroup);
    });

    // ------------------------------------------------------------
    // Public API for app.js
    // ------------------------------------------------------------

    function updateColors(twin, selectedSystem, hexMap) {
        if (!twin) return;

        Object.entries(systemMaterials).forEach(([system, mat]) => {
            const info = twin[system];
            if (!info) return;

            const colorHex = hexMap[info.color] || hexMap.green;
            mat.color.setHex(colorHex);

            if (system === selectedSystem) {
                mat.emissive.setHex(colorHex);
                mat.emissiveIntensity = 0.55;
            } else {
                mat.emissive.setHex(colorHex);
                mat.emissiveIntensity = 0.16;
            }
        });
    }

    function updateHeartbeat(timeMs, bpm) {
        if (!heartGroup) return;
        const rate = Math.max(40, Math.min(200, bpm || 72)) / 60;
        const phase = ((timeMs / 1000) * rate) % 1;
        // Realistic double-peak lub-dub cardiac contraction
        const lub = Math.exp(-Math.pow((phase - 0.14) / 0.06, 2));
        const dub = 0.62 * Math.exp(-Math.pow((phase - 0.30) / 0.055, 2));
        const scale = 1 + 0.16 * (lub + dub);
        heartGroup.scale.setScalar(scale);
    }

    return {
        group: root,
        parts,
        systemMeshes,
        updateColors,
        updateHeartbeat
    };
}
