"""Sea cliff: one dark, layered headland in a sea that a long exposure has turned to fog. By day low sun lies on the grass and on the point; at night one last warm strip runs along the rim.

cliff_make.py works out the rock, the blades of grass and the foam (scenes/cache/cliff.npz, made once). This file gives them materials, air and light and has Blender draw them.
cliff_develop.py then lays on the soft things, spray above all, and turns the linear picture into the finished one. 1 unit is about 6 metres.
Nothing is loaded but what cliff_make.py has worked out. Blender needs about 8 GB of free memory for it and 4 GB on the graphics card.
"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from studio import *
import cliff_develop as darkroom

DATA = np.load(os.path.join(HERE, "cache", "cliff.npz")); EYE = darkroom.EYE
# what differs between the halves. straw and olive: dark and light blade of both kinds of grass, much_olive: how green the second kind gets; low, thin: mist on the water and in the whole air; glow: what the mist gives off itself
DAY = dict(straw=("#8f7f58", "#d8c39b"), olive=("#51492e", "#948556"), much_olive=.8, low=.05, thin=.0014, glow=.12, glow_colour="#8aa4ba", sky=("#7f97ab", "#4a6379"), sky_light=.5, air="#94a2ad")
NIGHT = dict(straw=("#77776a", "#b9b19d"), olive=("#4c5046", "#87866f"), much_olive=.6, low=.09, thin=.002, glow=.03, glow_colour="#7f98ab", sky=("#5a6c7a", "#2f3f4d"), sky_light=.7, air="#1a232b")
GRASS, EARTH, SEA = ("#b3a181", "#8a7d60", "#4a4438"), "#2a2119", "#17242e"

class Graph:
    """Short words for wiring shader nodes. Every method gives an output that can go into the next one."""
    def __init__(self, material):
        self.nodes, self.link = material.node_tree.nodes, material.node_tree.links.new; g = self.nodes.new("ShaderNodeNewGeometry")
        self.pos, self.normal = g.outputs["Position"], g.outputs["Normal"]; self.x, self.y, self.z = self.split(self.pos)
    def put(self, node, socket, value):
        if hasattr(value, "is_output"): self.link(value, node.inputs[socket])
        else: node.inputs[socket].default_value = value
    def math(self, kind, *values):
        n = self.nodes.new("ShaderNodeMath"); n.operation = kind
        for i, v in enumerate(values): self.put(n, i, v)
        return n.outputs[0]
    def add(self, a, b): return self.math("ADD", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)
    def mul(self, a, b): return self.math("MULTIPLY", a, b)
    def fade(self, a, b): return self.math("EXPONENT", self.math("DIVIDE", self.mul(a, -1.), b))  # 1 at a = 0, dies away over the length b
    def split(self, vector): n = self.nodes.new("ShaderNodeSeparateXYZ"); self.link(vector, n.inputs[0]); return n.outputs
    def value(self, name): n = self.nodes.new("ShaderNodeAttribute"); n.attribute_name = name; return n.outputs["Fac"]
    def noise(self, scale, detail, rough=.5, twist=0., stretch=None):
        n = self.nodes.new("ShaderNodeTexNoise"); at = self.pos
        if stretch: q = self.nodes.new("ShaderNodeMapping"); self.link(at, q.inputs[0]); q.inputs["Scale"].default_value = stretch; at = q.outputs[0]
        for k, v in (("Vector", at), ("Scale", scale), ("Detail", detail), ("Roughness", rough), ("Distortion", twist)): self.put(n, k, v)
        return n.outputs[0]
    def ease(self, x, a, b, low=0., high=1.):
        n = self.nodes.new("ShaderNodeMapRange"); n.interpolation_type = "SMOOTHSTEP"
        for i, v in enumerate((x, a, b, low, high)): self.put(n, i, v)
        return n.outputs[0]
    def mix(self, share, a, b):
        n = self.nodes.new("ShaderNodeMix"); n.data_type = "RGBA"; self.put(n, 0, share)
        for i, c in zip([i for i in n.inputs if i.type == "RGBA"], (a, b)): self.link(c, i) if hasattr(c, "is_output") else setattr(i, "default_value", srgb(c))
        return [o for o in n.outputs if o.type == "RGBA"][0]
    def bump(self, height, strength, distance, under=None):
        n = self.nodes.new("ShaderNodeBump"); n.inputs["Strength"].default_value = strength; n.inputs["Distance"].default_value = distance; self.link(height, n.inputs["Height"])
        under and self.link(under, n.inputs["Normal"]); return n.outputs[0]

def sheet(name, x, y, z, material, **values):
    """A mesh from a grid of points, with a value per point for each name in values. Leaner than studio's surface(): the wall has 13 million points."""
    h, w = x.shape; n = (h - 1) * (w - 1); i = np.arange(h * w, dtype=np.int32).reshape(h, w); m = bpy.data.meshes.new(name)
    m.vertices.add(h * w); m.vertices.foreach_set("co", np.stack([x, y, z], -1).astype(np.float32).ravel()); m.loops.add(4 * n)
    m.loops.foreach_set("vertex_index", np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).ravel())
    m.polygons.add(n); m.polygons.foreach_set("loop_start", np.arange(0, 4 * n, 4, dtype=np.int32)); m.polygons.foreach_set("use_smooth", np.ones(n, bool)); m.update()
    m.materials.append(material)
    for k, a in values.items(): m.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", a.astype(np.float32).ravel())
    o = bpy.data.objects.new(name, m); bpy.context.collection.objects.link(o); return o

def cliff(p):
    m = principled("#222222", rough=.8, spec=.35, name="cliff"); b, _ = shader(m); g = Graph(m); fine, grit = g.noise(3.2, 9, .62, .3), g.noise(26, 8, .7)
    # rock: every bed has its own grey, cracks are dark, dust lies on the ledges
    c = g.mix(g.ease(g.value("tone"), -1.4, 1.4), "#1b1c1f", "#3e3e3f"); c = g.mix(g.ease(fine, .35, .68, 0, .55), c, "#2a2a2c")
    c = g.mix(g.mul(g.ease(g.value("cav"), 0, -.9), .75), c, "#070708")
    c = g.mix(g.mul(g.ease(g.split(g.normal)[2], .35, .8), g.ease(g.noise(5, 6, .6), .3, .6, .25, .6)), c, "#76726a"); wet = g.ease(g.add(g.z, g.mul(fine, -1.6)), 2.6, 0.)
    c = g.mix(wet, c, "#0b0c0d")
    # earth and turf
    t = g.mix(g.ease(g.noise(.55, 6, .62), .38, .62), *GRASS[:2]); t = g.mix(g.ease(g.noise(11, 6, .7), .4, .7, 0, .6), t, GRASS[2])
    t = g.mix(g.ease(g.value("patch"), -.1, -1.3, 0, p["much_olive"]), t, p["olive"][0]); c = g.mix(g.mul(g.value("soil"), .9), c, EARTH); c = g.mix(g.value("turf"), c, t)
    # the swell going up and down the foot of the rock, added up over a long exposure: a pale veil that also hides the grain
    veil = g.mul(g.ease(g.add(g.z, g.mul(g.sub(g.noise(1.1, 4, .55, .4, (1, 1, .35)), .5), -1.9)), .7, -.25), .30); c = g.mix(veil, c, "#59646b"); c = g.mix(g.value("dim"), "#050506", c)
    g.link(c, b.inputs["Base Color"]); g.link(g.add(g.sub(.85, g.mul(wet, .35)), g.mul(veil, .4)), b.inputs["Roughness"])
    n = g.nodes.new("ShaderNodeMix"); n.data_type = "VECTOR"; i = [i for i in n.inputs if i.type == "VECTOR" and i.name in "AB"]; g.link(g.mul(veil, .5), n.inputs[0])
    g.link(g.bump(grit, .5, .012, g.bump(fine, .5, .05)), i[0]); i[1].default_value = (0, 0, 1)
    v = g.nodes.new("ShaderNodeVectorMath"); v.operation = "NORMALIZE"; g.link([o for o in n.outputs if o.type == "VECTOR"][0], v.inputs[0]); g.link(v.outputs[0], b.inputs["Normal"])
    sheet("cliff", DATA["x"], DATA["y"], DATA["z"], m, **{k: DATA[k] for k in ("turf", "tone", "cav", "soil", "dim", "patch")})

def grass(p):
    """Wind-combed grass, one hair a blade, so the rim ends in something soft that the light can come through. All blades are four points long."""
    R, W, ledge = DATA["grass"], DATA["hang"], DATA["ledge"]; n, j, i = len(R), len(W), len(ledge); r = np.random.default_rng(4); T = np.array([0, .4, .75, 1.])
    # standing blades lean with the wind; on the rim most of them fall outwards. R: place, nearness to the rim, two moods, way out, length, kind
    h = .055 * R[:, 7] * r.lognormal(0, .35, n) * np.clip(1 + .30 * R[:, 5] + .25 * R[:, 3], .4, 2); turn = r.normal(-.5, .7, n); lean = r.uniform(.25, 1.1, n); sag = np.full(n, .35)
    over = r.random(n) < .75 * R[:, 3]; m = over.sum()
    turn[over] = R[over, 6] + r.normal(0, .5, m); lean[over] = r.uniform(.5, 1.0, m); sag[over] = r.uniform(.6, 1.9, m); h[over] *= 1.25; out = lean[:, None] * T ** 1.7 * h[:, None]
    P = np.stack([R[:, :1] + np.cos(turn)[:, None] * out, R[:, 1:2] + np.sin(turn)[:, None] * out, R[:, 2:3] + h[:, None] * (T - sag[:, None] * T ** 2)], -1).astype(np.float32)
    # blades and roots that hang down over the earth. W: place, way out, length
    long = W[:, 4:5]; turn = (W[:, 3] + r.normal(0, .8, j))[:, None]; out = long * r.uniform(.12, .55, (j, 1)) * (1 - np.exp(-2.6 * T))
    x = W[:, :1] + np.cos(turn) * out + long * r.normal(0, .34, (j, 1)) * T ** 1.5
    Q = np.stack([x, W[:, 1:2] + np.sin(turn) * out, W[:, 2:3] + long * (r.uniform(.1, .9, (j, 1)) * T - r.uniform(.8, 1.35, (j, 1)) * T ** 1.7)], -1).astype(np.float32)
    P = np.concatenate([P, Q, ledge]); hue = np.concatenate([R[:, 4], r.normal(-1.2, 1.1, j), DATA["hue"]]); kind = np.concatenate([R[:, 8], r.normal(.1, .6, j), r.normal(.1, .5, i)])
    n += j + i
    c = bpy.data.hair_curves.new("grass"); c.add_curves([4] * n); c.attributes["position"].data.foreach_set("vector", P.ravel())
    for k, a in ("radius", np.array([1, .8, .5, .12]) * .0022 * r.uniform(.7, 1.3, (n, 1))), ("hue", np.repeat(np.clip(.45 + .28 * hue + r.normal(0, .22, n), 0, 1), 4)), ("tip", np.tile(T, n)), ("patch", np.repeat(kind, 4)):
        (c.attributes.get(k) or c.attributes.new(k, "FLOAT", "POINT")).data.foreach_set("value", a.astype(np.float32).ravel())
    # straw or olive, darker at the root, and thin enough for light to shine through
    m = principled("#888888", rough=.7, spec=.2, name="grass"); b, _ = shader(m); g = Graph(m); q = g.value("hue")
    q = g.mix(g.ease(g.value("patch"), -.1, -1.3, 0, p["much_olive"]), g.mix(q, *p["straw"]), g.mix(q, *p["olive"])); q = g.mix(g.ease(g.value("tip"), .5, 0., 0, .8), q, GRASS[2])
    t = g.nodes.new("ShaderNodeBsdfTranslucent"); x = g.nodes.new("ShaderNodeMixShader"); x.inputs[0].default_value = .4; g.link(q, b.inputs["Base Color"]); g.link(q, t.inputs[0])
    g.link(b.outputs[0], x.inputs[1]); g.link(t.outputs[0], x.inputs[2]); g.link(x.outputs[0], g.nodes["Material Output"].inputs[0])
    c.materials.append(m); o = bpy.data.objects.new("grass", c); bpy.context.collection.objects.link(o)

def sea():
    """Flat water, white and dull where foam lies; plain water beyond, out to where the mist swallows it."""
    m = principled(SEA, rough=.28, name="sea"); b, _ = shader(m); g = Graph(m); f = g.value("foam"); g.link(g.mix(f, SEA, "#bfccd5"), b.inputs["Base Color"])
    g.link(g.ease(f, 0, .5, .28, .8), b.inputs["Roughness"])
    x, y = np.meshgrid(np.linspace(-60, 80, 1500), np.linspace(-45, 75, 1500)); sheet("water", x, y, 0 * x, m, foam=DATA["foam"][0])
    bpy.ops.mesh.primitive_plane_add(size=900, location=(0, 200, -.02)); bpy.context.object.data.materials.append(principled(SEA, rough=.28, name="sea far"))

def mist(p):
    """The air, one large box: a low layer in drifting banks, a thin rest everywhere, and water that has turned to fog, thickest where the foam is."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 120, 28)); o = bpy.context.object; o.name = "mist"; o.scale = 420, 420, 60; m = bpy.data.materials.new("mist"); m.use_nodes = True
    m.node_tree.nodes.clear(); g = Graph(m); o.data.materials.append(m)
    h = g.add(g.z, g.mul(g.sub(g.noise(.12, 3, .5, .4, (1, 1.4, 1.5)), .5), -1.6))
    d = g.add(g.mul(g.math("EXPONENT", g.math("MINIMUM", g.math("DIVIDE", g.sub(.3, h), .55), 1.6)), p["low"]), g.mul(g.fade(g.z, 9.), p["thin"]))
    # the foam as a picture laid over its piece of sea (x -60..80, y -45..75, SEA in cliff_make.py): red how much there is, green how near the rock is
    f = DATA["foam"]; a = np.ones(f.shape[1:] + (4,), np.float32); a[..., 0], a[..., 1] = f[2], f[1]; im = bpy.data.images.new("foam", 1500, 1500, float_buffer=True, is_data=True)
    im.pixels.foreach_set(a.ravel()); im.pack()
    q = g.nodes.new("ShaderNodeMapping"); q.inputs["Scale"].default_value = 1 / 140, 1 / 120, 1; q.inputs["Location"].default_value = 60 / 140, 45 / 120, 0; g.link(g.pos, q.inputs[0])
    x = g.nodes.new("ShaderNodeTexImage"); x.image = im; x.extension = "EXTEND"; g.link(q.outputs[0], x.inputs[0]); s = g.nodes.new("ShaderNodeSeparateColor")
    g.link(x.outputs[0], s.inputs[0])
    d = g.add(d, g.mul(g.mul(s.outputs[1], 6.), g.fade(g.add(g.z, g.mul(g.sub(h, g.z), .5)), .42)))
    d = g.add(d, g.mul(g.mul(g.math("POWER", s.outputs[0], 2.3), 3.2), g.math("EXPONENT", g.math("MINIMUM", g.math("DIVIDE", g.mul(h, -1.), .85), .3))))
    d = g.add(d, g.mul(g.ease(g.y, 4, 45), g.mul(g.fade(g.z, 22.), .04)))  # and a bank far behind, so the wall fades into the distance
    v = g.nodes.new("ShaderNodeVolumeScatter"); v.inputs["Color"].default_value = 1, 1, 1, 1; v.inputs["Anisotropy"].default_value = .35; g.link(d, v.inputs["Density"])
    e = g.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = srgb(p["glow_colour"]); g.link(g.mul(d, p["glow"]), e.inputs[1])
    a = g.nodes.new("ShaderNodeAddShader"); q = g.nodes.new("ShaderNodeOutputMaterial"); g.link(v.outputs[0], a.inputs[0]); g.link(e.outputs[0], a.inputs[1])
    g.link(a.outputs[0], q.inputs["Volume"])

def last_light():
    """The low sun from the other side. A bank far out of the picture keeps it off everything but the top of the wall; a second, faint one tints the air."""
    d = Vector((-.72, .66, -.012)).normalized(); sun(d, 38, "#ffa065", .7).visible_volume_scatter = False; sun(d, .12, "#ffa065", .7)
    bpy.ops.mesh.primitive_plane_add(size=1, location=Vector((14, 4, 9.58)) - d * 60 - Vector((0, 0, 100))); o = bpy.context.object; o.scale = 600, 200, 1
    o.rotation_euler = Vector((d.x, d.y, 0)).to_track_quat("Z", "Y").to_euler(); o.data.materials.append(principled("#000000", rough=1, spec=0))
    o.visible_camera = o.visible_diffuse = o.visible_glossy = o.visible_volume_scatter = False

def build(night):
    p = NIGHT if night else DAY; cliff(p); grass(p); sea(); mist(p)
    if night: sun((.8, .25, -.5), .9, "#b9cad8", 20.); last_light(); sun((.35, .8, -.45), .6, "#9fb4c4", 80.).visible_volume_scatter = False
    else: sun((.9, -.04, -.23), 12.5, "#ffecd3", 1.5)
    world(*p["sky"], strength=p["sky_light"], camera_low=p["air"]); camera(EYE, (*darkroom.TOWARDS, EYE[2]), darkroom.LENS, shift=(0, darkroom.SHIFT))

def picture(file):
    """What Blender has just drawn, as linear numbers, top row first."""
    i = bpy.context.scene.render.image_settings; keep = i.file_format, i.color_depth; i.file_format, i.color_depth = "OPEN_EXR", "32"; bpy.data.images["Render Result"].save_render(file)
    i.file_format, i.color_depth = keep
    i = bpy.data.images.load(file); i.colorspace_settings.name = "Linear Rec.709"; w, h = i.size; a = np.empty(w * h * i.channels, np.float32); i.pixels.foreach_get(a)
    a = a.reshape(h, w, -1)[::-1, :, :3].copy(); bpy.data.images.remove(i); os.remove(file); return a

def measure(file):
    """The same view without light and air: for every point how much of it is rock or grass, how high above the water that is (plus 1) and how far away. It is drawn as three colours that
    shine by themselves but light nothing: as lamps, 26 million triangles would fill all memory."""
    for o in list(bpy.data.objects):
        if o.type == "LIGHT" or o.name == "mist": bpy.data.objects.remove(o)
    world("#000000", strength=0.)
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVES"): continue
        m = bpy.data.materials.new("measure"); m.use_nodes = True; m.cycles.emission_sampling = "NONE"; m.node_tree.nodes.clear(); g = Graph(m); e = g.nodes.new("ShaderNodeEmission")
        e.inputs[0].default_value = 0, 0, 0, 1; g.link(e.outputs[0], g.nodes.new("ShaderNodeOutputMaterial").inputs[0]); o.data.materials.clear(); o.data.materials.append(m)
        if o.name in ("cliff", "grass"):
            far = g.nodes.new("ShaderNodeVectorMath"); far.operation = "DISTANCE"; g.link(g.pos, far.inputs[0]); far.inputs[1].default_value = EYE; c = g.nodes.new("ShaderNodeCombineXYZ")
            c.inputs[0].default_value = 1; g.link(g.add(g.z, 1.), c.inputs[1]); g.link(far.outputs["Value"], c.inputs[2]); g.link(c.outputs[0], e.inputs[0])
    c = bpy.context.scene.cycles; c.samples = 48; c.use_adaptive_sampling = False; c.use_denoising = False; c.max_bounces = 0; bpy.ops.render.render(); return picture(file)

run(build, samples=160); out = bpy.context.scene.render.filepath
try:
    drawn, view = picture(out + ".exr"), measure(out + ".exr"); bpy.ops.wm.read_factory_settings(use_empty=True)  # the scene is done with: gives its memory back
    darkroom.save(out, darkroom.develop(drawn, view, DATA["threads"], DATA["box"], "--night" in sys.argv))
except BaseException: os.remove(out); raise  # the undeveloped picture must not pass for the finished one
