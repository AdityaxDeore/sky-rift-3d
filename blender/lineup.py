import bpy,os,math
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bpy.ops.wm.read_factory_settings(use_empty=True)
ids=["eagle","viper","hornet","tomcat","warthog","raptor"]
for i,j in enumerate(ids):
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT,"public","models",f"jet_{j}.glb"))
    new=[o for o in bpy.data.objects if o not in before]
    roots=[o for o in new if o.parent is None]
    for r in roots: r.location.x=(i-2.5)*24
bpy.ops.mesh.primitive_plane_add(size=240,location=(0,0,-2.4))
g=bpy.context.object
m=bpy.data.materials.new("Ground");m.use_nodes=True
m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(0.08,0.1,0.13,1)
g.data.materials.append(m)
bpy.ops.object.light_add(type='SUN',location=(30,-40,60));s=bpy.context.object;s.data.energy=5;s.rotation_euler=(math.radians(48),0,math.radians(35))
bpy.ops.object.camera_add(location=(0,-82,36));c=bpy.context.object;c.rotation_euler=(math.radians(65),0,0);c.data.lens=30
sc=bpy.context.scene;sc.camera=c
w=bpy.data.worlds.new("W");sc.world=w;w.use_nodes=True
w.node_tree.nodes["Background"].inputs[0].default_value=(0.25,0.42,0.65,1);w.node_tree.nodes["Background"].inputs[1].default_value=0.7
sc.render.engine='CYCLES';sc.cycles.samples=12;sc.cycles.device='CPU';sc.render.resolution_x=1920;sc.render.resolution_y=900
os.makedirs(os.path.join(ROOT,"docs"),exist_ok=True)
sc.render.filepath=os.path.join(ROOT,"docs","blender-jets-lineup.png")
bpy.ops.render.render(write_still=True)
print("LINEUP DONE")
