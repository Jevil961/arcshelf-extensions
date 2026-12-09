"""Draw small original plugin marks from the same vector scene used for SVG.

Requires Pillow only when editing/regenerating the bundled artwork. Android
and the public SDK consume the checked-in PNGs without this build dependency.
"""
from pathlib import Path
import json
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SCALE = 4
SIZE = 128


def render(module, top, bottom, accent, symbol):
    shapes = []
    def polygon(points, fill): shapes.append(('polygon', points, fill))
    def line(points, fill, width=3): shapes.append(('line', (points,width), fill))
    polygon([(29,44),(47,40),(64,46),(64,94),(47,88),(29,91)], '#ffffff')
    polygon([(67,46),(85,40),(102,44),(102,91),(85,88),(67,94)], '#ffffff')
    line([(39,53),(48,51),(56,54)], top, 3)
    line([(39,64),(48,62),(56,65)], top, 3)
    line([(77,54),(85,51),(93,53)], top, 3)
    line([(77,65),(85,62),(93,64)], top, 3)
    if symbol == 'steam':
        line([(50,30),(47,25),(50,20)], accent, 4)
        line([(65,28),(62,22),(65,17)], accent, 4)
        line([(80,30),(77,25),(80,20)], accent, 4)
    elif symbol == 'star':
        polygon([(100,15),(103,25),(113,28),(103,31),(100,41),(97,31),(87,28),(97,25)], accent)
    else:
        polygon([(91,17),(108,25),(85,57),(77,61),(78,50)], accent)
    image=Image.new('RGB',(SIZE*SCALE,SIZE*SCALE));pixels=image.load()
    a=tuple(bytes.fromhex(top[1:]));b=tuple(bytes.fromhex(bottom[1:]))
    for y in range(image.height):
        color=tuple(round(a[c]+(b[c]-a[c])*y/(image.height-1)) for c in range(3))
        for x in range(image.width): pixels[x,y]=color
    mask=Image.new('L',image.size);ImageDraw.Draw(mask).rounded_rectangle((0,0,image.width-1,image.height-1),radius=29*SCALE,fill=255)
    image.putalpha(mask);draw=ImageDraw.Draw(image)
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128"><defs><linearGradient id="bg" x2="0" y2="1"><stop stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient></defs><rect width="128" height="128" rx="29" fill="url(#bg)"/>']
    for kind,data,fill in shapes:
        if kind=='polygon':
            draw.polygon([(x*SCALE,y*SCALE) for x,y in data],fill=fill)
            svg.append(f'<polygon points="{" ".join(f"{x},{y}" for x,y in data)}" fill="{fill}"/>')
        else:
            points,width=data
            draw.line([(x*SCALE,y*SCALE) for x,y in points],fill=fill,width=width*SCALE,joint='curve')
            for x,y in (points[0],points[-1]):
                r=width*SCALE/2;draw.ellipse((x*SCALE-r,y*SCALE-r,x*SCALE+r,y*SCALE+r),fill=fill)
            svg.append(f'<polyline points="{" ".join(f"{x},{y}" for x,y in points)}" fill="none" stroke="{fill}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>')
    svg.append('</svg>')
    folder=ROOT/'plugins'/module
    (folder/'icon.svg').write_text(''.join(svg)+'\n',encoding='utf-8')
    image=image.resize((SIZE,SIZE),Image.Resampling.LANCZOS)
    for path in (folder/'src/main/assets/arcshelf-plugin-icon.png',folder/'src/main/res/drawable/plugin_icon.png'):
        path.parent.mkdir(parents=True,exist_ok=True);image.save(path,optimize=True)
        assert path.stat().st_size<=32768
    print(json.dumps({'module':module,'png_bytes':(folder/'src/main/assets/arcshelf-plugin-icon.png').stat().st_size}))


if __name__=='__main__':
    render('baozi','#ff984f','#e75635','#ffe6a0','steam')
    render('kuwo','#8675ec','#5842b7','#ffe29a','star')
    render('biquge','#4fa98f','#217961','#d4f1aa','pen')
    render('reading-tools','#5262cc','#856dd7','#ffe3a2','pen')
