"""Generic scene executor. No chair/gada composition or preset asset geometry."""
def build(scene_spec,output):
    import bpy,json,math
    from pathlib import Path
    from mathutils import Vector
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    bpy.data.orphans_purge(do_recursive=True)
    palette={'gold':((.65,.37,.08),.85,.32),'iron':((.10,.12,.14),.8,.48),
        'ruby':((.40,.01,.02),.45,.18),'emerald':((.01,.22,.07),.5,.18),
        'leather':((.09,.025,.012),0,.65),'wood':((.38,.16,.055),0,.48),'neutral':((.5,.5,.5),0,.5)}
    materials={}
    for name,(color,metal,rough) in palette.items():
        m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes
        bs=n.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1)
        bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough
        materials[name]=m
    for spec in scene_spec['objects']:
        kind=spec['kind']
        if kind=='sphere':bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=.5)
        elif kind=='cylinder':bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.5,depth=1)
        elif kind=='cone':bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.5,radius2=0,depth=1)
        elif kind=='cube':bpy.ops.mesh.primitive_cube_add(size=1)
        elif kind=='torus':bpy.ops.mesh.primitive_torus_add(major_segments=48,minor_segments=12,major_radius=.4,minor_radius=.1)
        elif kind=='lathe':
            profile=spec['profile'];zmin,zmax=profile[0][0],profile[-1][0];rmax=max(p[1] for p in profile)
            verts=[];faces=[];segments=64
            for z,r in profile:
                for j in range(segments):
                    angle=2*math.pi*j/segments
                    verts.append((r/rmax*.5*math.sin(angle),-r/rmax*.5*math.cos(angle),(z-zmin)/(zmax-zmin)-.5))
            for i in range(len(profile)-1):
                for j in range(segments):
                    a=i*segments+j;b=i*segments+(j+1)%segments;faces.append((a,b,b+segments,a+segments))
            faces.extend([tuple(reversed(range(segments))),tuple((len(profile)-1)*segments+j for j in range(segments))])
            mesh=bpy.data.meshes.new(spec['id']);mesh.from_pydata(verts,[],faces);mesh.update()
            obj=bpy.data.objects.new(spec['id'],mesh);bpy.context.collection.objects.link(obj)
            bpy.context.view_layer.objects.active=obj;obj.select_set(True)
        else:raise ValueError('Unknown primitive')
        obj=bpy.context.object
        obj.name=spec['id'];obj.location=spec['location'];obj.dimensions=spec['dimensions']
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        obj.rotation_euler=[math.radians(x) for x in spec['rotation']]
        obj.data.materials.append(materials[spec['material']])
        for polygon in obj.data.polygons:polygon.use_smooth=(kind!='cube')
        obj.select_set(False)
    scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.device='CPU'
    scene.cycles.samples=16;scene.cycles.use_denoising=True
    scene.render.resolution_x=600;scene.render.resolution_y=900;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.world=bpy.data.worlds.new('Generic studio');scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.015,.018,.022,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.35
    for name,pos,power,size in [('Key',(-4,-6,8),1000,5),('Fill',(4,-3,5),700,4),('Rim',(1,3,7),1000,3)]:
        bpy.ops.object.light_add(type='AREA',location=pos);light=bpy.context.object;light.name=name
        light.data.energy=power;light.data.size=size
        light.rotation_euler=(Vector((0,0,3.5))-light.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add();camera=bpy.context.object;scene.camera=camera
    camera.data.type='ORTHO';camera.data.ortho_scale=7.5
    for name,pos in [('reference_view',(0,-14,3.9)),('side_view',(9,-9,3.9))]:
        camera.location=pos;camera.rotation_euler=(Vector((0,0,3.5))-camera.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
    camera.location=(0,-14,3.9);camera.rotation_euler=(Vector((0,0,3.5))-camera.location).to_track_quat('-Z','Y').to_euler()
    geometry=[o for o in scene.objects if o.type=='MESH']
    if len(geometry)!=len(scene_spec['objects']):raise ValueError('Primitive count mismatch')
    if sum(len(o.data.vertices) for o in geometry)>100000:raise ValueError('Vertex budget exceeded')
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene.blend'))
    (out/'validation.json').write_text(json.dumps(dict(valid=True,objects=len(geometry),asset='model-authored')))

if __name__ == '__main__':
    import sys,json
    from pathlib import Path
    args=sys.argv[sys.argv.index('--')+1:]
    build(json.loads(Path(args[0]).read_text()),args[1])
