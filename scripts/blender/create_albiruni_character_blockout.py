"""Generate a first-pass articulated Albiruni employee blockout in Blender.

Run:
  blender --background --python scripts/blender/create_albiruni_character_blockout.py

This is deliberately a proportion/rig-motion prototype, NOT a final realistic
human asset. It creates two independently editable modular characters and a
simple walk-cycle armature for silhouette and scale review. Replace the
primitive geometry with sculpted/retopologized meshes and proper skin weights
before production use.
"""
import bpy
import math
from mathutils import Vector

# Scene reset
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.armatures, bpy.data.materials):
    # Keep only datablocks not used by remaining scene objects.
    pass

def material(name, color, roughness=0.72):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.roughness = roughness
    return mat

SKIN = material("Skin - warm natural", (0.58, 0.34, 0.24))
BLUE = material("Shirt - powder blue", (0.24, 0.42, 0.72))
IVORY = material("Blouse - ivory", (0.86, 0.81, 0.70))
NAVY = material("Trousers - navy", (0.055, 0.09, 0.18))
CHARCOAL = material("Trousers - charcoal", (0.13, 0.14, 0.16))
BLACK = material("Shoes and belt", (0.025, 0.03, 0.04))
HAIR = material("Hair - dark", (0.035, 0.025, 0.02))
BADGE = material("ID badge - blue", (0.06, 0.24, 0.62))

def uv_part(name, loc, scale, mat, parent=None, segments=20, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj

def cube_part(name, loc, scale, mat, bevel=0.06, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        mod = obj.modifiers.new("Soft tailored edges", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj

def make_armature(prefix, x):
    data = bpy.data.armatures.new(prefix + " Rig")
    rig = bpy.data.objects.new(prefix + " Rig", data)
    bpy.context.collection.objects.link(rig)
    rig.location = (x, 0, 0)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = {
        "root": ((0, 0, 0.95), (0, 0, 1.05), None),
        "spine": ((0, 0, 1.0), (0, 0, 1.55), "root"),
        "head": ((0, 0, 1.55), (0, 0, 1.88), "spine"),
        "upper_arm.L": ((0.19, 0, 1.48), (0.38, 0, 1.19), "spine"),
        "upper_arm.R": ((-0.19, 0, 1.48), (-0.38, 0, 1.19), "spine"),
        "thigh.L": ((0.105, 0, 1.0), (0.12, 0, 0.55), "root"),
        "thigh.R": ((-0.105, 0, 1.0), (-0.12, 0, 0.55), "root"),
        "shin.L": ((0.12, 0, 0.55), (0.12, 0, 0.12), "thigh.L"),
        "shin.R": ((-0.12, 0, 0.55), (-0.12, 0, 0.12), "thigh.R"),
    }
    for name, (head, tail, parent) in bones.items():
        b = data.edit_bones.new(name)
        b.head, b.tail = head, tail
        if parent:
            b.parent = data.edit_bones[parent]
            b.use_connect = name.startswith("shin")
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.select_set(False)
    return rig

def animate_walk(rig, prefix):
    rig.animation_data_create()
    action = bpy.data.actions.new(prefix + " - Walk Blockout")
    rig.animation_data.action = action
    pose_bones = rig.pose.bones
    # Alternating swing is intentionally simple; foot roll/contact refinement
    # belongs to the final rig/IK pass.
    for frame, phase in ((1, 0.0), (7, 1.0), (13, 0.0), (19, -1.0), (25, 0.0)):
        for side, sign in (("L", 1), ("R", -1)):
            thigh = pose_bones["thigh." + side]
            shin = pose_bones["shin." + side]
            arm = pose_bones["upper_arm." + side]
            thigh.rotation_mode = "XYZ"
            shin.rotation_mode = "XYZ"
            arm.rotation_mode = "XYZ"
            thigh.rotation_euler[0] = math.radians(24 * phase * sign)
            shin.rotation_euler[0] = math.radians(18 * max(0, -phase * sign))
            arm.rotation_euler[0] = math.radians(-18 * phase * sign)
            for bone in (thigh, shin, arm):
                bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone.name)
        rig.keyframe_insert(data_path="location", frame=frame)
    action.frame_range = (1, 25)

def build_character(prefix, x, female=False):
    rig = make_armature(prefix, x)
    shirt = IVORY if female else BLUE
    pants = CHARCOAL if female else NAVY

    # Parts are grouped to the rig object for a movable, editable blockout.
    # This prototype does not claim deformation-ready skin weights.
    uv_part(prefix+" Torso", (x, 0, 1.34), (0.25, 0.15, 0.34), shirt, rig)
    uv_part(prefix+" Pelvis", (x, 0, 1.02), (0.23, 0.14, 0.14), pants, rig)
    uv_part(prefix+" Neck", (x, 0, 1.69), (0.075, 0.07, 0.10), SKIN, rig)
    uv_part(prefix+" Head", (x, -0.005, 1.82), (0.14, 0.13, 0.19), SKIN, rig, 24, 16)
    uv_part(prefix+" Hair", (x, 0.012, 1.94), (0.145, 0.135, 0.095), HAIR, rig)
    uv_part(prefix+" Nose", (x, -0.132, 1.83), (0.027, 0.035, 0.045), SKIN, rig)
    cube_part(prefix+" ID card", (x+0.09, -0.157, 1.34), (0.085, 0.012, 0.12), BADGE, 0.008, rig)

    for side, sign in (("L", 1), ("R", -1)):
        uv_part(prefix+f" Upper arm {side}", (x+sign*0.31, 0, 1.39), (0.09, 0.09, 0.22), shirt, rig)
        uv_part(prefix+f" Forearm {side}", (x+sign*0.37, -0.005, 1.15), (0.065, 0.065, 0.20), SKIN, rig)
        uv_part(prefix+f" Hand {side}", (x+sign*0.38, -0.015, 0.94), (0.06, 0.04, 0.085), SKIN, rig)
        uv_part(prefix+f" Thigh {side}", (x+sign*0.12, 0, 0.78), (0.105, 0.12, 0.25), pants, rig)
        uv_part(prefix+f" Shin {side}", (x+sign*0.12, 0, 0.34), (0.075, 0.09, 0.24), pants, rig)
        cube_part(prefix+f" Shoe {side}", (x+sign*0.12, -0.055, 0.08), (0.13, 0.26, 0.09), BLACK, 0.025, rig)

    # Simple office floor marker
    bpy.ops.mesh.primitive_plane_add(size=1.4, location=(x, 0, 0.015))
    floor = bpy.context.object
    floor.name = prefix + " Ground Marker"
    floor.data.materials.append(material(prefix+" Marker", (0.72, 0.75, 0.79)))

    animate_walk(rig, prefix)
    return rig

build_character("Albiruni Male", -0.8, female=False)
build_character("Albiruni Female", 0.8, female=True)

# Camera and lighting for a neutral review render
bpy.ops.object.camera_add(location=(0, -6.8, 2.25))
camera = bpy.context.object
camera.name = "Character Review Camera"
camera.rotation_euler = (math.radians(78), 0, 0)
bpy.context.scene.camera = camera

for name, loc, energy, size in (
    ("Key Softbox", (0, -3.5, 4.5), 850, 4.0),
    ("Fill Softbox", (3, -1.5, 3.0), 500, 3.0),
    ("Rim Softbox", (-3, 1.5, 3.5), 700, 3.0),
):
    bpy.ops.object.light_add(type="AREA", location=loc)
    light = bpy.context.object
    light.name = name
    light.data.energy = energy
    light.data.shape = "DISK"
    light.data.size = size

scene = bpy.context.scene
scene.frame_start = 1
scene.frame_end = 25
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x = 1200
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = "//albiruni-character-blockout.png"
scene.world.color = (0.18, 0.18, 0.18)
scene.frame_set(1)

# Select the two rigs for easy inspection in Blender.
bpy.ops.object.select_all(action="DESELECT")
for obj in bpy.data.objects:
    if obj.name.endswith(" Rig"):
        obj.select_set(True)
bpy.context.view_layer.objects.active = bpy.data.objects.get("Albiruni Male Rig")

print("Created Albiruni male/female articulated blockout. This is not a final production human mesh.")
