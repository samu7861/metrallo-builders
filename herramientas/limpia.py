#!/usr/bin/env python3
"""Deja una imagen lista para un aviso: 1024 x 512, sin transparencia y sin datos escondidos. Necesita Pillow (pip install pillow).

  python3 herramientas/limpia.py mi-imagen.jpg avisos/SU_USUARIO/nombre-del-aviso.png"""
import os, sys
from PIL import Image, ImageOps

if len(sys.argv) != 3: raise SystemExit(__doc__)
im = ImageOps.exif_transpose(Image.open(sys.argv[1]))
if abs(im.width / im.height - 2) > .04: print("OJO: no es el doble de ancha que de alta (%d x %d). Se recorta por el centro" % im.size)
if im.mode in ("RGBA", "LA", "P"): im = im.convert("RGBA"); f = Image.new("RGBA", im.size, (255, 255, 255, 255)); im = Image.alpha_composite(f, im)
im = ImageOps.fit(im.convert("RGB"), (1024, 512), Image.LANCZOS)
limpia = Image.new("RGB", im.size); limpia.paste(im); os.makedirs(os.path.dirname(os.path.abspath(sys.argv[2])), exist_ok=True); limpia.save(sys.argv[2], "PNG", optimize=True)
print("Listo:", sys.argv[2])
