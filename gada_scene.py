"""Procedural ceremonial gada. Trusted geometry, no generated code execution."""
def build(params, output):
    import bpy
    import math
    import json
    from mathutils import Vector
    from pathlib import Path
    from math import sin, cos, pi
    p = params
    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.data.orphans_purge(do_recursive=True)

    def material(name, color, metal, rough, noise=False):
        m=bpy.data.materials.new(name); m.use_nodes=True
        n=m.node_tree.nodes; links=m.node_tree.links
        bs=n.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=(*color,1)
        bs.inputs['Metallic'].default_value=metal
        bs.inputs['Roughness'].default_value=rough
        if noise:
            tex=n.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value=95
            tex.inputs['Detail'].default_value=3
            bump=n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.28; bump.inputs['Distance'].default_value=.025
            links.new(tex.outputs['Fac'],bump.inputs['Height']); links.new(bump.outputs['Normal'],bs.inputs['Normal'])
            ramp=n.new('ShaderNodeValToRGB')
            ramp.color_ramp.elements[0].color=(*[x*.35 for x in color],1)
            ramp.color_ramp.elements[1].color=(*[min(1,x*1.5) for x in color],1)
            links.new(tex.outputs['Fac'],ramp.inputs[0]); links.new(ramp.outputs[0],bs.inputs['Base Color'])
        return m
    gold=material('Antique gold',(0.60,.33,.075),.85,p['gold_roughness'],True)
    bright=material('Polished relief gold',(.83,.49,.13),.8,p['gold_roughness'])
    steel=material('Hammered dark iron',(.10,.12,.135),.8,p['steel_roughness'],True)
    ruby=material('Ruby',(.38,.008,.018),.45,.16)
    emerald=material('Emerald',(.008,.19,.065),.5,.16)
    leather=material('Leather wrist cord',(.09,.026,.012),0,.65)

    def assign(obj, mat):
        obj.data.materials.append(mat)
        if obj.type=='MESH':
            for face in obj.data.polygons: face.use_smooth=True
        return obj
    def lathe(name, profile, mat, segments=64):
        verts=[]; faces=[]
        for z,r in profile:
            for j in range(segments):
                a=2*pi*j/segments; verts.append((r*sin(a),-r*cos(a),z))
        for i in range(len(profile)-1):
            for j in range(segments):
                a=i*segments+j; b=i*segments+(j+1)%segments
                faces.append((a,b,b+segments,a+segments))
        faces.extend([tuple(reversed(range(segments))),tuple((len(profile)-1)*segments+j for j in range(segments))])
        mesh=bpy.data.meshes.new(name); mesh.from_pydata(verts,[],faces); mesh.update()
        obj=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(obj)
        return assign(obj,mat)
    def tube(name, points, radius, mat, cyclic=False):
        curve=bpy.data.curves.new(name,'CURVE'); curve.dimensions='3D'; curve.resolution_u=1
        curve.bevel_depth=radius; curve.bevel_resolution=2
        spl=curve.splines.new('POLY'); spl.points.add(len(points)-1)
        for v,co in zip(spl.points,points): v.co=(*co,1)
        spl.use_cyclic_u=cyclic
        obj=bpy.data.objects.new(name,curve); bpy.context.collection.objects.link(obj)
        obj.data.materials.append(mat)
        return obj
    def ring(name,z,r,thick=None):
        return tube(name,[(r*sin(2*pi*j/80),-r*cos(2*pi*j/80),z) for j in range(80)],thick or p['ring_thickness'],gold,True)
    def jewel(name,angle,r,z,size,mat):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,location=(r*sin(angle),-r*cos(angle),z))
        obj=bpy.context.object; obj.name=name
        obj.scale=(size,size*.65,size)
        obj.rotation_euler[2]=angle
        return assign(obj,mat)
    def motif(name,angle,r,z,size,petals=8):
        # Raised floral relief in the tangent plane; small rosette and curling tips.
        for j in range(petals):
            a=2*pi*j/petals
            points=[]
            for k in range(25):
                t=2*pi*k/24
                u=size*(.52+.42*cos(t))*cos(a)+size*.25*sin(t)*sin(a)
                v=size*(.52+.42*cos(t))*sin(a)-size*.25*sin(t)*cos(a)
                rr=r+.025*sin(t)**2
                points.append((rr*sin(angle)+u*cos(angle),-rr*cos(angle)+u*sin(angle),z+v))
            tube(name,points,.009,bright,True)
    def leaf(name,angle,r,z,height,width):
        pts=[]
        for j in range(41):
            t=2*pi*j/40
            v=(1-cos(t))*.5
            u=width*sin(t)*(1-v*.55)
            rr=r+.075*sin(pi*v)
            pts.append((rr*sin(angle)+u*cos(angle),-rr*cos(angle)+u*sin(angle),z+height*v))
        tube(name+' outline',pts,.018,gold,True)
        tube(name+' vein',[(r*sin(angle),-r*cos(angle),z),((r+.09)*sin(angle),-(r+.09)*cos(angle),z+height*.65),(r*sin(angle),-r*cos(angle),z+height)],.011,bright)

    L=p['shaft_length']; sr=p['shaft_radius']; pr=p['pommel_radius']; nh=p['neck_height']
    grip_bottom=.65; grip_top=grip_bottom+L
    lathe('Iron grip',[(grip_bottom,sr),(grip_top,sr)],steel)
    lathe('Lotus pommel',[(.02,.01),(.12,pr*.45),(.2,pr*.85),(.35,pr),(.48,pr*.88),(.57,pr*.7),(.65,sr*1.05)],gold)
    ring('Pommel rim',.49,pr*.9,.028)
    for i in range(10): leaf('Pommel petal',2*pi*i/10,pr*.89,.23,.23,.055)
    jewel('Pommel ruby',0,pr+.01,.36,.055,ruby)
    for i in range(7):
        z=grip_bottom+.14+i*(L-.28)/6
        ring('Grip ring',z,sr+.018)
        ring('Grip ring edge',z+.035,sr+.012,.012)
    lathe('Grip lower collar',[(.54,pr*.75),(.62,pr*.63),(.74,sr*1.05)],gold)
    lathe('Neck gold collar',[(grip_top-.05,sr*1.08),(grip_top+.06,sr*1.4),(grip_top+.13,sr*1.7),(grip_top+.2,sr*1.25),(grip_top+nh*.65,.29),(grip_top+nh,.40)],gold)
    for j in range(3): ring('Neck bead ring',grip_top+.12+j*.13,sr*1.5+j*.035,.018)
    for i in range(10): leaf('Neck lotus',2*pi*i/10,.31,grip_top+.28,nh*.6,.07)
    head_bottom=grip_top+nh; H=p['head_height']; R=p['head_radius']
    shape=[(0,.45),(.10,.70),(.25,.91),(.43,1),(.60,.97),(.76,.83),(.90,.58),(1,.30)]
    def radius(t):
        for (a,ra),(b,rb) in zip(shape,shape[1:]):
            if a<=t<=b: return R*(ra+(rb-ra)*(t-a)/(b-a))
        return R*.3
    lathe('Hammered iron head',[(head_bottom+t*H,rr*R) for t,rr in shape],steel,96)
    rib=p['rib_thickness']
    for i in range(12):
        a=2*pi*(i+.5)/12
        tube('Gold meridian rib',[( (radius(t)+.014)*sin(a),-(radius(t)+.014)*cos(a),head_bottom+t*H) for t in [j/48 for j in range(49)]],rib,gold)
        tube('Fine rib highlight',[( (radius(t)+.035)*sin(a+.018),-(radius(t)+.035)*cos(a+.018),head_bottom+t*H) for t in [j/32 for j in range(33)]],.008,bright)
    for t in (.10,.38,.66,.91): ring('Head latitude',head_bottom+t*H,radius(t)+.015,.018 if t in (.38,.66) else .028)
    for i in range(12):
        a=2*pi*i/12
        leaf('Head lotus skirt',a,radius(.10)+.035,head_bottom+.015,H*.24,.12*p['ornament_scale'])
        motif('Head floral relief',a,radius(.52)+.025,head_bottom+H*.52,.18*p['ornament_scale'])
        jewel('Gold jewel bezel',a,radius(.52)+.04,head_bottom+H*.52,p['gem_size']*1.35,gold)
        jewel('Ruby medallion',a,radius(.52)+.085,head_bottom+H*.52,p['gem_size'],ruby)
        motif('Upper scrollwork',a,radius(.79)+.025,head_bottom+H*.79,.10*p['ornament_scale'],4)
        jewel('Emerald crown studs',a,radius(.91)+.04,head_bottom+H*.91,.04,emerald)
    ring('Head lower flange',head_bottom,R*.47,.045)
    ring('Head upper flange',head_bottom+H,R*.32,.04)
    top=head_bottom+H
    lathe('Finial',[(top,R*.30),(top+.10,R*.27),(top+.16,R*.19),(top+.23,R*.16),(top+.30,R*.21),(top+.38,R*.17),(top+.62,.005)],gold)
    ring('Finial foot',top+.12,R*.25,.025)
    # Leather wrist loop on the right of the grip, similar to the source silhouette.
    points=[]
    z0=grip_bottom+L*.63
    for j in range(65):
        t=2*pi*j/64
        points.append((sr+.13+.14*sin(t),.015,z0-.55+.52*cos(t)))
    tube('Leather wrist strap',points,.024,leather,True)
    ring('Wrist attachment band',z0,sr+.035,.025)

    scene=bpy.context.scene
    scene.render.engine='CYCLES'; scene.cycles.device='CPU'; scene.cycles.samples=24
    scene.cycles.use_denoising=True
    scene.render.resolution_x=600; scene.render.resolution_y=900; scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.world=bpy.data.worlds.new('Dark studio'); scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.015,.018,.022,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.35
    for name,pos,power,size,color in [('Key',(-4,-6,8),1000,5,(1,.88,.70)),('Fill',(4,-3,5),700,4,(.80,.88,1)),('Rim',(1,3,7),1200,3,(1,.7,.35))]:
        bpy.ops.object.light_add(type='AREA',location=pos)
        light=bpy.context.object; light.name=name; light.data.energy=power; light.data.shape='DISK'; light.data.size=size; light.data.color=color
        light.rotation_euler=(Vector((0,0,3.5))-light.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add(); camera=bpy.context.object; scene.camera=camera
    camera.data.type='ORTHO'; camera.data.ortho_scale=7.5
    # Fixed framing prevents edits from hiding errors by moving the camera.
    for name,pos in [('reference_view',(0,-14,3.75)),('side_view',(9,-9,3.75))]:
        camera.location=pos; camera.rotation_euler=(Vector((0,0,3.25))-camera.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(out/(name+'.png')); bpy.ops.render.render(write_still=True)
    camera.location=(0,-14,3.75); camera.rotation_euler=(Vector((0,0,3.25))-camera.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene.blend'))
    parts=[o for o in scene.objects if o.type in ('MESH','CURVE')]
    if not 150<len(parts)<700: raise ValueError('Gada template outside expected complexity budget')
    if any(not math.isfinite(v) for o in parts for v in o.location): raise ValueError('Nonfinite geometry')
    (out/'validation.json').write_text(json.dumps({'valid':True,'parts':len(parts),'asset':'gada'}))

if __name__ == '__main__':
    import sys,json
    from pathlib import Path
    args=sys.argv[sys.argv.index('--')+1:]
    build(json.loads(Path(args[0]).read_text()),args[1])
