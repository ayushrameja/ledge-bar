"""What the wallpaper scenes share: shapes, materials, light, air, camera and the render itself. Runs inside Blender 4.5.

A scene file ends with run(build), where build(night) adds the objects, the lights and a camera.
World units are metres and Z is up. wallpapers/draw.py starts Blender with the right scene.
"""
import bpy, math, sys, argparse, random
import numpy as np
from mathutils import Vector, noise

def srgb(h, a=1.0):
    """'#rrggbb' to the linear colour Blender wants."""
    c = [int(h.lstrip('#')[i:i+2], 16) / 255 for i in (0, 2, 4)]; return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (a,)

# ---------- shapes ----------
def surface(fn, nu=400, nv=400, u=(0, 1), v=(0, 1), mat=None, thick=0, close_u=False, name="surface"):
    """Mesh from fn(U, V) -> (X, Y, Z), all numpy arrays of shape (nv, nu). thick > 0 gives the sheet a real edge."""
    U, V = np.meshgrid(np.linspace(*u, nu), np.linspace(*v, nv)); X, Y, Z = fn(U, V); P = np.stack([np.broadcast_to(a, U.shape) for a in (X, Y, Z)], -1).reshape(-1, 3).astype(np.float32)
    i = np.arange(nu * nv).reshape(nv, nu); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    if close_u: q = np.concatenate([q, np.stack([i[:-1, -1], i[:-1, 0], i[1:, 0], i[1:, -1]], -1)])
    m = bpy.data.meshes.new(name); m.vertices.add(len(P)); m.vertices.foreach_set("co", P.ravel()); m.loops.add(q.size); m.loops.foreach_set("vertex_index", q.ravel().astype(np.int32)); m.polygons.add(len(q)); m.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype=np.int32)); m.polygons.foreach_set("use_smooth", np.ones(len(q), bool)); m.update(); m.validate()
    uv = m.uv_layers.new(name="UVMap"); lo = np.zeros(q.size, np.int32); m.loops.foreach_get("vertex_index", lo); uv.data.foreach_set("uv", np.stack([(U.ravel())[lo], (V.ravel())[lo]], -1).astype(np.float32).ravel())
    o = bpy.data.objects.new(name, m); bpy.context.collection.objects.link(o)
    if thick: s = o.modifiers.new("thick", "SOLIDIFY"); s.thickness = thick; s.offset = 0; b = o.modifiers.new("edge", "BEVEL"); b.width = thick * .3; b.segments = 3; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(50)
    if mat: m.materials.append(mat)
    return o
def rounded_box(size, loc=(0, 0, 0), rot=(0, 0, 0), radius=.05, mat=None, segments=8):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.scale = size; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    b = o.modifiers.new("b", "BEVEL"); b.width = radius; b.segments = segments; bpy.ops.object.shade_smooth(); w = o.modifiers.new("w", "WEIGHTED_NORMAL"); w.keep_sharp = True
    if mat: o.data.materials.append(mat)
    return o
def sphere(r, loc, mat=None, sub=6):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=r, location=loc); o = bpy.context.object; bpy.ops.object.shade_smooth(); mat and o.data.materials.append(mat); return o
def fbm(x, y, z=0., octaves=5, seed=0):
    """Smooth noise in numpy, roughly -1..1, same shape as x."""
    r = np.random.default_rng(seed); out = 0; amp = 1; tot = 0; f = 1.
    for _ in range(octaves):
        for _ in range(4): a = r.uniform(0, 2 * np.pi); k = f * r.uniform(.7, 1.3); out = out + amp / 4 * 1.8 * np.sin(k * (np.cos(a) * x + np.sin(a) * y) * 2 + r.uniform(0, 6.28) + 1.3 * np.sin(k * (np.sin(a) * x - np.cos(a) * y) + r.uniform(0, 6.28) + z))
        tot += amp; amp *= .5; f *= 2
    return out / tot

# ---------- materials ----------
def principled(color="#888888", rough=.5, metal=0., spec=.5, coat=0., coat_rough=.1, sheen=0., sheen_rough=.4, sheen_tint=None, transmission=0., ior=1.45, sss=0., sss_radius=(1, .4, .2), sss_scale=.05, aniso=0., emission=None, emission_strength=0., thin_film=0., name="mat"):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes["Principled BSDF"]; s = lambda k, v: p.inputs[k].default_value.__class__ and setattr(p.inputs[k], "default_value", v)
    s("Base Color", srgb(color) if isinstance(color, str) else color); s("Roughness", rough); s("Metallic", metal); s("Specular IOR Level", spec); s("Coat Weight", coat); s("Coat Roughness", coat_rough); s("Sheen Weight", sheen); s("Sheen Roughness", sheen_rough); s("Transmission Weight", transmission); s("IOR", ior); s("Subsurface Weight", sss); s("Subsurface Radius", sss_radius); s("Subsurface Scale", sss_scale); s("Anisotropic", aniso)
    if sheen_tint: s("Sheen Tint", srgb(sheen_tint))
    if emission: s("Emission Color", srgb(emission)); s("Emission Strength", emission_strength)
    if thin_film: s("Thin Film Thickness", thin_film)
    return m
def shader(m): return m.node_tree.nodes["Principled BSDF"], m.node_tree
def ramp_on(m, source, stops, socket="Base Color", coord="Object", axis="Z", lo=0., hi=1.):
    """Colours a material along an axis. stops = [(0..1, '#hex'), ...]; lo/hi are positions on that axis. source is unused, pass None."""
    p, t = shader(m); n = t.nodes; g = n.new("ShaderNodeNewGeometry") if coord == "World" else n.new("ShaderNodeTexCoord"); x = n.new("ShaderNodeSeparateXYZ"); r = n.new("ShaderNodeMapRange"); c = n.new("ShaderNodeValToRGB"); t.links.new(g.outputs["Position" if coord == "World" else coord], x.inputs[0]); t.links.new(x.outputs[axis], r.inputs[0]); r.inputs[1].default_value = lo; r.inputs[2].default_value = hi; t.links.new(r.outputs[0], c.inputs[0]); c.color_ramp.interpolation = 'EASE'
    while len(c.color_ramp.elements) < len(stops): c.color_ramp.elements.new(.5)
    for e, (pos, h) in zip(c.color_ramp.elements, stops): e.position = pos; e.color = srgb(h)
    t.links.new(c.outputs[0], p.inputs[socket]); return c
def bump(m, scale=200., strength=.1, distance=.002, detail=6., stretch=(1, 1, 1), kind="noise"):
    """Fine surface grain: paper tooth, stone pores, weave. stretch=(1, 30, 1) gives brushed or woven streaks."""
    p, t = shader(m); n = t.nodes; c = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; x = n.new("ShaderNodeTexNoise" if kind == "noise" else "ShaderNodeTexVoronoi"); x.inputs["Scale"].default_value = scale
    if kind == "noise": x.inputs["Detail"].default_value = detail
    b = n.new("ShaderNodeBump"); b.inputs["Strength"].default_value = strength; b.inputs["Distance"].default_value = distance; t.links.new(c.outputs["Object"], mp.inputs[0]); t.links.new(mp.outputs[0], x.inputs["Vector"]); t.links.new(x.outputs[0], b.inputs["Height"])
    old = p.inputs["Normal"].links; old and t.links.new(old[0].from_socket, b.inputs["Normal"]); t.links.new(b.outputs[0], p.inputs["Normal"]); return b

# ---------- light, air, camera ----------
def aim(o, target): o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()
def area(loc, target, size=(2, 2), power=200., color="#ffffff", spread=180., visible=False):
    l = bpy.data.lights.new("area", 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y = size; l.energy = power; l.color = srgb(color)[:3]; l.spread = math.radians(spread); o = bpy.data.objects.new("area", l); o.location = loc; bpy.context.collection.objects.link(o); aim(o, target); o.visible_camera = visible; return o
def sun(direction, strength=3., color="#ffffff", softness=1.):
    """direction = the way the light travels. softness is the sun's size in degrees: .5 is crisp, 10 is very soft."""
    l = bpy.data.lights.new("sun", 'SUN'); l.energy = strength; l.color = srgb(color)[:3]; l.angle = math.radians(softness); o = bpy.data.objects.new("sun", l); bpy.context.collection.objects.link(o); o.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler(); return o
def world(low="#000000", high=None, strength=1., camera_low=None, camera_high=None, mid=.0, soft=1.):
    """Even or two-colour sky, low at the horizon. camera_* paints a different backdrop that lights nothing."""
    w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True; t = w.node_tree; n = t.nodes; bg = n["Background"]; out = n["World Output"]; bg.inputs[1].default_value = strength
    def grad(a, b):
        c = n.new("ShaderNodeTexCoord"); x = n.new("ShaderNodeSeparateXYZ"); r = n.new("ShaderNodeMapRange"); r.inputs[1].default_value = mid - .0; r.inputs[2].default_value = mid + soft; k = n.new("ShaderNodeMix"); k.data_type = 'RGBA'; t.links.new(c.outputs["Generated"], x.inputs[0]); t.links.new(x.outputs["Z"], r.inputs[0]); t.links.new(r.outputs[0], k.inputs["Factor"]); ab = [i for i in k.inputs if i.type == 'RGBA']; ab[0].default_value = srgb(a); ab[1].default_value = srgb(b); return [o for o in k.outputs if o.type == 'RGBA'][0]
    t.links.new(grad(low, high or low), bg.inputs[0])
    if camera_low:
        b2 = n.new("ShaderNodeBackground"); t.links.new(grad(camera_low, camera_high or camera_low), b2.inputs[0]); lp = n.new("ShaderNodeLightPath"); mx = n.new("ShaderNodeMixShader"); t.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); t.links.new(bg.outputs[0], mx.inputs[1]); t.links.new(b2.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], out.inputs[0])
    return w
def haze(size=(40, 40, 10), loc=(0, 0, 0), density=.02, color="#ffffff", aniso=.4):
    """A box of thin mist. Costs time: keep density low and use it only when the picture needs air."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.scale = size; m = bpy.data.materials.new("haze"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); v = t.nodes.new("ShaderNodeVolumePrincipled"); v.inputs["Density"].default_value = density; v.inputs["Color"].default_value = srgb(color); v.inputs["Anisotropy"].default_value = aniso; q = t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(v.outputs[0], q.inputs["Volume"]); o.data.materials.append(m); return o
def camera(loc, target, lens=50., fstop=None, focus=None, shift=(0, 0), ortho=None):
    """fstop turns on shallow focus; focus is the point that stays sharp. ortho = width in metres for a flat view."""
    c = bpy.data.cameras.new("cam"); c.lens = lens; c.clip_end = 5000; c.shift_x, c.shift_y = shift; o = bpy.data.objects.new("cam", c); o.location = loc; bpy.context.collection.objects.link(o); aim(o, target); bpy.context.scene.camera = o
    if ortho: c.type = 'ORTHO'; c.ortho_scale = ortho
    if fstop: c.dof.use_dof = True; c.dof.aperture_fstop = fstop; c.dof.focus_distance = (Vector(focus or target) - o.location).length
    return o
def grade(exposure=0., look="AgX - Medium High Contrast", gamma=1., transform="AgX"):
    """Looks: 'None', 'AgX - Punchy', 'AgX - Greyscale', 'AgX - Very High Contrast', 'AgX - High Contrast', 'AgX - Medium High Contrast', 'AgX - Base Contrast', 'AgX - Medium Low Contrast', 'AgX - Low Contrast'."""
    v = bpy.context.scene.view_settings; v.view_transform = transform; v.look = look if transform == "AgX" else 'None'; v.exposure = exposure; v.gamma = gamma

def graphics_card():
    """Turns on the fastest kind of card Cycles can use here. False: there is none, the processor has to do it."""
    p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try: p.compute_device_type = kind
        except TypeError: continue  # this Blender was built without it
        p.get_devices()
        for d in p.devices: d.use = d.type == kind
        if any(d.use for d in p.devices): return True
    return False

def run(build, samples=128, bounces=8):
    """Reads what draw.py asks for, builds the scene and renders it to a PNG."""
    p = argparse.ArgumentParser(); p.add_argument("--night", action="store_true"); p.add_argument("--size", default="1280x720"); p.add_argument("--samples", type=int); p.add_argument("--out", required=True)
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:]); bpy.ops.wm.read_factory_settings(use_empty=True); random.seed(3); np.random.seed(3); grade(); build(a.night)
    s = bpy.context.scene; s.render.engine = 'CYCLES'; card = graphics_card(); c = s.cycles; c.device = 'GPU' if card else 'CPU'; c.samples = a.samples or samples; c.use_adaptive_sampling = True; c.adaptive_threshold = .01; c.seed = 7
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_use_gpu = card; c.max_bounces = bounces; c.transmission_bounces = max(8, bounces); c.volume_bounces = 1; c.caustics_reflective = False; c.sample_clamp_indirect = 8
    r = s.render; r.resolution_x, r.resolution_y = map(int, a.size.split("x")); r.resolution_percentage = 100; r.dither_intensity = 1.; r.filepath = a.out; i = r.image_settings; i.file_format = 'PNG'; i.color_mode = 'RGB'; i.color_depth = '8'; bpy.ops.render.render(write_still=True)
