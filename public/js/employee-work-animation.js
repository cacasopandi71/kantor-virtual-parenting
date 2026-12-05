/**
 * Lightweight seated-work animation for the procedural staff rig.
 * Static GLB meshes cannot bend at the hips/knees/elbows; seated staff use
 * this articulated low-poly rig while the two desktop walkers keep their
 * publisher-rigged GLB clips. No external animation package is required.
 */
export function installEmployeeWorkAnimations({ THREE, employees, reducedMotion = false }) {
  if (!THREE || !Array.isArray(employees)) throw new TypeError("THREE and employees are required");

  const trouser = new THREE.MeshStandardMaterial({ color: 0x34434d, roughness: 0.95 });
  const shoe = new THREE.MeshStandardMaterial({ color: 0x202a30, roughness: 0.78 });
  const sole = new THREE.MeshStandardMaterial({ color: 0x11191e, roughness: 0.98 });
  const up = new THREE.Vector3(0, 1, 0);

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

    // Keep the torso/head rig, replace its straight standing legs with bent legs.
    rig.children.forEach(child => {
      if (child !== employee.hip) child.visible = false;
    });

    const legs = new THREE.Group();
    legs.name = "seated-work-legs";
    rig.add(legs);
    [-1, 1].forEach(side => {
      const x = side * 0.175;
      const hipPoint = new THREE.Vector3(x, 0.43, 0.015);
      const kneePoint = new THREE.Vector3(x, 0.43, 0.43 + (index % 2) * 0.025);
      const anklePoint = new THREE.Vector3(x, 0.12, 0.43 + (index % 2) * 0.025);
      segment(legs, trouser, hipPoint, kneePoint, 0.105);
      segment(legs, trouser, kneePoint, anklePoint, 0.085);
      const foot = new THREE.Mesh(new THREE.SphereGeometry(1, 14, 10), shoe);
      foot.position.set(x, 0.085, 0.59 + (index % 2) * 0.025);
      foot.scale.set(0.105, 0.07, 0.19);
      foot.castShadow = true;
      legs.add(foot);
      const soleMesh = new THREE.Mesh(new THREE.SphereGeometry(1, 12, 8), sole);
      soleMesh.position.set(x, 0.035, 0.60 + (index % 2) * 0.025);
      soleMesh.scale.set(0.108, 0.025, 0.19);
      legs.add(soleMesh);
    });

    employee.seatedRig = { legs, phase: index * 0.83 };
    employee.procedural.visible = true;
    if (employee.model) employee.model.visible = false;
  });

  function update(deltaSeconds, elapsedSeconds, employeesNow = employees) {
    if (reducedMotion) return;
    const dt = Math.min(0.05, Math.max(0, deltaSeconds));
    employeesNow.forEach((employee, index) => {
      if (!employee.seatedRig || employee.walker) return;
      const phase = employee.seatedRig.phase;
      const time = elapsedSeconds;
      const typing = Math.sin(time * (7.2 + (index % 3) * 0.7) + phase);
      const alternate = Math.sin(time * 3.4 + phase);
      const active = employee.currentAction !== "reading" && employee.currentAction !== "reviewing";
      const targetShoulder = active ? -0.94 : -0.72;
      employee.arms.forEach((arm, side) => {
        const sign = side === 0 ? 1 : -1;
        const target = targetShoulder + typing * (active ? 0.035 : 0.012);
        arm.rotation.x += (target - arm.rotation.x) * Math.min(1, dt * 5);
        arm.rotation.z += (sign * 0.045 - arm.rotation.z) * Math.min(1, dt * 3);
      });
      employee.forearms.forEach((forearm, side) => {
        const sign = side === 0 ? 1 : -1;
        const target = -0.16 + Math.max(0, typing) * 0.09 + (active ? 0 : 0.12);
        forearm.rotation.x += (target - forearm.rotation.x) * Math.min(1, dt * 7);
        forearm.rotation.z += (sign * (0.035 + Math.abs(typing) * 0.018) - forearm.rotation.z) * Math.min(1, dt * 5);
      });
      employee.hip.rotation.z += (Math.sin(time * 0.72 + phase) * 0.012 - employee.hip.rotation.z) * Math.min(1, dt * 2);
      employee.seatedRig.legs.rotation.x = Math.sin(time * 0.65 + phase) * 0.006;
    });
  }

  return { update, seatedCount: employees.filter(employee => employee.seatedRig).length };
}
