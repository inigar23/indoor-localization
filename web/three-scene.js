/**
 * 3D Indoor Room Visualization Engine using Three.js.
 * Renders the room bounding volume, floor grid, anchor nodes,
 * target tag, estimated position, error vector, and lines of sight.
 */

class RoomThreeScene {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    this.scene = null;
    this.camera = null;
    this.renderer = null;
    this.controls = null;

    // Room parameters (in metres)
    this.roomLength = 10.0;
    this.roomWidth = 10.0;
    this.roomHeight = 2.7432; // 9 feet

    // Object groups
    this.roomGroup = new THREE.Group();
    this.anchorsGroup = new THREE.Group();
    this.targetGroup = new THREE.Group();
    this.estimateGroup = new THREE.Group();
    this.connectionsGroup = new THREE.Group();
    this.labelsGroup = new THREE.Group();

    // Data references
    this.anchors = [];
    this.targetPos = [5.0, 5.0, 1.2];
    this.estimatedPos = [5.0, 5.0, 1.2];
    this.anchorMeshes = [];

    // Interaction
    this.raycaster = new THREE.Raycaster();
    this.mouse = new THREE.Vector2();
    this.selectedAnchorIndex = null;
    this.isDragging = false;
    this.dragPlane = new THREE.Plane();
    this.planeIntersect = new THREE.Vector3();
    this.onAnchorMovedCallback = null;
    this.onTargetMovedCallback = null;

    this.showLOS = true;
    this.showSpheres = false;

    this.init();
  }

  init() {
    const width = this.container.clientWidth || 800;
    const height = this.container.clientHeight || 550;

    // 1. Scene
    this.isLight = document.body.classList.contains("light-theme");
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(this.isLight ? 0xffffff : 0x0b0f17);

    // 2. Camera
    this.camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000);
    this.resetCamera("perspective");

    // 3. Renderer
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setSize(width, height);
    this.renderer.setPixelRatio(window.devicePixelRatio || 1);
    this.renderer.shadowMap.enabled = true;
    this.container.appendChild(this.renderer.domElement);

    // 4. OrbitControls
    if (THREE.OrbitControls) {
      this.controls = new THREE.OrbitControls(this.camera, this.renderer.domElement);
      this.controls.enableDamping = true;
      this.controls.dampingFactor = 0.08;
      this.controls.maxPolarAngle = Math.PI / 2 + 0.1; // allow viewing from floor level
      this.controls.target.set(this.roomLength / 2, this.roomHeight / 2, this.roomWidth / 2);
      this.controls.update();
    }

    // 5. Lighting
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.75);
    this.scene.add(ambientLight);

    const dirLight = new THREE.DirectionalLight(0xffffff, 0.6);
    dirLight.position.set(20, 40, 20);
    this.scene.add(dirLight);

    const pointLight = new THREE.PointLight(0x38bdf8, 0.5, 50);
    pointLight.position.set(5, 5, 2.7);
    this.scene.add(pointLight);

    // Add groups to scene
    this.scene.add(this.roomGroup);
    this.scene.add(this.anchorsGroup);
    this.scene.add(this.targetGroup);
    this.scene.add(this.estimateGroup);
    this.scene.add(this.connectionsGroup);
    this.scene.add(this.labelsGroup);

    // Coordinate Axes Helper (X=Red, Y=Green, Z=Blue)
    const axesHelper = new THREE.AxesHelper(2.0);
    this.scene.add(axesHelper);

    // Build Room Geometry
    this.buildRoom();

    // Event listeners
    window.addEventListener("resize", () => this.onWindowResize());
    this.setupInteractivity();

    // Animation Loop
    this.animate();
  }

  buildRoom() {
    // Clear old room geometry
    while (this.roomGroup.children.length > 0) {
      const obj = this.roomGroup.children[0];
      this.roomGroup.remove(obj);
    }

    const Lx = this.roomLength;
    const Ly = this.roomWidth;
    const Lz = this.roomHeight;

    // Note: In Three.js standard coordinates:
    // We map Room X -> Three.js X
    // We map Room Y -> Three.js Z (depth)
    // We map Room Z -> Three.js Y (elevation)
    // This provides standard 3D viewing where floor is in X-Z and height is Y.
    
    // Floor Grid (1m spacing)
    const gridHelper = new THREE.GridHelper(
      Math.max(Lx, Ly),
      Math.max(Lx, Ly),
      this.isLight ? 0x1d4ed8 : 0x3b82f6,
      this.isLight ? 0x94a3b8 : 0x1e293b
    );
    gridHelper.position.set(Lx / 2, 0, Ly / 2);
    this.roomGroup.add(gridHelper);

    // Floor Mesh
    const floorGeo = new THREE.PlaneGeometry(Lx, Ly);
    const floorMat = new THREE.MeshBasicMaterial({
      color: this.isLight ? 0xf8fafc : 0x111827,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: this.isLight ? 0.85 : 0.6,
    });
    const floorMesh = new THREE.Mesh(floorGeo, floorMat);
    floorMesh.rotation.x = Math.PI / 2;
    floorMesh.position.set(Lx / 2, 0, Ly / 2);
    this.roomGroup.add(floorMesh);

    // Room Bounding Wireframe Cuboid
    const boxGeo = new THREE.BoxGeometry(Lx, Lz, Ly);
    const boxEdges = new THREE.EdgesGeometry(boxGeo);
    const boxLine = new THREE.LineSegments(
      boxEdges,
      new THREE.LineBasicMaterial({ color: this.isLight ? 0x1e293b : 0x475569, linewidth: 2 })
    );
    boxLine.position.set(Lx / 2, Lz / 2, Ly / 2);
    this.roomGroup.add(boxLine);

    // Ceiling translucent plane
    const ceilGeo = new THREE.PlaneGeometry(Lx, Ly);
    const ceilMat = new THREE.MeshBasicMaterial({
      color: this.isLight ? 0xe2e8f0 : 0x1e293b,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: this.isLight ? 0.18 : 0.25,
    });
    const ceilMesh = new THREE.Mesh(ceilGeo, ceilMat);
    ceilMesh.rotation.x = Math.PI / 2;
    ceilMesh.position.set(Lx / 2, Lz, Ly / 2);
    this.roomGroup.add(ceilMesh);

    // Vertical height ruler tape
    const tapeGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(0, 0, 0),
      new THREE.Vector3(0, Lz, 0),
    ]);
    const tapeLine = new THREE.Line(
      tapeGeo,
      new THREE.LineBasicMaterial({ color: 0x06b6d4, linewidth: 3 })
    );
    this.roomGroup.add(tapeLine);

    if (this.controls) {
      this.controls.target.set(Lx / 2, Lz / 2, Ly / 2);
    }
  }

  setRoomDimensions(length, width, height = 2.7432) {
    this.roomLength = length;
    this.roomWidth = width;
    this.roomHeight = height;
    this.buildRoom();
    this.renderScene();
  }

  // Converts internal Room (x, y, z) [metres] -> Three.js (X, Y_elevation, Z_depth)
  roomToThree(x, y, z) {
    return new THREE.Vector3(x, z, y);
  }

  // Converts Three.js (X, Y_elevation, Z_depth) -> internal Room (x, y, z)
  threeToRoom(vec) {
    return [vec.x, vec.z, vec.y];
  }

  setAnchors(anchorsList) {
    this.anchors = anchorsList;
    this.updateAnchorMeshes();
    this.updateConnections();
  }

  updateAnchorMeshes() {
    while (this.anchorsGroup.children.length > 0) {
      this.anchorsGroup.remove(this.anchorsGroup.children[0]);
    }
    this.anchorMeshes = [];

    const colors = [0x38bdf8, 0x3b82f6, 0x6366f1, 0x8b5cf6, 0xa855f7, 0xd946ef, 0xec4899, 0xf43f5e];

    this.anchors.forEach((a, i) => {
      const pos = this.roomToThree(a[0], a[1], a[2]);

      // Anchor node sphere
      const col = colors[i % colors.length];
      const sphereGeo = new THREE.SphereGeometry(0.22, 24, 24);
      const sphereMat = new THREE.MeshStandardMaterial({
        color: col,
        roughness: 0.3,
        metalness: 0.2,
        emissive: col,
        emissiveIntensity: 0.3,
      });
      const mesh = new THREE.Mesh(sphereGeo, sphereMat);
      mesh.position.copy(pos);
      mesh.userData = { isAnchor: true, index: i };
      this.anchorsGroup.add(mesh);
      this.anchorMeshes.push(mesh);

      // Support drop-line down to floor
      const dropGeo = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(pos.x, 0, pos.z),
        pos,
      ]);
      const dropLine = new THREE.Line(
        dropGeo,
        new THREE.LineDashedMaterial({
          color: col,
          dashSize: 0.1,
          gapSize: 0.05,
          opacity: 0.6,
          transparent: true,
        })
      );
      dropLine.computeLineDistances();
      this.anchorsGroup.add(dropLine);

      // Ground anchor shadow circle
      const shadowGeo = new THREE.CircleGeometry(0.18, 16);
      const shadowMat = new THREE.MeshBasicMaterial({
        color: col,
        transparent: true,
        opacity: 0.4,
        side: THREE.DoubleSide,
      });
      const shadowMesh = new THREE.Mesh(shadowGeo, shadowMat);
      shadowMesh.rotation.x = Math.PI / 2;
      shadowMesh.position.set(pos.x, 0.01, pos.z);
      this.anchorsGroup.add(shadowMesh);
    });
  }

  setTarget(targetCoords) {
    this.targetPos = targetCoords;
    this.updateTargetMesh();
    this.updateConnections();
  }

  updateTargetMesh() {
    while (this.targetGroup.children.length > 0) {
      this.targetGroup.remove(this.targetGroup.children[0]);
    }

    const pos = this.roomToThree(this.targetPos[0], this.targetPos[1], this.targetPos[2]);

    // True Target Tag: Bright Yellow sphere
    const sphereGeo = new THREE.SphereGeometry(0.18, 24, 24);
    const sphereMat = new THREE.MeshStandardMaterial({
      color: 0xfacc15,
      emissive: 0xf59e0b,
      emissiveIntensity: 0.6,
      roughness: 0.2,
    });
    const targetMesh = new THREE.Mesh(sphereGeo, sphereMat);
    targetMesh.position.copy(pos);
    targetMesh.userData = { isTarget: true };
    this.targetGroup.add(targetMesh);

    // Pulsing outer halo ring
    const ringGeo = new THREE.RingGeometry(0.24, 0.28, 24);
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0xfde047,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.7,
    });
    const ringMesh = new THREE.Mesh(ringGeo, ringMat);
    ringMesh.rotation.x = Math.PI / 2;
    ringMesh.position.copy(pos);
    this.targetGroup.add(ringMesh);

    // Floor drop-line
    const dropGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(pos.x, 0, pos.z),
      pos,
    ]);
    const dropLine = new THREE.Line(
      dropGeo,
      new THREE.LineDashedMaterial({ color: 0xfacc15, dashSize: 0.1, gapSize: 0.05 })
    );
    dropLine.computeLineDistances();
    this.targetGroup.add(dropLine);
  }

  setEstimatedPosition(estCoords) {
    this.estimatedPos = estCoords;
    this.updateEstimateMesh();
    this.updateConnections();
  }

  updateEstimateMesh() {
    while (this.estimateGroup.children.length > 0) {
      this.estimateGroup.remove(this.estimateGroup.children[0]);
    }

    if (!this.estimatedPos) return;

    const estPos = this.roomToThree(this.estimatedPos[0], this.estimatedPos[1], this.estimatedPos[2]);

    // Estimated Target Tag: Magenta / Orange marker
    const sphereGeo = new THREE.SphereGeometry(0.18, 24, 24);
    const sphereMat = new THREE.MeshStandardMaterial({
      color: 0xef4444,
      emissive: 0xdc2626,
      emissiveIntensity: 0.5,
      roughness: 0.3,
    });
    const estMesh = new THREE.Mesh(sphereGeo, sphereMat);
    estMesh.position.copy(estPos);
    this.estimateGroup.add(estMesh);

    // 3D Error Vector: Line connecting True Target to Estimated Target
    const truePos = this.roomToThree(this.targetPos[0], this.targetPos[1], this.targetPos[2]);
    const errorDist = truePos.distanceTo(estPos);

    if (errorDist > 0.005) {
      const errPoints = [truePos, estPos];
      const errGeo = new THREE.BufferGeometry().setFromPoints(errPoints);
      const errLine = new THREE.Line(
        errGeo,
        new THREE.LineBasicMaterial({ color: 0xff0055, linewidth: 3 })
      );
      this.estimateGroup.add(errLine);
    }
  }

  updateConnections() {
    while (this.connectionsGroup.children.length > 0) {
      this.connectionsGroup.remove(this.connectionsGroup.children[0]);
    }

    if (!this.showLOS || !this.targetPos || this.anchors.length === 0) return;

    const targetPos = this.roomToThree(this.targetPos[0], this.targetPos[1], this.targetPos[2]);

    this.anchors.forEach((a) => {
      const anchorPos = this.roomToThree(a[0], a[1], a[2]);

      // Line of Sight ray
      const points = [anchorPos, targetPos];
      const geo = new THREE.BufferGeometry().setFromPoints(points);
      const mat = new THREE.LineDashedMaterial({
        color: this.isLight ? 0x0369a1 : 0x38bdf8,
        dashSize: 0.2,
        gapSize: 0.1,
        transparent: true,
        opacity: this.isLight ? 0.88 : 0.35,
      });
      const line = new THREE.Line(geo, mat);
      line.computeLineDistances();
      this.connectionsGroup.add(line);

      // Optional Range Sphere
      if (this.showSpheres) {
        const radius = anchorPos.distanceTo(targetPos);
        const sphereWire = new THREE.Mesh(
          new THREE.SphereGeometry(radius, 16, 16),
          new THREE.MeshBasicMaterial({
            color: 0x0ea5e9,
            wireframe: true,
            transparent: true,
            opacity: 0.08,
          })
        );
        sphereWire.position.copy(anchorPos);
        this.connectionsGroup.add(sphereWire);
      }
    });
  }

  setupInteractivity() {
    const dom = this.renderer.domElement;

    dom.addEventListener("pointerdown", (event) => {
      const rect = dom.getBoundingClientRect();
      this.mouse.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
      this.mouse.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

      this.raycaster.setFromCamera(this.mouse, this.camera);
      const intersects = this.raycaster.intersectObjects(this.anchorMeshes);

      if (intersects.length > 0) {
        this.selectedAnchorIndex = intersects[0].object.userData.index;
        this.isDragging = true;
        if (this.controls) this.controls.enabled = false;

        // Create horizontal dragging plane at anchor's height
        const anchorPos = intersects[0].object.position;
        this.dragPlane.setFromNormalAndCoplanarPoint(new THREE.Vector3(0, 1, 0), anchorPos);
      }
    });

    dom.addEventListener("pointermove", (event) => {
      if (!this.isDragging || this.selectedAnchorIndex === null) return;

      const rect = dom.getBoundingClientRect();
      this.mouse.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
      this.mouse.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

      this.raycaster.setFromCamera(this.mouse, this.camera);
      if (this.raycaster.ray.intersectPlane(this.dragPlane, this.planeIntersect)) {
        // Clamp to room bounds
        const newX = Math.max(0.1, Math.min(this.roomLength - 0.1, this.planeIntersect.x));
        const newY = Math.max(0.1, Math.min(this.roomWidth - 0.1, this.planeIntersect.z));
        const currentZ = this.anchors[this.selectedAnchorIndex][2];

        this.anchors[this.selectedAnchorIndex] = [
          parseFloat(newX.toFixed(3)),
          parseFloat(newY.toFixed(3)),
          parseFloat(currentZ.toFixed(3)),
        ];

        this.updateAnchorMeshes();
        this.updateConnections();

        if (this.onAnchorMovedCallback) {
          this.onAnchorMovedCallback(this.selectedAnchorIndex, this.anchors[this.selectedAnchorIndex]);
        }
      }
    });

    const stopDrag = () => {
      if (this.isDragging) {
        this.isDragging = false;
        this.selectedAnchorIndex = null;
        if (this.controls) this.controls.enabled = true;
      }
    };

    dom.addEventListener("pointerup", stopDrag);
    dom.addEventListener("pointerleave", stopDrag);
  }

  resetCamera(viewMode = "perspective") {
    const Lx = this.roomLength;
    const Ly = this.roomWidth;
    const Lz = this.roomHeight;
    const maxDim = Math.max(Lx, Ly);

    if (viewMode === "top") {
      // In Three.js, looking straight down along Y requires tilting the up vector
      // to avoid collinearity with the look-direction (which freezes OrbitControls)
      this.camera.up.set(0, 0, -1);
      this.camera.position.set(Lx / 2, maxDim * 1.6, Ly / 2 + 0.001);
    } else {
      this.camera.up.set(0, 1, 0);
      if (viewMode === "perspective") {
        this.camera.position.set(Lx * 1.35, Lz * 3.2, Ly * 1.85);
      } else if (viewMode === "front") {
        this.camera.position.set(Lx / 2, Lz * 0.9, Ly * 2.2);
      } else if (viewMode === "side") {
        this.camera.position.set(Lx * 2.2, Lz * 0.9, Ly / 2);
      }
    }

    if (this.controls) {
      this.controls.target.set(Lx / 2, Lz / 2, Ly / 2);
      this.controls.update();
    }
  }

  onWindowResize() {
    if (!this.container) return;
    const width = this.container.clientWidth;
    const height = this.container.clientHeight;
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height);
  }

  renderScene() {
    this.renderer.render(this.scene, this.camera);
  }

  animate() {
    requestAnimationFrame(() => this.animate());
    if (this.controls) {
      this.controls.update();
    }
    this.renderScene();
  }
}
