#!/usr/bin/env python3
"""Animal Stories procedural 3D scene builder - Blender 4.2+.
Keeps the pipeline contract: timeline.json + frames_dir -> frame_00001.png...
CPU-friendly, original stylized animal-village look. No background music.
"""
import bpy, sys, json, math, os, time, random
from pathlib import Path
from mathutils import Vector

random.seed(19)
args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else sys.argv[1:]
if len(args) < 2:
    raise RuntimeError("Usage: blender -b --python blender_scene.py -- timeline.json frames_dir")
TIMELINE_PATH, OUT = Path(args[0]), Path(args[1])
OUT.mkdir(parents=True, exist_ok=True)
with TIMELINE_PATH.open(encoding="utf-8") as f:
    T = json.load(f)

FPS = int(T.get("fps", T.get("render_fps", 12)))
WIDTH, HEIGHT = int(T.get("width",1280)), int(T.get("height",720))
SCALE = max(10,min(100,int(T.get("scale",100))))
SAMPLES = max(1,int(T.get("samples",6)))
ENGINE = str(T.get("engine","eevee")).lower()
SCENES = T.get("scenes",[])
TOTAL = int(T.get("total_frames",0))
if not SCENES: raise RuntimeError("No scenes found in timeline.")

# Reset scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
if ENGINE == "cycles":
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = SAMPLES
elif ENGINE == "workbench":
    scene.render.engine = "BLENDER_WORKBENCH"
else:
    try: scene.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception: scene.render.engine = "BLENDER_EEVEE"
    try: scene.eevee.taa_render_samples = SAMPLES
    except Exception: pass
scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
scene.render.resolution_percentage = SCALE
scene.render.fps = FPS
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.film_transparent = False
scene.render.image_settings.color_depth = "8"
try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
except Exception: pass
# Stable CPU-friendly quality settings across Blender 3.x/4.x builds.
try:
    scene.render.use_file_extension = True
    scene.render.image_settings.compression = 20
except Exception: pass
try:
    scene.eevee.taa_render_samples = max(8, SAMPLES)
except Exception: pass
try:
    scene.render.use_motion_blur = False
except Exception: pass

def mat(name, color, rough=0.78, metallic=0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    if p:
        p.inputs["Base Color"].default_value=(*color,1)
        p.inputs["Roughness"].default_value=rough
        p.inputs["Metallic"].default_value=metallic
    return m

M={
 "grass":mat("Meadow grass",(0.16,.34,.12)), "road":mat("Warm village path",(.34,.29,.23)),
 "wood":mat("Honey wood",(.27,.13,.065)), "roof":mat("Terracotta roof",(.48,.14,.09)),
 "white":mat("Warm ivory",(.95,.92,.82)), "black":mat("Eye black",(.012,.009,.008)),
 "gold":mat("Brass gold",(.88,.53,.12),.3,.25), "blue":mat("Window blue",(.12,.36,.62)),
 "leaf":mat("Leaf green",(.08,.32,.10)), "stone":mat("Path stone",(.43,.41,.36))
}
COLORS={"elephant":(.42,.49,.62),"fox":(.86,.30,.08),"penguin":(.12,.18,.27),
"duck":(.94,.75,.13),"rabbit":(.76,.64,.63),"bear":(.43,.23,.11),
"lion":(.78,.49,.13),"frog":(.18,.56,.20),"deer":(.57,.34,.17),
"mouse":(.58,.49,.53),"wolf":(.40,.43,.49),"cat":(.70,.54,.39)}

def sphere(name, loc, scale, material, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; o.data.materials.append(material)
    for p in o.data.polygons: p.use_smooth=True
    # A light subdivision pass softens silhouettes without a costly sculpt workflow.
    if name.endswith(("_Skull", "_Torso", "_MuzzleLeft", "_MuzzleRight", "_ManeMain")):
        sub=o.modifiers.new("Soft character silhouette", "SUBSURF")
        sub.levels=1; sub.render_levels=1
    if parent: o.parent=parent
    return o

def cube(name, loc, dims, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    bevel=o.modifiers.new("Soft rounded edges", "BEVEL")
    bevel.width=min(.06, min(dims)*.08); bevel.segments=2
    o.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    return o

def cone(name, loc, radius, depth, material, parent=None):
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=radius, radius2=0, depth=depth, location=loc)
    o=bpy.context.object; o.name=name; o.data.materials.append(material)
    if parent: o.parent=parent
    return o

def cylinder(name, loc, radius, depth, material):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=radius,depth=depth,location=loc)
    o=bpy.context.object; o.name=name; o.data.materials.append(material); return o

def build_house(x,y,color):
    wall=mat("House plaster "+str(x),color)
    cube("Village cottage",(x,y,1.15),(3.1,2.5,2.3),wall)
    cone("Cottage roof",(x,y,2.85),2.25,1.45,M["roof"])
    cube("Cottage door",(x,y-1.28,.72),(.65,.12,1.44),M["wood"])
    # Chimney, door trim, handle and divided windows make the cottages read as homes.
    cube("Cottage chimney",(x+.95,y+.25,3.35),(.42,.42,1.0),M["wood"])
    cube("Door frame",(x,y-1.34,.75),(.82,.10,1.55),M["white"])
    cube("Door inset",(x,y-1.405,.73),(.52,.035,1.30),M["wood"])
    sphere("Door brass handle",(x+.18,y-1.46,.72),(.055,.035,.055),M["gold"])
    for dx in (-.9,.9):
        cube("Blue cottage window",(x+dx,y-1.3,1.55),(.55,.1,.55),M["blue"])
        cube("Window frame vertical",(x+dx,y-1.37,1.55),(.06,.04,.62),M["white"])
        cube("Window frame horizontal",(x+dx,y-1.37,1.55),(.62,.04,.06),M["white"])

def build_tree(x,y):
    cylinder("Tree trunk",(x,y,1),.22,2,M["wood"])
    sphere("Tree crown lower",(x,y,2.1),(.95,.9,1.0),M["leaf"])
    sphere("Tree crown upper",(x-.35,y,2.7),(.65,.65,.7),M["leaf"])

def build_village():
    cube("Wide meadow",(0,0,-.35),(200,200,.5),M["grass"])
    cube("Village dirt road",(0,0,-.06),(100,5,.12),M["road"])
    build_house(-8,7,(.78,.55,.35)); build_house(0,8,(.76,.65,.4)); build_house(8,7,(.75,.43,.34))
    for x,y in [(-13,2),(-11,-5),(12,3),(14,-5),(-17,8),(18,8)]:
        build_tree(x,y)
    # Market stall and village furniture
    awning=mat("Market canopy red",(0.78,.22,.12))
    for x in (-2,2): cylinder("Stall support",(x,-5.2,1.35),.08,2.7,M["wood"])
    cube("Market counter",(0,-5.2,.8),(4.3,1,.25),M["wood"])
    cube("Market canopy",(0,-5.2,2.75),(4.8,1.35,.18),awning)
    for x in (-1.3,0,1.3): sphere("Market fruit",(x,-5.65,1.05),(.22,.22,.2),M["gold"])
    for x in (-7,7):
        cube("Village bench",(x,-4.3,.65),(2,.5,.18),M["wood"])
        for dx in (-.7,.7): cube("Bench leg",(x+dx,-4.3,.32),(.13,.13,.65),M["wood"])
    for x in (-10,0,10):
        cylinder("Lantern post",(x,-1.5,1.5),.07,3,M["wood"])
        cube("Golden lantern",(x,-1.5,3.1),(.4,.4,.5),M["gold"])
    for i in range(11): sphere("Stepping stone",(-5+i,-.8,-.02),(.4,.27,.07),M["stone"])
    flowers=[mat("Coral flower",(.9,.2,.24)),mat("Yellow flower",(1,.7,.1)),mat("Purple flower",(.48,.25,.78))]
    for i,x in enumerate((-15,-12,11,15)):
        for j in range(3):
            xx=x+j*.35; yy=-7+(j%2)*.4
            cylinder("Flower stem",(xx,yy,.17),.025,.34,M["leaf"])
            sphere("Flower head",(xx,yy,.36),(.12,.12,.1),flowers[(i+j)%3])
    cube("Village notice board",(5,-3,1.5),(2,.15,1.5),M["wood"])
    cylinder("Bell stand",(-4,-2,1.5),.12,3,M["wood"])
    sphere("Village bell",(-4,-2,3.1),(.42,.4,.42),M["gold"])

build_village()

def make_character(name,species,x,y):
    """Create a more articulated story character with layered anatomy."""
    species=str(species).lower()
    fur=mat(name+" coat",COLORS.get(species,(.6,.4,.3)),.88)
    light_fur=mat(name+" muzzle",tuple(min(1,c*1.22+.06) for c in COLORS.get(species,(.6,.4,.3))),.9)
    dark=mat(name+" markings",tuple(c*.48 for c in COLORS.get(species,(.6,.4,.3))),.9)
    cloth=mat(name+" tailored vest",(.08,.25,.52),.72)
    pink=mat(name+" inner ears",(.88,.34,.39),.8)
    root=bpy.data.objects.new(name+"_CharacterRoot",None); bpy.context.collection.objects.link(root); root.location=(x,y,0)
    # Torso, chest, hips and neck give the silhouette more anatomy than one blob.
    sphere(name+"_Torso",(0,0,1.02),(.53,.39,.69),fur,root)
    sphere(name+"_Chest",(0,-.285,1.12),(.39,.19,.48),light_fur,root)
    sphere(name+"_Hip",(0,.015,.57),(.46,.38,.34),fur,root)
    sphere(name+"_Vest",(0,-.018,1.02),(.555,.405,.43),cloth,root)
    neck=bpy.data.objects.new(name+"_NeckPivot",None); bpy.context.collection.objects.link(neck); neck.parent=root; neck.location=(0,0,1.48)
    sphere(name+"_Neck",(0,0,.05),(.30,.31,.38),fur,neck)
    head=bpy.data.objects.new(name+"_HeadPivot",None); bpy.context.collection.objects.link(head); head.parent=root; head.location=(0,0,1.83)
    sphere(name+"_Skull",(0,0,.05),(.59,.49,.57),fur,head)
    # Species-specific facial silhouette.
    if species=="lion":
        mane=mat(name+" sculpted mane",(.48,.22,.055),.92)
        sphere(name+"_ManeMain",(0,.035,.03),(.79,.57,.78),mane,head)
        sphere(name+"_FaceMask",(0,-.39,.02),(.48,.23,.43),fur,head)
        for side in (-1,1): sphere(name+"_ManeTuft",(side*.55,-.04,-.05),(.25,.3,.36),mane,head)
    elif species=="elephant":
        for side in (-1,1):
            sphere(name+"_EarOuter",(side*.62,.01,.03),(.46,.16,.56),fur,head)
            sphere(name+"_EarInner",(side*.64,-.13,.03),(.32,.055,.42),pink,head)
        trunk=sphere(name+"_TrunkBase",(0,-.43,-.24),(.19,.19,.40),fur,head)
        trunk2=sphere(name+"_TrunkTip",(0,-.48,-.53),(.14,.15,.27),fur,head); trunk2.rotation_euler.x=-.25
        for side in (-1,1): sphere(name+"_Tusk",(side*.19,-.48,-.39),(.065,.12,.18),M["white"],head)
    elif species in ("rabbit","fox","cat","wolf","deer","mouse"):
        for side in (-1,1):
            if species=="rabbit":
                ear=sphere(name+"_LongEar",(side*.31,.015,.67),(.19,.14,.57),fur,head); ear.rotation_euler.y=side*.12
                inner=sphere(name+"_EarPink",(side*.31,-.105,.68),(.105,.035,.40),pink,head); inner.rotation_euler.y=side*.12
            elif species=="fox":
                ear=cone(name+"_PointedEar",(side*.37,.01,.57),.24,.86,fur,head); ear.rotation_euler.y=side*.10
                sphere(name+"_EarDark",(side*.37,-.13,.57),(.12,.035,.28),dark,head)
            else:
                ear=sphere(name+"_Ear",(side*.39,.015,.52),(.22,.14,.38),fur,head)
                if species=="deer":
                    ant=cone(name+"_Antler",(side*.3,.03,.92),.10,.70,M["wood"],head); ant.rotation_euler.y=side*.3
    elif species=="bear":
        for side in (-1,1): sphere(name+"_RoundEar",(side*.48,.02,.48),(.23,.18,.24),fur,head)
    elif species=="penguin":
        sphere(name+"_Bib",(0,-.405,-.08),(.40,.105,.43),M["white"],head)
        cone(name+"_Beak",(0,-.57,-.20),.17,.30,M["gold"],head)
    elif species=="duck":
        sphere(name+"_BillUpper",(0,-.54,-.18),(.31,.18,.13),M["gold"],head)
        sphere(name+"_BillLower",(0,-.52,-.29),(.25,.13,.075),M["gold"],head)
    elif species=="frog":
        for side in (-1,1):
            sphere(name+"_EyeBulge",(side*.31,-.22,.47),(.23,.22,.25),fur,head)
    # Muzzle, cheeks, nose and smile line.
    if species not in ("penguin","duck","elephant","frog"):
        sphere(name+"_MuzzleLeft",(-.13,-.48,-.20),(.22,.16,.16),light_fur,head)
        sphere(name+"_MuzzleRight",(.13,-.48,-.20),(.22,.16,.16),light_fur,head)
        sphere(name+"_Nose",(0,-.625,-.16),(.09,.065,.065),M["black"],head)
    eyes=[]
    for side in (-1,1):
        eye_x=side*.235
        sphere(name+"_EyeSocket",(eye_x,-.414,.17),(.145,.085,.17),dark,head)
        sphere(name+"_EyeWhite",(eye_x,-.478,.17),(.105,.055,.125),M["white"],head)
        eye=sphere(name+"_Pupil",(eye_x,-.526,.17),(.052,.035,.078),M["black"],head); eyes.append(eye)
        sphere(name+"_EyeGlint",(eye_x-.018,-.558,.205),(.018,.012,.022),M["white"],head)
        brow=sphere(name+"_Eyebrow",(eye_x,-.47,.39),(.15,.045,.045),fur,head)
    jaw=bpy.data.objects.new(name+"_JawPivot",None); bpy.context.collection.objects.link(jaw); jaw.parent=head; jaw.location=(0,-.39,-.34)
    sphere(name+"_LowerJaw",(0,-.045,-.025),(.24,.09,.105),light_fur,jaw)
    sphere(name+"_MouthOpening",(0,-.11,.005),(.17,.025,.045),M["black"],jaw)
    # Pivoted limbs: geometry is parented to joints, so animation rotates a limb
    # around its shoulder/hip rather than spinning a floating sphere in place.
    arms=[]; legs=[]
    for side in (-1,1):
        shoulder=bpy.data.objects.new(name+"_ShoulderPivot",None); bpy.context.collection.objects.link(shoulder); shoulder.parent=root; shoulder.location=(side*.48,-.005,1.35)
        upper=sphere(name+"_UpperArm",(side*.08,0,-.23),(.19,.20,.34),fur,shoulder)
        elbow=sphere(name+"_Elbow",(side*.08,-.005,-.45),(.15,.16,.15),fur,shoulder)
        fore=sphere(name+"_Forearm",(side*.08,-.015,-.60),(.14,.16,.27),fur,shoulder)
        paw=sphere(name+"_Hand",(side*.08,-.055,-.82),(.18,.17,.15),fur,shoulder)
        for k in (-1,0,1): sphere(name+"_Finger",(side*.08+k*.075,-.13,-.91),(.045,.07,.09),fur,shoulder)
        arms.append(shoulder)
        hip=bpy.data.objects.new(name+"_HipPivot",None); bpy.context.collection.objects.link(hip); hip.parent=root; hip.location=(side*.23,0,.57)
        sphere(name+"_Thigh",(0,0,-.18),(.22,.24,.30),fur,hip)
        sphere(name+"_Knee",(0,-.015,-.38),(.17,.18,.15),fur,hip)
        sphere(name+"_Shin",(0,-.015,-.52),(.15,.18,.22),fur,hip)
        sphere(name+"_Foot",(0,-.13,-.66),(.22,.31,.13),fur,hip)
        legs.append(hip)
    tail=None
    if species in ("fox","cat","wolf","lion","bear","deer"):
        tail=bpy.data.objects.new(name+"_TailPivot",None); bpy.context.collection.objects.link(tail); tail.parent=root; tail.location=(0,.32,.72)
        sphere(name+"_TailBase",(0,.27,0),(.20,.43,.20),fur,tail)
        sphere(name+"_TailTip",(0,.58,.02),(.19,.23,.19),M["white"] if species=="fox" else fur,tail)
    return {"name":name,"species":species,"root":root,"head":head,"jaw":jaw,"eyes":eyes,"arms":arms,"legs":legs,"tail":tail}

def scene_frames(d):
    a=int(d.get("start_frame",d.get("frame_start",1))); b=int(d.get("end_frame",d.get("frame_end",0)))
    if b<=a: b=a+max(1,int(float(d.get("duration_sec",10))*FPS))
    return a,b

def specs(d):
    ch=d.get("characters",[])
    if isinstance(ch,dict): return [dict(v,name=k) for k,v in ch.items() if isinstance(v,dict)]
    return ch if isinstance(ch,list) else []

def key_visibility(ch,start,end):
    for o in [ch["root"]]+list(ch["root"].children_recursive):
        o.hide_render=True; o.keyframe_insert("hide_render",frame=0)
        o.hide_render=False; o.keyframe_insert("hide_render",frame=start)
        o.hide_render=True; o.keyframe_insert("hide_render",frame=end+1)

def gesture(ch,start,end,action):
    head,arms,root=ch["head"],ch["arms"],ch["root"]
    if action in ("wave","waving","greet","greeting"):
        arm=arms[1]
        vals=[(start,0),(min(end,start+4),-1.0),(min(end,start+8),-.3),(min(end,start+12),-1.0),(end,0)]
        for f,v in vals: arm.rotation_euler.x=v; arm.keyframe_insert("rotation_euler",frame=f)
    elif action in ("nod","nodding"):
        for f,v in [(start,0),(min(end,start+5),.25),(min(end,start+10),-.08),(end,0)]:
            head.rotation_euler.x=v; head.keyframe_insert("rotation_euler",frame=f)
    elif action in ("hop","jump","hopping"):
        for f,v in [(start,0),(min(end,start+4),.65),(min(end,start+8),0),(end,0)]:
            root.location.z=v; root.keyframe_insert("location",frame=f)
    elif action in ("dance","dancing"):
        for f in range(start,end+1,6):
            root.rotation_euler.z=math.sin(f*.15)*.25; root.keyframe_insert("rotation_euler",frame=f)
    elif action in ("swim","idle","standing","stand"):
        pass

def walk(ch,start,end,distance,running=False):
    root=ch["root"]; x=root.location.x
    root.location.x=x; root.keyframe_insert("location",frame=start)
    root.location.x=x+distance; root.keyframe_insert("location",frame=end)
    step=5 if running else 9; amp=.65 if running else .42
    for f in range(start,end+1,step):
        phase=(f-start)*math.pi/step
        for i,leg in enumerate(ch["legs"]):
            leg.rotation_euler.y=math.sin(phase+i*math.pi)*amp
            leg.keyframe_insert("rotation_euler",frame=f)
        for i,arm in enumerate(ch["arms"]):
            arm.rotation_euler.y=math.sin(phase+i*math.pi+math.pi)*amp*.8
            arm.keyframe_insert("rotation_euler",frame=f)
        if ch.get("tail"):
            ch["tail"].rotation_euler.x=math.sin(phase*.55)*.22
            ch["tail"].keyframe_insert("rotation_euler",frame=f)

def blink(ch,start,end):
    for eye in ch["eyes"]:
        original=eye.scale.copy()
        for f in range(start+12,end,48):
            eye.scale.z=.012; eye.keyframe_insert("scale",frame=f)
            eye.scale.z=original.z; eye.keyframe_insert("scale",frame=f+3)

def speak(ch,start,end,text_value=""):
    if end<=start:return
    jaw=ch["jaw"]; head=ch["head"]; seed=sum(map(ord,str(text_value)))%7
    step=max(2,min(5,(end-start)//12 or 2))
    for f in range(start,end+1,step):
        phase=(f+seed)*1.8
        jaw.rotation_euler.x=.08+abs(math.sin(phase))*.42
        jaw.keyframe_insert("rotation_euler",frame=f)
    jaw.rotation_euler.x=0; jaw.keyframe_insert("rotation_euler",frame=end)

def animate_scene(d):
    start,end=scene_frames(d); actors={}
    for s in specs(d):
        name=str(s.get("name",s.get("character","Animal"))); species=str(s.get("species","fox"))
        x=float(s.get("x",0)); y=float(s.get("y",-1.5))
        ch=make_character(name,species,x,y); actors[name.lower()]=ch
        action=str(s.get("action","idle")).lower(); to=float(s.get("to",x))
        if action in ("walk","walking","run","running"): walk(ch,start,end,to-x,action in ("run","running"))
        else: gesture(ch,start,end,action)
        blink(ch,start,end); key_visibility(ch,start,end)
    for ev in d.get("speech_events",[]):
        speaker=str(ev.get("speaker",ev.get("character",""))).lower()
        ch=actors.get(speaker)
        if not ch: continue
        sf=ev.get("start_frame",ev.get("start_time_sec",ev.get("start_sec",0)))
        ef=ev.get("end_frame",ev.get("end_time_sec",ev.get("end_sec",0)))
        if "start_frame" not in ev: sf=start+int(float(sf)*FPS)
        if "end_frame" not in ev: ef=start+int(float(ef)*FPS)
        speak(ch,max(start,int(sf)),min(end,int(ef)),ev.get("text",""))
    return start,end

def camera_for(d):
    arr=specs(d); xs=[]; ys=[]
    for s in arr:
        try:
            x=float(s.get("x",0)); xs += [x,float(s.get("to",x))]; ys.append(float(s.get("y",-1.5)))
        except (TypeError,ValueError): pass
    if not xs: return Vector((0,-22,9)),Vector((0,0,1.5)),38
    spread=max(2,max(xs)-min(xs)); cx=(min(xs)+max(xs))/2; cy=sum(ys)/len(ys) if ys else -1.5
    cfg=d.get("camera",{}); cfg=cfg if isinstance(cfg,dict) else {}
    target=Vector((float(cfg.get("target_x",cx)),float(cfg.get("target_y",cy)),float(cfg.get("target_z",1.6))))
    loc=Vector((float(cfg.get("x",cx+1.5)),float(cfg.get("y",cy-max(13,min(27,13+spread*1.15)))),float(cfg.get("z",7+spread*.18))))
    return loc,target,float(cfg.get("lens",max(32,min(48,44-spread*.45))))

def aim(cam,target):
    cam.rotation_euler=(Vector(target)-cam.location).to_track_quat("-Z","Y").to_euler()

# Warm world and cinematic soft lighting
world=bpy.data.worlds.new("Warm storybook sky") if not bpy.data.worlds else bpy.data.worlds[0]
scene.world=world; world.use_nodes=True
bg=world.node_tree.nodes.get("Background")
if bg: bg.inputs["Color"].default_value=(.28,.36,.48,1); bg.inputs["Strength"].default_value=.45
bpy.ops.object.camera_add(location=(0,-22,9)); camera=bpy.context.object; camera.name="Cinematic Camera"; scene.camera=camera
bpy.ops.object.light_add(type="AREA",location=(0,-8,14)); key=bpy.context.object; key.name="Soft sunlight"; key.data.energy=1600; key.data.shape="DISK"; key.data.size=10
bpy.ops.object.light_add(type="AREA",location=(8,5,8)); fill=bpy.context.object; fill.name="Village fill"; fill.data.energy=800; fill.data.size=8
bpy.ops.object.light_add(type="AREA",location=(-7,-3,5)); rim=bpy.context.object; rim.name="Warm character rim"; rim.data.energy=500; rim.data.size=6
# Enable soft shadows where the Blender version exposes the relevant switches.
for lamp in (key,fill,rim):
    try: lamp.data.use_shadow=True
    except Exception: pass
    try: lamp.data.use_contact_shadow=True
    except Exception: pass
# Ambient occlusion settings are version-dependent; ignore unavailable legacy controls.
try: scene.eevee.use_gtao=True; scene.eevee.gtao_distance=3; scene.eevee.gtao_factor=1.25
except Exception: pass

ranges=[]
for d in SCENES:
    a,b=animate_scene(d); ranges.append((a,b))
    loc,target,lens=camera_for(d); camera.location=loc; aim(camera,target); camera.data.lens=lens
    camera.keyframe_insert("location",frame=a); camera.keyframe_insert("rotation_euler",frame=a); camera.data.keyframe_insert("lens",frame=a)
    camera.keyframe_insert("location",frame=b); camera.keyframe_insert("rotation_euler",frame=b); camera.data.keyframe_insert("lens",frame=b)
if TOTAL<=0: TOTAL=max(b for a,b in ranges)
elif TOTAL<max(b for a,b in ranges): TOTAL=max(b for a,b in ranges)
scene.frame_start=1; scene.frame_end=TOTAL

# Constant interpolation for hide_render, smooth interpolation elsewhere
for obj in bpy.data.objects:
    ad=obj.animation_data
    if ad and ad.action:
        try:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation="CONSTANT" if fc.data_path=="hide_render" else "BEZIER"
        except Exception: pass

# Resumable frame-by-frame render, same filenames expected by make_episode.py
budget=float(os.environ.get("RENDER_BUDGET_SEC","0") or 0)
started=time.time(); rendered=0; skipped=0; stopped=False
tmp=OUT/"_tmp_render.png"
for frame in range(1,TOTAL+1):
    target=OUT/f"frame_{frame:05d}.png"
    if target.exists() and target.stat().st_size>0:
        skipped+=1; continue
    if budget and time.time()-started>budget:
        stopped=True; print(f"Render budget reached at frame {frame}",flush=True); break
    scene.frame_set(frame); scene.render.filepath=str(OUT/"_tmp_render")
    bpy.ops.render.render(write_still=True)
    if not tmp.exists(): raise RuntimeError(f"Blender did not write frame {frame}")
    os.replace(str(tmp),str(target)); rendered+=1
    if rendered==1 or rendered%10==0:
        elapsed=time.time()-started; left=TOTAL-rendered-skipped
        print(f"Frame {frame}/{TOTAL} | new {rendered}, reused {skipped} | ETA {elapsed/max(1,rendered)*left/60:.1f} min",flush=True)

stats={"engine":ENGINE,"samples":SAMPLES,"resolution_percent":SCALE,"total_frames":TOTAL,
"quality_profile":"storybook_3d_v2","soft_character_subdivision":True,"three_point_lighting":True,
"rendered_this_run":rendered,"skipped_existing":skipped,"render_seconds":round(time.time()-started,1),
"stopped_early":stopped,"scene_ranges":[[a,b] for a,b in ranges],"blender_version":bpy.app.version_string}
try:
    with (OUT.parent/"blender_stats.json").open("w",encoding="utf-8") as f: json.dump(stats,f,indent=2)
except Exception as e: print("Stats warning:",e)
print(f"Animal Stories render complete: {rendered} new frames, {skipped} reused. No background music.",flush=True)
