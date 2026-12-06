# -*- coding: utf-8 -*-
"""Листы чертежей: план, свайное поле, лаги, развёртки стен, перекрытие, стропила, разрез, фасады."""
import math

from .draw import Sheet, auto_scale, fmt_num
from .frame import complement
from .params import sec_str

ROW_LETTERS = 'АБВГДЕЖИКЛМН'


def _arc(cx, cy, r, a0, a1, n=14):
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n))
            for i in range(n + 1)]


def _door_swing(M, w, o):
    """Знак направления открывания: +1 — в сторону +Y (стена вдоль X) или +X (стена вдоль Y)."""
    inward = {'S': 1, 'N': -1, 'W': 1, 'E': -1}
    if w.exterior:
        s_in = inward[w.id]
        return s_in if o.get('swing') == 'in' else -s_in
    if o.get('swing') in ('in', 'out'):
        return 1 if o['swing'] == 'in' else -1
    for r in o.get('rooms', []):
        if r['type'] == 'steam':          # дверь парной открывается наружу из парной
            c = (r['y0'] + r['y1']) / 2.0 if w.axis == 'x' else (r['x0'] + r['x1']) / 2.0
            return 1 if w.at > c else -1
    return 1


def sheet_plan(M, S):
    fin_w = float((M.p.get('polok') or {}).get('wall_finish', 35))
    sh = Sheet('План бани', S, notes=[
        'Стены на плане: Ю — нижняя, С — верхняя, З — левая, В — правая.',
        'Размерные цепочки и габариты — по наружным граням каркаса (по ним ставится свайное поле).',
        'Проёмы — размеры в каркасе (ширина×высота). '
        'Толщина наружных стен (каркас) %d мм, перегородок %d мм.' % (M.d, M.pd),
        'Размеры и площади помещений — в чистоте, между обшивкой стен (%d мм от каркаса с каждой стороны).' % fin_w,
    ])
    L, W, T, Lt = M.L, M.W, M.T, M.Lt
    for wid, w in M.walls.items():
        cuts = [(o['x0'], o['x0'] + o['w']) for o in w.openings]
        for a, b in complement(0, w.length, cuts):
            if w.axis == 'x':
                sh.rect(w.start + a, w.at - w.depth / 2.0, b - a, w.depth, 'frame', 'wall')
            else:
                sh.rect(w.at - w.depth / 2.0, w.start + a, w.depth, b - a, 'frame', 'wall')
        for o in w.openings:
            a0 = w.start + o['x0']
            a1 = a0 + o['w']
            hd = w.depth / 2.0
            label = '%s %d×%d' % (o['name'], o['w'], o['h'])
            if o['type'] == 'door':
                s = _door_swing(M, w, o)
                if w.axis == 'x':
                    sh.line(a0, w.at - hd, a0, w.at + hd, 'open')
                    sh.line(a1, w.at - hd, a1, w.at + hd, 'open')
                    hy = w.at + s * hd
                    sh.line(a0, hy, a0, hy + s * o['w'], 'open')
                    sh.poly(_arc(a0, hy, o['w'], s * math.pi / 2.0, 0.0), 'open', closed=False)
                    sh.text((a0 + a1) / 2.0, w.at - s * (hd + 3.5 * S), label, h=1.9, layer='open')
                else:
                    sh.line(w.at - hd, a0, w.at + hd, a0, 'open')
                    sh.line(w.at - hd, a1, w.at + hd, a1, 'open')
                    hx = w.at + s * hd
                    sh.line(hx, a0, hx + s * o['w'], a0, 'open')
                    a_start = 0.0 if s > 0 else math.pi
                    sh.poly(_arc(hx, a0, o['w'], a_start, math.pi / 2.0), 'open', closed=False)
                    sh.text(w.at - s * (hd + 3.5 * S), (a0 + a1) / 2.0, label, h=1.9, layer='open', rot=90)
            else:
                inward = {'S': 1, 'N': -1, 'W': 1, 'E': -1}.get(w.id, 1)
                if w.axis == 'x':
                    sh.rect(a0, w.at - hd, o['w'], w.depth, 'open', 'glass')
                    sh.line(a0, w.at, a1, w.at, 'open')
                    sh.text((a0 + a1) / 2.0, w.at + inward * (hd + 3.5 * S), label, h=1.9, layer='open')
                else:
                    sh.rect(w.at - hd, a0, w.depth, o['w'], 'open', 'glass')
                    sh.line(w.at, a0, w.at, a1, 'open')
                    sh.text(w.at + inward * (hd + 3.5 * S), (a0 + a1) / 2.0, label, h=1.9, layer='open', rot=90)
    for q in M.parts:
        if q['axis'] == 'x':
            sh.text(q['a'] + 0.12 * (q['b'] - q['a']), q['at'] + M.pd / 2.0 + 3 * S, q['id'], h=2.0, layer='thin')
        else:
            sh.text(q['at'] - M.pd / 2.0 - 3 * S, q['a'] + 0.9 * (q['b'] - q['a']), q['id'], h=2.0,
                    layer='thin', rot=90)
    for r in M.rooms:
        cx, cy = (r['x0'] + r['x1']) / 2.0, (r['y0'] + r['y1']) / 2.0
        cw, cd = r['x1'] - r['x0'] - 2 * fin_w, r['y1'] - r['y0'] - 2 * fin_w
        sh.text(cx, cy + 3 * S, r['name'], h=3.0)
        sh.text(cx, cy - 2.5 * S, '%s м²' % fmt_num(cw * cd / 1e6), h=2.4)
        sh.text(cx, cy - 7 * S, '%d×%d в чистоте' % (round(cw), round(cd)), h=2.0)
    pk = getattr(M, 'polok', None)
    if pk and pk.get('rect'):
        px0, py0, px1, py1 = pk['rect']
        sh.rect(px0, py0, px1 - px0, py1 - py0, 'thin', 'deck')
        sh.text((px0 + px1) / 2.0, (py0 + py1) / 2.0, 'Полок', h=2.0, layer='thin', rot=90 if py1 - py0 > px1 - px0 else 0)
    if M.stove:
        sx, sy = M.stove['x'], M.stove['y']
        a, b = M.stove['size']
        rr = M.stove.get('room')
        if M.stove.get('remote') and rr:      # выносная топка: тоннель сквозь ближайшую стену
            tw, out = 300.0, M.pd + 80.0
            ds = [(sx - a / 2.0 - rr['x0'], 'W'), (rr['x1'] - sx - a / 2.0, 'E'),
                  (sy - b / 2.0 - rr['y0'], 'S'), (rr['y1'] - sy - b / 2.0, 'N')]
            side = min(ds)[1]
            if side == 'W':
                tr = (rr['x0'] - out, sy - tw / 2.0, sx - a / 2.0 - rr['x0'] + out, tw)
            elif side == 'E':
                tr = (sx + a / 2.0, sy - tw / 2.0, rr['x1'] + out - sx - a / 2.0, tw)
            elif side == 'S':
                tr = (sx - tw / 2.0, rr['y0'] - out, tw, sy - b / 2.0 - rr['y0'] + out)
            else:
                tr = (sx - tw / 2.0, sy + b / 2.0, tw, rr['y1'] + out - sy - b / 2.0)
            sh.rect(tr[0], tr[1], tr[2], tr[3], 'equip', 'stove')
            tx = {'W': rr['x0'] - out - 5 * S, 'E': rr['x1'] + out + 5 * S}.get(side, sx)
            ty = {'S': rr['y0'] - out - 2.5 * S, 'N': rr['y1'] + out + 2.5 * S}.get(side, sy)
            sh.text(tx, ty, 'топка', h=2.0, layer='equip', rot=90 if side in ('W', 'E') else 0)
        sh.rect(sx - a / 2.0, sy - b / 2.0, a, b, 'equip', 'stove')
        sh.circle(sx, sy - b / 6.0, 100, 'equip')
        sh.text(sx, sy + b / 2.0 - 3 * S, 'Печь', h=2.0, layer='equip')
    if T > 0:
        sh.rect(L, 0, T, W, 'thin', 'deck')
        pb = M.post_b
        for px, py in M.terrace_posts:
            sh.rect(px - pb / 2.0, py - pb / 2.0, pb, pb, 'frame', 'beam')
        sh.text(L + T / 2.0, W / 2.0 + 3 * S, 'Терраса', h=3.0, rot=90 if T < 1500 else 0)
        if T >= 1500:
            sh.text(L + T / 2.0, W / 2.0 - 2.5 * S, '%s м²' % fmt_num(T * W / 1e6), h=2.4)

    def edges(wid):
        out = []
        for o in M.walls[wid].openings:
            a0 = M.walls[wid].start + o['x0']
            out += [a0, a0 + o['w']]
        return out

    # низ (стена Ю)
    off = -9
    es = edges('S')
    if es:
        sh.chain([0, L] + es, 0, off)
        off -= 8
    px = [q['at'] for q in M.parts if q['axis'] == 'y']
    lv = [0, L] + px + ([Lt] if T > 0 else [])
    if len(set(lv)) > 2:
        sh.chain(lv, 0, off)
        off -= 8
    sh.dim(0, 0, Lt, 0, off)
    # верх (стена С)
    en = edges('N')
    if en:
        sh.chain([0, L] + en, W, 9)
    # слева (стена З)
    off = 9
    ew = edges('W')
    if ew:
        sh.chain([0, W] + ew, 0, off, axis='y')
        off += 8
    py = [q['at'] for q in M.parts if q['axis'] == 'x']
    if py:
        sh.chain([0, W] + py, 0, off, axis='y')
        off += 8
    sh.dim(0, 0, 0, W, off)
    # справа (стена В)
    ee = edges('E')
    if ee:
        sh.chain([0, W] + ee, Lt, -9, axis='y')
    return sh


def sheet_piles(M, S):
    f = M.p['foundation']
    r = f['pile_d'] / 2.0
    n_main = len([q for q in M.piles if q['kind'] == 'main'])
    n_st = len([q for q in M.piles if q['kind'] == 'stove'])
    n_mid = len([q for q in M.piles if q['kind'] == 'mid'])
    notes = [
        'Сваи винтовые Ø%d мм, длина %d мм — %d шт.%s%s' % (
            f['pile_d'], f['pile_len'], len(M.piles),
            ' (из них %d под печь)' % n_st if n_st else '',
            ' Из них %d — под несущей перегородкой, посередине между рядами.' % n_mid if n_mid else ''),
        'Оголовки %s мм. Верх оголовков в один уровень, %d мм над грунтом.' % (f['cap'], f['head_above_ground']),
        'Привязка осей свай — от наружных граней каркаса (пунктир).',
        'Глубину завинчивания и диаметр уточнить по грунту (пробное завинчивание).',
    ]
    sh = Sheet('План свайного поля', S, notes=notes)
    Lt, W, L, T = M.Lt, M.W, M.L, M.T
    sh.rect(0, 0, Lt, W, 'hidden')
    if T > 0:
        sh.line(L, 0, L, W, 'hidden')
    for i, x in enumerate(M.cols):
        sh.line(x, -7 * S, x, W + 5 * S, 'axis')
        sh.circle(x, -11 * S, 4 * S, 'axis')
        sh.text(x, -11 * S, str(i + 1), h=3.0, layer='axis')
    for j, y in enumerate(M.rows):
        sh.line(-5 * S, y, Lt + 7 * S, y, 'axis')
        sh.circle(Lt + 11 * S, y, 4 * S, 'axis')
        sh.text(Lt + 11 * S, y, ROW_LETTERS[j % len(ROW_LETTERS)], h=3.0, layer='axis')
    for q in M.piles:
        sh.circle(q['x'], q['y'], r, 'pile', 'pile')
        sh.rect(q['x'] - 125, q['y'] - 125, 250, 250, 'thin')
        if q['kind'] == 'stove':
            sh.text(q['x'], q['y'] - 125 - 2.5 * S, 'под печь', h=2.0, layer='pile')
    if getattr(M, 'mid_y', None):
        sh.chain([0] + sorted(list(M.rows) + list(M.mid_y)) + [W], M.bear_x[0], -6, axis='y', h=1.9)
    B = getattr(M, 'bearing', None)
    if B:
        for (x, y), v in B['piles'].items():
            sh.text(x + 140, y + 125 + 2.2 * S, '%.1f т' % (v / 9.81), h=1.8, layer='pile', ha='left')
        sh.notes.append('Цифры у свай — расчётная нагрузка, т (снег %.1f кПа, пол %.1f кПа, оценка): '
                        'сверить с несущей способностью сваи на грунте участка.' % (B['qr'], B['qf']))
    sh.chain([0] + list(M.cols) + [Lt], W, 9)
    sh.dim(0, W, Lt, W, 17)
    sh.chain([0] + list(M.rows) + [W], 0, 9, axis='y')
    sh.dim(0, 0, 0, W, 17)
    st = [q for q in M.piles if q['kind'] == 'stove']
    if st:
        q = st[0]
        sh.dim(0, q['y'], q['x'], q['y'], 0.01, text='%d' % round(q['x']), h=1.8)
        sh.dim(q['x'], 0, q['x'], q['y'], 0.01, text='%d' % round(q['y']), h=1.8)
    return sh


def sheet_floor(M, S):
    p = M.p
    n, b, h = M.gsec
    gname = ('%d×' % n if n > 1 else '') + sec_str(b, h)
    flush = getattr(M, 'flush', False)
    clear = p['floor']['step'] - M.jb
    if flush:
        notes = [
            'Обвязка по сваям %s — по рядам свай и торцам, верх на отметке 0. Поперечные балки: %s.'
            % (gname, ', '.join('%s — %d доски' % ('под несущей перегородкой' if any(abs(c['x'] - q) < 100 for q in M.bear_x)
                                                   else 'под стеной В', c['n']) for c in M.cross if not c['end'])
               or 'нет'),
            'Лаги пола %s%s — отрезки между рядами обвязки, в торец на опорах бруса или усиленных уголках (%d шт), включая лаги усиления под печью.'
            % (sec_str(M.jb, M.jh), ' мокрых зон' if getattr(M, 'terr', None) else '', M.hangers),
            'Раскладка лаг — от балки к балке, в свету %d мм под утеплитель; последняя ячейка режется по месту'
            % clear + (' или закрывается доборной лагой у балки.' if any(s[3] == 'sister' for s in M.joist_segs) else '.'),
        ]
    else:
        notes = [
            'Обвязка по сваям: %s, по рядам свай и по торцам.' % gname,
            'Лаги пола %s, шаг %d мм по осям (в свету %d — под утеплитель), по торцам — обвязочная доска.'
            % (sec_str(M.jb, M.jh), p['floor']['step'], clear),
        ]
    notes += [
        ('Между лагами — перемычки: ячейка в свету %d мм под лист утеплителя.' % p['floor']['blocking_clear'])
        if getattr(M, 'blocking_y', None) else 'Над внутренними рядами свай — распорки между лагами.',
        'Под обвязку на оголовки — гидроизоляция (рубероид в 2 слоя).',
    ]
    if getattr(M, 'dry_floor_note', None):
        notes.append(M.dry_floor_note)
    if getattr(M, 'gx0', 0):
        notes.append('Балка под стеной З сдвинута внутрь на %d мм: её грань вровень с каркасом стены, стена свешивается наружу; '
                     'к балке пришита доска — опора ОСП проливного пола.' % M.gx0)
    sh = Sheet('План обвязки и лаг пола', S, notes=notes)
    Lt, W, gb, jb = M.Lt, M.W, M.gb, M.jb
    for y in M.rows:
        sh.rect(getattr(M, 'gx0', 0), y - gb / 2.0, Lt - getattr(M, 'gx0', 0), gb, 'frame', 'beam')
    for c in M.cross:
        for y0, y1 in zip(M.rows, M.rows[1:]):
            sh.rect(c['a'], y0 + gb / 2.0, c['b'] - c['a'], y1 - y0 - gb, 'frame', 'beam')
    for q in M.piles:
        sh.circle(q['x'], q['y'], M.p['foundation']['pile_d'] / 2.0, 'hidden')
    by = getattr(M, 'blocking_y', None) or []
    rot = getattr(M, 'rot', None)
    if flush:
        for x, y0, y1, kind in M.joist_segs:
            sh.rect(x - jb / 2.0, y0, jb, y1 - y0, 'thin', 'extra' if kind == 'stove' else 'joist')
        for xa, xb, y in M.blocking:
            sh.rect(xa, y, xb - xa, jb, 'thin', 'extra')
        terr = getattr(M, 'terr', None)
        if terr and terr.get('dir') == 'x':
            tx0, tx1 = terr['bay']
            for y0, y1 in zip(M.rows, M.rows[1:]):
                sh.rect(tx0, y0 + gb / 2.0, terr['led_b'], y1 - y0 - gb, 'thin', 'king')
                sh.rect(tx1 - terr['led_b'], y0 + gb / 2.0, terr['led_b'], y1 - y0 - gb, 'thin', 'king')
            for y in terr['ys']:
                sh.rect(tx0, y - jb / 2.0, tx1 - tx0, jb, 'thin', 'joist')
            sh.chain([0] + [y - jb / 2.0 for y in terr['ys']] + [W], (tx0 + tx1) / 2.0 + 250, 0.01, axis='y', h=1.7)
            sh.text(tx0 + 330, W / 2.0 + 500, 'терраса: лаги на опорном бруске, +%d мм, без утепления' % terr['rise'],
                    h=1.8, rot=90)
        elif terr:
            tx0, tx1 = terr['bay']
            for y0, y1 in zip(M.rows, M.rows[1:]):
                sh.rect(tx0, y0 + gb / 2.0, tx1 - tx0, terr['led_b'], 'thin', 'king')
                sh.rect(tx0, y1 - gb / 2.0 - terr['led_b'], tx1 - tx0, terr['led_b'], 'thin', 'king')
            for x, y0, y1, kind in M.joist_segs:
                if kind == 'terr':
                    sh.rect(x - jb / 2.0, y0, jb, y1 - y0, 'thin', 'joist')
        if rot:
            bx0, bx1 = rot['bay']
            for y0, y1 in zip(M.rows, M.rows[1:]):
                ya, yb = max(y0 + gb / 2.0, rot['y0']), min(y1 - gb / 2.0, rot['y1'])
                sh.rect(bx0, ya, rot['led_b'], yb - ya, 'thin', 'king')          # опорный брусок
                sh.rect(bx1 - rot['led_b'], ya, rot['led_b'], yb - ya, 'thin', 'king')
            for y in rot['ys']:
                sh.rect(rot['x0'], y - jb / 2.0, rot['x1'] - rot['x0'], jb, 'thin', 'joist')
            for x, ya, yb in M.blocking_rot:
                sh.rect(x, ya, jb, yb - ya, 'thin', 'extra')
            xm = (rot['x0'] + rot['x1']) / 2.0
            sh.chain([0] + [y - jb / 2.0 for y in rot['ys']] + [W], xm + 350, 0.01, axis='y', h=1.7)
            sh.text(xm - 420, (rot['ys'][0] + rot['ys'][1]) / 2.0, 'лаги подняты на %d мм, на опорном бруске' % rot['rise'],
                    h=1.8)
            bxs = sorted(set(b[0] for b in M.blocking_rot))
            if bxs:
                sh.chain([rot['x0']] + bxs + [rot['x1']], (rot['ys'][-2] + rot['ys'][-1]) / 2.0, 0.01, h=1.7)
    else:
        sh.rect(0, 0, Lt, jb, 'thin', 'joist')
        sh.rect(0, W - jb, Lt, jb, 'thin', 'joist')
        for x in M.joists_x:
            sh.rect(x - jb / 2.0, jb, jb, W - 2 * jb, 'thin', 'joist')
        for y in by:
            sh.rect(jb, y, M.L - jb, jb, 'thin', 'extra')
    if by:
        sh.chain([0] + [y for y in by] + [W], Lt, -9, axis='y', h=1.9)
    G = getattr(M, 'gutter', None)
    if G:
        for s_ in (G.get('sup') or {}).values():
            if s_['kind'] == 'boards':
                xa_ = s_['face'] if s_['cx'] > s_['face'] else s_['face'] - s_['add']
                for ya_, yb_ in G.get('sup_bays', []):
                    sh.rect(xa_, ya_, s_['add'], yb_ - ya_, 'thin', 'joist')
        for g in G['segs']:
            sh.rect(G['x'] - 55, g['y0'], 110, g['len'], 'equip', 'light')
            ye = g['out'] - (55 if g['out'] > g['y0'] + 1 else -55)
            sh.circle(G['x'], ye, 45, 'equip')
            sh.text(G['x'] + 20 * S * 0.35 + 70, (g['y0'] + g['y1']) / 2.0, 'жёлоб Ø110', h=1.7, layer='equip', rot=90)
    sb = getattr(M, 'stove_base', None)
    if M.stove and sb:
        sh.rect(sb['x0'], sb['y0'], sb['x1'] - sb['x0'], sb['y1'] - sb['y0'], 'equip')
    if M.stove:
        a, b2 = M.stove['size']
        sh.rect(M.stove['x'] - a / 2.0, M.stove['y'] - b2 / 2.0, a, b2, 'equip')
        sh.text(M.stove['x'], M.stove['y'], 'печь', h=1.8, layer='equip')
    sh.chain([0] + list(M.joist_chain if flush else M.joists_x[1:-1]) + [Lt], W, 9, h=1.9)
    sh.dim(0, W, Lt, W, 17)
    sh.chain([0] + list(M.rows) + [W], 0, 9, axis='y')
    sh.dim(0, 0, 0, W, 17)
    return sh


def sheet_wall(M, w, S):
    notes = [
        'Цифры под стеной — привязка левой грани стойки от начала стены, мм.',
        'Тёмным выделены сдвоенные стойки проёмов и перемычки.',
        'Стойки %s, шаг %d мм по осям (в свету %d — под утеплитель).'
        % (sec_str(w.t, w.depth), M.p['walls']['step'], M.p['walls']['step'] - w.t),
    ]
    if getattr(w, 'light_ops', 0):
        notes.append('Окно в ненесущей стене: по одной цельной стойке с боков, коротких стоек нет.')
        notes.append('Перемычка — доска плашмя на уголках 50×50×35 (держит только утеплитель); подоконная доска плашмя на брусках 150 мм, пришитых к стойкам.')
    if getattr(w, 'ribbon', None):
        rb_ = M.ribbon
        notes.append('Ригель %s под балки перекрытия врезан в стойки изнутри на %d мм (паз %d×%d, верх на +%s), в каждую стойку 2 гвоздя 3,5×90.'
                     % (sec_str(rb_['b'], rb_['h']), rb_['notch'], rb_['notch'], rb_['h'], fmt_num(rb_['z'] / 1000.0, 3)))
        notes.append('Над проёмами балки лежат на опорной доске плашмя (на стойках проёма); перемычка на ребро — сразу над ней.')
        if getattr(w, 'notch', 0) > 0.5:
            notes.append('Над дверью опорная доска на %d мм выше ригеля: у балок, попадающих на неё, низ подрезать на %d мм на длине опоры.'
                         % (round(w.notch), round(w.notch)))
    if w.sloped:
        notes.append('Верх стены идёт под скат кровли: длины стоек разные, см. список элементов.')
    if w.braces:
        notes.append('Пунктир — укосины из доски от верхнего угла стены (у проёмов укорочены). '
                     'Углы каркаса — на усиленных металлических уголках.')
    sh = Sheet('Развёртка: %s' % w.title, S, notes=notes)
    top = w.top or (lambda x: w.H)
    h0, h1 = top(0), top(w.length)
    for pc in w.pieces:
        if pc.pts:
            sh.poly(pc.pts, 'frame', True, pc.kind)
        else:
            sh.rect(pc.x, pc.z, pc.w, pc.h, 'frame', pc.kind)
    for x1, z1, x2, z2 in w.braces:
        sh.line(x1, z1, x2, z2, 'hidden')
    last = -1e9
    for l in w.stud_lefts:
        if (l - last) / S >= 2.7:
            sh.text(l + w.t / 2.0, -1.5 * S, str(int(round(l))), h=1.8, layer='dim',
                    ha='right', va='center', rot=90)
            last = l
    off = -12
    es = []
    for o in w.openings:
        es += [o['x0'], o['x0'] + o['w']]
        cx = o['x0'] + o['w'] / 2.0
        cz = o['sill'] + o['h'] / 2.0
        sh.text(cx, cz + 2.5 * S, o['name'], h=2.8, layer='open')
        sh.text(cx, cz - 2.5 * S, '%d×%d' % (o['w'], o['h']), h=2.2, layer='open')
    if es:
        sh.chain([0, w.length] + es, 0, off)
        off -= 8
    sh.dim(0, 0, w.length, 0, off)
    sh.dim(0, 0, 0, h0, 9)
    zs = [0, h1]
    for o in w.openings:
        zs += [o['sill'], o['sill'] + o['h']]
    if len(set(zs)) > 2 or w.sloped:
        sh.chain(zs, w.length, -9, axis='y')
    y = (off - 12) * S
    order = ['Стойка', 'Стойка проёма (подпорка)', 'Короткая стойка', 'Перемычка проёма',
             'Перемычка окна плашмя (на уголках)', 'Опорная доска балок над проёмом (плашмя)',
             'Подоконная доска каркаса', 'Брусок-подкладка под подоконную доску',
             'Ригель врезной под балки перекрытия', 'Нижняя обвязка стены', 'Верхняя обвязка стены']
    mem = sorted(w.members, key=lambda m: (order.index(m[0]) if m[0] in order else 99, -m[2]))
    lines = []
    if w.sloped:
        # стойки под скат: одной строкой все длины, остальное — как обычно
        studs = sorted([m for m in mem if m[0] == 'Стойка'], key=lambda m: m[2])
        if studs:
            sec = studs[0][1]
            txt = ', '.join('%d' % m[2] + ('×%d' % m[3] if m[3] > 1 else '') for m in studs)
            n_all = sum(m[3] for m in studs)
            chunks, cur = [], ''
            for part in txt.split(', '):
                if len(cur) + len(part) > 78:
                    chunks.append(cur)
                    cur = part
                else:
                    cur = (cur + ', ' + part) if cur else part
            chunks.append(cur)
            lines.append('Стойка %s — %d шт, длины, мм:' % (sec_str(sec[1], sec[2]), n_all))
            lines += ['   ' + c for c in chunks]
        mem = [m for m in mem if m[0] != 'Стойка']
    sh.text(0, y, 'Элементы стены:', h=2.4, ha='left')
    for i, ln_ in enumerate(lines):
        sh.text(0, y - (i + 1) * 4.2 * S, ln_, h=2.1, ha='left')
    y -= len(lines) * 4.2 * S
    half = (len(mem) + 1) // 2
    for i, (name, sec, ln, q) in enumerate(mem):
        col = 0 if i < half else 1
        row = i if i < half else i - half
        sh.text(col * max(w.length / 2.0, 95 * S), y - (row + 1) * 4.2 * S,
                '%s %s, L=%d — %d шт' % (name, sec_str(sec[1], sec[2]), ln, q * sec[0]),
                h=2.1, ha='left')
    return sh


def sheet_ceiling(M, S):
    p = M.p
    if M.rx:
        L, W, cb = M.L, M.W, M.cb
        sh = Sheet('План балок перекрытия', S, notes=[
            'Балки перекрытия %s, шаг %d мм по осям (в свету %d), идут вдоль ската кровли.'
            % (sec_str(M.cb, M.ch), p['ceiling']['step'], p['ceiling']['step'] - M.cb),
            ('Балки лежат на опорах: двойная обвязка стены З, несущая перегородка, ригель %s, врезанный в стойки стены В на %d мм.'
             % (sec_str(M.ribbon['b'], M.ribbon['h']), M.ribbon['notch'])) if getattr(M, 'ribbon', None) else
            'Опоры: верхняя обвязка стены З, несущая перегородка, ригель на стойках высокой стены В.',
            ('Над проёмами стены В — опорная доска плашмя. Уголки только фиксируют балку от сдвига. Длина балок %d мм — %d шт.'
             % (round(M.cbeam_len), len(M.cjoists_x))) if getattr(M, 'ribbon', None) else 'Стропила ставятся рядом с балками.',
            'Крайние балки стоят внутри помещения вплотную к стойкам стен Ю и С и пришиваются к каждой стойке гвоздями 3,5×90.'
            if getattr(M, 'ribbon', None) else 'Крайние балки лежат на стенах Ю и С.',
            'Низ балок на отметке +%s (верх стены З). Стропила ставятся рядом с балками.' % fmt_num(M.H / 1000.0, 3),
        ])
        sh.rect(0, 0, L, W, 'hidden')
        sh.rect(M.d, M.d, L - 2 * M.d, W - 2 * M.d, 'hidden')
        if M.T > 0:
            sh.rect(L, 0, M.T, W, 'hidden')
        for q in M.parts:
            if q['axis'] == 'y':
                sh.rect(q['at'] - M.pd / 2.0, q['a'], M.pd, q['b'] - q['a'], 'hidden')
        rib = getattr(M, 'ribbon', None)
        for y in M.cjoists_x:
            sh.rect(0, y - cb / 2.0, getattr(M, 'cbeam_len', L - M.d), cb, 'thin', 'joist')
        if rib:
            xr0 = L - M.d - rib['b'] + rib['notch']
            wE = M.walls['E']
            for a, b in wE.ribbon:
                sh.rect(xr0, wE.start + a, rib['b'], b - a, 'frame', 'beam')
            for o in wE.openings:
                if 'rib_z' in o:
                    sh.rect(xr0, wE.start + o['x0'] - wE.t, M.d, o['w'] + 2 * wE.t, 'frame', 'sill')
            sh.text(xr0 - 3.5 * S, W / 2.0, 'ригель врезной (стена В)', h=1.9, rot=90)
            sh.chain([0] + [y - cb / 2.0 for y in M.cjoists_x] + [W], 0, 9, axis='y', h=1.9)
        else:
            sh.rect(L - M.d - cb, M.d, cb, W - 2 * M.d, 'frame', 'beam')
            sh.chain([0] + list(M.cjoists_x[1:-1]) + [W], 0, 9, axis='y', h=1.9)
        sh.dim(0, 0, 0, W, 17)
        sh.dim(0, W, L, W, 9)
        if M.chimney:
            sh.circle(M.stove['x'], M.stove['y'], 250, 'equip')
            sh.text(M.stove['x'], M.stove['y'], 'ППУ', h=1.8, layer='equip')
        return sh
    sh = Sheet('План балок перекрытия', S, notes=[
        'Балки перекрытия %s, шаг %d мм, опираются на верхнюю обвязку стен Ю и С.'
        % (sec_str(M.cb, M.ch), p['ceiling']['step']),
        'Балки ставить над стойками стен (соосно).',
    ])
    L, W, Lt = M.L, M.W, M.Lt
    sh.rect(0, 0, L, W, 'hidden')
    sh.rect(M.d, M.d, L - 2 * M.d, W - 2 * M.d, 'hidden')
    if M.T > 0:
        sh.rect(L, 0, M.T, W, 'hidden')
    for x in M.cjoists_x:
        sh.rect(x - M.cb / 2.0, 0, M.cb, W, 'thin', 'joist')
    last = M.cjoists_x[-1] + M.cb / 2.0
    sh.chain([0] + list(M.cjoists_x[1:-1]) + [last], W, 9, h=1.9)
    sh.dim(0, W, last, W, 17)
    sh.dim(0, 0, 0, W, 9)
    if M.chimney:
        sh.circle(M.stove['x'], M.stove['y'], 250, 'equip')
        sh.text(M.stove['x'], M.stove['y'], 'ППУ', h=1.8, layer='equip')
    return sh


def _sheet_rafters_x(M, S):
    R, tr = M.roof, M.terr_roof
    eo, eh, og, rb = R['eo'], R['eo_hi'], R['og'], R['rb']
    L, Lt, W = M.L, M.Lt, M.W
    notes = [
        'Стропила %s, шаг %d мм, длина %d мм — %d шт.' % (sec_str(rb, R['rh']), R['step'], math.ceil(R['raf_len']), R['n_raf']),
        ('Уклон %s° (%d мм на 1 м). Свесы: нижний %d, верхний %d, боковые %d мм.' % (
            fmt_num(R['pitch'], 1), round(math.tan(R['a']) * 1000), eo, eh, og)) if og > 0 else
        ('Уклон %s° (%d мм на 1 м). Свесы только на З (%d мм) и В (%d мм); на Ю и С свесов нет — кровля вровень со стеной.' % (
            fmt_num(R['pitch'], 1), round(math.tan(R['a']) * 1000), eo, eh)),
        'Скат понижается к стене З (слева на плане); высокая сторона — стена В (вход).',
    ] + ([] if og > 0 else [
        'Торцы Ю и С: обрешётка и профнастил выпущены на %d мм за каркас (толщина фасада), снизу ветровая доска 25×150, сверху торцевая (ветровая) планка.'
        % R.get('rake_cover', 50)]) + [
        'Площадь кровли %s м²%s.' % (fmt_num(R['area']), ' вместе с навесом террасы' if tr else ''),
    ]
    if tr:
        notes.append('Навес террасы: стропила %s, длина %d мм — %d шт; верх у стены на %d мм ниже основных стропил.' % (
            sec_str(tr['rb'], tr['rh']), math.ceil(tr['raf_len']), tr['n'], round(R['z_bot'](L) - tr['zw'])))
    sh = Sheet('План стропил', S, notes=notes)
    sh.rect(0, 0, Lt, W, 'hidden')
    if tr:
        sh.rect(L, -og, M.T + tr['eo'], W + 2 * og, 'roof')
        for y in tr['ys']:
            sh.rect(L, y - tr['rb'] / 2.0, M.T + tr['eo'], tr['rb'], 'thin', 'roof')
        sh.text(L + (M.T + tr['eo']) / 2.0, W / 2.0, 'навес террасы', h=2.2, rot=90)
    sh.rect(-eo, -og, L + eo + eh, W + 2 * og, 'roof')
    for y in R['xs']:
        sh.rect(-eo, y - rb / 2.0, L + eo + eh, rb, 'thin', 'roof')
    for s in R.get('supports', [])[1:-1]:
        sh.line(s, 0, s, W, 'hidden')
    sh.text(-eo + 4 * S, W / 2.0, 'низ ската', h=2.2, rot=90)
    sh.text(L + eh - 4 * S, W / 2.0, 'верх ската', h=2.2, rot=90)
    if M.chimney:
        sh.circle(M.stove['x'], M.stove['y'], 150, 'equip')
        sh.text(M.stove['x'], M.stove['y'] - 150 - 2.5 * S, 'труба', h=1.8, layer='equip')
    sh.chain(sorted(set([-og, 0] + [y for y in R['xs'][1:-1] if 0 < y < W] + [W, W + og])), -eo, 9, axis='y', h=1.9)
    sh.dim(-eo, -og, -eo, W + og, 17)
    xsd = [-eo, 0, L, L + eh] + ([Lt, Lt + tr['eo']] if tr else [])
    sh.chain(xsd, W + og, 9)
    return sh


def sheet_rafters(M, S):
    if M.rx:
        return _sheet_rafters_x(M, S)
    R = M.roof
    eo, og, rb = R['eo'], R['og'], R['rb']
    Lt, W = M.Lt, M.W
    gable = R['type'] == 'gable'
    notes = [
        'Стропила %s, шаг %d мм, длина %d мм — %d шт.' % (sec_str(rb, R['rh']), R['step'], math.ceil(R['raf_len']), R['n_raf']),
        'Уклон %s°. Свесы: карнизный %d мм, фронтонный %d мм.' % (fmt_num(R['pitch'], 0), eo, og),
        'Площадь кровли %s м².' % fmt_num(R['area']),
    ]
    if gable:
        notes.append('Конёк вдоль длинной стороны. Коньковая доска 50×200.')
    else:
        notes.append('Скат понижается к стене Ю (низ плана), подстропильная стенка — над стеной С.')
    sh = Sheet('План стропил', S, notes=notes)
    sh.rect(0, 0, Lt, W, 'hidden')
    sh.rect(-og, -eo, Lt + 2 * og, W + 2 * eo, 'roof')
    for x in R['xs']:
        sh.rect(x - rb / 2.0, -eo, rb, W + 2 * eo, 'thin', 'roof')
    if gable:
        sh.rect(-og, W / 2.0 - 25, Lt + 2 * og, 50, 'frame', 'beam')
        sh.text(Lt / 2.0, W / 2.0 + 4 * S, 'конёк', h=2.2)
    else:
        sh.text(Lt / 2.0, -eo + 4 * S, 'низ ската (водосток)', h=2.2)
        sh.text(Lt / 2.0, W + eo - 4 * S, 'верх ската', h=2.2)
    if M.chimney:
        sh.circle(M.stove['x'], M.stove['y'], 150, 'equip')
        sh.text(M.stove['x'], M.stove['y'] - 150 - 2.5 * S, 'труба', h=1.8, layer='equip')
    sh.chain([-og, 0] + [x for x in R['xs'][1:-1] if 0 < x < Lt] + [Lt, Lt + og], W + eo, 9, h=1.9)
    sh.dim(-og, W + eo, Lt + og, W + eo, 17)
    ys = [-eo, 0, W, W + eo] + ([W / 2.0] if gable else [])
    sh.chain(ys, -og, 9, axis='y')
    sh.dim(-og, -eo, -og, W + eo, 17)
    return sh


def _sheet_section_x(M, S):
    """Разрез вдоль ската (для односкатной кровли с высокой стеной В)."""
    p, R, tr = M.p, M.roof, M.terr_roof
    f = p['foundation']
    L, Lt, T, H, d, t = M.L, M.Lt, M.T, M.H, M.d, M.t
    head, pdia = f['head_above_ground'], f['pile_d']
    fb = M.fb
    zg = -(fb + head)
    eo, eh = R['eo'], R['eo_hi']
    zb, zt = R['z_bot'], R['z_top']
    He = M.walls['E'].H
    n, b, h = M.gsec
    gname = ('%d×' % n if n > 1 else '') + sec_str(b, h)
    notes = [
        'Отметка 0,000 — верх лаг пола (низ нижней обвязки стен). Разрез вдоль ската, вид с юга.',
        'Сваи Ø%d×%d, оголовки %s; обвязка %s.' % (pdia, f['pile_len'], f['cap'], gname),
        'Лаги пола %s шаг %d; стойки стен %s шаг %d.' % (sec_str(M.jb, M.jh), p['floor']['step'], sec_str(t, d), p['walls']['step']),
        'Балки перекрытия %s шаг %d; стропила %s шаг %d, L=%d.' % (
            sec_str(M.cb, M.ch), p['ceiling']['step'], sec_str(R['rb'], R['rh']), R['step'], math.ceil(R['raf_len'])),
        'Утепление: пол %d, стены %d, потолок %d мм. Чердак холодный, вентилируемый.' % (
            p['floor']['insulation'], p['walls']['insulation'], p['ceiling']['insulation']),
    ]
    if M.clear:
        rt = getattr(M, 'rot', None)
        dz = (rt['top'] - M.floor_bu) if rt else 0
        notes.append('Чистовая высота помещений %d мм (от чистого пола до подшивки потолка)%s.' % (
            M.clear, '; %s — %d мм (пол выше на %d мм)' % (rt['room'].lower(), M.clear - dz, dz) if dz > 0.5 else ''))
    sh = Sheet('Разрез 1–1 (вдоль ската)', S, notes=notes)
    xr = Lt + (tr['eo'] if tr else 0) if T > 0 else L + eh
    sh.line(-eo - 900, zg, xr + 900, zg, 'ground')
    for x in M.cols:
        sh.rect(x - pdia / 2.0, zg - 700, pdia, 700 + head - 10, 'pile', 'pile')
        sh.rect(x - 125, -fb - 10, 250, 10, 'pile', 'metal')
    sh.rect(getattr(M, 'gx0', 0), -fb, Lt - getattr(M, 'gx0', 0), M.gh, 'frame', 'beam')
    for x in M.joists_x:
        sh.rect(x - M.jb / 2.0, -M.jh, M.jb, M.jh, 'thin', 'joist')
    terr = getattr(M, 'terr', None)
    if terr:
        for x in terr['xs']:
            sh.rect(x - M.jb / 2.0, -M.jh + terr['rise'], M.jb, M.jh, 'thin', 'joist')
        if terr.get('dir') == 'x':
            tz = -M.jh + terr['rise']
            sh.rect(terr['x0'], tz, terr['x1'] - terr['x0'], M.jh, 'thin', 'joist')
            sh.rect(terr['x0'], tz - terr['led_h'], terr['led_b'], terr['led_h'], 'thin', 'king')
            sh.rect(terr['x1'] - terr['led_b'], tz - terr['led_h'], terr['led_b'], terr['led_h'], 'thin', 'king')
    rot = getattr(M, 'rot', None)
    if rot:
        rz = rot['rise']
        lb_, lh_ = rot['led_b'], rot['led_h']
        sh.rect(rot['x0'], -M.jh + rz, rot['x1'] - rot['x0'], M.jh, 'thin', 'joist')
        sh.rect(rot['bay'][0], -M.jh + rz - lh_, lb_, lh_, 'thin', 'king')
        sh.rect(rot['bay'][1] - lb_, -M.jh + rz - lh_, lb_, lh_, 'thin', 'king')
        for c in M.cross:
            sh.rect(c['a'], -fb, c['b'] - c['a'], M.gh, 'frame', 'beam')
        sh.rect(rot['x0'], rz + rot['kb'], rot['x1'] - rot['x0'], rot['bt'], 'thin', 'deck')
    sh.line(0, 0, Lt, 0, 'thin')
    sh.rect(0, 0, d, H, 'frame', 'reg')
    for z in (t, H - 2 * t, H - t):
        sh.line(0, z, d, z, 'thin')
    sh.rect(L - d, 0, d, He, 'frame', 'reg')
    for z in (t, He - 2 * t, He - t):
        sh.line(L - d, z, L, z, 'thin')
    for q in M.parts:
        if q['axis'] == 'y':
            sh.rect(q['at'] - M.pd / 2.0, 0, M.pd, H, 'thin', 'reg')
            if q['at'] in R.get('supports', []):
                sh.rect(q['at'] - M.pt / 2.0, H, M.pt, zb(q['at']) - H, 'thin', 'reg')
    rib = getattr(M, 'ribbon', None)
    sh.rect(0, H, getattr(M, 'cbeam_len', L - d), M.ch, 'frame', 'joist')
    if rib:
        sh.rect(L - d - rib['b'] + rib['notch'], H - rib['h'], rib['b'], rib['h'], 'frame', 'beam')
    sh.poly([(-eo, zb(-eo)), (L + eh, zb(L + eh)), (L + eh, zt(L + eh)), (-eo, zt(-eo))], 'roof', True, 'roof')
    sh.dim(-eo, zt(-eo), L + eh, zt(L + eh), 7, text='L=%d' % math.ceil(R['raf_len']))
    sh.text(-eo + 8 * S, zb(-eo) - 5 * S, '%s°' % fmt_num(R['pitch'], 1), h=2.6, layer='roof')
    if T > 0 and tr:
        pb, bh = M.post_b, M.tbeam_h
        ztt = tr['z_top']
        x1 = Lt + tr['eo']
        sh.rect(Lt - pb, 0, pb, tr['post_h'], 'frame', 'beam')
        sh.rect(Lt - pb, tr['post_h'], pb, bh, 'frame', 'beam')
        sh.poly([(L, ztt(L) - tr['rv']), (x1, ztt(x1) - tr['rv']), (x1, ztt(x1)), (L, ztt(L))], 'roof', True, 'roof')
        sh.text(L + T / 2.0, tr['post_h'] / 2.0, 'терраса', h=2.4)
    if M.stove and M.chimney:
        sx = M.stove['x']
        a = M.stove['size'][0]
        sh.rect(sx - a / 2.0, 0, a, M.stove['height'], 'equip', 'stove')
        sh.rect(sx - 60, M.stove['height'], 120, M.chimney['top'] - M.stove['height'], 'equip', 'metal')
    if M.clear:
        fbu = M.floor_bu
        xc = d + 0.7 * (L - 2 * d)
        if M.stove and abs(xc - M.stove['x']) < 500:
            xc = d + 0.3 * (L - 2 * d)
        z0c, cl = fbu, M.clear
        rot = getattr(M, 'rot', None)
        if rot and rot['x0'] <= xc <= rot['x1'] and rot.get('top', fbu) > fbu:
            z0c, cl = rot['top'], M.clear - (rot['top'] - fbu)
        sh.dim(xc, z0c, xc, z0c + cl, 0.01, text='%d чист.' % cl, h=2.0)
    xm = xr + 250
    ztop = zt(L + eh)
    for z in (zg, -fb, 0, H, He, ztop):
        sh.level(xm, z)
    sh.chain([zg, -fb, 0, H, zt(-eo)], -eo - 250, 9, axis='y')
    sh.dim(-eo - 250, zg, -eo - 250, ztop, 17)
    zbm = zg - 700
    sh.chain([0] + list(M.cols) + [Lt], zbm, -9)
    sh.chain([-eo, 0, L] + ([Lt] if T > 0 else []) + [xr], zbm, -17)
    return sh


def sheet_section(M, S):
    if M.rx:
        return _sheet_section_x(M, S)
    p, R = M.p, M.roof
    f = p['foundation']
    W, H, d, t = M.W, M.H, M.d, M.t
    head, pdia = f['head_above_ground'], f['pile_d']
    fb = M.fb
    zg = -(fb + head)
    eo = R['eo']
    zb, zt = R['z_bot'], R['z_top']
    gable = R['type'] == 'gable'
    n, b, h = M.gsec
    gname = ('%d×' % n if n > 1 else '') + sec_str(b, h)
    sh = Sheet('Разрез 1–1 (поперечный)', S, notes=[
        'Отметка 0,000 — верх лаг пола (низ нижней обвязки стен).',
        'Сваи Ø%d×%d, оголовки %s; обвязка %s.' % (pdia, f['pile_len'], f['cap'], gname),
        'Лаги пола %s шаг %d; стойки стен %s шаг %d.' % (sec_str(M.jb, M.jh), p['floor']['step'], sec_str(t, d), p['walls']['step']),
        'Балки перекрытия %s шаг %d; стропила %s шаг %d, L=%d.' % (
            sec_str(M.cb, M.ch), p['ceiling']['step'], sec_str(R['rb'], R['rh']), R['step'], math.ceil(R['raf_len'])),
        'Утепление: пол %d, стены %d, потолок %d мм. Чердак холодный, вентилируемый.' % (
            p['floor']['insulation'], p['walls']['insulation'], p['ceiling']['insulation']),
    ])
    sh.line(-eo - 900, zg, W + eo + 900, zg, 'ground')
    for y in M.rows:
        sh.rect(y - pdia / 2.0, zg - 700, pdia, 700 + head - 10, 'pile', 'pile')
        sh.rect(y - 125, -fb - 10, 250, 10, 'pile', 'metal')
        sh.rect(y - M.gb / 2.0, -fb, M.gb, M.gh, 'frame', 'beam')
    sh.rect(0, -M.jh, W, M.jh, 'frame', 'joist')
    if getattr(M, 'flush', False):          # лаги в уровне обвязки: балки рядов режут лагу на отрезки
        for y in M.rows:
            sh.rect(y - M.gb / 2.0, -fb, M.gb, M.gh, 'frame', 'beam')
    for y0 in (0, W - d):
        sh.rect(y0, 0, d, H, 'frame', 'reg')
        for z in (t, H - 2 * t, H - t):
            sh.line(y0, z, y0 + d, z, 'thin')
    sh.rect(0, H, W, M.ch, 'frame', 'joist')
    if gable:
        sh.poly([(-eo, zb(-eo)), (W / 2.0, zb(W / 2.0)), (W / 2.0, zt(W / 2.0)), (-eo, zt(-eo))], 'roof', True, 'roof')
        sh.poly([(W + eo, zb(W + eo)), (W / 2.0, zb(W / 2.0)), (W / 2.0, zt(W / 2.0)), (W + eo, zt(W + eo))], 'roof', True, 'roof')
        sh.rect(W / 2.0 - 25, zt(W / 2.0) - 200, 50, 200, 'frame', 'beam')
        zr = R['Zb'] + R['rise'] * 0.6
        yk = (zr - R['Zb']) / math.tan(R['a'])
        sh.rect(yk, zr, W - 2 * yk, 100, 'thin', 'joist')
        sh.dim(-eo, zt(-eo), W / 2.0, zt(W / 2.0), 7, text='L=%d' % math.ceil(R['raf_len']))
    else:
        sh.poly([(-eo, zb(-eo)), (W + eo, zb(W + eo)), (W + eo, zt(W + eo)), (-eo, zt(-eo))], 'roof', True, 'roof')
        sh.poly([(W - M.pd, R['Zb']), (W, R['Zb']), (W, zb(W)), (W - M.pd, zb(W - M.pd))], 'frame', True, 'reg')
        sh.dim(-eo, zt(-eo), W + eo, zt(W + eo), 7, text='L=%d' % math.ceil(R['raf_len']))
    sh.text(-eo + 6 * S, zb(-eo) - 5 * S, '%s°' % fmt_num(R['pitch'], 0), h=2.6, layer='roof')
    xm = W + eo + 250
    ztop = R['ridge_z'] if gable else zt(W + eo)
    sh.level(xm, zg)
    sh.level(xm, -fb)
    sh.level(xm, 0)
    sh.level(xm, H)
    sh.level(xm, ztop)
    sh.chain([zg, -fb, 0, H, R['Zb'], ztop], -eo - 250, 9, axis='y')
    sh.dim(-eo - 250, zg, -eo - 250, ztop, 17)
    zbm = zg - 700
    sh.chain([0] + list(M.rows) + [W], zbm, -9)
    sh.chain([-eo, 0, W, W + eo], zbm, -17)
    return sh


def _facade_long(sh, M, ox, mirror, wid, title):
    p, R = M.p, M.roof
    f = p['foundation']
    L, Lt, W, H = M.L, M.Lt, M.W, M.H
    fb = M.fb
    zg = -(fb + f['head_above_ground'])
    og, eo = R['og'], R['eo']
    zt, zb = R['z_top'], R['z_bot']
    S = sh.S

    def X(x, w=0.0):
        return ox + ((Lt - x - w) if mirror else x)

    sh.line(X(-og - 500, Lt + 2 * og + 1000), zg, X(-og - 500, Lt + 2 * og + 1000) + Lt + 2 * og + 1000, zg, 'ground')
    for x in M.cols:
        sh.rect(X(x - f['pile_d'] / 2.0, f['pile_d']), zg, f['pile_d'], f['head_above_ground'], 'pile', 'pile')
    sh.rect(X(0, L), -fb, L, R['Zb'] + fb, 'frame', 'facade')
    sh.line(X(0, L), 0, X(0, L) + L, 0, 'thin')
    if M.T > 0:
        pb, bh = M.post_b, M.tbeam_h
        sh.rect(X(L, M.T), -fb, M.T, fb, 'frame', 'deck')
        sh.rect(X(Lt - pb, pb), 0, pb, H - bh, 'frame', 'beam')
        sh.rect(X(L, M.T), H - bh, M.T, bh, 'frame', 'beam')
    for o in M.walls[wid].openings:
        fill = 'glass' if o['type'] == 'window' else 'light'
        x0 = X(o['pos'], o['w'])
        sh.rect(x0, o['sill'], o['w'], o['h'], 'open', fill)
        if o['type'] == 'window':
            sh.line(x0 + o['w'] / 2.0, o['sill'], x0 + o['w'] / 2.0, o['sill'] + o['h'], 'open')
        sh.text(x0 + o['w'] / 2.0, o['sill'] + o['h'] + 2.2 * S, o['name'], h=1.9, layer='open')
    if M.chimney:
        sy = M.stove['y']
        sh.rect(X(M.stove['x'] - 100, 200), zt(sy) - 50, 200, M.chimney['top'] - zt(sy) + 50, 'equip', 'metal')
    rx = X(-og, Lt + 2 * og)
    if R['type'] == 'gable':
        z0 = zb(-eo)
        sh.rect(rx, z0, Lt + 2 * og, R['ridge_z'] - z0, 'roof', 'roof')
    elif wid == 'S':
        z0 = zb(-eo)
        sh.rect(rx, z0, Lt + 2 * og, zt(W + eo) - z0, 'roof', 'roof')
    else:
        sh.rect(X(0, Lt), R['Zb'], Lt, zb(W) - R['Zb'], 'frame', 'facade')
        sh.rect(rx, zb(W + eo), Lt + 2 * og, zt(W + eo) - zb(W + eo), 'roof', 'roof')
    sh.text(ox + Lt / 2.0, zg - 6 * S, title, h=3.0)


def _facade_side(sh, M, ox, mirror, wid, title):
    p, R = M.p, M.roof
    f = p['foundation']
    W, H = M.W, M.H
    fb = M.fb
    zg = -(fb + f['head_above_ground'])
    eo = R['eo']
    zt, zb = R['z_top'], R['z_bot']
    S = sh.S

    def Y(y, w=0.0):
        return ox + ((W - y - w) if mirror else y)

    def P(pts):
        return [(Y(y), z) for y, z in pts]

    sh.line(Y(-eo - 500, W + 2 * eo + 1000), zg, Y(-eo - 500, W + 2 * eo + 1000) + W + 2 * eo + 1000, zg, 'ground')
    for y in M.rows:
        sh.rect(Y(y - f['pile_d'] / 2.0, f['pile_d']), zg, f['pile_d'], f['head_above_ground'], 'pile', 'pile')
    if R['type'] == 'gable':
        wall = [(0, -fb), (W, -fb), (W, zb(W)), (W / 2.0, zb(W / 2.0)), (0, zb(0))]
        band = [(-eo, zt(-eo)), (W / 2.0, zt(W / 2.0)), (W + eo, zt(W + eo)),
                (W + eo, zb(W + eo)), (W / 2.0, zb(W / 2.0)), (-eo, zb(-eo))]
    else:
        wall = [(0, -fb), (W, -fb), (W, zb(W)), (0, zb(0))]
        band = [(-eo, zt(-eo)), (W + eo, zt(W + eo)), (W + eo, zb(W + eo)), (-eo, zb(-eo))]
    sh.poly(P(wall), 'frame', True, 'facade')
    sh.line(Y(0), 0, Y(W), 0, 'thin')
    sh.line(Y(0), R['Zb'], Y(W), R['Zb'], 'thin')
    for o in M.walls[wid].openings:
        fill = 'glass' if o['type'] == 'window' else 'light'
        y0 = Y(o['pos'], o['w'])
        sh.rect(y0, o['sill'], o['w'], o['h'], 'open', fill)
        if o['type'] == 'window':
            sh.line(y0 + o['w'] / 2.0, o['sill'], y0 + o['w'] / 2.0, o['sill'] + o['h'], 'open')
        sh.text(y0 + o['w'] / 2.0, o['sill'] + o['h'] + 2.2 * S, o['name'], h=1.9, layer='open')
    if M.T > 0 and wid == 'E':
        pb, bh = M.post_b, M.tbeam_h
        sh.rect(Y(0, W), -fb, W, fb, 'frame', 'deck')
        for px, py in M.terrace_posts:
            sh.rect(Y(py - pb / 2.0, pb), 0, pb, H - bh, 'frame', 'beam')
        sh.rect(Y(0, W), H - bh, W, bh, 'frame', 'beam')
    if M.chimney:
        sy = M.stove['y']
        sh.rect(Y(sy - 100, 200), zt(sy) - 50, 200, M.chimney['top'] - zt(sy) + 50, 'equip', 'metal')
    sh.poly(P(band), 'roof', True, 'roof')
    sh.text(ox + W / 2.0, zg - 6 * S, title, h=3.0)


def _openings_on(sh, M, wid, place):
    S = sh.S
    for o in M.walls[wid].openings:
        fill = 'glass' if o['type'] == 'window' else 'light'
        x0 = place(o['pos'], o['w'])
        sh.rect(x0, o['sill'], o['w'], o['h'], 'open', fill)
        if o['type'] == 'window' and o['w'] >= 900:
            sh.line(x0 + o['w'] / 2.0, o['sill'], x0 + o['w'] / 2.0, o['sill'] + o['h'], 'open')
        sh.text(x0 + o['w'] / 2.0, o['sill'] + o['h'] + 2.2 * S, o['name'], h=1.9, layer='open')


def _facade_long_x(sh, M, ox, mirror, wid, title):
    """Боковой фасад (Ю или С) при скате вдоль X: стена-трапеция и навес террасы в профиль."""
    R, tr = M.roof, M.terr_roof
    f = M.p['foundation']
    L, Lt, T = M.L, M.Lt, M.T
    fb = M.fb
    zg = -(fb + f['head_above_ground'])
    eo, eh = R['eo'], R['eo_hi']
    zt, zb = R['z_top'], R['z_bot']
    S = sh.S
    x_hi = Lt + (tr['eo'] if tr else 0) if T > 0 else L + eh
    span = x_hi + eo

    def X(x, w=0.0):
        return ox + ((x_hi - x - w) if mirror else (x + eo))

    def P(pts):
        return [(X(x), z) for x, z in pts]

    sh.line(ox - 500, zg, ox + span + 500, zg, 'ground')
    for x in M.cols:
        sh.rect(X(x - f['pile_d'] / 2.0, f['pile_d']), zg, f['pile_d'], f['head_above_ground'], 'pile', 'pile')
    sh.poly(P([(0, -fb), (L, -fb), (L, zb(L)), (0, zb(0))]), 'frame', True, 'facade')
    sh.line(X(0), 0, X(L), 0, 'thin')
    if T > 0 and tr:
        pb, bh = M.post_b, M.tbeam_h
        ztt = tr['z_top']
        x1 = Lt + tr['eo']
        sh.rect(X(L, T), -fb, T, fb, 'frame', 'deck')
        sh.rect(X(Lt - pb, pb), 0, pb, tr['post_h'], 'frame', 'beam')
        sh.rect(X(Lt - pb, pb), tr['post_h'], pb, bh, 'frame', 'beam')
        sh.poly(P([(L, ztt(L) - tr['rv']), (x1, ztt(x1) - tr['rv']), (x1, ztt(x1)), (L, ztt(L))]), 'roof', True, 'roof')
    _openings_on(sh, M, wid, X)
    if M.chimney:
        sx = M.stove['x']
        sh.rect(X(sx - 100, 200), zt(sx) - 30, 200, M.chimney['top'] - zt(sx) + 30, 'equip', 'metal')
    sh.poly(P([(-eo, zb(-eo)), (L + eh, zb(L + eh)), (L + eh, zt(L + eh)), (-eo, zt(-eo))]), 'roof', True, 'roof')
    sh.text(ox + span / 2.0, zg - 6 * S, title, h=3.0)
    return span


def _facade_side_x(sh, M, ox, mirror, wid, title):
    """Торцевой фасад при скате вдоль X: З — низкая стена, В — высокая стена с навесом террасы."""
    R, tr = M.roof, M.terr_roof
    f = M.p['foundation']
    L, W, H = M.L, M.W, M.H
    fb = M.fb
    zg = -(fb + f['head_above_ground'])
    eo, eh, og = R['eo'], R['eo_hi'], R['og']
    zt, zb = R['z_top'], R['z_bot']
    S = sh.S

    def Y(y, w=0.0):
        return ox + og + ((W - y - w) if mirror else y)

    sh.line(ox - 500, zg, ox + W + 2 * og + 500, zg, 'ground')
    for y in M.rows:
        sh.rect(Y(y - f['pile_d'] / 2.0, f['pile_d']), zg, f['pile_d'], f['head_above_ground'], 'pile', 'pile')
    ztop = zt(L + eh)
    if wid == 'W':
        sh.rect(Y(0, W), -fb, W, H + fb, 'frame', 'facade')
        sh.line(Y(0, W), 0, Y(0, W) + W, 0, 'thin')
        _openings_on(sh, M, wid, Y)
        if M.chimney and M.chimney['top'] > zt(M.stove['x']):
            sh.rect(Y(M.stove['y'] - 100, 200), zt(M.stove['x']), 200, M.chimney['top'] - zt(M.stove['x']),
                    'equip', 'metal')
        sh.rect(ox, zb(-eo), W + 2 * og, ztop - zb(-eo), 'roof', 'roof')
        if M.chimney and M.chimney['top'] > ztop:
            sh.rect(Y(M.stove['y'] - 100, 200), ztop, 200, M.chimney['top'] - ztop, 'equip', 'metal')
    else:
        He = M.walls['E'].H
        sh.rect(Y(0, W), -fb, W, He + fb, 'frame', 'facade')
        sh.line(Y(0, W), 0, Y(0, W) + W, 0, 'thin')
        _openings_on(sh, M, wid, Y)
        if M.chimney and M.chimney['top'] > ztop:
            sh.rect(Y(M.stove['y'] - 100, 200), ztop, 200, M.chimney['top'] - ztop, 'equip', 'metal')
        sh.rect(ox, zb(L + eh), W + 2 * og, ztop - zb(L + eh), 'roof', 'roof')
        if M.T > 0 and tr:
            pb, bh = M.post_b, M.tbeam_h
            x1 = M.Lt + tr['eo']
            z_low = tr['z_top'](x1) - tr['rv']
            sh.rect(Y(0, W), -fb, W, fb, 'frame', 'deck')
            sh.rect(ox, z_low, W + 2 * og, tr['zw'] - z_low, 'roof', 'roof')
            for px, py in M.terrace_posts:
                sh.rect(Y(py - pb / 2.0, pb), 0, pb, tr['post_h'], 'frame', 'beam')
            sh.rect(Y(0, W), tr['post_h'], W, bh, 'frame', 'beam')
    sh.text(ox + og + W / 2.0, zg - 6 * S, title, h=3.0)


def sheet_facades_long(M, S):
    R = M.roof
    sh = Sheet('Фасады Ю и С', S, notes=[
        'Фасады показаны схематично: габариты, проёмы, кровля, дымоход.',
        'Отделка фасада: %s.' % M.p['finish']['facade'],
    ])
    if M.rx:
        span = _facade_long_x(sh, M, 0.0, False, 'S', 'Фасад Ю')
        _facade_long_x(sh, M, span + 1000 + 25 * S, True, 'N', 'Фасад С')
        return sh
    w = M.Lt + 2 * R['og'] + 1000
    _facade_long(sh, M, 0.0, False, 'S', 'Фасад Ю')
    _facade_long(sh, M, w + 25 * S, True, 'N', 'Фасад С')
    return sh


def sheet_facades_side(M, S):
    R = M.roof
    notes = ['Фасады показаны схематично: габариты, проёмы, кровля, дымоход.']
    if M.chimney:
        notes.append('Верх дымохода %s м от пола: %s.' % (fmt_num(M.chimney['top'] / 1000.0, 2), M.chimney['rule']))
    sh = Sheet('Фасады З и В', S, notes=notes)
    if M.rx:
        w = M.W + 2 * R['og'] + 1000
        _facade_side_x(sh, M, 0.0, True, 'W', 'Фасад З (низкая сторона)')
        _facade_side_x(sh, M, w + 25 * S, False, 'E', 'Фасад В (вход)')
        return sh
    w = M.W + 2 * R['eo'] + 1000
    _facade_side(sh, M, 0.0, True, 'W', 'Фасад З')
    _facade_side(sh, M, w + 25 * S, False, 'E', 'Фасад В')
    return sh


def sheet_drain(M, S):
    """Схема узла проливного пола мокрых зон: уклон под настилом, контрлаги вдоль стока."""
    D = M.drain
    s = D['slope'] / 1000.0
    rise = D['rise']
    jb, jh = M.jb, M.jh
    step = float(M.p['floor']['step'])
    cbs = D['batten_step']
    along = D['along']
    topb = D['top'] - 28             # верх контрлаг (горизонт) над верхом лаг
    sh = Sheet('Узел проливного пола (мокрые зоны)', S, notes=[
        '1 — лага пола %s; 2 — клин-подкладка под ОСП, высота растёт от низкой стороны (уклон %g мм/м); 3 — ОСП 12 мм;'
        % (sec_str(jb, jh), D['slope']),
        '4 — рулонная гидроизоляция: сплошной водосборный слой, на стены заведён на %d мм под вагонку (узел — на листе узлов);' % D.get('upturn', 100),
        '5 — контрлага клиновидная вдоль стока (%s): низ по уклону, верх в горизонт; 6 — доска пола с зазором 6–8 мм;'
        % ('над лагами' if along else 'шаг %d мм' % cbs),
        '7 — водосбор у низкой стороны: жёлоб → воронка между лагами → выпуск; над ним съёмная доска для чистки.',
        'Контрлаги идут вдоль уклона и не перегораживают сток. Уклон: %s.' % D['dirs'],
        ('Чистый пол +%d мм от верха лаг во всех помещениях — без порога. ' % D['top'] if D['level'] else '')
        + 'Место выпуска — по объекту; до настила — контрольный пролив.',
    ])

    def mark(n, x, z, tx, tz):
        sh.line(x, z, tx, tz, 'thin')
        sh.circle(tx, tz, 2.3 * S, 'thin', 'light')
        sh.text(tx, tz, str(n), h=2.4)

    xg = 190.0                       # начало уклона (за зоной водосбора)
    xe = xg + 2 * step + 120         # конец фрагмента
    zo = lambda x: s * max(0.0, x - xg)      # низ ОСП
    ty = D['top'] + 16 * S
    yb = -jh - 9 * S

    sh.rect(-100, 0, 100, D['top'] + 190, 'frame', 'wall')
    sh.text(-50, D['top'] + 110, 'стена', h=2.0, rot=90)
    sh.line(0, 16, 0, 16 + D.get('upturn', 100), 'roof')
    if along:
        # --- А. разрез вдоль стока = вдоль лаги ---
        sh.rect(0, -jh, xe, jh, 'frame', 'joist')
        sh.poly([(xg, 0), (xe, 0), (xe, zo(xe))], 'thin', True, 'extra')
        sh.poly([(0, 0), (xg, 0), (xe, zo(xe)), (xe, zo(xe) + 12), (xg, 12), (0, 12)], 'frame', True, 'plate')
        sh.poly([(0, 12), (xg, 12), (xe, zo(xe) + 12), (xe, zo(xe) + 16), (xg, 16), (0, 16)], 'roof', True, 'metal')
        sh.poly([(45, 16), (165, 16), (125, -55), (125, -jh - 40), (85, -jh - 40), (85, -55)], 'equip', True, 'light')
        x0b = xg + 30
        sh.poly([(x0b, zo(x0b) + 16), (xe, zo(xe) + 16), (xe, topb), (x0b, topb)], 'frame', True, 'joist')
        title_a = 'А. Разрез вдоль стока (вдоль лаги), фрагмент у низкой стороны'
        m1 = (xg + 1.5 * step, -jh / 2.0)
        m2 = (xg + 1.9 * step, zo(xg + 1.9 * step) / 2.0)
        m7 = (105, -40)
    else:
        # --- А. разрез вдоль стока = поперёк лаг ---
        for x in (0.0, xg, xg + step, xg + 2 * step):
            sh.rect(x, -jh, jb, jh, 'frame', 'joist')
            if zo(x) > 0.5:
                sh.rect(x, 0, jb, zo(x), 'thin', 'extra')
        sh.poly([(jb + 12, 16), (jb + 12, -70), (xg - 12, -70), (xg - 12, 16)], 'equip', False)
        sh.poly([(xg, zo(xg)), (xe, zo(xe)), (xe, zo(xe) + 12), (xg, 12)], 'frame', True, 'plate')
        sh.poly([(xg, 12), (xe, zo(xe) + 12), (xe, zo(xe) + 16), (xg, 16)], 'roof', True, 'metal')
        sh.line(xg, 14, xg - 20, -30, 'roof')
        x0b = xg + 30
        sh.poly([(x0b, zo(x0b) + 16), (xe, zo(xe) + 16), (xe, topb), (x0b, topb)], 'frame', True, 'joist')
        sh.dim(xg + step, -jh, xg + 2 * step, -jh, -7)
        title_a = 'А. Разрез вдоль стока (поперёк лаг), фрагмент у жёлоба'
        m1 = (xg + step + jb / 2.0, -jh / 2.0)
        m2 = (xg + 2 * step + jb / 2.0, zo(xg + 2 * step) / 2.0)
        m7 = ((jb + xg) / 2.0, -40)
    x = x0b
    while x + 140 <= xe:
        sh.rect(x, topb, 140, 28, 'frame', 'deck')
        x += 147
    sh.rect(8, topb, x0b - 7 - 8, 28, 'hidden')
    sh.text((8 + x0b - 7) / 2.0, topb + 14, 'съёмная', h=1.6)
    sh.text(xg + 1.1 * step, -jh - 4.5 * S if along else -jh * 0.45, '← уклон %g мм/м, вода к низкой стороне' % D['slope'],
            h=2.2, layer='equip')
    sh.dim(xe, 0, xe, D['top'], -8, text='%d' % D['top'])
    mark(1, m1[0], m1[1], m1[0] + 14 * S, yb - 6 * S)
    mark(2, m2[0], m2[1], m2[0] + 14 * S, yb - 6 * S)
    mark(3, xg + 0.3 * step, zo(xg + 0.3 * step) + 6, xg + 0.3 * step, yb - 6 * S)
    mark(4, xg + 0.6 * step, zo(xg + 0.6 * step) + 14, xg + 0.6 * step, yb - 6 * S)
    mark(5, xg + 1.2 * step, (zo(xg + 1.2 * step) + 16 + topb) / 2.0, xg + 1.2 * step, ty)
    mark(6, x0b + 147 * 5 + 70, topb + 14, x0b + 147 * 5 + 70, ty)
    mark(7, m7[0], m7[1], m7[0], yb - 6 * S)
    sh.text(xe / 2.0, yb - 16 * S, title_a, h=3.0)

    # --- Б. разрез поперёк стока ---
    oz = yb - 30 * S - D['top'] - 12 * S       # отметка верха лаг второго вида
    hs = max(4.0, rise / 2.0)                   # подкладка в середине уклона
    zb = oz + hs + 16
    if along:
        wb = 2 * step + jb
        for k in range(3):
            sh.rect(k * step, oz - jh, jb, jh, 'frame', 'joist')
            sh.rect(k * step, oz, jb, hs, 'thin', 'extra')
            sh.rect(k * step, zb, jb, oz + topb - zb, 'frame', 'joist')
        sh.dim(0, oz - jh, step, oz - jh, -7)
        bx = [jb / 2.0 + k * step for k in range(3)]
        title_b = 'Б. Разрез поперёк стока (поперёк лаг)'
    else:
        wb = 2 * cbs + 200
        sh.rect(0, oz - jh, wb, jh, 'frame', 'joist')
        sh.rect(0, oz, wb, hs, 'thin', 'extra')
        for k in range(3):
            sh.rect(80 + k * cbs, zb, 40, oz + topb - zb, 'frame', 'joist')
        sh.dim(100, oz - jh, 100 + cbs, oz - jh, -7)
        bx = [100 + k * cbs for k in range(3)]
        title_b = 'Б. Разрез поперёк стока (вдоль лаги)'
    sh.rect(0, oz + hs, wb, 12, 'frame', 'plate')
    sh.rect(0, oz + hs + 12, wb, 4, 'roof', 'metal')
    sh.rect(0, oz + topb, wb, 28, 'frame', 'deck')
    for k in range(2):
        sh.text((bx[k] + bx[k + 1]) / 2.0, zb + (oz + topb - zb) / 2.0, 'сток воды', h=1.8, layer='equip')
    ty2 = oz + D['top'] + 12 * S
    mark(1, bx[2], oz - jh / 2.0, wb + 14 * S, oz - jh / 2.0)
    mark(2, bx[2] + 5, oz + hs / 2.0, wb + 22 * S, oz + hs / 2.0 + 6 * S)
    mark(5, bx[1], zb + (oz + topb - zb) / 2.0, bx[1], ty2)
    mark(6, (bx[1] + bx[2]) / 2.0 + 60, oz + topb + 14, (bx[1] + bx[2]) / 2.0 + 60, ty2)
    sh.text(wb / 2.0, oz - jh - 16 * S, title_b, h=3.0)
    return sh


def sheet_drain_gutter(M, S):
    """Проливной пол с жёлобом по оси мокрых комнат: два уклона поперёк лаг к трубе-жёлобу между парой лаг."""
    D, G = M.drain, M.gutter
    jb, jh, gb, gh, d, W = M.jb, M.jh, M.gb, M.gh, M.d, M.W
    rise, top = D['rise'], D['top']
    topb = top - 28
    xg, gap = G['x'], G['gap']
    pl, pr = G['pair']
    x0b, x1b = G['bay']
    gs = D.get('gutter_slope', 10)
    lw = 50.0                                   # опорная рейка у стены 25×50
    under = getattr(M, 'subfloor_under', False)
    SUP = G.get('sup') or dict(lo=dict(kind='lath', nfill=0, add=0.0, tb=jb), hi=dict(kind='lath', nfill=0, add=0.0, tb=jb))
    sl = SUP['lo']
    def _supt(s_, where):
        if s_['kind'] == 'boards' and not s_['nfill']:
            return '%s — доска %s к балке обвязки гвоздями 3,5×70 в 2 ряда через 300 мм, верх на %d мм выше балки' % (
                where, sec_str(jb, jh), rise)
        if s_['kind'] == 'boards':
            return '%s — %d доски %s к балке обвязки гвоздями 3,5×70 через 300 мм, крайняя выше на %d мм' % (
                where, s_['nfill'] + 1, sec_str(jb, jh), rise)
        return '%s — рейка 25×50 на выступе балки, гвозди сверху' % where
    sh = Sheet('Узел проливного пола: жёлоб по оси парной и душевой', S, notes=[
        '1 — лага пола %s; 2 — пара лаг с просветом %d мм под жёлоб; 4 — полоса ОСП 12 мм на средней лаге; 10 — подшивка 25 мм и утеплитель;'
        % (sec_str(jb, jh), gap),
        '3 — опора высокого края ОСП (+%d мм): %s;' % (rise, _supt(sl, 'у стены')),
        '     %s;' % _supt(SUP['hi'], 'у перегородки'),
        '5 — ОСП 12 мм, две плоскости с уклоном ≈ %g мм/м к жёлобу, у жёлоба лежит прямо на лагах;' % D['slope'],
        '6 — рулонная гидроизоляция: на стены заведена на %d мм, у жёлоба край опущен в прорезь на 30–40 мм;' % D.get('upturn', 100),
        '7 — жёлоб: труба ПП Ø110 с прорезью 20–25 мм по верху, на перфоленте через 500 мм, уклон %g мм/м; у ряда обвязки — отвод 87° вниз (фрагмент В);' % gs,
        '8 — контрлага клиновидная вдоль уклона, шаг %d мм: %d → %d мм; 9 — доска пола вдоль жёлоба, над ним съёмная. Чистый пол +%d. До настила — пролив.'
        % (D['batten_step'], D['cb_low'] - rise, D['cb_low'], top),
    ])

    def mark(n, x, z, tx, tz):
        sh.line(x, z, tx, tz, 'thin')
        sh.circle(tx, tz, 2.3 * S, 'thin', 'light')
        sh.text(tx, tz, str(n), h=2.4)

    # ---------------- А. разрез поперёк лаг: от наружной стены до жёлоба ----------------
    sup_x = G.get('sup_x') or (d + lw / 2.0, x1b - 25.0)
    xw = sup_x[0]
    xin = x0b + sl['add']                           # грань опорных досок: отсюда ячейка утеплителя
    xs_l, xs_r = xg - 15.0, xg + 15.0               # кромки ОСП у прорези
    xe = pr + jb / 2.0 + 115.0                      # правая граница фрагмента
    zl = lambda x: rise * (pl - x) / (pl - xw)      # низ ОСП западнее жёлоба
    zr = lambda x: rise * (x - pr) / (sup_x[1] - pr)
    xba = G['beam'][0] if G.get('beam') else 0.0
    sh.rect(xba, -gh, x0b - xba, gh, 'frame', 'beam')
    sh.rect(0, 0, d, 40, 'frame', 'plate')
    sh.rect(0, 40, d, top + 150, 'frame', 'wall')
    sh.text(d / 2.0, top + 95, 'стена', h=2.0, rot=90)
    mids_l = [x for x in G['mids'] if x < pl]
    for x in mids_l + [pl, pr]:
        sh.rect(x - jb / 2.0, -jh, jb, jh, 'frame', 'joist')
    if under:
        sh.rect(x0b, -jh - 25, xe - x0b, 25, 'thin', 'deck')
    cells = [xin] + [v for x in mids_l for v in (x - jb / 2.0, x + jb / 2.0)] + [pl - jb / 2.0]
    for a, b in zip(cells[0::2], cells[1::2]):
        sh.rect(a + 2, -jh + 2, b - a - 4, float(M.p['floor'].get('insulation') or 100), 'thin', 'light')
    if sl['kind'] == 'boards':
        for i in range(sl['nfill']):
            sh.rect(x0b + i * sl['tb'], -jh, sl['tb'], jh, 'frame', 'beam')
        sh.rect(xin - sl['tb'], -jh + rise, sl['tb'], jh, 'frame', 'king')
    else:
        sh.rect(d, 0, lw, rise, 'frame', 'king')
    for x in mids_l:
        sh.rect(x - jb / 2.0, 0, jb, zl(x), 'frame', 'extra')
    # ОСП и гидроизоляция, две плоскости
    sh.poly([(d, zl(d)), (xs_l, zl(xs_l)), (xs_l, zl(xs_l) + 12), (d, zl(d) + 12)], 'frame', True, 'plate')
    sh.poly([(xs_r, zr(xs_r)), (xe, zr(xe)), (xe, zr(xe) + 12), (xs_r, zr(xs_r) + 12)], 'frame', True, 'plate')
    up = D.get('upturn', 100)
    sh.poly([(d + 1, zl(d) + 12 + up), (d + 1, zl(d) + 14), (xs_l, zl(xs_l) + 14), (xs_l + 4, -38)], 'roof', False)
    sh.poly([(xe, zr(xe) + 14), (xs_r, zr(xs_r) + 14), (xs_r - 4, -38)], 'roof', False)
    # жёлоб: труба с прорезью, подвес
    import math as _m
    rr, zc = 55.0, -8.0 - 55.0
    arc = [(xg + rr * _m.cos(_m.radians(a)), zc + rr * _m.sin(_m.radians(a))) for a in range(102, 439, 6)]
    sh.poly(arc, 'equip', False)
    sh.poly([(pl + jb / 2.0, -15), (xg - rr - 1, zc), (xg, zc - rr - 2), (xg + rr + 1, zc), (pr - jb / 2.0, -15)], 'thin', False)
    # контрлаги и настил
    for a, b, zf in ((d + 12, xs_l - 8, zl), (xs_r + 8, xe, zr)):
        sh.poly([(a, zf(a) + 16), (b, zf(b) + 16), (b, topb), (a, topb)], 'frame', True, 'joist')
    bw, pitch = 140.0, 147.0
    x = xg - bw / 2.0
    while x - pitch >= d + 14:
        x -= pitch
    while x + bw <= xe + 1:
        if abs(x + bw / 2.0 - xg) < 1:
            sh.rect(x, topb, bw, 28, 'hidden')
            sh.text(x + bw / 2.0, topb + 14, 'съёмная', h=1.6)
        else:
            sh.rect(x, topb, bw, 28, 'frame', 'deck')
        x += pitch
    sh.text((d + xs_l) / 2.0, -jh - 25 - 5 * S, 'уклон ≈ %g мм/м → к жёлобу' % D['slope'], h=2.2, layer='equip')
    sh.dim(xe, 0, xe, top, -8, text='%d' % top)
    sh.dim(d, top + 60, xg, top + 60, 6, text='%d — от стены до оси жёлоба' % (xg - d))
    yb = -jh - 25 - 16 * S
    sh.chain([0] + ([xba] if xba > 1 else []) + [x0b] + ([xin] if xin > x0b + 1 else []) + [v for x in mids_l + [pl, pr] for v in (x - jb / 2.0,)] + [pr + jb / 2.0], yb, -4, h=1.8)
    ty = top + 60 + 16 * S
    mark(1, mids_l[0] if mids_l else pl, -jh * 0.6, (mids_l[0] if mids_l else pl) - 60, yb - 14 * S)
    mark(2, pr, -jh * 0.75, pr + 150, yb - 14 * S)
    if sl['kind'] == 'boards':
        mark(3, xin - sl['tb'] / 2.0, -25.0, d + 110, ty)
    else:
        mark(3, d + lw / 2.0, rise / 2.0, d + 110, ty)
    if mids_l:
        mark(4, mids_l[0], zl(mids_l[0]) / 2.0, mids_l[0] + 30, yb - 14 * S)
    mark(5, (xw + pl) / 2.0 + 90, zl((xw + pl) / 2.0 + 90) + 6, (xw + pl) / 2.0 + 90, yb - 14 * S)
    mark(6, xs_l - 40, zl(xs_l - 40) + 14, xs_l - 260, ty)
    mark(7, xg + 25, zc - 45, xg + 40, yb - 14 * S)
    mark(8, (xw + pl) / 2.0 - 60, (zl((xw + pl) / 2.0 - 60) + 16 + topb) / 2.0, (xw + pl) / 2.0 - 60, ty)
    mark(9, xg - pitch, topb + 14, xg - pitch, ty)
    mark(10, xin + 120, -jh + 60, xin + 120, yb - 14 * S)
    sh.text(xe / 2.0, yb - 24 * S, 'А. Разрез поперёк лаг: наружная стена — жёлоб (вторая половина пола — зеркально, от перегородки)', h=3.0)

    # ---------------- В. нижний конец жёлоба у ряда обвязки: разрез вдоль жёлоба, в масштабе листа ----------------
    el = float(G.get('elbow', 150.0))
    dropv = gs * (G['segs'][0]['len'] - el) / 1000.0 if G['segs'] else 20.0
    U0, OZ = xe + 150 + 340.0, 190.0
    ztp = -8.0 - dropv

    def vrect(u, z, w, h, layer, fill=None):
        sh.rect(U0 + u, OZ + z, w, h, layer, fill)

    vrect(0, -gh, gb, gh, 'frame', 'beam')
    sh.text(U0 + gb / 2.0, OZ - gh / 2.0, 'ряд обвязки', h=1.8, rot=90)
    vrect(-el, 0, el + gb + 90, 12, 'frame', 'plate')
    vrect(-340, 0, 340 - el, 12, 'hidden')
    sh.line(U0 - 340, OZ + 14, U0 - el, OZ + 14, 'roof')
    sh.text(U0 - (340 + el) / 2.0, OZ + 27, 'прорезь: ОСП, гидроизоляция, труба', h=1.7)
    if under:
        vrect(-340, -jh - 25, 340 - 130, 25, 'thin', 'deck')
    vrect(-340, ztp - 110, 340 - el, 110, 'equip', 'light')
    sh.text(U0 - (340 + el) / 2.0, OZ + ztp - 55, 'жёлоб Ø110', h=1.8, layer='equip')
    yo_, yi_ = -10.0, -120.0
    zb_ = ztp - 110 - 70
    elb = [(-el, ztp), (yo_ - 45, ztp), (yo_ - 13, ztp - 13), (yo_, ztp - 45), (yo_, zb_), (yi_, zb_), (yi_, ztp - 110), (-el, ztp - 110)]
    sh.poly([(U0 + u_, OZ + z_) for u_, z_ in elb], 'equip', True, 'metal')
    ye_ = (yo_ + yi_) / 2.0
    vrect(ye_ - 32, zb_ - 45, 64, 45, 'equip', 'light')              # переход 110/50
    vrect(ye_ - 27, zb_ - 45 - 130, 54, 130, 'equip', 'metal')       # сухой затвор
    zc_ = zb_ - 45 - 130 - 25
    vrect(ye_ - 25, zc_ - 25, gb + 90 - (ye_ - 25), 50, 'equip', 'light')
    lxv = U0 - 165
    sh.text(U0 + ye_ + 6, OZ + ztp - 62, 'отвод 87°', h=1.8, layer='equip')
    for (u_, z_, txt) in ((ye_ - 32, zb_ - 22, 'переход 110/50'),
                          (ye_ - 27, zb_ - 110, 'сухой затвор Ø50'), (ye_ - 25, zc_, 'отвод Ø50')):
        sh.line(U0 + u_, OZ + z_, lxv, OZ + z_, 'thin')
        sh.text(lxv - 1.5 * S, OZ + z_, txt, h=1.8, ha='right', layer='equip')
    sh.text(U0 + gb + 90, OZ + zc_ - 42, 'к тройнику под обвязкой →', h=1.7, ha='right', layer='equip')
    sh.dim(U0 - el, OZ + 12, U0, OZ + 12, 9, text='≈%d — без прорези' % el, h=1.9)
    sh.text(U0 - 110, OZ + 12 + 24 * S, 'В. Нижний конец жёлоба: отвод вниз у ряда обвязки', h=2.6)

    # ---------------- Б. схема вдоль жёлоба (не в масштабе листа) ----------------
    k = min(0.36, (xe + 60 * S) / float(W) if W else 0.36)
    k = max(0.22, min(0.36, 330.0 * S / W))
    bz0 = yb - 24 * S - 16 * S - 170 * k
    B = lambda y, z: (y * k, bz0 + z * k)

    def brect(y, z, w, h, layer, fill=None):
        px, pz = B(y, z)
        sh.rect(px, pz, w * k, h * k, layer, fill)

    wet = sorted([r for r in M.rooms if r['name'] in G['rooms']], key=lambda r: r['y0'])
    ylo, yhi = wet[0]['y0'], wet[-1]['y1']
    brect(ylo - d, 0, d, 170, 'frame', 'wall')
    brect(yhi, 0, d, 170, 'frame', 'wall')
    for ra, rb_ in zip(wet, wet[1:]):
        brect(ra['y1'], 0, rb_['y0'] - ra['y1'], 170, 'frame', 'wall')
        px, pz = B((ra['y1'] + rb_['y0']) / 2.0, 170)
        sh.text(px, pz + 3 * S, 'перегородка', h=1.8)
    for r in wet:
        brect(r['y0'], 0, r['y1'] - r['y0'], 12, 'frame', 'plate')
        px, pz = B((r['y0'] + r['y1']) / 2.0, 95)
        sh.text(px, pz, r['name'], h=2.4)
    for y in M.rows:
        brect(y - gb / 2.0, -gh, gb, gh, 'frame', 'beam')
    inner = [y for y in M.rows[1:-1]]
    for y in inner:
        px, pz = B(y, -gh)
        sh.text(px, pz - 46 * k - 0 * S, '', h=1.8)
    zdn = -gh - 250.0                       # отметка сборной трубы под обвязкой
    outs = []
    for g in G['segs']:
        hi = g['y0'] if abs(g['out'] - g['y1']) < 1 else g['y1']
        sgn = 1 if g['out'] > hi else -1
        pe = g['out'] - sgn * el                      # конец трубы с прорезью, дальше — отвод вниз
        ln = g['len'] - el
        drop = gs * ln / 1000.0
        zt_hi, zt_out = -8.0, -8.0 - drop
        p = [B(hi, zt_hi), B(pe, zt_out), B(pe, zt_out - 110), B(hi, zt_hi - 110)]
        sh.poly(p, 'equip', True, 'light')
        # прорезь — по верху жёлоба в пределах мокрых комнат
        for r in wet:
            a, b = max(r['y0'], min(hi, pe)), min(r['y1'], max(hi, pe))
            if b - a > 50:
                fa = (a - hi) / (pe - hi)
                fb = (b - hi) / (pe - hi)
                sh.line(B(a, 0)[0], B(0, zt_hi + (zt_out - zt_hi) * fa)[1], B(b, 0)[0], B(0, zt_hi + (zt_out - zt_hi) * fb)[1], 'roof')
        yo, yi = g['out'] - sgn * 10.0, g['out'] - sgn * 120.0
        zbe = zt_out - 110 - 70
        elb2 = [(pe, zt_out), (yo - sgn * 45, zt_out), (yo - sgn * 13, zt_out - 13), (yo, zt_out - 45), (yo, zbe),
                (yi, zbe), (yi, zt_out - 110), (pe, zt_out - 110)]
        sh.poly([B(*q) for q in elb2], 'equip', True, 'metal')                # отвод 87°
        ye = (yo + yi) / 2.0                          # ось стояка
        brect(ye - 25, zdn + 25, 50, zbe - zdn - 25, 'equip', 'metal')        # переход + сухой затвор Ø50
        outs.append(ye)
        px, pz = B((hi + g['out']) / 2.0, zt_hi - 55 - drop / 2.0)
        sh.text(px, pz, 'жёлоб Ø110, L = %d, уклон %g мм/м →' % (round(ln), gs) if sgn > 0
                else '← жёлоб Ø110, L = %d, уклон %g мм/м' % (round(ln), gs), h=1.9, layer='equip')
        px, pz = B(hi, zt_hi)
        sh.text(px + sgn * 2 * S, pz + 3.2 * S, 'заглушка', h=1.7, ha='left' if sgn > 0 else 'right')
    if outs:
        ya, yb2 = min(outs) - 25, max(outs) + 25
        brect(ya, zdn - 25, yb2 - ya, 50, 'equip', 'metal')
        ym = (ya + yb2) / 2.0
        px, pz = B(ym, zdn)
        sh.circle(px, pz, 4.2 * S * 0.5, 'equip', 'light')
        sh.text(px, pz - 9 * S, 'тройник Ø50 → выпуск Ø50 наружу (на схеме — «на нас»), уклон от 30 мм/м,', h=1.9, layer='equip')
        sh.text(px, pz - 13 * S, 'в утеплителе-скорлупе с греющим кабелем; точка сброса — по месту', h=1.9, layer='equip')
        px2, pz2 = B(max(outs) + 25, zdn + 110)
        sh.text(px2 + 3 * S, pz2, 'переход 110/50 + сухой затвор Ø50', h=1.8, ha='left', layer='equip')
        px3, pz3 = B(min(outs) - 80, -8 - 110 - 60)
        sh.text(px3 - 2 * S, pz3 - 4 * S, 'отвод 87°', h=1.8, ha='right', layer='equip')
    for y in inner:
        px, pz = B(y, 0)
        sh.text(px, pz + 20 * k + 2.2 * S, 'ряд обвязки', h=1.7)
    x_a, _ = B(ylo, 0)
    x_b, _ = B(yhi, 0)
    _, zdim = B(0, 170)
    sh.dim(x_a, zdim, x_b, zdim, 9, text='%d' % (yhi - ylo))
    sh.text((x_a + x_b) / 2.0, bz0 + (zdn - 25) * k - 22 * S,
            'Б. Схема вдоль жёлоба (уменьшено): красная линия — прорезь; под перегородкой труба без прорези; у ряда обвязки — отводы вниз',
            h=3.0)
    return sh



def _fit(builder, scales):
    sh = None
    for S in scales:
        sh = builder(S)
        if sh.fits():
            break
    return sh


def all_sheets(M):
    from . import nodes
    out = _base_sheets(M)
    if getattr(M, 'drain', None):
        if M.drain.get('mode') == 'gutter' and getattr(M, 'gutter', None):
            out.append(_fit(lambda S: sheet_drain_gutter(M, S), (5, 6, 8, 10, 15)))
        else:
            out.append(_fit(lambda S: sheet_drain(M, S), (4, 5, 8, 10, 15)))
    from . import polok
    ns = nodes.node_sheets(M)
    ps = polok.sheets(M)
    if len(ns) >= 2:
        ns[-2:-2] = ps                # перед «Схемой крепежа» и «Порядком сборки»
    else:
        ns += ps
    return out + ns


def _base_sheets(M):
    builders = [
        lambda S: sheet_plan(M, S),
        lambda S: sheet_piles(M, S),
        lambda S: sheet_floor(M, S),
    ]
    for wid in M.walls:
        builders.append(lambda S, w=M.walls[wid]: sheet_wall(M, w, S))
    builders += [
        lambda S: sheet_ceiling(M, S),
        lambda S: sheet_rafters(M, S),
        lambda S: sheet_section(M, S),
        lambda S: sheet_facades_long(M, S),
        lambda S: sheet_facades_side(M, S),
    ]
    return [auto_scale(b) for b in builders]
