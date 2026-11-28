"""Модель баллистической ракеты: коробки + развёртка текстуры. Генерирует MissileModel.java и 3 текстуры."""
import random
from PIL import Image
# (name, x,y,z, w,h,d, material)  — координаты модели (y вниз), нос внизу у y=0
BOX = [
 ("tip",   -0.5,-2,-0.5, 1,2,1, "nose_dark"),
 ("nose1", -1,-5,-1, 2,3,2, "nose_dark"),
 ("nose2", -1.5,-9,-1.5, 3,4,3, "nose"),
 ("nose3", -2,-13,-2, 4,4,4, "nose"),
 ("nose4", -2.5,-17,-2.5, 5,4,5, "nose"),
 ("ring1", -3.25,-18,-3.25, 6.5,1,6.5, "band"),
 ("body1", -3,-34,-3, 6,16,6, "body"),
 ("ring2", -3.25,-35,-3.25, 6.5,1,6.5, "band"),
 ("body2", -3,-52,-3, 6,17,6, "body2"),
 ("ring3", -3.25,-53,-3.25, 6.5,1,6.5, "band"),
 ("tail",  -3,-62,-3, 6,9,6, "body"),
 ("nozzle",-2,-65,-2, 4,3,4, "nozzle"),
 ("canA",  -6,-24,-0.5, 12,3,1, "fin"),
 ("canB",  -0.5,-24,-6, 1,3,12, "fin"),
 ("finA",  -9,-63,-0.5, 18,10,1, "fin"),
 ("finB",  -0.5,-63,-9, 1,10,18, "fin"),
]
PAL = {
 "iskander": dict(nose=(92,104,74),nose_dark=(52,58,44),band=(40,40,38),body=(104,116,84),body2=(96,108,78),nozzle=(30,30,30),fin=(84,94,68),mark=(230,230,220)),
 "kinzhal":  dict(nose=(60,60,64),nose_dark=(30,30,34),band=(45,45,48),body=(222,224,226),body2=(210,212,214),nozzle=(28,28,28),fin=(190,192,196),mark=(40,40,40)),
 "oreshnik": dict(nose=(56,60,66),nose_dark=(24,26,30),band=(150,40,36),body=(70,74,80),body2=(64,68,74),nozzle=(20,20,20),fin=(58,62,68),mark=(220,220,220)),
}
import math
def uvsize(w,h,d):
    w,h,d=math.ceil(w),math.ceil(h),math.ceil(d)
    return 2*d+2*w, d+h
def main(out_java, out_tex_dir):
    # раскладка по рядам
    W=128; x=y=0; rowh=0; uv={}
    for b in BOX:
        sw,sh=uvsize(*b[4:7])
        if x+sw>W: x=0; y+=rowh; rowh=0
        uv[b[0]]=(x,y); x+=sw; rowh=max(rowh,sh)
    H=128; assert y+rowh<=H, y+rowh
    lines=[]
    for b in BOX:
        n,bx,by,bz,w,h,d,m=b
        u,v=uv[n]
        f=lambda q: f"{q}f"
        lines.append(f"                        /* {n} */ .texOffs({u}, {v}).addBox({f(bx)}, {f(by)}, {f(bz)}, {f(w)}, {f(h)}, {f(d)})")
    java=f'''package com.bpla.threat.client;

import net.minecraft.client.model.EntityModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.model.geom.builders.PartDefinition;
import net.minecraft.client.renderer.entity.state.LivingEntityRenderState;

/** Баллистическая ракета (сгенерировано tools/gen_missile.py): головной обтекатель, отсеки с поясами, рули, стабилизаторы, сопло. Нос внизу. */
public class MissileModel extends EntityModel<LivingEntityRenderState> {{
    public MissileModel(ModelPart root) {{
        super(root);
    }}

    public static LayerDefinition createBodyLayer() {{
        MeshDefinition mesh = new MeshDefinition();
        PartDefinition root = mesh.getRoot();
        root.addOrReplaceChild("body", CubeListBuilder.create()
{chr(10).join(lines)},
                PartPose.offset(0f, 24f, 0f));
        return LayerDefinition.create(mesh, {W}, {H});
    }}
}}
'''
    open(out_java,'w').write(java)
    for name,pal in PAL.items():
        rnd=random.Random(name)
        im=Image.new('RGBA',(W,H),(0,0,0,0)); px=im.load()
        for b in BOX:
            n,bx,by,bz,w,h,d,m=b
            u,v=uv[n]; sw,sh=uvsize(w,h,d)
            base=pal[m]
            for i in range(sw):
                for j in range(sh):
                    k=rnd.randint(-6,6)
                    c=tuple(max(0,min(255,q+k)) for q in base)
                    # панели: тонкие тёмные швы на корпусе
                    if m in('body','body2') and j>=math.ceil(d) and (j-math.ceil(d))%8==7: c=tuple(q-25 for q in c)
                    if m=='body' and n=='body1' and j>=math.ceil(d) and 5<= (j-math.ceil(d)) <=9 and (i%math.ceil(w+d))<3:
                        c=pal['mark']
                    px[u+i,v+j]=c+(255,)
        im.save(f"{out_tex_dir}/missile_{name}.png")
if __name__=='__main__':
    import sys; main(sys.argv[1], sys.argv[2])
