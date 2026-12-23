/**
 * Lightweight articulated seated-work animation for the procedural staff rig.
 * The original static GLBs do not expose a usable humanoid skeleton, so seated
 * staff use this low-cost local rig. Desktop corridor walkers retain their
 * authored Grab3D Walk clips. No external animation package is required.
 */
export function installEmployeeWorkAnimations({ THREE, employees, reducedMotion = false }) {
  if (!THREE || !Array.isArray(employees)) throw new TypeError("THREE and employees are required");

  const trouser = new THREE.MeshStandardMaterial({ color: 0x34434d, roughness: 0.95 });
  const shoe = new THREE.MeshStandardMaterial({ color: 0x202a30, roughness: 0.78 });
  const sole = new THREE.MeshStandardMaterial({ color: 0x11191e, roughness: 0.98 });
  const up = new THREE.Vector3(0, 1, 0);
  const allowedModes = new Set(["typing", "reading", "reviewing", "resting", "discussing"]);

  function joint(parent, material, position, radius) {
    const mesh = new THREE.Mesh(new THREE.SphereGeometry(radius, 12, 9), material);
    mesh.position.copy(position);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  }

  function segment(parent, material, start, end, radius) {
    const direction = new THREE.Vector3().subVectors(end, start);
    const mesh = new THREE.Mesh(
      new THREE.CylinderGeometry(radius * 0.92, radius, direction.length(), 12),
      material
    );
    mesh.position.copy(start).add(end).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(up, direction.normalize());
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    parent.add(mesh);
    joint(parent, material, start, radius);
    joint(parent, material, end, radius);
    return mesh;
  }

  employees.forEach((employee, index) => {
    const rig = employee.procedural;
    if (!rig || !employee.hip || !employee.arms || !employee.forearms) return;

    // Hide the original straight legs while preserving the articulated torso,
    // head and arms. The new thighs sit on the workstation chair.
    rig.children.forEach(child => {
      if (child !== employee.hip) child.visible = false;
    });

    const legs = new THREE.Group();
    legs.name = "seated-work-legs";
    rig.add(legs);
    const phase = index * 0.83;
    const kneeForward = 0.42 + (index % 2) * 0.025;
    [-1, 1].forEach(side => {
      const x = side * 0.175;
      const hipPoint = new THREE.Vector3(x, 0.43, 0.015);
      const kneePoint = new THREE.Vector3(x, 0.43, kneeForward);
      const anklePoint = new THREE.Vector3(x, 0.12, kneeForward);
      segment(legs, trouser, hipPoint, kneePoint, 0.105);
      segment(legs, trouser, kneePoint, anklePoint, 0.085);

      const foot = new THREE.Mesh(new THREE.SphereGeometry(1, 14, 10), shoe);
      foot.position.set(x, 0.085, kneeForward + 0.16);
      foot.scale.set(0.105, 0.07, 0.19);
      foot.castShadow = true;
      legs.add(foot);

      const soleMesh = new THREE.Mesh(new THREE.SphereGeometry(1, 12, 8), sole);
      soleMesh.position.set(x, 0.035, kneeForward + 0.17);
      soleMesh.scale.set(0.108, 0.025, 0.19);
      legs.add(soleMesh);
    });

    employee.seatedRig = { legs, phase };
    employee.currentAction = employee.currentAction || "typing";
    employee.procedural.visible = true;
    if (employee.model) employee.model.visible = false;
  });

  function setMode(employee, mode) {
    if (!employee || !employee.seatedRig) return false;
    employee.currentAction = allowedModes.has(mode) ? mode : "typing";
    return true;
  }

  function update(deltaSeconds, elapsedSeconds, employeesNow = employees) {
    if (reducedMotion) return;
    const dt = Math.min(0.05, Math.max(0, deltaSeconds));
    employeesNow.forEach((employee, index) => {
      if (!employee.seatedRig || employee.walker) return;
      const phase = employee.seatedRig.phase;
      const time = elapsedSeconds;
      const mode = employee.currentAction || "typing";
      const typingMode = mode === "typing";
      const readingMode = mode === "reading";
      const reviewingMode = mode === "reviewing";
      const restingMode = mode === "resting";
      const discussingMode = mode === "discussing";
      const typing = Math.sin(time * (7.2 + (index % 3) * 0.7) + phase);
      const alternate = Math.sin(time * 2.1 + phase);

      // Subtle forward lean toward the monitor; reading/reviewing lowers the
      // head and shoulders slightly, while resting relaxes the torso.
      const leanTarget = readingMode ? 0.105 : reviewingMode ? 0.075 : restingMode ? -0.025 : 0.065;
      employee.hip.rotation.x += (leanTarget - employee.hip.rotation.x) * Math.min(1, dt * 2.8);
      const sway = discussingMode ? Math.sin(time * 1.25 + phase) * 0.018 : Math.sin(time * 0.72 + phase) * 0.009;
      employee.hip.rotation.z += (sway - employee.hip.rotation.z) * Math.min(1, dt * 2);

      employee.arms.forEach((arm, side) => {
        const sign = side === 0 ? 1 : -1;
        let shoulderTarget = -0.94;
        let shoulderMotion = typing * 0.035;
        if (readingMode) { shoulderTarget = -0.78; shoulderMotion = alternate * 0.012; }
        if (reviewingMode) { shoulderTarget = -0.86; shoulderMotion = alternate * 0.02; }
        if (restingMode) { shoulderTarget = -0.48; shoulderMotion = alternate * 0.008; }
        if (discussingMode) { shoulderTarget = -0.72; shoulderMotion = Math.sin(time * 2.4 + phase + side) * 0.075; }
        arm.rotation.x += (shoulderTarget + shoulderMotion - arm.rotation.x) * Math.min(1, dt * 4.5);
        const lateral = discussingMode ? sign * (0.11 + Math.max(0, alternate) * 0.06) : sign * 0.045;
        arm.rotation.z += (lateral - arm.rotation.z) * Math.min(1, dt * 3);
      });

      employee.forearms.forEach((forearm, side) => {
        const sign = side === 0 ? 1 : -1;
        let elbowTarget = -0.16 + Math.max(0, typing) * 0.09;
        if (readingMode) elbowTarget = -0.05 + Math.max(0, alternate) * 0.025;
        if (reviewingMode) elbowTarget = -0.11 + Math.max(0, alternate) * 0.05;
        if (restingMode) elbowTarget = -0.02;
        if (discussingMode) elbowTarget = -0.08 + Math.max(0, Math.sin(time * 2.4 + phase + side)) * 0.14;
        forearm.rotation.x += (elbowTarget - forearm.rotation.x) * Math.min(1, dt * 6);
        const wristTarget = typingMode ? sign * (0.035 + Math.abs(typing) * 0.018)
          : discussingMode ? sign * (0.09 + Math.max(0, alternate) * 0.04) : sign * 0.025;
        forearm.rotation.z += (wristTarget - forearm.rotation.z) * Math.min(1, dt * 4.5);
      });

      // Small foot movement prevents the lower body from looking frozen.
      employee.seatedRig.legs.rotation.x = restingMode
        ? Math.sin(time * 0.55 + phase) * 0.012
        : Math.sin(time * 0.65 + phase) * 0.004;
    });
  }

  return {
    update,
    setMode,
    seatedCount: employees.filter(employee => employee.seatedRig).length
  };
}
