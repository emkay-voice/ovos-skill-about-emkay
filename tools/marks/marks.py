"""python marks.py mark1|mark2 [samples] [width] - the two Marks in colour, from the Nugget's models."""
import sys,pathlib
HERE=pathlib.Path(__file__).parent
src=(HERE/'guests.py').read_text().split("if which.startswith('s'):")[0]
# the eyes are blue, the mouth is white
src=src.replace("prim('primitive_uv_sphere_add',LED,e","prim('primitive_uv_sphere_add',EYE,e").replace("LED if (c,r) in on else DIM","LED if (c,r) in SMILE else DIM")
exec(src)
def tint(n,rgb,rough=.5,emit=0):
    m=mat(n,.5,rough);b=m.node_tree.nodes['Principled BSDF'];b.inputs['Base Color'].default_value=(*rgb,1)
    if emit:b.inputs['Emission Color'].default_value=(*rgb,1);b.inputs['Emission Strength'].default_value=emit
    return m
EYE=tint('eye',(.004,.16,.9),.4,3.2)
WHITE=tint('body',(.80,.79,.76),.42)
SMILE={(round(15.5+x),round(1.2+4.6*(1-(x/9.5)**2)**.5)+d) for x in [i/4-9.5 for i in range(77)] for d in (0,1)}
def face():
    im=Image.new('RGB',(1600,960),(0,0,0));d=ImageDraw.Draw(im);w=(238,243,248)
    for x in (510,1090):
        d.ellipse((x-135,150,x+135,470),fill=w);d.ellipse((x-68,225,x+68,395),fill=(8,95,190));d.ellipse((x-38,262,x+38,358),fill=(4,8,14));d.ellipse((x+8,240,x+52,284),fill=w)
    P=[(800+430*math.cos(a),560+225*math.sin(a)) for a in [math.pi*(.06+.88*i/80) for i in range(81)]]
    for i,(x,y) in enumerate(P):
        r=12+20*math.sin(math.pi*i/80);d.ellipse((x-r,y-r,x+r,y+r),fill=w)
    im.save('/tmp/face.png')
W=int(sys.argv[3]) if len(sys.argv)>3 else 960
r=s.render;r.resolution_x=W;r.resolution_y=W*220//320;r.resolution_percentage=100
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
bg.inputs[0].default_value=(.02,.03,.045,1);bg.inputs[1].default_value=.5
# a dark table that mirrors a little, and a blue glow on the wall behind
prim('primitive_plane_add',tint('table',(.016,.018,.022),.22),None,False,size=60,location=(0,0,0))
prim('primitive_plane_add',tint('wall',(.05,.06,.075),.9),None,False,size=60,location=(0,5,0),rotation=(math.pi/2,0,0))
def lamp(loc,to,en,size,rgb=(1,1,1)):
    light('AREA',loc,to,en,size);bpy.context.scene.collection.objects[-1].data.color=rgb;bpy.context.scene.collection.objects[-1].visible_glossy=False
lamp((-3.2,-4.2,4.2),(0,0,.5),520,2.4,(1,.96,.90))
lamp((4,-2.5,2),(0,0,.6),90,2.5,(.75,.87,1))
lamp((2.4,2.8,3.2),(0,0,.8),230,1.5,(.45,.72,1))
lamp((0,2.4,.6),(0,5,1.2),130,1.2,(.06,.36,1))
if which=='mark1':
    m=mark1('');m.rotation_euler=(0,0,math.radians(-24));m.location=(0,0,.0);low=.42;aim=(.0,0,.36);c=(0,-7.4,1.9);L=88
else:
    m=mark2();m.rotation_euler=(0,0,math.radians(24));aim=(-.03,0,.64);c=(0,-7.6,1.7);L=80
bpy.context.view_layer.update()
z=min((o.matrix_world@Vector(q)).z for o in [m,*m.children_recursive] if o.type=='MESH' for q in o.bound_box);m.location.z-=z
cam(c,aim,L)
r.filepath=str(HERE/f'{which}-raw.png');bpy.ops.render.render(write_still=True)
Image.open(r.filepath).convert('RGB').resize((640,440),Image.LANCZOS).save(HERE.parents[1]/'gui/images'/f'{which}.jpg',quality=84,optimize=True,progressive=True)
