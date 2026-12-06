# -*- coding: utf-8 -*-
"""Геометрия каркаса бани: сваи, обвязка, лаги, стены, перекрытие, терраса, крыша.

Система координат (мм): X — вдоль длины бани (0..L), Y — вдоль ширины (0..W).
Точка (0, 0) — наружный юго-западный угол каркаса. Стена Ю лежит на y=0,
стена С на y=W, стена З на x=0, стена В на x=L. Терраса пристраивается к стене В
(x от L до L+T). Отметка z=0 — верх лаг пола (низ нижней обвязки стен).
"""
import math

from .params import parse_section, sec_key

WALL_ALIASES = {
    'S': 'S', 'Ю': 'S', 'N': 'N', 'С': 'N', 'C': 'N',
    'W': 'W', 'З': 'W', 'E': 'E', 'В': 'E', 'B': 'E', 'Е': 'E',
}


class Piece(object):
    """Прямоугольник элемента на развёртке стены: x — вдоль стены, z — вверх."""
    __slots__ = ('x', 'z', 'w', 'h', 'kind', 'pts')

    def __init__(self, x, z, w, h, kind, pts=None):
        self.x, self.z, self.w, self.h, self.kind = x, z, w, h, kind
        self.pts = pts            # контур для наклонных элементов (верхняя обвязка под скат)


class Wall(object):
    def __init__(self, wid, title, axis, at, start, length, H, t, depth, exterior):
        self.id = wid
        self.title = title
        self.axis = axis          # 'x' — стена идёт вдоль X, 'y' — вдоль Y
        self.at = at              # координата осевой линии стены
        self.start = start        # координата начала стены вдоль её оси
        self.length = length
        self.H = H
        self.t = t                # толщина доски (ширина стойки на развёртке)
        self.depth = depth        # толщина стены (глубина стойки)
        self.exterior = exterior
        self.top = None           # функция верха стены от координаты вдоль стены (None — ровная, высота H)
        self.sloped = False
        self.braces = []          # укосины: (x1, z1, x2, z2)
        self.pieces = []
        self.openings = []
        self.stud_lefts = []
        self.members = []         # (name, (n, b, h), length, qty)


class Model(object):
    def __init__(self, p):
        self.p = p
        self.members = []
        self.warnings = []
        self.walls = {}
        self.parts = []
        self.openings = []
        self.rooms = []
        self.piles = []
        self.stove = None
        self.chimney = None
        self.terrace_posts = []
        self.splices = 0

    def warn(self, s):
        if s not in self.warnings:
            self.warnings.append(s)

    def add(self, group, name, sec, length, qty=1):
        n, b, h = sec
        length = int(math.ceil(length - 0.01))
        qty = int(qty) * n
        if length <= 0 or qty <= 0:
            return
        for m in self.members:
            if (m['group'], m['name'], m['b'], m['h'], m['length']) == (group, name, b, h, length):
                m['qty'] += qty
                return
        self.members.append(dict(group=group, name=name, b=b, h=h, length=length, qty=qty))


def layout(a, b, step, t):
    """Оси элементов на отрезке [a, b]: крайние вплотную к краям, рядовые — кратно шагу от 0."""
    xs = [a + t / 2.0]
    k = int(math.ceil((a + 1.5 * t + 1) / float(step)))
    while k * step <= b - 1.5 * t - 1:
        xs.append(float(k * step))
        k += 1
    xs.append(b - t / 2.0)
    return xs


def complement(a, b, cuts):
    """Отрезок [a, b] за вычетом интервалов cuts."""
    segs = []
    cur = a
    for c0, c1 in sorted(cuts):
        if c0 > cur:
            segs.append((cur, min(c0, b)))
        cur = max(cur, c1)
    if cur < b:
        segs.append((cur, b))
    return [(s0, s1) for s0, s1 in segs if s1 - s0 > 0.5]


def frame_wall(wall, step, openings, extras, header, header_flat, warn, light=0, prune=0, ribbon=None):
    """Раскладка стены: стойки, проёмы (сдвоенные стойки + перемычка), обвязки.

    light — наибольшая ширина окна, которое в ненесущей стене обрамляется по-простому: две цельные
    стойки, перемычка плашмя на уголках, подоконная доска плашмя на брусках-подкладках (0 — выключено).
    prune — рядовая стойка, оказавшаяся ближе этого расстояния к стойке проёма или угла, убирается,
    если ячейка после этого не шире плиты утеплителя (0 — не убирать)."""
    t, H, length, depth = wall.t, wall.H, wall.length, wall.depth
    wall.light_ops = 0
    wall.ribbon = []
    wall.notch = 0.0
    rib_cuts = []
    top = wall.top or (lambda x: H)
    sloped = wall.sloped

    def under(a, b=None):
        """Низ верхней обвязки на участке [a, b] — по нижней точке (для стен под скат)."""
        b = a + t if b is None else b
        a, b = max(0.0, a), min(length, b)
        return min(top(a), top(b)) - 2 * t

    pri = {'reg': 0, 'extra': 1, 'end': 2, 'king': 3}
    studs = {}

    def put(left, kind):
        left = round(left, 1)
        for l in list(studs):
            if abs(l - left) < t - 0.5:
                if pri[kind] >= pri[studs[l]]:
                    del studs[l]
                else:
                    return
        studs[left] = kind

    reg_lefts = []
    k = 1
    while k * step + t / 2.0 <= length - t - 1:
        reg_lefts.append(round(k * step - t / 2.0, 1))
        k += 1
    for l in reg_lefts:
        put(l, 'reg')
    put(0, 'end')
    put(length - t, 'end')
    for e in extras:
        if t <= e <= length - 2 * t:
            put(e, 'extra')

    pieces = []
    mem = {}

    def m(name, sec, ln, q=1):
        key = (name, sec, int(round(ln)))
        mem[key] = mem.get(key, 0) + q

    sec = (1, t, depth)
    door_cuts = []
    for o in sorted(openings, key=lambda o: o['x0']):
        x0, w = o['x0'], o['w']
        x1 = x0 + w
        zh = o['sill'] + o['h']
        lite = bool(light) and o['type'] == 'window' and o['sill'] > 2 * t + 40 and w <= light
        mz = t if lite else 2 * t                      # зона стоек проёма с каждой стороны
        if x0 - mz < -0.5 or x1 + mz > length + 0.5:
            warn('Проём %s в стене %s выходит за край стены или ближе %d мм к углу — сдвиньте проём.'
                 % (o['name'], wall.id, mz))
        for l in list(studs):
            if l + t > x0 - mz + 0.5 and l < x1 + mz - 0.5:
                if studs[l] == 'king':
                    warn('Проёмы в стене %s стоят слишком близко друг к другу (около %s) — разнесите минимум на %d мм.'
                         % (wall.id, o['name'], 4 * t))
                del studs[l]
        if lite:
            # Окно в ненесущей стене: по цельной стойке с каждой стороны, перемычка и подоконная доска плашмя.
            # Перемычка держит только утеплитель — садится на уголки; подоконная доска лежит на брусках-
            # подкладках, пришитых к стойкам. Короткие стойки — только если в проём попадает рядовая стойка.
            put(max(0.0, x0 - t), 'king')
            put(min(length - t, x1), 'king')
            pieces.append(Piece(x0, zh, w, t, 'header'))
            m('Перемычка окна плашмя (на уголках)', sec, w)
            pieces.append(Piece(x0, o['sill'] - t, w, t, 'sill'))
            m('Подоконная доска каркаса', sec, w)
            bl = 150.0
            for l in (x0, x1 - t):
                pieces.append(Piece(l, o['sill'] - t - bl, t, bl, 'cripple'))
            m('Брусок-подкладка под подоконную доску', sec, bl, 2)
            for l in reg_lefts:
                if w > step - t + 1 and x0 + t <= l <= x1 - 2 * t:
                    gap = math.floor(under(l) - (zh + t))
                    if gap >= 40:
                        pieces.append(Piece(l, zh + t, t, gap, 'cripple'))
                        m('Короткая стойка', sec, gap)
                    pieces.append(Piece(l, t, t, o['sill'] - 2 * t, 'cripple'))
                    m('Короткая стойка', sec, o['sill'] - 2 * t)
            o['light'] = True
            wall.light_ops += 1
            wall.openings.append(o)
            continue
        put(max(0.0, x0 - 2 * t), 'king')
        put(min(length - t, x1 + t), 'king')
        zh0 = zh
        if ribbon:
            # Стена, на которую через врезной ригель опираются балки перекрытия: над проёмом ригель прерывается,
            # балки ложатся на опорную доску плашмя (на стойках проёма), перемычка на ребро — над ней.
            zs = max(zh, ribbon['z'] - t)
            pieces.append(Piece(x0 - t, zs, w + 2 * t, t, 'sill'))
            m('Опорная доска балок над проёмом (плашмя)', sec, w + 2 * t)
            rib_cuts.append((x0 - t, x1 + t))
            if zs + t > ribbon['z'] + 0.5:
                wall.notch = max(wall.notch, zs + t - ribbon['z'])
            o['rib_z'] = zs
            zh = zs + t
        jl = (zh - t if ribbon else zh) - t
        pieces.append(Piece(x0 - t, t, t, jl, 'jack'))
        pieces.append(Piece(x1, t, t, jl, 'jack'))
        m('Стойка проёма (подпорка)', sec, jl, 2)
        hn, hb, hh_full = header
        hh = hb if header_flat else hh_full
        top_z = under(x0 - t, x1 + t)
        if zh + hh > top_z + 0.5:
            warn('Проём %s в стене %s слишком высокий: перемычка не помещается под верхнюю обвязку '
                 '(верх проёма %d мм при высоте стены в этом месте %d мм).' % (o['name'], wall.id, zh, top_z + 2 * t))
            hh = max(t, top_z - zh)
        pieces.append(Piece(x0 - t, zh, w + 2 * t, hh, 'header'))
        m('Перемычка проёма', (1, hb, hh_full), w + 2 * t, hn)
        for l in reg_lefts:
            if x0 - t - 0.5 <= l <= x1 + 0.5:
                gap = under(l) - (zh + hh)
                if gap >= 40:
                    gap = math.floor(gap)
                    pieces.append(Piece(l, zh + hh, t, gap, 'cripple'))
                    m('Короткая стойка', sec, gap)
        if o['sill'] > 2 * t + 40:
            pieces.append(Piece(x0, o['sill'] - t, w, t, 'sill'))
            m('Подоконная доска каркаса', sec, w)
            cl = o['sill'] - 2 * t
            lefts = {round(x0, 1), round(x1 - t, 1)}
            for l in reg_lefts:
                if x0 + t <= l <= x1 - 2 * t:
                    lefts.add(l)
            for l in sorted(lefts):
                pieces.append(Piece(l, t, t, cl, 'cripple'))
                m('Короткая стойка', sec, cl)
        elif o['type'] == 'door':
            door_cuts.append((x0, x1))
        zh = zh0
        wall.openings.append(o)

    # Лишние рядовые стойки: стойка сетки, вставшая почти вплотную к стойке проёма, угла или примыкания,
    # не нужна, если ячейка без неё не шире плиты утеплителя (шаг в свету + 10 мм).
    wall.pruned = []
    while prune:
        order = sorted(studs)
        drop = None
        for a, l, b in zip(order, order[1:], order[2:]):
            if studs[l] != 'reg':
                continue
            near = ((l - a - t < prune and studs[a] != 'reg') or (b - l - t < prune and studs[b] != 'reg'))
            if near and b - a - t <= step - t + 10.5:
                drop = l
                break
        if drop is None:
            break
        del studs[drop]
        wall.pruned.append(drop)
    # Щель в 1–5 см между соседними стойками ни утеплить, ни сшить. Рядовую стойку сетки просто
    # придвигаем вплотную к соседней (сшиваем в пакет); если обе стойки привязаны к проёмам — предупреждаем.
    wall.shifted = []
    order = sorted(studs)
    for a, b in zip(order, order[1:]):
        g = b - a - t
        if not (0.5 < g < 50) or a not in studs or b not in studs:
            continue
        if studs[a] == 'reg' and studs[b] != 'reg' and (b - t) not in studs:
            studs[b - t] = studs.pop(a)
            wall.shifted.append((a, b - t))
        elif studs[b] == 'reg' and studs[a] != 'reg' and (a + t) not in studs:
            studs[a + t] = studs.pop(b)
            wall.shifted.append((b, a + t))
    order = sorted(studs)
    for a, b in zip(order, order[1:]):
        g = b - a - t
        if 0.5 < g < 50:
            warn('В стене %s между стойками на %d и %d мм остаётся щель %d мм — сдвиньте ближайший проём на %d мм, '
                 'чтобы стойки сшить в пакет.' % (wall.id, a, b, g, g))

    for l, kind in sorted(studs.items()):
        sl = under(l) - t
        if sloped:
            sl = math.floor(sl / 5.0) * 5          # стойки под скат — каждая своей длины, кратно 5 мм
            m('Стойка', sec, sl)
        pieces.append(Piece(l, t, t, sl, kind))
    if not sloped:
        m('Стойка', sec, H - 3 * t, len(studs))
    for a, b in complement(0, length, door_cuts):
        pieces.append(Piece(a, 0, b - a, t, 'plate'))
        m('Нижняя обвязка стены', sec, b - a)
    if sloped:
        z0, z1 = top(0), top(length)
        for k in (2, 1):
            pieces.append(Piece(0, min(z0, z1) - k * t, length, t, 'plate', pts=[
                (0, z0 - k * t), (length, z1 - k * t), (length, z1 - (k - 1) * t), (0, z0 - (k - 1) * t)]))
        m('Верхняя обвязка стены', sec, math.hypot(length, z1 - z0), 2)
    else:
        pieces.append(Piece(0, H - 2 * t, length, t, 'plate'))
        pieces.append(Piece(0, H - t, length, t, 'plate'))
        m('Верхняя обвязка стены', sec, length, 2)

    if ribbon:
        for a, b in complement(0, length, rib_cuts):
            wall.ribbon.append((a, b))
            pieces.append(Piece(a, ribbon['z'] - ribbon['h'], b - a, ribbon['h'], 'beam'))
            m('Ригель врезной под балки перекрытия', (1, ribbon['b'], ribbon['h']), b - a)
    wall.pieces = pieces
    wall.stud_lefts = sorted(studs)
    wall.members = [(k[0], k[1], k[2], q) for k, q in mem.items()]


# --------------------------------------------------------------------------- #

def build(p):
    M = Model(p)
    M.L = float(p['dims']['length'])
    M.W = float(p['dims']['width'])
    fin = p.get('finish') or {}
    wh, clear = p['dims'].get('wall_height'), p['dims'].get('clear_height')
    # Пирог пола над лагами. При проливном поле «без порога» чистый пол во всех комнатах выводится
    # на уровень мокрых зон: подкладки (уклон) + ОСП + гидроизоляция + контрлаги + доска.
    fl = p.get('floor') or {}
    base_bu = float(fin.get('floor_buildup', 45))
    M.floor_bu, M.drain_plan = base_bu, None
    wet = [r for r in (p.get('rooms') or []) if r.get('type') in ('steam', 'wash')]
    if fl.get('drain') and wet and fin.get('floor_wet'):
        slope = float(fl.get('drain_slope') or 15)
        mode = str(fl.get('drain_mode') or 'slope').lower()
        rooms = []
        for r in wet:
            dr = WALL_ALIASES.get(str(r.get('drain_dir') or fl.get('drain_dir') or 'S').strip().upper(), 'S')
            run = abs(float(r['y1']) - float(r['y0'])) if dr in ('S', 'N') else abs(float(r['x1']) - float(r['x0']))
            if mode == 'gutter':
                # Жёлоб вдоль лаг посередине комнаты, два уклона к нему поперёк лаг. Подъём краёв — стандартной
                # рейкой (floor.drain_rise, 25 мм) у стен и полосой ОСП на средней лаге, без клиньев.
                run = abs(float(r['x1']) - float(r['x0'])) / 2.0
                rooms.append(dict(name=r['name'], dir='G', run=run, rise=float(fl.get('drain_rise') or 25)))
                continue
            rooms.append(dict(name=r['name'], dir=dr, run=run, rise=int(round(slope * run / 1000.0 / 5.0)) * 5))
        rise = max(q['rise'] for q in rooms)
        level = bool(fl.get('level_floor', True))
        M.drain_plan = dict(slope=slope, rise=rise, rooms=rooms, level=level, mode=mode,
                            min_bu=float(fl.get('drain_min_buildup') or 64))
        if mode == 'gutter':
            M.drain_plan['slope'] = round(rise / max(q['run'] for q in rooms) * 1000.0)
        if level:
            M.floor_bu = max(base_bu, M.drain_plan['min_bu'] + rise)
    # дверные блоки стоят ниже чистого пола на утопленный порог коробки (как при базовом пироге 45 мм)
    M.door_base = max(0.0, M.floor_bu - base_bu)
    if wh:
        M.H = float(wh)
        M.clear = None
    elif clear:
        # чистовая высота помещения → высота каркаса: + пирог пола над лагами + подшивка потолка
        M.clear = float(clear)
        M.H = M.clear + M.floor_bu + float(fin.get('ceiling_buildup', 15))
    else:
        raise ValueError('Задайте dims.wall_height (высота каркаса стен) или dims.clear_height (чистовая высота).')
    M.T = float((p.get('terrace') or {}).get('depth') or 0)
    M.Lt = M.L + M.T
    _, M.t, M.d = parse_section(p['walls']['stud'])
    _, M.pt, M.pd = parse_section(p['walls']['partition_stud'])
    if M.L <= 0 or M.W <= 0 or M.H <= 0:
        raise ValueError('Размеры бани должны быть положительными.')
    r = p['roof']
    if r.get('slope_mm_per_m'):
        # уклон можно задать «по-строительному»: сколько мм подъёма на 1 м ската в плане
        r['pitch'] = round(math.degrees(math.atan(float(r['slope_mm_per_m']) / 1000.0)), 2)
    hs = WALL_ALIASES.get(str(r.get('high_side') or 'N').strip().upper(), '?')
    if r.get('type') == 'shed' and hs not in ('N', 'E'):
        raise ValueError('roof.high_side: высокая сторона односкатной кровли может быть "N" (стена С) '
                         'или "E" (стена В, со стороны террасы).')
    # rx — односкатная кровля со скатом вдоль X: высокая стена В (вход/терраса), низкая — З
    M.rx = (r.get('type') == 'shed' and hs == 'E')
    M.rtan = math.tan(math.radians(float(r['pitch']))) if M.rx else 0.0
    M.terr_roof = None

    _partitions(M)
    _rooms(M)
    _stove_pos(M)
    _openings(M)
    _walls(M)
    _room_openings(M)
    _foundation(M)
    _floor(M)
    _ceiling(M)
    _roof(M)
    _terrace(M)
    _chimney(M)
    _checks(M)
    _bearing(M)
    from . import polok
    polok.plan(M)                     # полок парной и выдвижная лавка
    return M


def _partitions(M):
    p, d, pd = M.p, M.d, M.pd
    parts = []
    for i, pp in enumerate(p.get('partitions') or []):
        (x1, y1), (x2, y2) = pp['from'], pp['to']
        if abs(x1 - x2) < 0.5:
            axis, at = 'y', float(x1)
            a, b = sorted((float(y1), float(y2)))
        elif abs(y1 - y2) < 0.5:
            axis, at = 'x', float(y1)
            a, b = sorted((float(x1), float(x2)))
        else:
            raise ValueError('Перегородка %s идёт под углом — поддерживаются только перегородки вдоль X или Y.'
                             % pp.get('id', i + 1))
        parts.append(dict(id=str(pp.get('id') or 'П%d' % (i + 1)), axis=axis, at=at,
                          a=a, b=b, a0=a, b0=b, extras=[]))
    lim = {'x': (d, M.L - d), 'y': (d, M.W - d)}
    for q in parts:
        lo, hi = lim[q['axis']]
        q['ext_a'] = q['a0'] <= lo + 1
        q['ext_b'] = q['b0'] >= hi - 1
        q['a'] = max(q['a'], lo)
        q['b'] = min(q['b'], hi)
        q['junc'] = []
        for r in parts:
            if r is q or r['axis'] == q['axis']:
                continue
            if r['a0'] - 1 <= q['at'] <= r['b0'] + 1:
                if abs(q['a0'] - r['at']) < 1:
                    q['a'] = r['at'] + pd / 2.0
                    q['junc'].append(r)
                if abs(q['b0'] - r['at']) < 1:
                    q['b'] = r['at'] - pd / 2.0
                    q['junc'].append(r)
    for q in parts:
        for r in q['junc']:
            r['extras'].append(q['at'] - r['a'] - M.pt / 2.0)
    M.parts = parts


def _rooms(M):
    rooms = []
    for r in M.p.get('rooms') or []:
        x0, x1 = sorted((float(r['x0']), float(r['x1'])))
        y0, y1 = sorted((float(r['y0']), float(r['y1'])))
        w, h = x1 - x0, y1 - y0
        rooms.append(dict(name=r.get('name', 'Помещение'), type=r.get('type', 'other'),
                          x0=x0, y0=y0, x1=x1, y1=y1, w=w, h=h,
                          area=w * h / 1e6, perim=2 * (w + h) / 1000.0, open_area=0.0))
    if not rooms:
        d = M.d
        w, h = M.L - 2 * d, M.W - 2 * d
        rooms.append(dict(name='Помещение', type='other', x0=d, y0=d, x1=M.L - d, y1=M.W - d,
                          w=w, h=h, area=w * h / 1e6, perim=2 * (w + h) / 1000.0, open_area=0.0))
        M.warn('Помещения (rooms) не заданы — отделка, печь и электрика посчитаны как для одной комнаты.')
    M.rooms = rooms


def _stove_pos(M):
    st = M.p.get('stove') or {}
    if not st.get('enabled', True):
        return
    steam = [r for r in M.rooms if r['type'] == 'steam']
    x, y = st.get('x'), st.get('y')
    if x is None or y is None:
        if not steam:
            M.warn('Парная (помещение с type="steam") не задана — печь и дымоход не посчитаны.')
            return
        r = steam[0]
        x, y = (r['x0'] + r['x1']) / 2.0, (r['y0'] + r['y1']) / 2.0
        M.warn('Положение печи не задано — принято в центре парной; уточните stove.x и stove.y.')
    M.stove = dict(x=float(x), y=float(y), size=st.get('size', [500, 700]),
                   height=float(st.get('height', 850)), room=steam[0] if steam else None,
                   remote=bool(st.get('remote_firebox')), d=str(st.get('chimney_d', '115/200')),
                   pile=bool(st.get('pile', True)), above=st.get('chimney_above_roof'))
    M.stove_base = None
    base_kind = str(st.get('base', 'brick')).lower()
    if base_kind in ('brick', 'sheet'):
        # Негорючий постамент: ЦСП по лагам, базальтовый картон, ряд кирпича плашмя. Выступает за печь на
        # stove.base_margin; если до стены остаётся узкая полоса — доводится до стены.
        mg = float(st.get('base_margin', 150))
        a, b = [float(v) for v in M.stove['size']]
        bx = [M.stove['x'] - a / 2.0 - mg, M.stove['x'] + a / 2.0 + mg]
        by = [M.stove['y'] - b / 2.0 - mg, M.stove['y'] + b / 2.0 + mg]
        r = M.stove['room']
        if r:
            if bx[0] - r['x0'] < 250: bx[0] = float(r['x0'])
            if r['x1'] - bx[1] < 250: bx[1] = float(r['x1'])
            if by[0] - r['y0'] < 250: by[0] = float(r['y0'])
            if r['y1'] - by[1] < 250: by[1] = float(r['y1'])
        area = (bx[1] - bx[0]) * (by[1] - by[0]) / 1e6
        M.stove_base = dict(x0=bx[0], x1=bx[1], y0=by[0], y1=by[1], area=area,
                            bricks=int(math.ceil(area / (0.26 * 0.13) * 1.05)), h=65.0, kind=base_kind,
                            plate_t=float(st.get('base_plate_t', 8)), steel_t=float(st.get('base_steel_t', 1)))


def _openings(M):
    nd = nw = 0
    for o in M.p.get('openings') or []:
        raw = str(o['wall']).strip()
        wid = WALL_ALIASES.get(raw.upper(), raw)
        typ = o.get('type', 'window')
        if typ == 'door':
            nd += 1
            name = o.get('name') or 'Д%d' % nd
        else:
            nw += 1
            name = o.get('name') or 'О%d' % nw
        M.openings.append(dict(
            name=name, type=typ, wall=wid, pos=float(o['pos']),
            w=float(o['width']), h=float(o['height']),
            sill=float(o.get('sill', 0 if typ == 'door' else 1000)),
            swing=o.get('swing'), kind=o.get('kind')))


def _walls(M):
    p, L, W, H, t, d, pt, pd = M.p, M.L, M.W, M.H, M.t, M.d, M.pt, M.pd
    step = float(p['walls']['step'])
    header = parse_section(p['walls']['header'])
    ext = [
        ('S', 'Стена Ю (вид снаружи)', 'x', d / 2.0, 0.0, L),
        ('N', 'Стена С (вид изнутри)', 'x', W - d / 2.0, 0.0, L),
        ('W', 'Стена З (вид изнутри)', 'y', d / 2.0, d, W - 2 * d),
        ('E', 'Стена В (вид снаружи)', 'y', L - d / 2.0, d, W - 2 * d),
    ]
    extras = {'S': [t, L - 2 * t], 'N': [t, L - 2 * t], 'W': [], 'E': []}
    for q in M.parts:
        if q['axis'] == 'y':
            if q['ext_a']:
                extras['S'].append(q['at'] - t / 2.0)
            if q['ext_b']:
                extras['N'].append(q['at'] - t / 2.0)
        else:
            if q['ext_a']:
                extras['W'].append(q['at'] - d - t / 2.0)
            if q['ext_b']:
                extras['E'].append(q['at'] - d - t / 2.0)

    known = set(w[0] for w in ext) | set(q['id'] for q in M.parts)
    for o in M.openings:
        if o['wall'] not in known:
            raise ValueError('Проём %s: неизвестная стена %r. Допустимо: S, N, W, E (или Ю, С, З, В) и id перегородок: %s.'
                             % (o['name'], o['wall'], ', '.join(q['id'] for q in M.parts) or '—'))

    tan = M.rtan
    He = H + (L - d) * tan
    tops = {'S': lambda x: H + x * tan, 'N': lambda x: H + x * tan,
            'W': lambda x: H, 'E': lambda x: He}
    wp = p['walls']
    brace = parse_section(wp.get('brace') or wp['stud']) if wp.get('braces') else None

    # Несущие стены (на них лежат стропила и балки перекрытия): при скате вдоль длины — З и В, иначе Ю и С.
    bearing = set(('W', 'E') if M.rx else ('S', 'N'))
    light_w = float(wp.get('light_window_max') or 0) if wp.get('light_windows', True) else 0.0
    prune = float(wp.get('prune_studs') or 0)
    _, cb_, ch_ = parse_section(p['ceiling']['joist'])
    M.ribbon = None
    if M.rx and wp.get('ribbon', True) and He - H > ch_ + 2 * t:
        # балки перекрытия у высокой стены В лежат на ригеле, врезанном в стойки на глубину ribbon_notch
        M.ribbon = dict(z=H, b=cb_, h=ch_, notch=float(wp.get('ribbon_notch') or 20))

    def make(wid, title, axis, at, start, length, tt, depth, exterior, ex, hdr, flat, group):
        wall = Wall(wid, title, axis, at, start, length, H, tt, depth, exterior)
        if exterior and M.rx:
            wall.top = tops[wid]
            wall.H = max(wall.top(0), wall.top(length))
            wall.sloped = abs(wall.top(0) - wall.top(length)) > 1
        ops = []
        for o in M.openings:
            if o['wall'] != wid:
                continue
            o['x0'] = o['pos'] - start
            o['axis'], o['at'], o['exterior'], o['depth'] = axis, at, exterior, depth
            c = o['pos'] + o['w'] / 2.0
            o['mid'] = (c, at) if axis == 'x' else (at, c)
            ops.append(o)
        frame_wall(wall, step, ops, ex, hdr, flat, M.warn,
                   light=(light_w if exterior and wid not in bearing else 0), prune=prune,
                   ribbon=(M.ribbon if wid == 'E' else None))
        for name, sec, ln, q in wall.members:
            M.add(group, name, sec, ln, q)
        if exterior and brace:
            # укосины от верхних углов стены вниз к середине (жёсткость каркаса без ОСП)
            top = wall.top or (lambda x: wall.H)
            for xc, sgn in ((tt, 1), (length - tt, -1)):
                hgt = top(xc) - 3 * tt
                run = min(0.6 * hgt, length / 2.0 - 2 * tt)
                for o in ops:
                    # укосина не должна заходить в проём и его сдвоенные стойки
                    free = (o['x0'] - 2 * tt - xc) if sgn > 0 else (xc - (o['x0'] + o['w'] + 2 * tt))
                    if free < run:
                        run = free
                if run >= 500:
                    wall.braces.append((xc, top(xc) - 2 * tt, xc + sgn * run, tt))
                    M.add(group, 'Укосина', brace, math.hypot(hgt, run), 1)
                else:
                    M.warn('%s: у %s угла проём ближе 0,5 м — укосина не помещается; жёсткость этого угла '
                           'дайте уголками и укосиной в примыкающей стене либо сместите проём.'
                           % (title.split(' (')[0], 'левого' if sgn > 0 else 'правого'))
        M.walls[wid] = wall

    for wid, title, axis, at, start, length in ext:
        make(wid, title, axis, at, start, length, t, d, True, extras[wid], header, False,
             'Каркас наружных стен')
    for q in M.parts:
        length = q['b'] - q['a']
        if length < 300:
            M.warn('Перегородка %s получилась короче 300 мм — проверьте координаты.' % q['id'])
        view = 'вид с юга' if q['axis'] == 'x' else 'вид с востока'
        make(q['id'], 'Перегородка %s (%s)' % (q['id'], view), q['axis'], q['at'], q['a'], length, pt, pd, False,
             q['extras'], (1, pt, pd), True, 'Каркас перегородок')


def _room_openings(M):
    for o in M.openings:
        mx, my = o['mid']
        o['rooms'] = []
        for r in M.rooms:
            tol = 300
            inside = (r['x0'] - tol <= mx <= r['x1'] + tol) and (r['y0'] - tol <= my <= r['y1'] + tol)
            deep = (r['x0'] + tol < mx < r['x1'] - tol) and (r['y0'] + tol < my < r['y1'] - tol)
            if inside and not deep:
                r['open_area'] += o['w'] * o['h'] / 1e6
                o['rooms'].append(r)


def _foundation(M):
    p, L, W, T, Lt = M.p, M.L, M.W, M.T, M.Lt
    f = p['foundation']
    gn, gbb, gh = parse_section(f['grillage'])
    gb = gn * gbb
    M.gsec, M.gb, M.gh = (gn, gbb, gh), gb, gh
    edge = gb / 2.0
    pmax = float(f['pile_step_max'])
    rmax = float(f['row_step_max'])
    n_rows = max(2, int(math.ceil((W - gb) / rmax - 1e-6)) + 1)
    ys = [edge + i * (W - gb) / (n_rows - 1) for i in range(n_rows)]
    # несущие перегородки поперёк бани (на них опираются стропила и балки при скате вдоль длины):
    # под каждой — ось свай и поперечная балка обвязки
    bear = []
    if M.rx:
        bear = sorted(q['at'] for q in M.parts if q['axis'] == 'y' and (q['b'] - q['a']) > 0.6 * W
                      and edge + 600 < q['at'] < L - edge - 600)
    # Балка под стеной З может быть сдвинута внутрь (foundation.wall_w_inset): её внутренняя грань встаёт
    # вровень с внутренней гранью каркаса стены, стена свешивается наружу. Ряды обвязки начинаются от балки.
    ins = float(f.get('wall_w_inset') or 0)
    M.gx0 = ins
    pts = [edge + ins] + bear + [L - edge]
    xs = []
    for a, b in zip(pts, pts[1:]):
        k = max(1, int(math.ceil((b - a) / pmax - 1e-6)))
        xs += [a + i * (b - a) / k for i in range(k)]
    xs.append(L - edge)
    if T > 0:
        mt = max(1, int(math.ceil(T / pmax - 1e-6)))
        xs += [L - edge + T * k / float(mt) for k in range(1, mt + 1)]
    M.rows, M.cols, M.bear_x = ys, xs, bear
    M.piles = [dict(x=x, y=y, kind='main') for y in ys for x in xs]
    M.mid_y = []
    if bear and f.get('bearing_mid_piles'):
        # промежуточные сваи под несущей перегородкой — посередине между рядами
        M.mid_y = [(a + b) / 2.0 for a, b in zip(ys, ys[1:])]
        M.piles += [dict(x=x, y=y, kind='mid') for x in bear for y in M.mid_y]
    group = 'Обвязка по сваям'
    if M.stove and M.stove['pile']:
        sx, sy = M.stove['x'], M.stove['y']
        near = min(math.hypot(sx - q['x'], sy - q['y']) for q in M.piles)
        if near > 400:
            M.piles.append(dict(x=sx, y=sy, kind='stove'))
            M.add(group, 'Балка под печь', M.gsec, 1500, 1)
    cx = [xs[0], xs[-1]] + bear
    if T > 0:
        cx.append(L - edge)
    # балка под стеной В (стена террасы) может быть усилена: пакет из большего числа досок,
    # наружная грань пакета — по наружной грани каркаса
    wn = int(f.get('terrace_wall_boards') or 0)
    cross = []
    bn = int(f.get('bearing_boards') or 0)          # досок в балке под несущей перегородкой; 0 — как вся обвязка
    for c in sorted(set(cx)):
        n, a, b = gn, c - gb / 2.0, c + gb / 2.0
        if bn > gn and any(abs(c - q) < 1 for q in bear):
            n, a, b = bn, c - bn * gbb / 2.0, c + bn * gbb / 2.0
        if T > 0 and abs(c - (L - edge)) < 1 and wn > gn:
            n, a, b = wn, L - wn * gbb, L
        cross.append(dict(x=(a + b) / 2.0, a=a, b=b, n=n, end=(abs(c - xs[0]) < 1 or abs(c - xs[-1]) < 1)))
    seg = (W - gb) / (n_rows - 1) - gb
    one = (1, gbb, gh)
    lap = bool(f.get('lap_joints')) and gn == 2
    M.lap = lap
    if lap:
        # перевязка углов («в замок»): наружная доска ряда — на всю длину, наружная доска торца — между ними,
        # внутренние доски перекрывают стыки наружных. Средний ряд заходит в торцевую балку по той же схеме.
        M.add(group, 'Обвязка ряда: доска наружная, на всю длину', one, Lt - ins, 2)
        M.add(group, 'Обвязка ряда: доска внутренняя', one, Lt - ins - 2 * gbb, n_rows)
        if n_rows > 2:
            M.add(group, 'Обвязка среднего ряда: вторая доска', one, Lt - ins - 4 * gbb, n_rows - 2)
        M.add(group, 'Обвязка торца: доска наружная', one, W - 2 * gbb, 2)
        M.add(group, 'Обвязка торца: доска внутренняя', one, seg, 2)
        if n_rows > 2:
            M.add(group, 'Обвязка торца: доска внутренняя (до среднего ряда)', one, seg + gbb, 2 * (n_rows - 2))
        for c in cross:
            if not c['end']:
                M.add(group, 'Балка обвязки поперечная (встык между рядами)', one, seg, c['n'] * (n_rows - 1))
    else:
        M.add(group, 'Балка обвязки продольная', M.gsec, Lt - ins, n_rows)
        for c in cross:
            M.add(group, 'Балка обвязки поперечная', (c['n'], gbb, gh), seg, n_rows - 1)
    M.cross = cross
    M.cross_x = [c['x'] for c in cross]
    M.row_span = (W - gb) / (n_rows - 1)


def _floor(M):
    p = M.p
    fl = p['floor']
    _, jb, jh = parse_section(fl['joist'])
    step = float(fl['step'])
    M.jb, M.jh = jb, jh
    gb, gh = M.gb, M.gh
    flush = bool(fl.get('flush'))
    if flush and jh > gh:
        M.warn('Лаги %d×%d выше обвязки (%d мм) — в один уровень их не собрать, лаги уложены поверх обвязки. '
               'Возьмите обвязку не ниже лаги или отключите floor.flush.' % (jb, jh, gh))
        flush = False
    M.flush = flush
    M.fb = max(gh, jh) if flush else jh + gh           # от верха лаг до оголовка сваи
    M.blocking_y, M.blocking, M.joist_segs, M.hangers = [], [], [], 0
    g = 'Лаги пола'
    sec = (1, jb, jh)
    bc = float(fl.get('blocking_clear') or 0)
    if flush:
        _floor_flush(M, g, sec, step, bc)
        return
    xs = layout(0, M.Lt, step, jb)
    M.joists_x = xs
    M.add(g, 'Лага', sec, M.W - 2 * jb, len(xs))
    M.add(g, 'Обвязочная доска лаг', sec, M.Lt, 2)
    nd = len([q for q in M.parts if q['axis'] == 'y'])
    if nd:
        M.add(g, 'Лага усиления под перегородку', sec, M.W - 2 * jb, nd)
    if M.stove:
        M.add(g, 'Лага усиления под печь', sec, M.W - 2 * jb, 2)
    # перемычки между лагами: ячейка в свету под лист утеплителя (floor.blocking_clear)
    nb = len([x for x in xs if 0 < x <= M.L + 1])          # пролётов между лагами в утеплённой части
    if bc > 0:
        y = jb + bc
        while y + jb + 150 <= M.W - jb:
            M.blocking_y.append(y)
            y += jb + bc
        if M.blocking_y:
            M.add(g, 'Перемычка между лагами (под утеплитель)', sec, step - jb, len(M.blocking_y) * nb)
    inner = len(M.rows) - 2
    n_sp = (len(xs) - 1 - nb) if M.blocking_y else (len(xs) - 1)
    if inner > 0 and n_sp > 0:
        M.add(g, 'Распорка между лагами', sec, step - jb, inner * n_sp)


def _floor_flush(M, g, sec, step, bc):
    """Лаги в одном уровне с обвязкой: отрезки между рядами обвязки, раскладка от балки к балке.

    Ячейка в свету = шаг − толщина лаги (под утеплитель). Если у следующей балки остаётся ячейка чуть шире
    утеплителя, к балке ставится доборная лага вплотную; если уже — последняя ячейка режется по месту.
    """
    jb, gb = M.jb, M.gb
    clear = step - jb
    beams = sorted(M.cross_x)
    cr = sorted(M.cross, key=lambda c: c['x'])
    ybays = [(a + gb / 2.0, b - gb / 2.0) for a, b in zip(M.rows, M.rows[1:])]
    seg = ybays[0][1] - ybays[0][0]
    reg, sis, part, cells = [], [], [], []
    M.rot, M.blocking_rot, M.terr = None, [], None
    M.gutter = None
    fl = M.p['floor']
    # Опорный брусок (floor.ledger, например "50x50"): пришивается к граням балок заподлицо с низом обвязки,
    # лаги встают на него и оказываются выше обвязки на высоту бруска. На нём стоят развёрнутые лаги сухой
    # комнаты и лаги террасы — вместо опор бруса.
    led_b, led_h, led_on = 50.0, 40.0, False
    if fl.get('ledger'):
        _, led_b, led_h = parse_section(fl['ledger'])
        led_b, led_h, led_on = float(led_b), float(led_h), True
    terr_xs = []
    DP = getattr(M, 'drain_plan', None)
    want_rot = bool(fl.get('dry_joists_across')) and str(fl.get('dry_floor') or '') == 'tongue'
    for ca, cb_ in zip(cr, cr[1:]):
        x0, x1 = ca['b'], cb_['a']
        b = cb_['x']
        warm = b <= M.L + 1
        tj = str(fl.get('terrace_joists') or 'auto').lower()
        if (not warm) and led_on and fl.get('terrace_on_ledger', True) and (
                tj == 'x' or (tj == 'auto' and M.W > x1 - x0)):
            # Терраса, настил вдоль длинной стороны: лаги поперёк (вдоль X), между балкой под стеной В и
            # торцевой балкой, на опорном бруске по граням этих балок. Без утепления.
            ysj = []
            for ya, yb in ybays:
                span = yb - ya - jb
                n_in = max(0, int(math.ceil(span / float(step) - 1e-6)) - 1)
                ysj += [ya + jb / 2.0 + i * span / (n_in + 1.0) for i in range(n_in + 2)]
            M.add(g, 'Лага террасы (поперёк, на опорном бруске)', sec, x1 - x0, len(ysj))
            M.terr = dict(dir='x', xs=[], ys=ysj, x0=x0, x1=x1, rise=led_h + M.jh - M.gh, led_b=led_b, led_h=led_h,
                          bay=(x0, x1), ledger=2 * sum(yb - ya for ya, yb in ybays) / 1000.0, n=len(ysj),
                          beams=(ca, cb_), pitch=(ysj[1] - ysj[0]) if len(ysj) > 1 else step)
            continue
        if (not warm) and led_on and fl.get('terrace_on_ledger', True):
            # терраса: лаги на опорном бруске по граням рядов обвязки; крайние — у стены и у торцевой балки
            a0 = x0 + 50.0 if abs(x0 - M.L) < 1 else x0          # отступ под фасадную обшивку стены
            span = x1 - a0 - 2 * jb
            n_in = max(0, int(math.ceil((span + jb) / float(step) - 1e-6)) - 1)
            xt = [a0 + jb / 2.0 + i * (span + jb) / (n_in + 1.0) for i in range(n_in + 2)]
            for x in xt:
                for y0, y1 in ybays:
                    M.joist_segs.append((x, y0, y1, 'terr'))
            M.add(g, 'Лага террасы (на опорном бруске)', sec, seg, len(xt) * len(ybays))
            terr_xs += xt
            M.terr = dict(dir='y', xs=list(terr_xs), rise=led_h + M.jh - M.gh, led_b=led_b, led_h=led_h, bay=(x0, x1),
                          ledger=(M.terr['ledger'] if M.terr else 0.0) + 2 * len(ybays) * (x1 - x0) / 1000.0,
                          n=(M.terr['n'] if M.terr else 0) + len(xt) * len(ybays))
            continue
        if want_rot and warm and M.rot is None:
            # Сухая комната со шпунтованным полом занимает весь пролёт между поперечными балками: лаги в ней
            # разворачиваются поперёк бани (вдоль X), чтобы доска пола шла вдоль комнаты. Лаги подняты над
            # обвязкой так, чтобы рейка по лагам + шпунт вышли в общий уровень чистого пола, и стоят на опорном
            # бруске, пришитом к балкам обвязки (без опор бруса).
            room = [r for r in M.rooms if r['type'] not in ('steam', 'wash')
                    and r['x0'] <= x0 + 60 and r['x1'] >= x1 - 60 and r['y0'] <= 200 and r['y1'] >= M.W - 200]
            kb = float(fl.get('tongue_batten_t') or 25)
            bt = float(fl.get('tongue_t') or 36)
            rz = M.floor_bu - kb - bt
            if led_on:
                rz = led_h + M.jh - M.gh        # брусок заподлицо с низом обвязки
            if room and not (DP and DP['level']):
                M.warn('Разворот лаг под шпунтованный пол рассчитан на общий уровень пола (floor.level_floor) — '
                       'лаги оставлены вдоль ширины бани.')
            elif room and not (0 <= rz <= M.jh / 2.0):
                M.warn('Разворот лаг под шпунтованный пол: подъём лаг %d мм вне разумных пределов — лаги оставлены '
                       'вдоль ширины бани, проверьте толщины пирога пола.' % rz)
            elif room:
                r = room[0]
                xa, xb = max(x0, r['x0']), min(x1, r['x1'])
                ya, yb = float(r['y0']), float(r['y1'])
                ysj = [ya + jb / 2.0]
                cur = ya + jb
                while yb - jb - cur > clear + 1:
                    ysj.append(cur + clear + jb / 2.0)
                    cur += clear + jb
                ysj.append(yb - jb / 2.0)
                hit = [y for y in ysj if any(abs(y - rw) < gb / 2.0 + jb / 2.0 for rw in M.rows[1:-1])]
                if hit:
                    M.warn('Развёрнутая лага комнаты «%s» (y = %d) попадает на ряд обвязки — сдвиньте ряд свай или '
                           'раскладку.' % (r['name'], hit[0]))
                led = 2 * sum(min(y1, yb) - max(y0, ya) for y0, y1 in ybays) / 1000.0
                M.rot = dict(room=r['name'], x0=xa, x1=xb, y0=ya, y1=yb, ys=ysj, rise=rz, kb=kb, bt=bt,
                             ledger=led, beams=(ca, cb_), bay=(x0, x1), led_b=led_b, led_h=led_h,
                             flush=led_on, top=rz + kb + bt)
                M.add(g, 'Лага комнаты «%s» (поперёк бани, на опорном бруске)' % r['name'], sec, xb - xa, len(ysj))
                if bc > 0:
                    x = xa + bc
                    while x + jb + 150 <= xb:
                        for y_a, y_b in zip(ysj, ysj[1:]):
                            lo, hi = y_a + jb / 2.0, y_b - jb / 2.0
                            cuts = sorted((rw - gb / 2.0, rw + gb / 2.0) for rw in M.rows
                                          if lo < rw + gb / 2.0 and rw - gb / 2.0 < hi)
                            pos = lo
                            for c0, c1 in cuts + [(hi, hi)]:
                                if c0 - pos > 60:
                                    M.blocking_rot.append((x, pos, c0))
                                    M.add(g, 'Перемычка между лагами (под утеплитель)', sec, c0 - pos, 1)
                                pos = max(pos, c1)
                        x += jb + bc
                continue
        wet_here = [r for r in M.rooms if r['type'] in ('steam', 'wash')
                    and r['x0'] >= x0 - 60 and r['x1'] <= x1 + 60]
        if DP and DP.get('mode') == 'gutter' and warm and wet_here:
            # Проливной пол с жёлобом: по оси пролёта — пара лаг с просветом под трубу-жёлоб, остальные лаги
            # делят половины пролёта на равные ячейки не шире плиты утеплителя.
            gw = float(fl.get('gutter_gap') or 130)
            xg = (x0 + x1) / 2.0
            pair = [xg - gw / 2.0 - jb / 2.0, xg + gw / 2.0 + jb / 2.0]
            # Опора высокого края ОСП — на самой обвязке, а не на рейке сбоку стены. Если балка выступает из-под
            # стены хотя бы на высоту подъёма — рейка 25×50 прибивается сверху к выступу. Если обвязка стены
            # свешивается над балкой — к балке изнутри пришиваются доски: сначала заподлицо (закрывают свес),
            # последняя — выше на подъём, на неё и ложится ОСП.
            rise_g = float(fl.get('drain_rise') or 25)
            wf_lo = min(r['x0'] for r in wet_here)
            wf_hi = max(r['x1'] for r in wet_here)

            def _sup(face, wallf, sgn):
                over = (wallf - face) * sgn
                if over <= -rise_g:
                    return dict(kind='lath', nfill=0, add=0.0, tb=jb, face=face, wall=wallf, cx=wallf + sgn * 25.0)
                nfill = int(math.ceil(max(over, 0.0) / jb - 1e-6))
                return dict(kind='boards', nfill=nfill, add=(nfill + 1) * jb, tb=jb, face=face, wall=wallf,
                            cx=face + sgn * (nfill * jb + jb / 2.0))
            s_lo, s_hi = _sup(x0, wf_lo, 1), _sup(x1, wf_hi, -1)
            mids = []
            for a, b in ((x0 + s_lo['add'], pair[0] - jb / 2.0), (pair[1] + jb / 2.0, x1 - s_hi['add'])):
                sub = b - a
                n_in = max(0, int(math.ceil((sub + jb) / float(step) - 1e-6)) - 1)
                cw = (sub - n_in * jb) / (n_in + 1.0)
                for i in range(n_in):
                    mids.append(a + (i + 1) * cw + i * jb + jb / 2.0)
                for i in range(n_in + 1):
                    cells.append((a + i * (cw + jb), a + i * (cw + jb) + cw, warm))
            reg += mids + pair
            # жёлоб лежит между рядами обвязки (ряд он не пересекает): по одному отрезку на пролёт рядов,
            # низкий конец — у внутреннего ряда, там выпуски сходятся под обвязкой
            ylo = min(r['y0'] for r in wet_here)
            yhi = max(r['y1'] for r in wet_here)
            segs = []
            for (ya, yb), row_a, row_b in zip(ybays, M.rows, M.rows[1:]):
                g0, g1 = max(ya + 10, ylo), min(yb - 10, yhi)
                if g1 - g0 < 300:
                    continue
                inner_hi = row_b < M.rows[-1] - 1          # верхний край пролёта — внутренний ряд
                inner_lo = row_a > M.rows[0] + 1
                out = g1 if (inner_hi and not inner_lo) else g0 if (inner_lo and not inner_hi) else g0
                segs.append(dict(y0=g0, y1=g1, out=out, len=g1 - g0))
            nb = sum(s_['nfill'] + 1 for s_ in (s_lo, s_hi) if s_['kind'] == 'boards')
            sup_bays = [(ya, yb) for ya, yb in ybays if min(yb, yhi) - max(ya, ylo) > 300]
            for ya, yb in sup_bays:
                if nb:
                    M.add(g, 'Доска опоры ОСП проливного пола (к балке обвязки)', sec, yb - ya, nb)
            M.gutter = dict(x=xg, gap=gw, pair=pair, mids=mids, bay=(x0, x1), segs=segs,
                            rooms=[r['name'] for r in wet_here], sup=dict(lo=s_lo, hi=s_hi), beam=(ca['a'], ca['b']),
                            sup_x=(s_lo['cx'], s_hi['cx']), sup_bays=sup_bays, elbow=150.0, rise=rise_g)
            continue
        cur = x0
        while True:
            r = x1 - cur
            if r <= clear + 1:
                break
            if warm and r <= clear + jb:
                sis.append(x1 - jb / 2.0)
                x1 -= jb
                break
            reg.append(cur + clear + jb / 2.0)
            cells.append((cur, cur + clear, warm))
            cur += clear + jb
        if x1 - cur > 1:
            cells.append((cur, x1, warm))
    for q in M.parts:
        if q['axis'] != 'y':
            continue
        if any(abs(c - q['at']) <= 150 for c in beams) or any(abs(c - q['at']) <= jb for c in reg + sis):
            continue
        part.append(q['at'])
    for kind, lst in (('reg', reg), ('sister', sis), ('part', part)):
        for x in lst:
            for y0, y1 in ybays:
                M.joist_segs.append((x, y0, y1, kind))
    M.joists_x = sorted(reg + sis + part)
    M.joist_chain = sorted(reg + [c for c in beams[1:-1]] + terr_xs)
    nby = len(ybays)
    M.add(g, 'Лага (отрезок между рядами обвязки)', sec, seg, len(reg) * nby)
    if sis:
        M.add(g, 'Лага доборная вплотную к балке обвязки', sec, seg, len(sis) * nby)
    if part:
        M.add(g, 'Лага усиления под перегородку', sec, seg, len(part) * nby)
    n_st = 0
    if M.stove:
        # две лаги усиления под печью — в том же уровне, на опорах бруса; ставятся под краями печи,
        # а если там уже есть лага или балка — под серединой
        a = float(M.stove['size'][0])
        sx, sy = float(M.stove['x']), float(M.stove['y'])
        st = []
        for c in (sx - a / 2.0 + jb / 2.0, sx + a / 2.0 - jb / 2.0, sx):
            if len(st) == 2:
                break
            if any(abs(c - t) < jb + 60 for t in reg + sis + part + st):
                continue
            if any(abs(c - t) < gb / 2.0 + jb / 2.0 + 60 for t in beams):
                continue
            st.append(c)
        bay = [yb for yb in ybays if yb[0] <= sy <= yb[1]] or [ybays[0]]
        for x in st:
            M.joist_segs.append((x, bay[0][0], bay[0][1], 'stove'))
        n_st = len(st)
        if n_st:
            M.add(g, 'Лага усиления под печь', sec, seg, n_st)
    M.hangers = 2 * ((len(reg) + len(part)) * nby + n_st)
    M.joist_run_house = (seg * nby * len([x for x in reg + sis + part if x <= M.L + 1]) + seg * n_st) / 1000.0
    M.beam_faces_house = seg * nby * (2 * len([c for c in beams if gb < c < M.L - gb]) + 2) / 1000.0
    if M.rot:
        # в пролёте с развёрнутыми лагами грани балок заняты опорным бруском, черепной брусок — по лагам
        M.joist_run_house += (len(M.rot['ys']) - 1) * (M.rot['x1'] - M.rot['x0']) / 1000.0
        M.beam_faces_house -= 2 * seg * nby / 1000.0
    if bc > 0:
        for y0, y1 in ybays:
            y = y0 + bc
            while y + jb + 150 <= y1:
                M.blocking_y.append(y)
                y += jb + bc
        warm_cells = [c for c in cells if c[2] and c[1] - c[0] > 60]
        for y in M.blocking_y:
            for xa, xb, _ in warm_cells:
                M.blocking.append((xa, xb, y))
        for xa, xb, _y in M.blocking:
            M.add(g, 'Перемычка между лагами (под утеплитель)', sec, xb - xa, 1)


def _ceiling(M):
    p = M.p
    _, cb, ch = parse_section(p['ceiling']['joist'])
    step = float(p['ceiling']['step'])
    M.cb, M.ch = cb, ch
    M.cdir = 'y'
    if M.rx:
        # балки идут вдоль ската (по X): стена З → несущие перегородки → ригель на высокой стене В
        M.cdir = 'x'
        g = 'Балки перекрытия'
        rib = getattr(M, 'ribbon', None)
        if rib:
            # крайние балки — внутри помещения, вплотную к стойкам стен Ю и С (пришиваются к ним);
            # у стены В балки лежат на врезном ригеле и заходят на всю его толщину
            ys = layout(M.d, M.W - M.d, step, cb)
            M.cbeam_len = M.L - M.d + rib['notch']
        else:
            ys = layout(0, M.W, step, cb)
            M.cbeam_len = M.L - M.d
            M.add(g, 'Ригель под балки на стене В', (1, cb, ch), M.W - 2 * M.d, 1)
        M.cjoists_x = ys
        M.add(g, 'Балка перекрытия', (1, cb, ch), M.cbeam_len, len(ys))
        return
    lc = M.Lt if p['roof']['type'] == 'gable' else M.L
    xs = layout(0, lc, step, cb)
    M.cjoists_x = xs
    M.add('Балки перекрытия', 'Балка перекрытия', (1, cb, ch), M.W, len(xs))


def _terrace(M):
    if M.T <= 0:
        return
    tp = M.p['terrace']
    pn, pbb, ph = parse_section(tp['post'])
    pb = pn * pbb
    bsec = parse_section(tp['beam'])
    n_posts = max(2, int(math.ceil(M.W / 4500.0 - 1e-6)) + 1)
    ys = [pb / 2.0 + i * (M.W - pb) / (n_posts - 1) for i in range(n_posts)]
    M.terrace_posts = [(M.Lt - pb / 2.0, y) for y in ys]
    for o in M.openings:
        if o['wall'] == 'E' and o['type'] == 'door':
            for y in ys[1:-1]:
                if o['pos'] - pb / 2.0 < y < o['pos'] + o['w'] + pb / 2.0:
                    M.warn('Средний столб террасы стоит напротив двери %s — сдвиньте дверь или столб.' % o['name'])
    M.post_b = pb
    M.tbeam_h = bsec[2]
    g = 'Терраса'
    if not M.rx:
        M.post_h = M.H - bsec[2]
        M.add(g, 'Столб террасы', (pn, pbb, ph), M.post_h, n_posts)
        M.add(g, 'Балка террасы продольная', bsec, M.T, 2)
        M.add(g, 'Балка террасы торцевая', bsec, M.W, 1)
        return
    # Высокая стена со стороны террасы: у террасы свой навес, заведённый под свес основной кровли.
    R = M.roof
    a = math.radians(float(tp.get('roof_pitch') or R['pitch']))
    tt, ct = math.tan(a), math.cos(a)
    _, trb, trh = parse_section(tp.get('rafter') or M.p['roof']['rafter'])
    eo_t = float(tp.get('roof_overhang', 300))
    trv = trh / ct
    zw = R['z_bot'](M.L) - float(tp.get('roof_drop', 150))      # верх стропил навеса у стены
    zbeam = zw - trv - (M.T - pb / 2.0) * tt                   # верх балки по столбам
    post_h = math.floor(zbeam - bsec[2])
    ysr = layout(-R['og'], M.W + R['og'], R['step'], trb)
    if R['og'] <= 0:
        ysr = [y for y in ysr if not (0 < min(y - ysr[0], ysr[-1] - y) < 200)]
    raf = (M.T + eo_t) / ct
    run = R['run']
    M.post_h = post_h
    M.add(g, 'Столб террасы', (pn, pbb, ph), post_h, n_posts)
    M.add(g, 'Балка навеса по столбам', bsec, M.W, 1)
    M.add(g, 'Опорная доска навеса на стене В', (1, trb, trh), M.W, 1)
    M.add(g, 'Стропило навеса террасы', (1, trb, trh), raf, len(ysr))
    M.terr_roof = dict(zw=zw, tan=tt, rv=trv, eo=eo_t, rb=trb, rh=trh, ys=ysr, raf_len=raf, n=len(ysr),
                       area=raf * run / 1e6, post_h=post_h, zbeam=zbeam,
                       z_top=lambda x: zw - (x - M.L) * tt)
    R['planes'].append(dict(name='навес террасы', raf_len=raf, run=run, n_raf=len(ysr)))
    R['area'] += raf * run / 1e6
    R['eave_len'] += run / 1000.0
    R['edge_len'] += 2 * raf / 1000.0
    R['top_len'] += M.W / 1000.0
    R['n_raf_all'] = R['n_raf'] + len(ysr)
    if post_h < 1900:
        M.warn('Навес террасы получается низким: столбы %d мм. Уменьшите уклон навеса (terrace.roof_pitch) '
               'или глубину террасы.' % post_h)


def _roof(M):
    p, Lt, W, H, t, pt, pd = M.p, M.Lt, M.W, M.H, M.t, M.pt, M.pd
    r = p['roof']
    a = math.radians(float(r['pitch']))
    eo, og, step = float(r['eave_overhang']), float(r['gable_overhang']), float(r['step'])
    _, rb, rh = parse_section(r['rafter'])
    tan, cos = math.tan(a), math.cos(a)
    Zb = H + M.ch
    rv = rh / cos
    xs = layout(-og, Lt + og, step, rb)
    g = 'Стропильная система'
    gs = (1, pt, pd)
    R = dict(type=r['type'], a=a, pitch=float(r['pitch']), eo=eo, og=og, step=step,
             rb=rb, rh=rh, rv=rv, Zb=Zb, xs=xs, covering=r.get('covering', 'metal_tile'),
             axis='y', eo_hi=eo, run=Lt + 2 * og)
    if r['type'] == 'shed' and M.rx:
        # Скат вдоль X: низ над стеной З (x=0), верх над стеной В (x=L). Стропила лежат прямо
        # на верхних обвязках стен, рядом с балками перекрытия.
        L, d = M.L, M.d
        eo_hi = float(r.get('eave_overhang_high', eo))
        Zb = H
        xs = layout(-og, W + og, step, rb)                     # положения стропил вдоль Y
        if og <= 0:
            # без боковых свесов крайнее стропило лежит на стене; рядовое почти вплотную к нему не нужно
            xs = [x for x in xs if not (0 < min(x - xs[0], xs[-1] - x) < 200)]
        rise = L * tan
        raf_len = (L + eo + eo_hi) / cos
        M.add(g, 'Стропило', (1, rb, rh), raf_len, len(xs))
        sup = [d]
        for q in M.parts:
            if q['axis'] == 'y' and (q['b'] - q['a']) > 0.6 * W:
                sup.append(q['at'])
                hgt = q['at'] * tan
                if hgt >= 80:
                    n_in = len([y for y in xs if q['a'] <= y <= q['b']])
                    M.add(g, 'Стойка-коротыш под стропило над перегородкой %s' % q['id'], gs, hgt, n_in)
        sup.append(L - d)
        sup.sort()
        # без боковых свесов кровля идёт вровень со стенами Ю и С: обрешётка и покрытие выпускаются
        # за каркас на толщину фасада (roof.rake_cover), торец закрывает торцевая (ветровая) планка
        cov = og if og > 0 else float(r.get('rake_cover', 50))
        R.update(xs=xs, Zb=Zb, eo_hi=eo_hi, axis='x', run=W + 2 * cov, supports=sup, rake_cover=cov,
                 raf_len=raf_len, rise=rise, n_raf=len(xs),
                 area=raf_len * (W + 2 * cov) / 1e6,
                 eave_len=(W + 2 * cov) / 1000.0, edge_len=2 * raf_len / 1000.0,
                 ridge_len=0.0, top_len=(W + 2 * cov) / 1000.0,
                 gable_area=(L + W) * rise / 1e6, slopes=1,
                 ridge_z=Zb + (L + eo_hi) * tan + rv,
                 span=max(b - a_ for a_, b in zip(sup, sup[1:])) / cos)
        R['z_top'] = lambda x: Zb + rv + x * tan               # аргумент — координата X
    elif r['type'] == 'gable':
        raf_len = (W / 2.0 + eo) / cos
        ridge_h = W / 2.0 * tan
        M.add(g, 'Стропило', (1, rb, rh), raf_len, 2 * len(xs))
        M.add(g, 'Коньковая доска', (1, 50, 200), Lt + 2 * og, 1)
        M.add(g, 'Ригель (затяжка)', (1, 50, 100), W / 3.0, len(xs))
        k = 1
        while k * step < W - 1:
            y = k * step
            hgt = min(y, W - y) * tan - t
            if hgt >= 150:
                M.add('Фронтоны', 'Стойка фронтона', gs, hgt, 2)
            k += 1
        R.update(raf_len=raf_len, rise=ridge_h, n_raf=2 * len(xs),
                 area=2 * raf_len * (Lt + 2 * og) / 1e6,
                 eave_len=2 * (Lt + 2 * og) / 1000.0, edge_len=4 * raf_len / 1000.0,
                 ridge_len=(Lt + 2 * og) / 1000.0, top_len=0.0,
                 gable_area=W * ridge_h / 1e6, slopes=2,
                 ridge_z=Zb + ridge_h + rv, span=(W / 2.0 - M.d) / cos)
        R['z_top'] = lambda y: Zb + rv + (W / 2.0 - abs(y - W / 2.0)) * tan
    elif r['type'] == 'shed':
        rise = W * tan
        raf_len = (W + 2 * eo) / cos
        M.add(g, 'Стропило', (1, rb, rh), raf_len, len(xs))
        kn = layout(0, Lt, step, pt)
        if rise - 2 * pt >= 100:
            M.add(g, 'Стойка подстропильной стенки', gs, rise - 2 * pt, len(kn))
            M.add(g, 'Обвязка подстропильной стенки', gs, Lt, 2)
        else:
            M.add(g, 'Подкладочный брус под стропила', gs, Lt, max(1, int(round(rise / pt))))
        k = 1
        while k * step < W - 1:
            hgt = k * step * tan - t
            if hgt >= 150:
                M.add('Фронтоны', 'Стойка боковой зашивки', gs, hgt, 2)
            k += 1
        R.update(raf_len=raf_len, rise=rise, n_raf=len(xs),
                 area=raf_len * (Lt + 2 * og) / 1e6,
                 eave_len=(Lt + 2 * og) / 1000.0, edge_len=2 * raf_len / 1000.0,
                 ridge_len=0.0, top_len=(Lt + 2 * og) / 1000.0,
                 gable_area=(W * rise + Lt * rise) / 1e6, slopes=1,
                 ridge_z=Zb + rise + rv, span=(W - 2 * M.d) / cos)
        R['z_top'] = lambda y: Zb + rv + y * tan
    else:
        raise ValueError('roof.type должен быть "gable" (двускатная) или "shed" (односкатная), получено %r.'
                         % (r['type'],))
    R['z_bot'] = lambda y: R['z_top'](y) - rv
    R['planes'] = [dict(name='скат', raf_len=R['raf_len'], run=R['run'], n_raf=R['n_raf'] // R['slopes'])
                   for _ in range(R['slopes'])]
    R['n_raf_all'] = R['n_raf']
    M.roof = R


def _chimney(M):
    if not M.stove:
        return
    R, W = M.roof, M.W
    sx, sy = M.stove['x'], M.stove['y']
    rx = R['axis'] == 'x'
    along, across = (sx, sy) if rx else (sy, sx)       # вдоль ската / поперёк (по шагу стропил)
    if R['type'] == 'gable':
        d = abs(sy - W / 2.0)
    else:
        d = (M.L - sx) if rx else (W - sy)
    exit_z = R['z_top'](along)
    above = M.stove.get('above')
    if above:
        top = exit_z + float(above)
        rule = 'по стандарту исполнителя: %d мм над кровлей, оголовок с искрогасителем' % above
    elif d <= 1500:
        top = R['ridge_z'] + 500
        rule = 'труба ближе 1,5 м к коньку — на 0,5 м выше конька'
    elif d <= 3000:
        top = R['ridge_z']
        rule = 'труба в 1,5–3 м от конька — не ниже конька'
    else:
        top = R['ridge_z'] - d * math.tan(math.radians(10))
        rule = 'труба дальше 3 м от конька — не ниже линии 10° от конька'
    if not above:
        if exit_z + 500 > top:
            top = exit_z + 500
            rule = 'не менее 0,5 м над кровлей в месте прохода'
        if top < 5300:
            top = 5300.0
            rule = 'высота дымохода от колосника не менее 5 м (СП 7.13130)'
    length = top - M.stove['height']
    M.chimney = dict(top=top, exit_z=exit_z, length=length, rule=rule,
                     above_roof=top - exit_z, dist_ridge=d)
    # разделка: от сэндвича до дерева не менее 130 мм
    try:
        r_out = float(M.stove['d'].split('/')[-1]) / 2.0
    except ValueError:
        r_out = 100.0
    near = []
    for name, xs, b in (('стропила', R['xs'], R['rb']), ('балки перекрытия', M.cjoists_x, M.cb)):
        gap = min(abs(across - x) for x in xs) - b / 2.0 - r_out
        if gap < 130:
            near.append('%s (%d мм)' % (name, max(0, gap)))
    if R['type'] == 'gable' and abs(sy - W / 2.0) - 25 - r_out < 130:
        near.append('коньковой доски (%d мм)' % max(0, abs(sy - W / 2.0) - 25 - r_out))
    if near:
        step = R['step']
        best = (math.floor(across / step) + 0.5) * step
        M.warn('Дымоход проходит ближе 130 мм от: %s. Сдвиньте печь, чтобы труба шла посередине между '
               'балками (например, stove.%s = %d), или предусмотрите разделку с ригелями.'
               % (', '.join(near), 'y' if rx else 'x', best))


def _limit(table, b, h, step):
    row = (table or {}).get(sec_key(b, h))
    if not row:
        return None
    steps = sorted(int(s) for s in row)
    if step <= steps[0]:
        return row[str(steps[0])]
    for a, b in zip(steps, steps[1:]):
        if step <= b:                       # между колонками — линейная интерполяция
            la, lb = float(row[str(a)]), float(row[str(b)])
            return int(la + (lb - la) * (step - a) / float(b - a))
    last = steps[-1]
    if step <= last * 1.1:                  # чуть шире последней колонки (630 при колонке 600) — по прочности
        return int(float(row[str(last)]) * (last / float(step)) ** 0.5)
    return None


def _checks(M):
    p, R = M.p, M.roof
    lim = p.get('limits') or {}
    stock = float(p['stock']['length'])
    fl = _limit(lim.get('floor_joist'), M.jb, M.jh, float(p['floor']['step']))
    if fl is None:
        M.warn('Для лаг %d×%d с шагом %s нет строки в таблице пролётов — проверьте пролёт вручную.'
               % (M.jb, M.jh, p['floor']['step']))
    elif M.row_span > fl:
        M.warn('Пролёт лаг пола %d мм больше допустимого %d мм для сечения %d×%d — добавьте ряд свай '
               '(foundation.row_step_max) или увеличьте сечение.' % (M.row_span, fl, M.jb, M.jh))
    if M.rx:
        supports = R['supports']
    else:
        supports = sorted([M.d] + [q['at'] for q in M.parts if q['axis'] == 'x'
                                   and (q['b'] - q['a']) > 0.6 * M.L] + [M.W - M.d])
    cspan = max(b - a for a, b in zip(supports, supports[1:]))
    cl = _limit(lim.get('ceiling_joist'), M.cb, M.ch, float(p['ceiling']['step']))
    if cl is None:
        M.warn('Для балок перекрытия %d×%d нет строки в таблице пролётов — проверьте пролёт вручную.'
               % (M.cb, M.ch))
    elif cspan > cl:
        M.warn('Пролёт балок перекрытия %d мм больше допустимого %d мм для сечения %d×%d — увеличьте сечение '
               'или поставьте прогон/несущую перегородку.' % (cspan, cl, M.cb, M.ch))
    rl = _limit(lim.get('rafter'), R['rb'], R['rh'], R['step'])
    if rl is None:
        M.warn('Для стропил %d×%d нет строки в таблице пролётов — проверьте пролёт вручную.'
               % (R['rb'], R['rh']))
    elif R['span'] > rl:
        M.warn('Пролёт стропила %d мм больше допустимого %d мм для сечения %d×%d — увеличьте сечение, '
               'уменьшите шаг или добавьте прогон со стойками.' % (R['span'], rl, R['rb'], R['rh']))
    if R['raf_len'] > stock:
        M.warn('Длина стропила %d мм больше доски %d мм — закажите доску нужной длины или предусмотрите '
               'сращивание на опоре.' % (R['raf_len'], stock))
    if M.W > stock:
        M.warn('Ширина бани %d мм больше длины доски %d мм: лаги и балки перекрытия придётся сращивать '
               'на внутреннем ряду свай/несущей перегородке.' % (M.W, stock))
    if float(R['pitch']) < 12 and R['covering'] == 'metal_tile':
        M.warn('Уклон %s° мал для металлочерепицы (минимум около 12–14°) — возьмите профнастил или фальц.'
               % R['pitch'])
    if M.H - 3 * M.t > stock / 2.0:
        M.warn('Стойка длиной %d мм: из доски %d мм выходит только одна стойка, много обрезков.'
               % (M.H - 3 * M.t, stock))
    steam = [r for r in M.rooms if r['type'] == 'steam']
    if steam and M.stove and not (steam[0]['x0'] <= M.stove['x'] <= steam[0]['x1']
                                  and steam[0]['y0'] <= M.stove['y'] <= steam[0]['y1']):
        M.warn('Печь стоит вне парной — проверьте stove.x и stove.y.')


# --------------------------------------------------------------------------- #
#  Оценка несущей способности обвязки и нагрузок на сваи
# --------------------------------------------------------------------------- #
def _cont(spans, q=None):
    """Неразрезная балка под равномерной нагрузкой: опорные моменты, реакции опор, наибольший момент.

    q — нагрузка по пролётам (по умолчанию 1 во всех пролётах)."""
    n = len(spans)
    q = [float(v) for v in q] if q is not None else [1.0] * n
    if n == 1:
        return [0.0, 0.0], [q[0] * spans[0] / 2.0] * 2, q[0] * spans[0] ** 2 / 8.0
    k = n - 1
    A = [[0.0] * k for _ in range(k)]
    B = [0.0] * k
    for i in range(k):
        l1, l2 = spans[i], spans[i + 1]
        A[i][i] = 2.0 * (l1 + l2)
        if i > 0:
            A[i][i - 1] = l1
        if i < k - 1:
            A[i][i + 1] = l2
        B[i] = -(q[i] * l1 ** 3 + q[i + 1] * l2 ** 3) / 4.0
    for i in range(k):
        piv = A[i][i]
        A[i] = [v / piv for v in A[i]]
        B[i] /= piv
        for r in range(k):
            if r != i and A[r][i]:
                fct = A[r][i]
                A[r] = [v - fct * w for v, w in zip(A[r], A[i])]
                B[r] -= fct * B[i]
    Ms = [0.0] + B + [0.0]
    Rs = []
    for i in range(n + 1):
        r = 0.0
        if i > 0:
            l = spans[i - 1]
            r += q[i - 1] * l / 2.0 + (Ms[i - 1] - Ms[i]) / l
        if i < n:
            l = spans[i]
            r += q[i] * l / 2.0 + (Ms[i + 1] - Ms[i]) / l
        Rs.append(r)
    mmax = max(abs(m) for m in Ms)
    for i, l in enumerate(spans):                       # пролётные моменты
        v = q[i] * l / 2.0 + (Ms[i + 1] - Ms[i]) / l
        if q[i] > 1e-9 and 0.0 < v / q[i] < l:
            mmax = max(mmax, abs(Ms[i] + v * v / (2.0 * q[i])))
    return Ms, Rs, mmax


def _bearing(M):
    """Упрощённая проверка обвязки на изгиб и сбор нагрузок на сваи (расчётные нагрузки).

    Это оценка для выбора сечения, а не расчёт конструктора: балки считаются неразрезными,
    нагрузки — равномерными, совместная работа обвязки с лагами и стенами не учитывается."""
    p = M.p
    ld = p.get('loads') or {}
    if not ld.get('enabled', True) or not ld:
        M.bearing = None
        return
    R = M.roof
    W, L, T = M.W, M.L, M.T
    qr = float(ld['snow_kpa']) * float(ld.get('snow_factor', 1.4)) + float(ld['roof_dead_kpa']) * 1.1
    qf = float(ld['floor_dead_kpa']) * 1.1 + float(ld['floor_live_kpa']) * 1.3
    qc = float(ld['ceiling_kpa'])
    ww = float(ld['wall_kn_m'])
    Rb = float(ld['r_bend_mpa'])
    gn, gbb, gh = M.gsec
    Wg = gn * gbb * gh ** 2 / 6.0                        # мм³
    Wj = 2 * M.jb * M.jh ** 2 / 6.0                      # две лаги под перегородкой
    rows, cols = M.rows, M.cols
    rs = M.row_span / 1000.0
    if getattr(M, 'flush', False):
        # лаги в уровне обвязки — разрезные отрезки: на ряд приходит по половине пролёта с каждой стороны
        kr = [rs / 2.0] + [rs] * (len(rows) - 2) + [rs / 2.0]
    else:
        _, kr, _ = _cont([rs] * (len(rows) - 1))
    step = float(R['step']) / 1000.0
    og, eo = R['og'] / 1000.0, R['eo'] / 1000.0

    # --- погонные нагрузки на продольные ряды обвязки, кН/м ---
    w = [k * qf for k in kr]
    for i in (0, len(rows) - 1):
        w[i] += ww
        if M.rx:
            w[i] += qr * (og + step / 2.0)
        else:
            w[i] += qr * (W / 2000.0 + eo) + qc * W / 2000.0
    sx = [(b - a) / 1000.0 for a, b in zip(cols, cols[1:])]
    rot = getattr(M, 'rot', None)
    # в пролёте с развёрнутыми лагами пол опирается не на ряды, а на поперечные балки
    fr = [0.0] * len(sx)
    if rot:
        r0, r1 = rot['bay']
        for j, (a, b) in enumerate(zip(cols, cols[1:])):
            fr[j] = max(0.0, min(b, r1) - max(a, r0)) / (b - a)
    terr = getattr(M, 'terr', None)
    terr_x = terr if (terr and terr.get('dir') == 'x') else None
    if terr_x:
        r0, r1 = terr_x['bay']
        for j, (a, b) in enumerate(zip(cols, cols[1:])):
            fr[j] = min(1.0, fr[j] + max(0.0, min(b, r1) - max(a, r0)) / (b - a))
    pile = {}
    res_rows = []
    for i, y in enumerate(rows):
        qs = [w[i] - kr[i] * qf * fr[j] for j in range(len(sx))]
        _, rx_, mx = _cont(sx, qs)
        for j, x in enumerate(cols):
            pile[(round(x), round(y))] = rx_[j]
        res_rows.append(dict(y=y, w=max(qs), sigma=mx * 1e6 / Wg))
    Wb = dict((round(c['x']), c['n'] * gbb * gh ** 2 / 6.0) for c in M.cross)
    rot_w = {}
    if rot:
        for c in rot['beams']:
            rot_w[round(c['x'])] = qf * (rot['x1'] - rot['x0']) / 2000.0
    if terr_x:
        for c in terr_x['beams']:
            rot_w[round(c['x'])] = rot_w.get(round(c['x']), 0.0) + qf * (terr_x['x1'] - terr_x['x0']) / 2000.0

    # --- поперечные несущие линии (скат вдоль длины): стены З, В и несущие перегородки ---
    res_cross = []
    if M.rx:
        sup = R['supports']
        _, ks, _ = _cont([(b - a) / 1000.0 for a, b in zip(sup, sup[1:])])
        for n, xs_ in enumerate(sup):
            wl = ks[n] * (qr + qc) + ww
            name = 'несущая перегородка'
            if n == 0:
                wl += qr * eo
                name = 'стена З'
            elif n == len(sup) - 1:
                wl += qr * R['eo_hi'] / 1000.0
                name = 'стена В'
                if M.terr_roof:
                    wl += qr * T / 2000.0
            on_beam = [c for c in M.cross_x if abs(c - xs_) <= 150]
            ys = list(rows)
            if on_beam and M.mid_y and any(abs(b - xs_) <= 150 for b in M.bear_x):
                ys = sorted(ys + M.mid_y)
            _, ky, my = _cont([(b - a) / 1000.0 for a, b in zip(ys, ys[1:])])
            wm = Wb[round(on_beam[0])] if on_beam else Wj
            if on_beam:
                wl += rot_w.pop(round(on_beam[0]), 0.0)   # пол комнаты с развёрнутыми лагами
            res_cross.append(dict(x=xs_, name=name, w=wl, sigma=wl * my * 1e6 / wm, on_beam=bool(on_beam),
                                  member=('обвязка' if on_beam else '2 лаги')))
            col = min(cols, key=lambda c: abs(c - xs_))
            for k, y in enumerate(ys):
                key = (round(col if abs(col - xs_) <= 150 else xs_), round(y))
                pile[key] = pile.get(key, 0.0) + wl * ky[k]
            if not on_beam:
                M.warn('%s (x = %d) стоит не над поперечной балкой обвязки: нагрузка %.1f кН/м идёт через лаги.'
                       % (name.capitalize(), xs_, wl))
        if M.terr_roof:
            # столбы навеса террасы стоят на крайней оси свай
            pt = qr * (T / 2000.0 + M.terr_roof['eo'] / 1000.0) * W / 1000.0
            ends = [(round(cols[-1]), round(rows[0])), (round(cols[-1]), round(rows[-1]))]
            for key in ends:
                pile[key] = pile.get(key, 0.0) + pt / 2.0
    for cxr, wl in sorted(rot_w.items()):
        # поперечные балки под развёрнутыми лагами, не попавшие в несущие линии кровли
        ys = list(rows)
        _, ky, my = _cont([(b - a) / 1000.0 for a, b in zip(ys, ys[1:])])
        res_cross.append(dict(x=cxr, name='балка под лагами пола', w=wl, sigma=wl * my * 1e6 / Wb[cxr],
                              on_beam=True, member='обвязка'))
        col = min(cols, key=lambda c: abs(c - cxr))
        for k, y in enumerate(ys):
            key = (round(col), round(y))
            pile[key] = pile.get(key, 0.0) + wl * ky[k]
    real = set((round(q['x']), round(q['y'])) for q in M.piles)
    pl = dict((k, v) for k, v in pile.items() if k in real)
    lost = sum(v for k, v in pile.items() if k not in real)
    kmax = max(pl, key=pl.get)
    pd = p['foundation']['pile_d']
    ref = (ld.get('pile_ref_kn') or {}).get(str(int(pd)))
    M.bearing = dict(qr=qr, qf=qf, Rb=Rb, rows=res_rows, cross=res_cross, piles=pl, pile_max=(kmax, pl[kmax]),
                     pile_ref=ref, total=sum(pile.values()), off_pile=lost)
    gname = ('%d×' % gn if gn > 1 else '') + '%d×%d' % (gbb, gh)
    bad = [r for r in res_rows if r['sigma'] > Rb * 1.03]
    if bad:
        r = max(bad, key=lambda r: r['sigma'])
        M.warn('Обвязка %s не проходит по изгибу: ряд свай y = %d, нагрузка %.1f кН/м, напряжение %.0f МПа при '
               'допустимых %.0f МПа — увеличьте сечение обвязки или уменьшите шаг свай.'
               % (gname, r['y'], r['w'], r['sigma'], Rb))
    for c in res_cross:
        if c['sigma'] > Rb * 1.03:
            M.warn('%s (x = %d): %s под ней не проходит по изгибу — %.1f кН/м, %.0f МПа при допустимых %.0f МПа. '
                   'Варианты: сваи посередине пролёта (foundation.bearing_mid_piles), более высокая обвязка, пакет из 3 досок под стеной В (foundation.terrace_wall_boards).'
                   % (c['name'].capitalize(), c['x'], c['member'], c['w'], c['sigma'], Rb))
    if ref and pl[kmax] > ref:
        M.warn('Самая нагруженная свая (x = %d, y = %d) получает около %.1f т расчётной нагрузки — больше ориентира '
               '%.1f т для свай Ø%d. Нужны сваи большего диаметра в этих точках, дополнительные сваи или '
               'подтверждение несущей способности по грунту.' % (kmax[0], kmax[1], pl[kmax] / 9.81, ref / 9.81, pd))
