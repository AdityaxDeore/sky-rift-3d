import bpy, math, os, json
from mathutils import Vector
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT=os.path.join(ROOT,"public","models"); os.makedirs(OUT,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene

def mat(name,color,metal=0.1,rough=0.45,alpha=1.0,emit=None,emit_s=0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value=(*color,1); b.inputs["Metallic"].default_value=metal
    b.inputs["Roughness"].default_value=rough; b.inputs["Alpha"].default_value=alpha
    if "Coat Weight" in b.inputs: b.inputs["Coat Weight"].default_value=0.5
    if emit:
        b.inputs["Emission Color"].default_value=(*emit,1); b.inputs["Emission Strength"].default_value=emit_s
    if alpha<1: m.surface_render_method='BLENDED'
    return m

M={
 'paint':mat("Paint",(0.42,0.46,0.5),0.35,0.38),'paint2':mat("PaintDark",(0.22,0.25,0.29),0.4,0.42),
 'stealth':mat("Stealth",(0.16,0.18,0.2),0.55,0.35),'olive':mat("Olive",(0.32,0.36,0.3),0.2,0.55),
 'glass':mat("Canopy",(0.05,0.12,0.18),0.9,0.08,0.72),'dark':mat("Dark",(0.03,0.03,0.035),0.3,0.6),
 'metal':mat("Metal",(0.55,0.57,0.6),0.95,0.28),'burner':mat("Burner",(0.2,0.05,0.01),0.2,0.4,1,(1,0.32,0.03),4),
 'screen':mat("Screen",(0.01,0.08,0.03),0.1,0.3,1,(0.05,1,0.35),2.2),
 'red':mat("RedLight",(0.3,0,0),0.1,0.3,1,(1,0.05,0.02),5),'green':mat("GreenLight",(0,0.3,0.05),0.1,0.3,1,(0.05,1,0.25),5),
 'white':mat("White",(0.85,0.87,0.88),0.2,0.4),'seat':mat("Seat",(0.12,0.14,0.11),0,0.8),
 'hud':mat("HUDGlass",(0.2,0.9,0.5),0.1,0.1,0.22,(0.1,1,0.4),0.7),
}
def parent(o,p): o.parent=p; return o
def finish(o,m,p,sub=0,bev=0.0):
    if m: o.data.materials.append(m)
    if bev>0:
        mod=o.modifiers.new("bev","BEVEL"); mod.width=bev; mod.segments=3
    if sub>0:
        if o.name not in ("Fuselage","Canopy","Nose","Spine"): sub=min(sub,1)
        mod=o.modifiers.new("sub","SUBSURF"); mod.levels=sub; mod.render_levels=sub
    for poly in o.data.polygons: poly.use_smooth=True
    return parent(o,p)
def sphere(name,loc,scale,m,p,sub=2):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=32,location=loc); o=bpy.context.object; o.name=name; o.scale=scale
    bpy.ops.object.transform_apply(scale=True); return finish(o,m,p,sub)
def box(name,loc,scale,m,p,rot=(0,0,0),bev=0.04,sub=1):
    bpy.ops.mesh.primitive_cube_add(location=loc); o=bpy.context.object; o.name=name; o.dimensions=scale; o.rotation_euler=rot
    bpy.ops.object.transform_apply(scale=True); return finish(o,m,p,sub,bev)
def cyl(name,loc,r,depth,m,p,rot=(math.radians(90),0,0),verts=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=depth,location=loc); o=bpy.context.object; o.name=name; o.rotation_euler=rot
    return finish(o,m,p,1,0.015)
def cone(name,loc,r1,r2,depth,m,p,rot=(-math.radians(90),0,0)):
    bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=r1,radius2=r2,depth=depth,location=loc); o=bpy.context.object; o.name=name; o.rotation_euler=rot
    return finish(o,m,p,2)
def prism(name,pts,thick,z,m,p):
    # pts XY polygon, extrude Z
    n=len(pts); verts=[(x,y,z-thick/2) for x,y in pts]+[(x,y,z+thick/2) for x,y in pts]
    faces=[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]
    for i in range(n):
        j=(i+1)%n; faces.append((i,j,j+n,i+n))
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.update()
    o=bpy.data.objects.new(name,me); scene.collection.objects.link(o)
    return finish(o,m,p,1,0.035)
def empty(name,p=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None); scene.collection.objects.link(o); o.location=loc
    if p:o.parent=p
    return o

JETS=[
 dict(id="eagle",name="F-15-like Eagle",paint='paint',L=19.4,span=13,wing_sweep=0.42,tails=2,tail_cant=0,engines=2,eng_x=0.85,intake='box',canopy_y=5.2,flat=0.82),
 dict(id="viper",name="F-16-like Viper",paint='paint',L=15,span=9.8,wing_sweep=0.55,tails=1,tail_cant=0,engines=1,eng_x=0,intake='chin',canopy_y=3.8,flat=0.9),
 dict(id="hornet",name="F/A-18-like Hornet",paint='paint2',L=17,span=12.3,wing_sweep=0.48,tails=2,tail_cant=0.32,engines=2,eng_x=0.72,intake='side',canopy_y=4.6,flat=0.85),
 dict(id="tomcat",name="F-14-like Tomcat",paint='paint',L=19.1,span=15,wing_sweep=0.72,tails=2,tail_cant=0,engines=2,eng_x=1.25,intake='box',canopy_y=5.4,flat=0.8),
 dict(id="warthog",name="A-10-like Warthog",paint='olive',L=16.2,span=17.5,wing_sweep=0.08,tails=2,tail_cant=0,engines=2,eng_x=1.05,intake='nacelle',canopy_y=4.8,flat=0.95),
 dict(id="raptor",name="F-22-like Raptor",paint='stealth',L=18.9,span=13.6,wing_sweep=0.62,tails=2,tail_cant=0.48,engines=2,eng_x=0.8,intake='stealth',canopy_y=5.0,flat=0.62),
]

def build_jet(cfg,offset_x=0):
    root=empty(cfg['id'],loc=(offset_x,0,0)); ext=empty("Exterior",root); cock=empty("Cockpit",root)
    L=cfg['L']; half=L/2; paint=M[cfg['paint']]; flat=cfg['flat']
    # fuselage: nose +Y
    sphere("Fuselage",(0,-0.4,0),(1.05,half*0.78,0.82*flat+0.25),paint,ext,2)
    cone("Nose",(0,half-1.5,0.02),0.72,0.05,3.4,paint,ext)
    sphere("Spine",(0,-1.2,0.55),(0.72,half*0.62,0.42),paint,ext,2)
    if cfg['id']=='raptor':
        box("StealthBody",(0,-0.8,0),(3.4,11,0.75),paint,ext,bev=0.22,sub=2)
    if cfg['id']=='tomcat':
        box("Glove",(0,0.6,0.15),(4.6,4.2,0.55),paint,ext,bev=0.25,sub=2)
    # canopy + frame
    cy=cfg['canopy_y']
    sphere("Canopy",(0,cy,0.78),(0.58,1.65,0.55),M['glass'],ext,2)
    box("CanopyFrame",(0,cy-1.55,0.72),(1.05,0.16,0.75),M['dark'],ext,rot=(0.35,0,0),bev=0.05)
    # wings (mirrored prisms)
    span=cfg['span']/2; sweep=cfg['wing_sweep']; root_y=0.9 if cfg['id']!='warthog' else 1.8
    tip_y=root_y-span*sweep*1.5; chord=3.6 if cfg['id']!='warthog' else 2.4
    for s in (-1,1):
        pts=[(s*0.7,root_y+chord/2),(s*span,tip_y+chord*0.22),(s*span,tip_y-chord*0.22),(s*0.7,root_y-chord/2)]
        if s<0: pts=list(reversed(pts))
        prism("Wing",pts,0.22 if cfg['id']!='warthog' else 0.34,0.05,paint,ext)
        # control surface + tip missile + lights
        box("Aileron",(s*(span-1.1),tip_y-chord*0.28,0.06),(2.0,0.7,0.14),M['paint2'],ext,rot=(0,0,s*sweep*0.55),bev=0.04)
        cyl("TipMissile",(s*(span+0.25),tip_y,0.0),0.14,2.6,M['white'],ext)
        cone("MissileTip",(s*(span+0.25),tip_y+1.55,0),0.14,0.01,0.55,M['paint2'],ext)
        sphere("NavLight",(s*span,tip_y,0.18),(0.13,0.13,0.13),M['red'] if s<0 else M['green'],ext,1)
        # underwing pylons + missiles/bombs
        for i,px in enumerate([span*0.45,span*0.72]):
            py=root_y-px*sweep*1.5
            box("Pylon",(s*px,py,-0.35),(0.16,1.1,0.55),M['paint2'],ext,bev=0.03)
            cyl("Store",(s*px,py,-0.75),0.24,2.8,M['white'] if i==0 else M['olive'],ext)
            cone("StoreTip",(s*px,py+1.65,-0.75),0.24,0.02,0.6,M['dark'],ext)
            for a in range(4):
                box("Fin",(s*px,py-1.25,-0.75),(0.65 if a%2==0 else 0.06,0.45,0.06 if a%2==0 else 0.65),M['paint2'],ext,bev=0.01,sub=0)
    # LERX hornet/raptor
    if cfg['id'] in ('hornet','raptor','viper'):
        for s in (-1,1):
            pts=[(s*0.55,cy-0.4),(s*2.0,root_y+1.2),(s*0.8,root_y+0.4)]
            if s<0: pts=list(reversed(pts))
            prism("LERX",pts,0.16,0.42,paint,ext)
    # horizontal stabilizers
    for s in (-1,1):
        pts=[(s*0.6,-half+2.4),(s*span*0.48,-half+0.7),(s*span*0.48,-half+0.1),(s*0.6,-half+0.5)]
        if s<0: pts=list(reversed(pts))
        prism("Stabilizer",pts,0.18,0.05,paint,ext)
    # engine bays / tail booms: carry structure aft so the fins have something to sit on
    eng_xs=[0] if cfg['engines']==1 else [-cfg['eng_x'],cfg['eng_x']]
    if cfg['id']=='warthog':
        sphere("TailBoom",(0,-half+2.4,0.2),(0.6,2.9,0.55),paint,ext,2)
    else:
        bay_aft=-half+0.7; bay_fwd=-half*0.15
        for ex in eng_xs:
            cyl("EngineBay",(ex,(bay_aft+bay_fwd)/2,0.0),0.62,bay_fwd-bay_aft,paint,ext)
    # vertical tails: fin profile in local XY (x=height, y=chord), extruded in Z, then
    # rotated -90deg about Y so local +X (height) maps to world +Z (fin points up)
    tail_xs=[0] if cfg['tails']==1 else [-cfg['eng_x']-0.25,cfg['eng_x']+0.25]
    fin_z=0.42
    if cfg['id']=='warthog':
        tail_xs=[-span*0.48,span*0.48]; fin_z=-0.75   # A-10: fins on stabilizer tips, straddling them
    for tx in tail_xs:
        c=math.copysign(cfg['tail_cant'],tx if tx else 1) if cfg['tail_cant'] else 0.0  # outward cant
        fin=prism("TailFin",[(0,-1.7),(0,1.5),(1.9,0.4),(2.1,-1.2)],0.16,0,paint,ext)
        fin.location=(tx,-half+1.9,fin_z); fin.rotation_euler=(0,-math.radians(90)+c,0)
        # rudder on the fin's own axis, along its trailing edge (height dir = (sin c, cos c) in XZ)
        h=1.05
        box("Rudder",(tx+math.sin(c)*h,-half+0.42,fin_z+math.cos(c)*h),(0.2,0.62,1.55),M['paint2'],ext,rot=(0,c,0),bev=0.03)
    # intakes + engines
    if cfg['intake']=='chin':
        box("ChinIntake",(0,2.2,-0.85),(1.25,2.6,0.75),M['dark'],ext,bev=0.18,sub=2)
    elif cfg['intake']=='nacelle':
        for s in (-1,1):
            cyl("Nacelle",(s*1.05,-half+2.6,1.05),0.72,4.6,paint,ext)
            cyl("Fan",(s*1.05,-half+4.95,1.05),0.6,0.12,M['dark'],ext)
            for a in range(12):
                ang=a*math.pi/6
                box("FanBlade",(s*1.05+math.cos(ang)*0.3,-half+5.02,1.05+math.sin(ang)*0.3),(0.09,0.04,0.5),M['metal'],ext,rot=(0,ang,0),bev=0.01,sub=0)
    else:
        for s in (-1,1):
            box("Intake",(s*1.25,1.6,-0.15),(0.95,3.4,1.15),paint,ext,bev=0.14,sub=2)
            box("IntakeMouth",(s*1.25,3.32,-0.15),(0.78,0.1,0.92),M['dark'],ext,bev=0.05)
    for i,ex in enumerate(eng_xs):
        ez=1.05 if cfg['id']=='warthog' else 0.0; ey=-half+0.25
        cyl("Exhaust",(ex,ey,ez),0.58,1.1,M['metal'],ext)
        cyl("BurnerL" if i==0 else "BurnerR",(ex,ey-0.58,ez),0.44,0.1,M['burner'],ext)
        for a in range(16):
            ang=a*math.pi/8
            box("Petal",(ex+math.cos(ang)*0.55,ey-0.35,ez+math.sin(ang)*0.55),(0.2,0.75,0.05),M['metal'],ext,rot=(ang,0,0),bev=0.01,sub=0)
    if cfg['id']=='warthog':
        cyl("Gatling",(0,half-0.4,-0.45),0.22,1.8,M['dark'],ext)
        for a in range(7):
            ang=a*2*math.pi/7; cyl("Barrel",(math.cos(ang)*0.13,half+0.35,-0.45+math.sin(ang)*0.13),0.035,0.7,M['metal'],ext,verts=16)
    # panel details: spine antenna, probes, formation lights
    box("Antenna",(0,-2.5,1.05),(0.07,0.7,0.55),M['dark'],ext,bev=0.02)
    cyl("Pitot",(0,half+0.55,0.02),0.035,1.2,M['metal'],ext,verts=16)
    for s in (-1,1):
        box("FormationLight",(s*1.08,0.5,0.45),(0.04,1.6,0.18),M['screen'],ext,bev=0.01,sub=0)
    # ---- cockpit interior ----
    box("Tub",(0,cy-0.2,0.05),(1.15,3.4,0.75),M['dark'],cock,bev=0.12,sub=2)
    box("Seat",(0,cy-1.15,0.55),(0.72,0.75,1.15),M['seat'],cock,rot=(-0.18,0,0),bev=0.1,sub=2)
    box("Headrest",(0,cy-1.45,1.32),(0.5,0.35,0.55),M['seat'],cock,bev=0.08,sub=2)
    sphere("Helmet",(0,cy-1.05,1.28),(0.31,0.34,0.36),M['white'],cock,2)
    sphere("Visor",(0,cy-0.78,1.3),(0.27,0.18,0.24),M['glass'],cock,2)
    box("Dash",(0,cy+1.25,0.72),(1.25,0.55,0.85),M['dark'],cock,rot=(0.42,0,0),bev=0.08,sub=2)
    for i,dx in enumerate([-0.38,0,0.38]):
        box("MFD",(dx,cy+1.02,0.98),(0.34,0.05,0.34),M['screen'],cock,rot=(0.42,0,0),bev=0.01,sub=0)
    box("HUDGlass",(0,cy+1.45,1.28),(0.55,0.03,0.5),M['hud'],cock,rot=(0.25,0,0),bev=0.01,sub=0)
    cyl("Stick",(0,cy+0.25,0.55),0.055,0.65,M['dark'],cock,rot=(0.35,0,0),verts=24)
    sphere("StickGrip",(0,cy+0.36,0.88),(0.09,0.11,0.16),M['dark'],cock,1)
    for s in (-1,1):
        box("Console",(s*0.58,cy-0.1,0.48),(0.34,2.2,0.42),M['dark'],cock,bev=0.05,sub=1)
        for r in range(6):
            for c in range(2):
                cyl("Button",(s*0.58+(c-0.5)*0.14,cy-0.85+r*0.3,0.72),0.035,0.04,M['screen'] if (r+c)%3==0 else M['metal'],cock,rot=(0,0,0),verts=16)
        box("CanopyRail",(s*0.58,cy,0.95),(0.09,3.1,0.14),M['dark'],cock,bev=0.02)
    box("CanopyArch",(0,cy+1.35,1.18),(1.2,0.12,0.16),M['dark'],cock,bev=0.03)
    return root

import sys
ONLY=int(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else -1
roots=[]
for i,cfg in enumerate(JETS):
    if ONLY>=0 and i!=ONLY: continue
    roots.append(build_jet(cfg,offset_x=0 if ONLY>=0 else (i-2.5)*24))
JETS_SEL=[c for i,c in enumerate(JETS) if ONLY<0 or i==ONLY]

# ground + lights for render
bpy.ops.mesh.primitive_plane_add(size=220,location=(0,0,-2.2)); g=bpy.context.object; g.name="Ground"
g.data.materials.append(mat("GroundMat",(0.08,0.1,0.13),0.1,0.8))
bpy.ops.object.light_add(type='SUN',location=(30,-40,60)); sun=bpy.context.object; sun.data.energy=5; sun.rotation_euler=(math.radians(48),0,math.radians(35))
bpy.ops.object.camera_add(location=(0,-78,34)); cam=bpy.context.object; cam.rotation_euler=(math.radians(66),0,0); scene.camera=cam; cam.data.lens=32
world=bpy.data.worlds.new("World"); scene.world=world; world.use_nodes=True
world.node_tree.nodes["Background"].inputs[0].default_value=(0.25,0.42,0.65,1); world.node_tree.nodes["Background"].inputs[1].default_value=0.7

stats={}
for cfg,root in zip(JETS_SEL,roots):
    bpy.ops.object.select_all(action='DESELECT')
    root.location=(0,0,0)
    # count evaluated tris
    dg=bpy.context.evaluated_depsgraph_get(); tris=0
    objs=[root]+list(root.children_recursive)
    for o in objs:
        o.select_set(True)
        if o.type=='MESH':
            ev=o.evaluated_get(dg); me=ev.to_mesh(); me.calc_loop_triangles(); tris+=len(me.loop_triangles); ev.to_mesh_clear()
    stats[cfg['id']]=tris
    path=os.path.join(OUT,f"jet_{cfg['id']}.glb")
    bpy.ops.export_scene.gltf(filepath=path,export_format='GLB',use_selection=True,export_apply=True,
        export_draco_mesh_compression_enable=True,export_draco_mesh_compression_level=6,export_yup=True)
    print(cfg['id'],tris,os.path.getsize(path))
    root.location=(0,0,0)

sp=os.path.join(ROOT,"blender","jet_stats.json")
old=json.load(open(sp)) if os.path.exists(sp) else {}
old.update(stats)
with open(sp,"w") as f: json.dump(old,f,indent=1)
if ONLY>=0:
    print("DONE",stats); raise SystemExit
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT,"blender","sky_rift_jets.blend"))
scene.render.engine='BLENDER_EEVEE_NEXT'; scene.render.resolution_x=1920; scene.render.resolution_y=900
scene.render.filepath=os.path.join(ROOT,"docs","blender-jets-lineup.png")
os.makedirs(os.path.join(ROOT,"docs"),exist_ok=True)
bpy.ops.render.render(write_still=True)
print("DONE",stats)
