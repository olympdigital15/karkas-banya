# -*- coding: utf-8 -*-
"""Примитивы чертежа и два вывода: PDF (листы А3 в масштабе) и DXF (модель 1:1 в мм).

Лист строится в «модельных» миллиметрах. Высоты текста и отступы размерных линий
задаются в миллиметрах бумаги и умножаются на масштаб S, поэтому один и тот же лист
одинаково читается и на печати, и в CAD.
"""
import datetime
import math

PW, PH = 420.0, 297.0                               # А3 альбомный
AX0, AY0, AW, AH = 28.0, 50.0, 380.0, 232.0         # поле чертежа на листе, мм
SCALES = [10, 15, 20, 25, 30, 40, 50, 75, 100, 150, 200, 250, 400]

LAYERS = {
    'frame':  dict(dxf='КАРКАС', aci=7, color='#111111', lw=0.6),
    'thin':   dict(dxf='ТОНКИЕ', aci=8, color='#555555', lw=0.3),
    'hidden': dict(dxf='НЕВИДИМЫЕ', aci=8, color='#777777', lw=0.35, ls=(0, (5, 3)), lt='DASHED'),
    'axis':   dict(dxf='ОСИ', aci=1, color='#c0392b', lw=0.3, ls=(0, (10, 3, 2, 3)), lt='CENTER'),
    'dim':    dict(dxf='РАЗМЕРЫ', aci=5, color='#1f4e9c', lw=0.3),
    'text':   dict(dxf='ТЕКСТ', aci=7, color='#111111', lw=0.3),
    'open':   dict(dxf='ПРОЁМЫ', aci=3, color='#1e7d32', lw=0.45),
    'pile':   dict(dxf='СВАИ', aci=6, color='#6a1b9a', lw=0.6),
    'roof':   dict(dxf='КРОВЛЯ', aci=30, color='#a04000', lw=0.6),
    'ground': dict(dxf='ГРУНТ', aci=42, color='#6d4c41', lw=0.9),
    'equip':  dict(dxf='ОБОРУДОВАНИЕ', aci=4, color='#00838f', lw=0.5),
}

FILLS = {
    'wall': '#d9d9d9', 'reg': '#f3e2bd', 'end': '#f3e2bd', 'extra': '#e9cf9a',
    'king': '#e0b96b', 'jack': '#f0c987', 'header': '#d99a4e', 'cripple': '#f7ecd2',
    'sill': '#e6c88f', 'plate': '#e2cfa4', 'beam': '#d9b382', 'joist': '#f3e2bd',
    'pile': '#c9b6dd', 'roof': '#e8c7a8', 'deck': '#efe4d0', 'stove': '#b2dfdb',
    'light': '#f5f5f5', 'glass': '#d6ecf7', 'facade': '#f1e3c6', 'metal': '#9e9e9e',
}


class Sheet(object):
    def __init__(self, title, S, notes=None):
        self.title = title
        self.S = float(S)
        self.items = []
        self.notes = list(notes or [])

    # --- примитивы ---
    def line(self, x1, y1, x2, y2, layer='frame'):
        self.items.append(('line', (x1, y1, x2, y2), layer, None))

    def poly(self, pts, layer='frame', closed=True, fill=None):
        self.items.append(('poly', [(float(x), float(y)) for x, y in pts], layer,
                           dict(closed=closed, fill=fill)))

    def rect(self, x, y, w, h, layer='frame', fill=None):
        self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], layer, True, fill)

    def circle(self, x, y, r, layer='frame', fill=None):
        self.items.append(('circle', (x, y, r), layer, dict(fill=fill)))

    def text(self, x, y, s, h=2.5, layer='text', ha='center', va='center', rot=0):
        self.items.append(('text', (x, y, str(s)), layer, dict(h=h, ha=ha, va=va, rot=rot)))

    def dim(self, x1, y1, x2, y2, off, text=None, h=2.2, flip=False, layer='dim'):
        """Размер между точками. off — отступ размерной линии в мм бумаги;
        плюс — влево от направления p1→p2 (для слева-направо это «вверх»)."""
        if math.hypot(x2 - x1, y2 - y1) < 0.5:
            return
        self.items.append(('dim', (x1, y1, x2, y2), layer, dict(off=off, text=text, h=h, flip=flip)))

    def chain(self, coords, fixed, off, axis='x', h=2.2):
        """Цепочка размеров вдоль оси. fixed — координата по другой оси."""
        cs = sorted(set(round(c, 1) for c in coords))
        narrow_prev = False
        for a, b in zip(cs, cs[1:]):
            if b - a < 0.5:
                continue
            narrow = (b - a) / self.S < len(str(int(round(b - a)))) * h * 0.75
            flip = narrow and narrow_prev
            narrow_prev = narrow and not flip
            if axis == 'x':
                self.dim(a, fixed, b, fixed, off, h=h, flip=flip)
            else:
                self.dim(fixed, a, fixed, b, off, h=h, flip=flip)

    def level(self, x, z, label=None, side=1, h=2.2):
        """Высотная отметка: полка на уровне z и подпись."""
        S = self.S
        txt = label if label is not None else fmt_level(z)
        self.line(x, z, x + side * 14 * S, z, 'dim')
        self.line(x + side * 2 * S, z + 2 * S, x + side * 4 * S, z, 'dim')
        self.line(x + side * 6 * S, z + 2 * S, x + side * 4 * S, z, 'dim')
        self.text(x + side * 4 * S, z + 3.6 * S, txt, h=h, layer='dim',
                  ha='left' if side > 0 else 'right', va='center')

    # --- габариты ---
    def bbox(self):
        S = self.S
        xs, ys = [], []
        for kind, geo, layer, opt in self.items:
            if kind == 'line':
                xs += [geo[0], geo[2]]
                ys += [geo[1], geo[3]]
            elif kind == 'poly':
                xs += [p[0] for p in geo]
                ys += [p[1] for p in geo]
            elif kind == 'circle':
                xs += [geo[0] - geo[2], geo[0] + geo[2]]
                ys += [geo[1] - geo[2], geo[1] + geo[2]]
            elif kind == 'text':
                for px, py in _text_box(geo, opt, S):
                    xs.append(px)
                    ys.append(py)
            elif kind == 'dim':
                x1, y1, x2, y2 = geo
                ln = math.hypot(x2 - x1, y2 - y1)
                nx, ny = -(y2 - y1) / ln, (x2 - x1) / ln
                o = opt['off'] * S
                pad = (opt['h'] + 2.5) * S * (1 if opt['off'] >= 0 else -1)
                for px, py in ((x1, y1), (x2, y2)):
                    xs += [px, px + nx * o, px + nx * (o + pad), px + nx * (o - pad)]
                    ys += [py, py + ny * o, py + ny * (o + pad), py + ny * (o - pad)]
        if not xs:
            return (0, 0, 1, 1)
        return (min(xs), min(ys), max(xs), max(ys))

    def fits(self):
        x0, y0, x1, y1 = self.bbox()
        return (x1 - x0) / self.S <= AW and (y1 - y0) / self.S <= AH


def fmt_level(z):
    if abs(z) < 0.5:
        return '0,000'
    return ('%+.3f' % (z / 1000.0)).replace('.', ',')


def fmt_num(v, nd=1):
    return ('%.*f' % (nd, v)).replace('.', ',')


def _text_box(geo, opt, S):
    x, y, s = geo
    h = opt['h'] * S
    w = 0.62 * h * max(1, len(s))
    lx = {'left': 0.0, 'center': -w / 2.0, 'right': -w}[opt['ha']]
    ly = {'bottom': 0.0, 'center': -h / 2.0, 'top': -h}[opt['va']]
    a = math.radians(opt['rot'])
    ca, sa = math.cos(a), math.sin(a)
    out = []
    for px, py in ((lx, ly), (lx + w, ly), (lx + w, ly + h), (lx, ly + h)):
        out.append((x + px * ca - py * sa, y + px * sa + py * ca))
    return out


def auto_scale(builder):
    """Подобрать самый крупный стандартный масштаб, при котором лист помещается на А3."""
    sh = None
    for S in SCALES:
        sh = builder(S)
        if sh.fits():
            return sh
    return sh


# --------------------------------------------------------------------------- #
#  PDF
# --------------------------------------------------------------------------- #

def _dim_geometry(geo, opt, S):
    x1, y1, x2, y2 = geo
    ln = math.hypot(x2 - x1, y2 - y1)
    ux, uy = (x2 - x1) / ln, (y2 - y1) / ln
    nx, ny = -uy, ux
    o = opt['off'] * S
    sg = 1.0 if opt['off'] >= 0 else -1.0
    a = (x1 + nx * o, y1 + ny * o)
    b = (x2 + nx * o, y2 + ny * o)
    lines = []
    for (px, py), (qx, qy) in (((x1, y1), a), ((x2, y2), b)):
        lines.append((px + nx * 1.0 * S * sg, py + ny * 1.0 * S * sg,
                      qx + nx * 1.5 * S * sg, qy + ny * 1.5 * S * sg))
    lines.append((a[0] - ux * 1.5 * S, a[1] - uy * 1.5 * S, b[0] + ux * 1.5 * S, b[1] + uy * 1.5 * S))
    for px, py in (a, b):
        k = 0.9 * S
        lines.append((px - (ux + nx) * k, py - (uy + ny) * k, px + (ux + nx) * k, py + (uy + ny) * k))
    ang = math.degrees(math.atan2(uy, ux))
    if ang > 90.0 + 1e-6:
        ang -= 180.0
    elif ang <= -90.0 + 1e-6:
        ang += 180.0
    ra = math.radians(ang)
    tnx, tny = -math.sin(ra), math.cos(ra)
    side = -1.0 if opt.get('flip') else 1.0
    gap = (0.5 * opt['h'] + 0.8) * S * side
    tx = (a[0] + b[0]) / 2.0 + tnx * gap
    ty = (a[1] + b[1]) / 2.0 + tny * gap
    txt = opt['text'] if opt['text'] is not None else str(int(round(ln)))
    return lines, (tx, ty, ang, txt)


def render_pdf(sheets, path, project_name, png_dir=None, disclaimer=''):
    import os
    import warnings
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Circle, Polygon

    warnings.filterwarnings('ignore')
    plt.rcParams['font.family'] = 'DejaVu Sans'
    today = datetime.date.today().strftime('%d.%m.%Y')
    total = len(sheets)
    pngs = []
    with PdfPages(path) as pdf:
        for i, sh in enumerate(sheets, 1):
            S = sh.S
            fig = plt.figure(figsize=(PW / 25.4, PH / 25.4))
            ax = fig.add_axes([0, 0, 1, 1])
            ax.set_xlim(0, PW)
            ax.set_ylim(0, PH)
            ax.axis('off')
            # рамка и основная надпись
            ax.add_patch(Polygon([(20, 5), (PW - 5, 5), (PW - 5, PH - 5), (20, PH - 5)],
                                 closed=True, fill=False, lw=0.9, ec='#111111'))
            bx0, bx1, by0, by1 = PW - 5 - 185, PW - 5, 5, 40
            ax.add_patch(Polygon([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)],
                                 closed=True, fill=False, lw=0.9, ec='#111111'))
            ax.plot([bx0, bx1], [by0 + 12, by0 + 12], color='#111111', lw=0.4)
            ax.plot([bx0, bx1], [by0 + 24, by0 + 24], color='#111111', lw=0.4)
            ax.plot([bx1 - 60, bx1 - 60], [by0, by0 + 12], color='#111111', lw=0.4)
            ax.plot([bx1 - 30, bx1 - 30], [by0, by0 + 12], color='#111111', lw=0.4)
            ax.text(bx0 + 3, by0 + 29.5, project_name, fontsize=11, va='center', ha='left', weight='bold')
            ax.text(bx0 + 3, by0 + 18, sh.title, fontsize=10, va='center', ha='left')
            ax.text(bx0 + 3, by0 + 6, 'Размеры в мм  ·  %s' % today, fontsize=7.5, va='center', ha='left')
            ax.text(bx1 - 45, by0 + 6, ('М 1:%g' % S).replace('.', ','), fontsize=9, va='center', ha='center')
            ax.text(bx1 - 15, by0 + 6, 'Лист %d / %d' % (i, total), fontsize=9, va='center', ha='center')
            ny = 36.0
            for note in sh.notes[:7]:
                ax.text(24, ny, note, fontsize=6.6, va='center', ha='left', color='#333333')
                ny -= 4.2
            if disclaimer:
                ax.text(24, 8, disclaimer, fontsize=5.6, va='center', ha='left', color='#777777')

            x0, y0, x1, y1 = sh.bbox()
            ox = AX0 + (AW - (x1 - x0) / S) / 2.0 - x0 / S
            oy = AY0 + (AH - (y1 - y0) / S) / 2.0 - y0 / S

            def T(x, y):
                return (ox + x / S, oy + y / S)

            for kind, geo, layer, opt in sh.items:
                st = LAYERS[layer]
                col, lw, ls = st['color'], st['lw'], st.get('ls', '-')
                if kind == 'line':
                    (ax1, ay1), (ax2, ay2) = T(geo[0], geo[1]), T(geo[2], geo[3])
                    ax.plot([ax1, ax2], [ay1, ay2], color=col, lw=lw, ls=ls, solid_capstyle='butt')
                elif kind == 'poly':
                    pts = [T(px, py) for px, py in geo]
                    fill = opt.get('fill')
                    if opt['closed']:
                        ax.add_patch(Polygon(pts, closed=True, fill=bool(fill),
                                             fc=FILLS.get(fill, fill) if fill else 'none',
                                             ec=col, lw=lw, ls=ls, joinstyle='miter'))
                    else:
                        ax.plot([q[0] for q in pts], [q[1] for q in pts], color=col, lw=lw, ls=ls)
                elif kind == 'circle':
                    cx, cy = T(geo[0], geo[1])
                    fill = opt.get('fill')
                    ax.add_patch(Circle((cx, cy), geo[2] / S, fill=bool(fill),
                                        fc=FILLS.get(fill, fill) if fill else 'none', ec=col, lw=lw))
                elif kind == 'text':
                    tx, ty = T(geo[0], geo[1])
                    ax.text(tx, ty, geo[2], fontsize=opt['h'] * 3.7, color=col, rotation=opt['rot'],
                            ha=opt['ha'], va=opt['va'], rotation_mode='anchor')
                elif kind == 'dim':
                    lines, (tx, ty, ang, txt) = _dim_geometry(geo, opt, S)
                    for lx1, ly1, lx2, ly2 in lines:
                        (p1x, p1y), (p2x, p2y) = T(lx1, ly1), T(lx2, ly2)
                        ax.plot([p1x, p2x], [p1y, p2y], color=col, lw=lw)
                    px, py = T(tx, ty)
                    ax.text(px, py, txt, fontsize=opt['h'] * 3.7, color=col, rotation=ang,
                            ha='center', va='center', rotation_mode='anchor')
            pdf.savefig(fig)
            if png_dir:
                os.makedirs(png_dir, exist_ok=True)
                png = os.path.join(png_dir, 'list_%02d.png' % i)
                fig.savefig(png, dpi=110)
                pngs.append(png)
            plt.close(fig)
    return pngs


# --------------------------------------------------------------------------- #
#  DXF
# --------------------------------------------------------------------------- #

def render_dxf(sheets, path, project_name):
    import ezdxf
    from ezdxf.enums import TextEntityAlignment as TA

    doc = ezdxf.new('R2010', setup=True)
    doc.header['$INSUNITS'] = 4
    doc.header['$MEASUREMENT'] = 1
    doc.header['$LTSCALE'] = 25
    if 'KB' not in doc.styles:
        doc.styles.add('KB', font='arial.ttf')
    for key, st in LAYERS.items():
        if st['dxf'] not in doc.layers:
            doc.layers.add(st['dxf'], color=st['aci'], linetype=st.get('lt', 'CONTINUOUS'))
    align = {
        ('left', 'bottom'): TA.BOTTOM_LEFT, ('left', 'center'): TA.MIDDLE_LEFT, ('left', 'top'): TA.TOP_LEFT,
        ('center', 'bottom'): TA.BOTTOM_CENTER, ('center', 'center'): TA.MIDDLE_CENTER,
        ('center', 'top'): TA.TOP_CENTER,
        ('right', 'bottom'): TA.BOTTOM_RIGHT, ('right', 'center'): TA.MIDDLE_RIGHT, ('right', 'top'): TA.TOP_RIGHT,
    }
    msp = doc.modelspace()
    ox = 0.0
    for i, sh in enumerate(sheets, 1):
        S = sh.S
        x0, y0, x1, y1 = sh.bbox()
        dx, dy = ox - x0, -y0
        t = msp.add_text('%d. %s (М 1:%g)' % (i, sh.title, S),
                         dxfattribs={'layer': LAYERS['text']['dxf'], 'style': 'KB', 'height': 5 * S})
        t.set_placement((ox, (y1 - y0) + 10 * S), align=TA.BOTTOM_LEFT)
        for kind, geo, layer, opt in sh.items:
            la = {'layer': LAYERS[layer]['dxf']}
            if kind == 'line':
                msp.add_line((geo[0] + dx, geo[1] + dy), (geo[2] + dx, geo[3] + dy), dxfattribs=la)
            elif kind == 'poly':
                msp.add_lwpolyline([(px + dx, py + dy) for px, py in geo], close=opt['closed'], dxfattribs=la)
            elif kind == 'circle':
                msp.add_circle((geo[0] + dx, geo[1] + dy), geo[2], dxfattribs=la)
            elif kind == 'text':
                at = dict(la)
                at.update({'style': 'KB', 'height': opt['h'] * S, 'rotation': opt['rot']})
                e = msp.add_text(geo[2], dxfattribs=at)
                e.set_placement((geo[0] + dx, geo[1] + dy), align=align[(opt['ha'], opt['va'])])
            elif kind == 'dim':
                x1_, y1_, x2_, y2_ = geo
                ov = dict(dimtxt=opt['h'] * S, dimasz=1.3 * S, dimtsz=1.0 * S, dimexe=1.5 * S,
                          dimexo=1.0 * S, dimgap=0.7 * S, dimdec=0, dimtad=1, dimtxsty='KB',
                          dimclrd=5, dimclre=5, dimclrt=7, dimlfac=1.0)
                d = msp.add_aligned_dim(p1=(x1_ + dx, y1_ + dy), p2=(x2_ + dx, y2_ + dy),
                                        distance=opt['off'] * S,
                                        text=opt['text'] if opt['text'] is not None else '<>',
                                        dimstyle='EZDXF', override=ov, dxfattribs=la)
                d.render()
        ox += (x1 - x0) + 80 * S
    doc.saveas(path)
