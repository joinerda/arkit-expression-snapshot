"""Prepare WebP textures for the Rocketbox Female_Adult_02 avatar.

Input: the seven f002_*.tga files from Microsoft-Rocketbox
(Assets/Avatars/Adults/Female_Adult_02/Textures, MIT licence) in SRC.
Output: WebP files in OUT, flipped vertically for glTF's top-left UV origin.
Roughness is derived from the Rocketbox specular map (rough = clip(0.88 - 0.9*spec, 0.3, 0.95)),
packed into the G channel of a glTF metallicRoughness texture (B = metalness = 0).
"""
import os, sys
import numpy as np
from PIL import Image, ImageOps

SRC = sys.argv[1] if len(sys.argv) > 1 else 'rocketbox/gh'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'work/tex'
os.makedirs(OUT, exist_ok=True)

def load(n):
    return ImageOps.flip(Image.open(os.path.join(SRC, n + '.tga')))

def save(im, name, size, q):
    if im.size[0] != size:
        im = im.resize((size, size), Image.LANCZOS)
    im.save(os.path.join(OUT, name + '.webp'), 'WEBP', quality=q, method=6)

def rough(n):
    s = np.asarray(load(n).convert('L'), dtype=np.float32) / 255
    g = (np.clip(0.88 - 0.9 * s, 0.3, 0.95) * 255).astype(np.uint8)
    return Image.fromarray(np.dstack([np.full_like(g, 255), g, np.zeros_like(g)]), 'RGB')

save(load('f002_head_color').convert('RGB'), 'head_color', 2048, 90)
save(load('f002_head_normal').convert('RGB'), 'head_normal', 2048, 90)
save(rough('f002_head_specular'), 'head_mr', 1024, 85)
save(load('f002_body_color').convert('RGB'), 'body_color', 2048, 88)
save(load('f002_body_normal').convert('RGB'), 'body_normal', 1024, 88)
save(rough('f002_body_specular'), 'body_mr', 1024, 85)
save(load('f002_opacity_color'), 'opacity_color', 1024, 90)
