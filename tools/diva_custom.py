"""Дива из присланных файлов (tools/concert/custom/): стандартный скин игрока + плоский головной убор.

diva.png            — скин Minecraft Java 64×64 или HD 128×128 (руки classic, второй слой разрешён)
diva_headpiece.png  — холст 48×48, вид спереди; квадрат x16–32, y32–48 = голова (2 px холста = 1 px скина)

Выход:
  textures/entity/performer/diva.png  — 128×256: сверху скин (HD), снизу атлас граней головного убора
  src/client/.../PerformerMesh.java   — сетка артиста (раскладка игрока 64×64 + головной убор «star» на голове)
  /tmp/diva_view_*.png                — предпросмотр модели (перед, зад, бок, 3/4)

Головной убор выдавливается как предмет в Minecraft: каждая горизонтальная полоска непрозрачных пикселей
становится брусом 0.5 × 0.5 × THICK единиц модели с собственными гранями в атласе.
DEPTH: 'front' — надо лбом, 'center' — по центру головы, 'back' — за головой (ореол)."""
import os, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from modelview import Box, render

SRC = os.path.join(HERE, 'concert/custom/')
TEX_OUT = os.path.join(HERE, '../src/main/resources/assets/bpla_threat/textures/entity/performer/diva.png')
JAVA_OUT = os.path.join(HERE, '../src/client/java/com/bpla/threat/client/PerformerMesh.java')
DEPTH = 'center'
THICK = 1.5                       # толщина убора в пикселях скина
ATLAS_Y = 128                     # атлас начинается под скином (тексели PNG)


def load_skin():
    sk = Image.open(SRC + 'diva.png').convert('RGBA')
    if sk.size == (64, 64): sk = sk.resize((128, 128), Image.NEAREST)
    assert sk.size == (128, 128), sk.size
    return sk


def strips(sprite):
    """Горизонтальные полоски непрозрачных пикселей: (строка, начало, [цвета])."""
    px = sprite.load()
    W, H = sprite.size
    out = []
    for r in range(H):
        c = 0
        while c < W:
            if px[c, r][3] < 128:
                c += 1
                continue
            c0 = c
            cols = []
            while c < W and px[c, r][3] >= 128:
                cols.append(px[c, r][:3] + (255,))
                c += 1
            out.append((r, c0, cols))
    return out


def build():
    skin = load_skin()
    sprite = Image.open(SRC + 'diva_headpiece.png').convert('RGBA')
    assert sprite.size == (48, 48), sprite.size
    tex = Image.new('RGBA', (128, 256), (0, 0, 0, 0))
    tex.paste(skin, (0, 0))
    px = tex.load()
    z0 = {'front': -4.0 - THICK, 'center': -THICK / 2, 'back': 4.0}[DEPTH]
    dT = int(round(THICK * 2))                       # толщина в текселях
    boxes = []                                       # (u, v, x, y, z, w, h, d) в единицах модели
    cx, cy, rowh = 0, ATLAS_Y, 0
    for r, c0, cols in strips(sprite):
        n = len(cols)
        need_w = 2 * dT + 2 * n                      # ширина развёртки бруса в текселях
        need_h = dT + 1
        need_w += need_w % 2                         # texOffs кратен 2 текселям (раскладка 64×128 при PNG 128×256)
        need_h += need_h % 2
        if cx + need_w > 128:
            cx, cy, rowh = 0, cy + rowh, 0
        U, V = cx, cy
        assert cy + need_h <= 256, 'атлас переполнен'
        # грани (тексели): верх (U+dT, V) n×dT; низ (U+dT+n, V) n×dT; правый бок (U, V+dT) dT×1;
        # перед (U+dT, V+dT) n×1; левый бок (U+dT+n, V+dT) dT×1; зад (U+2dT+n, V+dT) n×1 (зеркально)
        for i, col in enumerate(cols):
            for j in range(dT):
                px[U + dT + i, V + j] = col
                px[U + dT + n + i, V + j] = col
            px[U + dT + i, V + dT] = col
            px[U + 2 * dT + n + (n - 1 - i), V + dT] = col
        for j in range(dT):
            px[U + j, V + dT] = cols[0]
            px[U + dT + n + j, V + dT] = cols[-1]
        boxes.append((U // 2, V // 2, (c0 - 24) * 0.5, (r - 48) * 0.5, z0, n * 0.5, 0.5, THICK))
        cx += need_w
        rowh = max(rowh, need_h)
    tex.save(TEX_OUT)
    return tex, boxes


def f(v):
    s = ('%.4f' % v).rstrip('0').rstrip('.')
    return (s if s not in ('-0', '') else '0') + 'f'


def write_java(boxes):
    lines = []
    for (u, v, x, y, z, w, h, d) in boxes:
        lines.append(f'                .texOffs({u}, {v}).addBox({f(x)}, {f(y)}, {f(z)}, {f(w)}, {f(h)}, {f(d)})')
    java = f'''package com.bpla.threat.client;

import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeDeformation;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.model.geom.builders.PartDefinition;

/**
 * СГЕНЕРИРОВАНО tools/diva_custom.py — не править руками.
 * Раскладка скина игрока 64×64 (руки classic, второй слой: шапка, куртка, рукава, штанины),
 * PNG 128×256: сверху скин, снизу атлас граней головного убора «star» ({len(boxes)} брусьев, положение: {DEPTH}).
 */
public final class PerformerMesh {{
    private PerformerMesh() {{
    }}

    public static LayerDefinition createBodyLayer() {{
        MeshDefinition mesh = HumanoidModel.createMesh(CubeDeformation.NONE, 0.0f);
        PartDefinition root = mesh.getRoot();
        CubeDeformation hat = new CubeDeformation(0.5f), layer = new CubeDeformation(0.25f);
        PartDefinition head = root.addOrReplaceChild("head", CubeListBuilder.create().texOffs(0, 0).addBox(-4f, -8f, -4f, 8f, 8f, 8f), PartPose.ZERO);
        head.addOrReplaceChild("hat", CubeListBuilder.create().texOffs(32, 0).addBox(-4f, -8f, -4f, 8f, 8f, 8f, hat), PartPose.ZERO);
        PartDefinition body = root.addOrReplaceChild("body", CubeListBuilder.create().texOffs(16, 16).addBox(-4f, 0f, -2f, 8f, 12f, 4f), PartPose.ZERO);
        body.addOrReplaceChild("jacket", CubeListBuilder.create().texOffs(16, 32).addBox(-4f, 0f, -2f, 8f, 12f, 4f, layer), PartPose.ZERO);
        PartDefinition ra = root.addOrReplaceChild("right_arm", CubeListBuilder.create().texOffs(40, 16).addBox(-3f, -2f, -2f, 4f, 12f, 4f), PartPose.offset(-5f, 2f, 0f));
        ra.addOrReplaceChild("right_sleeve", CubeListBuilder.create().texOffs(40, 32).addBox(-3f, -2f, -2f, 4f, 12f, 4f, layer), PartPose.ZERO);
        PartDefinition la = root.addOrReplaceChild("left_arm", CubeListBuilder.create().texOffs(32, 48).addBox(-1f, -2f, -2f, 4f, 12f, 4f), PartPose.offset(5f, 2f, 0f));
        la.addOrReplaceChild("left_sleeve", CubeListBuilder.create().texOffs(48, 48).addBox(-1f, -2f, -2f, 4f, 12f, 4f, layer), PartPose.ZERO);
        PartDefinition rl = root.addOrReplaceChild("right_leg", CubeListBuilder.create().texOffs(0, 16).addBox(-2f, 0f, -2f, 4f, 12f, 4f), PartPose.offset(-1.9f, 12f, 0f));
        rl.addOrReplaceChild("right_pants", CubeListBuilder.create().texOffs(0, 32).addBox(-2f, 0f, -2f, 4f, 12f, 4f, layer), PartPose.ZERO);
        PartDefinition ll = root.addOrReplaceChild("left_leg", CubeListBuilder.create().texOffs(16, 48).addBox(-2f, 0f, -2f, 4f, 12f, 4f), PartPose.offset(1.9f, 12f, 0f));
        ll.addOrReplaceChild("left_pants", CubeListBuilder.create().texOffs(0, 48).addBox(-2f, 0f, -2f, 4f, 12f, 4f, layer), PartPose.ZERO);
        head.addOrReplaceChild("star", CubeListBuilder.create()
{chr(10).join(lines)}, PartPose.ZERO);
        return LayerDefinition.create(mesh, 64, 128);
    }}
}}
'''
    open(JAVA_OUT, 'w').write(java)


def preview(tex, boxes):
    T = 2
    P = (0, 0, 0, 0, 0, 0)
    parts = [
        Box(0, 0, -4, -8, -4, 8, 8, 8, P, T), Box(32, 0, -4, -8, -4, 8, 8, 8, P, T, 0.5),
        Box(16, 16, -4, 0, -2, 8, 12, 4, P, T), Box(16, 32, -4, 0, -2, 8, 12, 4, P, T, 0.25),
        Box(40, 16, -3, -2, -2, 4, 12, 4, (-5, 2, 0, 0, 0, 0), T), Box(40, 32, -3, -2, -2, 4, 12, 4, (-5, 2, 0, 0, 0, 0), T, 0.25),
        Box(32, 48, -1, -2, -2, 4, 12, 4, (5, 2, 0, 0, 0, 0), T), Box(48, 48, -1, -2, -2, 4, 12, 4, (5, 2, 0, 0, 0, 0), T, 0.25),
        Box(0, 16, -2, 0, -2, 4, 12, 4, (-1.9, 12, 0, 0, 0, 0), T), Box(0, 32, -2, 0, -2, 4, 12, 4, (-1.9, 12, 0, 0, 0, 0), T, 0.25),
        Box(16, 48, -2, 0, -2, 4, 12, 4, (1.9, 12, 0, 0, 0, 0), T), Box(0, 48, -2, 0, -2, 4, 12, 4, (1.9, 12, 0, 0, 0, 0), T, 0.25),
    ]
    parts += [Box(u, v, x, y, z, w, h, d, P, T) for (u, v, x, y, z, w, h, d) in boxes]
    views = {'front': (0, 30, 52), 'back': (0, 30, -52), 'side': (52, 30, 0), 'q34': (36, 38, 38)}
    imgs = []
    for k, eye in views.items():
        imgs.append(render(parts, tex, f'/tmp/diva_view_{k}.png', eye, (0, 25, 0), size=(360, 520), fov=52, ground=False))
    sheet = Image.new('RGB', (360 * 4, 520))
    for i, im in enumerate(imgs): sheet.paste(im, (360 * i, 0))
    sheet.save('/tmp/diva_views.png')


if __name__ == '__main__':
    t, b = build()
    write_java(b)
    preview(t, b)
    print('boxes', len(b))
