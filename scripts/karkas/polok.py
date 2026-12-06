# -*- coding: utf-8 -*-
"""Полок парной и выдвижная лавка под ним: геометрия, листы, детали для спецификации и раскроя.

Полок ставится у стены напротив печи. Спереди у него нет стоек — под ним ходит лавка, — поэтому передняя
кромка лежит на одной балке во всю длину, а концы балки — на опорных брусках торцевых стен.
Лавка катится на колёсах по направляющим брускам, пришитым к торцевым стенам: четыре опорных колеса несут вес,
четыре боковых (осью вертикально) катятся по стенам и не дают лавке перекоситься и заклинить.

Местные координаты: u — вдоль полка (0 — чистовая грань одной торцевой стены), v — от стены полка в комнату
(0 — чистовая грань стены), z — вверх от чистого пола.
"""
import math
import re

from .draw import Sheet
from .params import parse_section, sec_str

OPP = {'W': 'E', 'E': 'W', 'S': 'N', 'N': 'S'}
RU = {'W': 'З', 'E': 'В', 'S': 'Ю', 'N': 'С'}
GROUP = 'Полок и лавка'
BAR_NAME = 'Брусок полка 50×70, липа/осина'
WHEEL_NAME = 'Колесо неповоротное в стальной обойме'


def up(v):
    return int(math.ceil(v - 1e-6))


def _r5(v):
    return int(round(v / 5.0)) * 5


def _wh(name):
    m = re.search(r'(\d+)\s*[×xх]\s*(\d+)', name or '')
    return (float(m.group(1)), float(m.group(2))) if m else (28.0, 90.0)


def _short(name):
    return (name or '').split(',')[0].strip()


def _spread(length, bw, g=10.0):
    """Сколько досок шириной bw уложить на длине length и какой между ними зазор."""
    n = max(1, int((length + g) // (bw + g)))
    gap = (length - n * bw) / (n - 1) if n > 1 else 0.0
    if gap > 12 and (length - (n + 1) * bw) / n >= 5:
        n += 1
        gap = (length - n * bw) / (n - 1)
    return n, gap


def _bend(b, h, n, span, q, pt, e=10000.0):
    """Балка на двух опорах: прогиб (мм) и напряжение (МПа) от погонной нагрузки q (Н/мм) и силы pt (Н) в середине."""
    i = n * b * h ** 3 / 12.0
    w = n * b * h ** 2 / 6.0
    d = 5 * q * span ** 4 / (384 * e * i) + pt * span ** 3 / (48 * e * i)
    return d, (q * span ** 2 / 8.0 + pt * span / 4.0) / w


def _wall_title(M, r, side):
    for w in M.walls.values():
        hd = w.depth / 2.0
        if side == 'S' and w.axis == 'x' and abs(w.at + hd - r['y0']) < 30 and w.start <= r['x0'] + 60:
            return w.title.split(' (')[0]
        if side == 'N' and w.axis == 'x' and abs(w.at - hd - r['y1']) < 30 and w.start <= r['x0'] + 60:
            return w.title.split(' (')[0]
        if side == 'W' and w.axis == 'y' and abs(w.at + hd - r['x0']) < 30 and w.start <= r['y0'] + 60:
            return w.title.split(' (')[0]
        if side == 'E' and w.axis == 'y' and abs(w.at - hd - r['x1']) < 30 and w.start <= r['y0'] + 60:
            return w.title.split(' (')[0]
    return 'Стена ' + RU[side]


# --------------------------------------------------------------------------- #
#  Геометрия
# --------------------------------------------------------------------------- #
def plan(M):
    from .frame import WALL_ALIASES
    M.polok = None
    pp = M.p.get('polok') or {}
    if not pp.get('enabled', True):
        return
    steam = [r for r in M.rooms if r['type'] == 'steam']
    if not steam:
        return
    st = M.stove
    r = st['room'] if st and st.get('room') else steam[0]
    fin = float(pp.get('wall_finish', 35))
    D = float(pp.get('depth', 600))
    F = M.p['finish']
    bt, bw = _wh(F.get('polok'))
    _, bb, bh = parse_section(pp.get('beam', '40x150'))
    _, rb, rh = parse_section(pp.get('bar', '50x70'))
    step, t = float(M.p['walls']['step']), M.t

    ops = {'W': [], 'E': [], 'S': [], 'N': []}
    for o in M.openings:
        if not any(q is r for q in o.get('rooms', [])):
            continue
        if o['axis'] == 'x':
            ops['S' if o['at'] < (r['y0'] + r['y1']) / 2.0 else 'N'].append(o)
        else:
            ops['W' if o['at'] < (r['x0'] + r['x1']) / 2.0 else 'E'].append(o)

    gaps = None
    if st and st.get('room') is r:
        a, b = [float(v) for v in st['size']]
        gaps = {'W': st['x'] - a / 2.0 - r['x0'], 'E': r['x1'] - st['x'] - a / 2.0,
                'S': st['y'] - b / 2.0 - r['y0'], 'N': r['y1'] - st['y'] - b / 2.0}

    def wall_len(s):
        return (r['h'] if s in ('W', 'E') else r['w']) - 2 * fin

    def fits(s):
        return not any(o['type'] == 'door' for o in ops[s]) and wall_len(s) >= 1500

    want = WALL_ALIASES.get(str(pp.get('wall') or '').strip().upper())
    if want:
        cands = [want]
    elif gaps:
        cands = [OPP[s] for s in sorted(gaps, key=lambda k: (gaps[k], k))]     # печь у стены s — полок напротив
    else:
        cands = sorted('WNES', key=lambda s: -wall_len(s))
    side = next((s for s in cands if fits(s)), None)
    if side is None:
        side = cands[0]
        M.warn('Полок: у стены %s дверь или стена короче 1,5 м — проверьте лист полка, задайте polok.wall.' % RU[side])
    elif gaps and not want and side != cands[0]:
        M.warn('Полок: прямо напротив печи (стена %s) — дверь или стена короче 1,5 м; полок поставлен у стены %s.'
               % (RU[cands[0]], RU[side]))

    if side in ('W', 'E'):
        U, V = r['h'] - 2 * fin, r['w'] - 2 * fin
        u_of = lambda x, y: y - (r['y0'] + fin)
        v_of = (lambda x, y: x - (r['x0'] + fin)) if side == 'W' else (lambda x, y: (r['x1'] - fin) - x)
        ends = ('S', 'N')
    else:
        U, V = r['w'] - 2 * fin, r['h'] - 2 * fin
        u_of = lambda x, y: x - (r['x0'] + fin)
        v_of = (lambda x, y: y - (r['y0'] + fin)) if side == 'S' else (lambda x, y: (r['y1'] - fin) - y)
        ends = ('W', 'E')

    def span(o):
        if o['axis'] == 'x':
            pts = [(o['pos'], o['at']), (o['pos'] + o['w'], o['at'])]
        else:
            pts = [(o['at'], o['pos']), (o['at'], o['pos'] + o['w'])]
        return sorted(v_of(*q) for q in pts), sorted(u_of(*q) for q in pts)

    clear = M.clear or (M.H - M.floor_bu - float(F.get('ceiling_buildup', 15)))
    Hp = float(pp.get('height') or min(900, max(700, _r5(clear - 1100))))
    zt = Hp - bt
    P = dict(room=r['name'], side=side, wall=_wall_title(M, r, side), ends=ends,
             end_walls=[_wall_title(M, r, e) for e in ends], opp_wall=_wall_title(M, r, OPP[side]),
             U=U, V=V, D=D, fin=fin, Hp=Hp, zt=zt, clear=clear, bt=bt, bw=bw, bb=bb, bh=bh, rb=rb, rh=rh,
             floor_bu=M.floor_bu, stock_len=int(pp.get('stock_len', 3000)), bench=None, ops=[], stove=None,
             opposite=bool(gaps and side == cands[0]))
    x0, x1, y0, y1 = r['x0'] + fin, r['x1'] - fin, r['y0'] + fin, r['y1'] - fin
    P['rect'] = {'W': (x0, y0, x0 + D, y1), 'E': (x1 - D, y0, x1, y1),
                 'S': (x0, y0, x1, y0 + D), 'N': (x0, y1 - D, x1, y1)}[side]      # полок на общем плане
    for s_ in ('W', 'E', 'S', 'N'):
        for o in ops[s_]:
            vs, us = span(o)
            P['ops'].append(dict(side=s_, where=('wall' if s_ == side else 'opp' if s_ == OPP[side] else
                                                 'end0' if s_ == ends[0] else 'end1'),
                                 v=vs, u=us, name=o['name'], type=o['type']))
            if s_ == side and o['type'] != 'door' and o['sill'] - M.floor_bu < Hp + 250:
                M.warn('Полок: окно %s над полком — низ окна ближе 250 мм к настилу; поднимите окно или сдвиньте полок.'
                       % o['name'])
    sv = None
    if gaps:
        a, b = [float(v) for v in st['size']]
        cs = [(st['x'] + i * a / 2.0, st['y'] + j * b / 2.0) for i in (-1, 1) for j in (-1, 1)]
        vv, uu = sorted(v_of(*q) for q in cs), sorted(u_of(*q) for q in cs)
        sv = vv[0]
        P['stove'] = dict(v=(vv[0], vv[-1]), u=(uu[0], uu[-1]), h=float(st.get('height', 850)))
        P['d_shelf'] = sv - D
        if sv - D < 500:
            M.warn('Полок: от кромки полка до печи %d мм — меньше 500 мм; проверьте по паспорту печи или уменьшите '
                   'polok.depth.' % round(sv - D))

    # ---- полок ----
    beam_len = up(U - 4)
    n_f = up((bh + bt) / bw)                            # лобовые доски закрывают балку и торцы настила
    sb_len = up(D - bt - 10)
    n_s, g_s = _spread(U - 10, bw)
    bar_len = 300.0
    d_s, sig_s = _bend(bb, bh, 1, U - rb, 1.0, 1000.0)
    r_lim = 0.8 * float(M.p['loads'].get('r_bend_mpa', 13))
    if d_s > (U - rb) / 250.0 or sig_s > r_lim:
        M.warn('Полок: передняя балка %s на пролёте %d мм прогибается на %d мм (напряжение %.1f МПа) — возьмите '
               'сечение больше (polok.beam).' % (sec_str(bb, bh), U - rb, round(d_s), sig_s))
    P.update(beam_len=beam_len, n_f=n_f, sb_len=sb_len, n_s=n_s, g_s=g_s, bar_len=bar_len, d_s=d_s, sig_s=sig_s)
    parts = [
        dict(pos=1, name='Задний опорный брусок полка', mat='bar', b=rb, h=rh, length=up(U), qty=1),
        dict(pos=2, name='Передняя балка полка', mat='pine', b=bb, h=bh, length=beam_len, qty=1),
        dict(pos=3, name='Опорный брусок под конец балки', mat='bar', b=rb, h=rh, length=up(bar_len), qty=2),
        dict(pos=4, name='Настил полка', mat='lime', b=bt, h=bw, length=sb_len, qty=n_s),
        dict(pos=5, name='Лобовая доска полка', mat='lime', b=bt, h=bw, length=beam_len, qty=n_f),
    ]
    n_block = 2 * 2                                     # закладные под опорные бруски балки
    fast = dict(s140=2 * (up(U / step) + 1) + 2 * 4, s100=4, s50=n_s * 4 + n_f * up(beam_len / 400.0), s25=0)

    # ---- выдвижная лавка ----
    bn = pp.get('bench') or {}
    if bn.get('enabled', True):
        Db, lip = float(bn.get('depth', 400)), float(bn.get('lip', 20))
        _, cb, ch = parse_section(bn.get('beam', '40x150'))
        _, kb, kw = parse_section(bn.get('plank', '40x100'))
        wd, wh = float(bn.get('wheel_d', 50)), float(bn.get('wheel_h', 73))
        wpl = [float(v) for v in bn.get('wheel_plate', [100, 85])]
        play, eg = float(bn.get('play', 2)), float(bn.get('end_gap', 8))
        sb = float(bn.get('stop', 50))
        stack = bt + ch + kb + wh
        g_top = float(_r5(float(bn.get('height', 450)) - stack))
        top = g_top + stack
        casing = float(pp.get('casing', 70))
        v_lim, why = V - 50.0, ''
        for e in ends:
            for o in ops[e]:
                vs, _ = span(o)
                if o['type'] != 'door' and o['sill'] - M.floor_bu > top + 250:
                    continue
                if vs[0] < D:
                    M.warn('Полок: проём %s попадает в зону полка у торцевой стены — сдвиньте проём или полок.' % o['name'])
                if vs[0] - casing < v_lim:
                    v_lim, why = vs[0] - casing, 'дверью %s' % o['name'] if o['type'] == 'door' else 'окном %s' % o['name']
        if sv is not None and sv - 150 < v_lim:
            v_lim, why = sv - 150, 'печью'
        f_in = D - 20 - lip                             # передняя грань рамы задвинутой лавки
        f_out = min(D + Db, v_lim - sb)
        if bn.get('travel'):
            f_out = min(f_out, f_in + float(bn['travel']))
        f_out = math.floor(f_out / 5.0) * 5.0
        if f_out >= D + Db - 1:
            why = ''
        travel, expose = f_out - f_in, f_out + lip - D
        Lb = up(U - 2 * eg)
        e_off = wh + play                               # торцевая поперечина отступает на высоту бокового колеса
        n_mid = max(0, int(round(Lb / 800.0)) - 1)
        n_b, g_b = _spread(Lb, bw)
        u_w = eg + wpl[1] / 2.0 + 0.5                   # ось опорного колеса от стены
        guide_w = rh
        if u_w + 12 > guide_w - 4:
            M.warn('Лавка: опорное колесо сходит с направляющей %d мм — возьмите брусок шире (polok.bar) или колесо '
                   'с площадкой уже.' % guide_w)
        guide_len = up(f_out + sb)
        d_b, sig_b = _bend(cb, ch, 2, Lb - 2 * u_w, 3000.0 / max(1.0, Lb - 2 * u_w), 1200.0)
        if d_b > (Lb - 2 * u_w) / 250.0 or sig_b > r_lim:
            M.warn('Лавка: балки %s на пролёте %d мм прогибаются на %d мм — возьмите сечение больше '
                   '(polok.bench.beam).' % (sec_str(cb, ch), Lb - 2 * u_w, round(d_b)))
        skew = play / max(1.0, Db / 2.0 - cb - wpl[0] / 2.0)
        if expose < 200:
            M.warn('Лавка выезжает из-под полка только на %d мм (ход ограничен %s) — как ступень и сиденье узка; '
                   'сдвиньте дверь, уменьшите polok.depth или откажитесь от лавки (polok.bench.enabled: false).'
                   % (round(expose), why or 'размерами парной'))
        if sv is not None:
            d_out = sv - (f_out + lip)
            if d_out < 500:
                M.warn('Выдвинутая лавка — в %d мм от печи (задвинутая — под полком, до печи %d мм). По паспортам '
                       'печей до дерева обычно не менее 500 мм: держите лавку задвинутой, когда печь топится без '
                       'присмотра, либо поставьте экран / сократите ход (polok.bench.travel).'
                       % (round(d_out), round(sv - D)))
        else:
            d_out = None
        back0 = f_in - Db + wpl[0] / 2.0 - wd / 2.0 - 100.0    # задний упор: брусок на направляющей под заднее колесо
        vol = (2 * cb * ch * Lb + (2 + n_mid) * cb * ch * (Db - 2 * cb) + 2 * kb * kw * Db
               + n_b * bt * bw * (Db + lip)) / 1e9
        P['bench'] = dict(Db=Db, lip=lip, cb=cb, ch=ch, kb=kb, kw=kw, wd=wd, wh=wh, wpl=wpl, play=play, eg=eg, sb=sb,
                          g_top=g_top, top=top, f_in=f_in, f_out=f_out, travel=travel, expose=expose, why=why, Lb=Lb,
                          e_off=e_off, n_mid=n_mid, n_b=n_b, g_b=g_b, u_w=u_w, guide_w=guide_w, guide_h=rb,
                          guide_len=guide_len, d_b=d_b, sig_b=sig_b, d_out=d_out, back0=back0 if back0 >= 0 else None,
                          mass=vol * 500.0 + 3.0, skew=skew * Lb, corner=skew * Db / 2.0)
        parts += [
            dict(pos=6, name='Балка лавки', mat='pine', b=cb, h=ch, length=Lb, qty=2),
            dict(pos=7, name='Поперечина лавки', mat='pine', b=cb, h=ch, length=up(Db - 2 * cb), qty=2 + n_mid),
            dict(pos=8, name='Подколёсная доска лавки', mat='pine', b=kb, h=kw, length=up(Db), qty=2),
            dict(pos=9, name='Настил лавки', mat='lime', b=bt, h=bw, length=up(Db + lip), qty=n_b),
            dict(pos=10, name='Направляющий брусок лавки', mat='bar', b=rb, h=rh, length=guide_len, qty=2),
            dict(pos=11, name='Упор лавки передний', mat='p50', b=50, h=50, length=200, qty=2),
        ]
        if back0 >= 0:
            parts.append(dict(pos=12, name='Упор лавки задний', mat='p50', b=50, h=50, length=100, qty=2))
        n_block += 2 * (up(guide_len / step) + 1)       # под направляющую и второй ряд под передний упор
        fast['s140'] += 2 * up(guide_len / 150.0) + 2 * 2
        fast['s100'] += (2 + n_mid) * 2 * 3 + 2 * 2 * 2 + (4 if back0 >= 0 else 0)
        fast['s50'] += n_b * 4
        fast['s25'] = 8 * 4
    blk = up(step - t)
    parts.append(dict(pos=15, name='Закладная доска в стене под бруски полка и лавки', mat='pine', b=t, h=M.d,
                      length=blk, qty=n_block))
    for q in parts:
        q['use'] = q['name']
        if q['mat'] == 'pine':
            M.add(GROUP, q['name'], (1, int(q['b']), int(q['h'])), q['length'], q['qty'])
    P['parts'], P['fast'], P['n_block'], P['blk'] = parts, fast, n_block, blk
    M.polok = P


# --------------------------------------------------------------------------- #
#  Спецификация, крепёж, раскрой
# --------------------------------------------------------------------------- #
def _run(P, mat):
    return sum(q['length'] * q['qty'] for q in P['parts'] if q['mat'] == mat) / 1000.0


def _list(P, mat):
    return ', '.join('%s %d×%d мм' % (q['name'].lower(), q['qty'], q['length']) for q in P['parts'] if q['mat'] == mat)


def spec_rows(M, it, sec):
    """Строки раздела «Обшивка и отделка»: липа, бруски, колёса."""
    P, F = M.polok, M.p['finish']
    B = P['bench']
    what = 'полок' + (' и выдвижная лавка' if B else '')
    it(sec, F['polok'], '%s: %s' % (what, _list(P, 'lime')), 'п.м', round(_run(P, 'lime') * 1.05, 1))
    it(sec, BAR_NAME, '%s: %s' % (what, _list(P, 'bar')), 'п.м', round(_run(P, 'bar') * 1.05, 1))
    if B:
        it(sec, 'Брусок 50×50', 'упоры выдвижной лавки: %s' % _list(P, 'p50'), 'п.м', round(_run(P, 'p50'), 1))
        it(sec, WHEEL_NAME, 'Ø%d мм, высота с площадкой %d мм, полиамид или термостойкая резина, от 80 кг на колесо; '
           'лавка: 4 опорных + 4 боковых' % (B['wd'], B['wh']), 'шт', 8,
           'обычные серые мебельные колёса в парную не ставить')


def fastener_spec(M, it, sec):
    P = M.polok
    f, what = P['fast'], 'полок' + (' и лавка' if P['bench'] else '')
    it(sec, 'Саморезы конструкционные 6×140', '%s: опорные бруски, направляющие и упоры — к стойкам и закладным '
       'через обшивку' % what, 'шт', up(f['s140'] * 1.1 / 10.0) * 10)
    it(sec, 'Саморезы конструкционные 6×100 (потай или шестигранник)', '%s: балка полка к опорным брускам, рама лавки'
       % what, 'шт', up(f['s100'] * 1.1 / 10.0) * 10)
    it(sec, 'Саморезы нержавеющие 4×50, потай', '%s: настил и лобовая доска, шляпки утопить на 3–5 мм' % what, 'шт',
       up(f['s50'] * 1.1 / 50.0) * 50)
    if f['s25']:
        it(sec, 'Саморезы 5×25 с полукруглой головкой', 'колёса лавки, по 4 шт на площадку', 'шт', f['s25'] + 8)


def fastener_group(M):
    """Строки для листа «Схема крепежа»."""
    P = getattr(M, 'polok', None)
    if not P:
        return None
    rows = [
        ('Задний опорный брусок полка к стене', 'Саморез конструкционный 6×140', '2 шт в каждую стойку стены, через вагонку и рейку', 'Полок и лавка'),
        ('Опорный брусок под конец балки полка', 'Саморез конструкционный 6×140', '4 шт в закладную доску, в шахматном порядке', 'Полок и лавка'),
        ('Передняя балка полка на опорных брусках', 'Саморез конструкционный 6×100', '2 шт сверху наискось с каждого конца', 'Полок и лавка'),
        ('Настил и лобовая доска полка', 'Саморез нержавеющий 4×50, потай', '2 шт на каждую опору доски; лобовая — через 400 мм', 'Полок и лавка'),
    ]
    if P['bench']:
        rows += [
            ('Направляющие бруски лавки к стене', 'Саморез конструкционный 6×140', 'через 150 мм в шахматном порядке, в стойки и закладные', 'Узлы лавки'),
            ('Упоры лавки', 'Саморез конструкционный 6×140 / 6×100', 'передний — 2 шт в закладные; задний — 2 шт сверху в направляющую', 'Узлы лавки'),
            ('Рама лавки: поперечины, подколёсные доски', 'Саморез конструкционный 6×100', '3 шт через балку в торец поперечины; доска — 2 шт снизу в каждую балку', 'Узлы лавки'),
            ('Колёса лавки', 'Саморез 5×25 с полукруглой головкой', '4 шт на площадку, во все отверстия', 'Узлы лавки'),
        ]
    return ('Полок и выдвижная лавка' if P['bench'] else 'Полок', rows)


def demand(M, secs, section, kerf):
    """Заготовки полка и лавки для раскроя. Возвращает покрытые строки спецификации."""
    P = getattr(M, 'polok', None)
    if not P:
        return []
    F = M.p['finish']
    stock = int(P['stock_len'])
    cov = []
    for mat, name in (('lime', F['polok']), ('bar', BAR_NAME)):
        qs = [q for q in P['parts'] if q['mat'] == mat]
        if not qs:
            continue
        b, h = _wh(name)
        s = section(secs, _short(name), 'extra', stock, kerf, int(b), int(h))
        for q in qs:
            s['fixed'] += [(int(q['length']), q['name'])] * q['qty']
        cov.append((name, 'полок', 'полок и лавка' if P['bench'] else 'полок'))
    qs = [q for q in P['parts'] if q['mat'] == 'p50']
    if qs:
        s = section(secs, 'Брусок 50×50', 'extra', int(M.p['stock']['length']), kerf, 50, 50)
        for q in qs:
            s['fixed'] += [(int(q['length']), q['name'])] * q['qty']
        cov.append(('Брусок 50×50', 'упоры выдвижной лавки', 'упоры лавки'))
    return cov


def summary(M):
    P = getattr(M, 'polok', None)
    if not P:
        return None
    B = P['bench']
    out = dict(wall=P['wall'], opposite_stove=P['opposite'], length=round(P['U']), depth=round(P['D']),
               top=round(P['Hp']), to_ceiling=round(P['clear'] - P['Hp']),
               to_stove=round(P['d_shelf']) if P.get('d_shelf') is not None else None,
               beam_deflection_mm=round(P['d_s'], 1))
    if B:
        out['bench'] = dict(length=B['Lb'], depth=round(B['Db'] + B['lip']), top=round(B['top']),
                            guide_top=round(B['g_top']), travel=round(B['travel']), exposed=round(B['expose']),
                            limited_by=B['why'] or None,
                            to_stove_out=round(B['d_out']) if B['d_out'] is not None else None,
                            deflection_mm=round(B['d_b'], 1), mass_kg=round(B['mass']))
    return out


# --------------------------------------------------------------------------- #
#  Листы
# --------------------------------------------------------------------------- #
class _K(object):
    """Фрагмент листа со своим началом координат и увеличением k (размеры подписываются настоящие)."""

    def __init__(self, sh, ox, oy, k=1.0):
        self.sh, self.ox, self.oy, self.k, self.S = sh, float(ox), float(oy), float(k), sh.S

    def X(self, x):
        return self.ox + self.k * x

    def Y(self, y):
        return self.oy + self.k * y

    def rect(self, x, y, w, h, layer='frame', fill=None):
        self.sh.rect(self.X(x), self.Y(y), self.k * w, self.k * h, layer, fill)

    def line(self, x1, y1, x2, y2, layer='frame'):
        self.sh.line(self.X(x1), self.Y(y1), self.X(x2), self.Y(y2), layer)

    def poly(self, pts, layer='frame', closed=True, fill=None):
        self.sh.poly([(self.X(x), self.Y(y)) for x, y in pts], layer, closed, fill)

    def circle(self, x, y, r, layer='frame', fill=None):
        self.sh.circle(self.X(x), self.Y(y), self.k * r, layer, fill)

    def text(self, x, y, s, **kw):
        self.sh.text(self.X(x), self.Y(y), s, **kw)

    def dim(self, x1, y1, x2, y2, off, text=None, **kw):
        if text is None:
            text = '%d' % round(math.hypot(x2 - x1, y2 - y1))
        self.sh.dim(self.X(x1), self.Y(y1), self.X(x2), self.Y(y2), off, text=text, **kw)

    def mark(self, n, x, y, tx, ty):
        S = self.S
        px, py, qx, qy = self.X(x), self.Y(y), self.X(tx), self.Y(ty)
        self.sh.line(px, py, qx, qy, 'thin')
        self.sh.circle(px, py, 0.5 * S, 'thin', 'metal')
        self.sh.circle(qx, qy, 2.4 * S, 'thin', 'light')
        self.sh.text(qx, qy, str(n), h=2.4)

    def screw(self, x1, y1, x2, y2):
        S = self.S
        px, py, qx, qy = self.X(x1), self.Y(y1), self.X(x2), self.Y(y2)
        self.sh.line(px, py, qx, qy, 'equip')
        ln = math.hypot(qx - px, qy - py) or 1.0
        nx, ny = -(qy - py) / ln * 1.0 * S, (qx - px) / ln * 1.0 * S
        self.sh.line(px - nx, py - ny, px + nx, py + ny, 'equip')

    def legend(self, x, y, lines, h=2.1):
        for i, s in enumerate(lines):
            self.sh.text(self.X(x), self.Y(y) - i * 1.9 * h * self.S, s, h=h, ha='left')


def _lc(t_):
    return t_[:1].lower() + t_[1:]


def _legend(P, short=False):
    out = []
    for q in P['parts']:
        nm = q['name'][:1].lower() + q['name'][1:]
        if short:
            nm = nm.replace(' полка', '').replace(' лавки', '').replace(' в стене под бруски и', ' в стене')
            out.append('%d — %s, %d×%d×%d' % (q['pos'], nm, q['b'], q['h'], q['length']))
            continue
        mat = {'pine': 'ель/сосна', 'lime': 'липа', 'bar': 'липа/осина', 'p50': 'хвоя'}[q['mat']]
        out.append('%d — %s: %d×%d × %d мм, %s — %d шт' % (q['pos'], nm, q['b'], q['h'], q['length'], mat, q['qty']))
    B = P['bench']
    if B:
        if short:
            out.insert(len(out) - 1, '13 — колесо опорное Ø%d' % B['wd'])
            out.insert(len(out) - 1, '14 — колесо боковое Ø%d' % B['wd'])
        else:
            out.insert(len(out) - 1, '13 — колесо опорное Ø%d (ось поперёк хода), под подколёсной доской — 4 шт' % B['wd'])
            out.insert(len(out) - 1, '14 — колесо боковое Ø%d (ось вертикально), на торцевой поперечине — 4 шт' % B['wd'])
    return out


def _bench_side(A, P, f, layer='frame', fills=True):
    """Лавка в разрезе поперёк (v–z): f — передняя грань рамы."""
    B = P['bench']
    Db, cb, ch, kb = B['Db'], B['cb'], B['ch'], B['kb']
    back = f - Db
    z_pl = B['g_top'] + B['wh']
    zb = z_pl + kb
    fl = (lambda name: name) if fills else (lambda name: None)
    A.rect(back + cb, zb, Db - 2 * cb, ch, 'thin' if fills else layer)
    A.rect(back, z_pl, Db, kb, layer, fl('plate'))
    A.rect(back, zb, cb, ch, layer, fl('joist'))
    A.rect(f - cb, zb, cb, ch, layer, fl('joist'))
    A.rect(back, zb + ch, Db + B['lip'], P['bt'], layer, fl('deck'))
    for c in (back + B['wpl'][0] / 2.0, f - B['wpl'][0] / 2.0):
        if fills:
            A.rect(c - B['wpl'][0] / 2.0, z_pl - 3, B['wpl'][0], 3, 'equip', 'metal')
            A.line(c - 14, z_pl - 3, c - 5, B['g_top'] + B['wd'] / 2.0, 'equip')
            A.line(c + 14, z_pl - 3, c + 5, B['g_top'] + B['wd'] / 2.0, 'equip')
        A.circle(c, B['g_top'] + B['wd'] / 2.0, B['wd'] / 2.0, 'equip' if fills else layer, fl('metal'))


def sheet_main(M, S):
    P = M.polok
    B = P['bench']
    U, V, D, fin = P['U'], P['V'], P['D'], P['fin']
    bt, bw, bb, bh, rb, rh, Hp, zt = P['bt'], P['bw'], P['bb'], P['bh'], P['rb'], P['rh'], P['Hp'], P['zt']
    notes = [
        'Полок — %s%s. Настил %d×%d мм, верх +%d от чистого пола, до потолка %d мм%s.'
        % (_lc(P['wall']), ', напротив печи' if P['opposite'] else '', U, D, Hp, P['clear'] - Hp,
           ', от кромки до печи %d мм' % P['d_shelf'] if P.get('d_shelf') is not None else ''),
        'Стоек спереди нет%s. Кромка лежит на одной балке %s, её концы — на опорных брусках (3). Прогиб под тремя людьми ≈ %d мм.'
        % (': под полком ходит лавка' if B else '', sec_str(bb, bh), max(1, round(P['d_s']))),
        'Настил полка%s — поперёк, липа %d×%d с зазором %d мм, на двух опорах без поперечин; покрыть маслом для парной.'
        % (' и лавки' if B else '', bt, bw, round(P['g_s'])),
        'Балки — сухая строганая ель/сосна без смоляных карманов; закрыты липой, кожи не касаются.',
    ]
    if B:
        why = B['why'].replace('дверью', 'дверь').replace('окном', 'окно').replace('печью', 'печь')
        notes.append('Лавка %d×%d мм катится по брускам (10) на стенах: %s и %s. Ход %d мм, из-под полка выезжает на %d мм%s.'
                     % (B['Lb'], B['Db'] + B['lip'], _lc(P['end_walls'][0]), _lc(P['end_walls'][1]),
                        B['travel'], B['expose'], ' — дальше мешает %s' % why if why else ''))
        if B['d_out'] is not None and B['d_out'] < 500:
            notes.append('Выдвинутая лавка — в %d мм от печи: когда печь топится без присмотра, лавку держать задвинутой.'
                         % B['d_out'])
    zs = '+%d под брусок балки' % round(zt - bh - rh / 2.0)
    if B:
        zs = '+%d и +%d под направляющую и упор, ' % (round(B['g_top'] - rb / 2.0), round(B['g_top'] + 75)) + zs
    notes.append('Закладные %s (15) — до обшивки: оси %s; это от чистого пола, от низа каркаса — на %d мм больше.'
                 % (sec_str(M.t, M.d), zs, round(P['floor_bu'])))
    sh = Sheet('Полок и выдвижная лавка: план и разрез' if B else 'Полок: план и разрез', S, notes=notes)
    wt = 100.0
    cap = lambda t_: t_[:1].upper() + t_[1:]
    T = _K(sh, 0, 0)
    # ---- план (v — вправо, u — вверх) ----
    T.rect(-fin - wt, -fin - wt, wt, U + 2 * fin + 2 * wt, 'frame', 'wall')
    T.rect(V + fin, -fin - wt, wt, U + 2 * fin + 2 * wt, 'frame', 'wall')
    T.rect(-fin, -fin - wt, V + 2 * fin, wt, 'frame', 'wall')
    T.rect(-fin, U + fin, V + 2 * fin, wt, 'frame', 'wall')
    T.rect(0, 0, V, U, 'thin')
    for o in P['ops']:
        fill = 'light' if o['type'] == 'door' else 'glass'
        if o['where'] in ('end0', 'end1'):
            y = -fin - wt if o['where'] == 'end0' else U + fin
            T.rect(o['v'][0], y, o['v'][1] - o['v'][0], wt, 'open', fill)
            T.text((o['v'][0] + o['v'][1]) / 2.0, y + wt / 2.0, o['name'], h=2.0, layer='open')
        else:
            x = -fin - wt if o['where'] == 'wall' else V + fin
            T.rect(x, o['u'][0], wt, o['u'][1] - o['u'][0], 'open', fill)
            T.text(x + wt / 2.0, (o['u'][0] + o['u'][1]) / 2.0, o['name'], h=2.0, layer='open', rot=90)
    T.text(-fin - wt / 2.0, U * 0.8, cap(P['wall']), h=2.0, rot=90, layer='thin')
    T.text(V * 0.22, -fin - wt / 2.0, cap(P['end_walls'][0]), h=2.0, layer='thin')
    T.text(V * 0.22, U + fin + wt / 2.0, cap(P['end_walls'][1]), h=2.0, layer='thin')
    for i in range(P['n_s']):
        T.rect(10, 5 + i * (bw + P['g_s']), D - bt - 10, bw, 'frame', 'deck')
    T.rect(D - bt, 2, bt, U - 4, 'frame', 'sill')
    T.text((D - bt) / 2.0, U * 0.5, 'ПОЛОК  +%d' % Hp, h=3.0, rot=90)
    if B:
        f_out, lip, Db = B['f_out'], B['lip'], B['Db']
        gl = B['guide_len']
        for y0 in (0, U - B['guide_w']):
            T.rect(0, y0, gl, B['guide_w'], 'hidden')
            T.rect(f_out + lip, y0, gl - f_out - lip, B['guide_w'], 'frame', 'beam')
        for y0 in (0, U - 50):
            T.rect(f_out, y0, B['sb'], 50, 'frame', 'king')
        for i in range(B['n_b']):
            T.rect(D, B['eg'] + i * (bw + B['g_b']), f_out + lip - D, bw, 'frame', 'plate')
        T.rect(f_out - Db, B['eg'], D - (f_out - Db), B['Lb'], 'hidden')
        T.text((D + f_out + lip) / 2.0, U * 0.5, 'ЛАВКА  +%d' % B['top'], h=2.6, rot=90)
        T.text(f_out + lip + 4 * S, U * 0.2, 'лавка выдвинута до упора', h=1.9, rot=90, layer='thin')
        T.mark(11, f_out + B['sb'] / 2.0, 25, f_out + B['sb'] + 9 * S, 9 * S)
        T.mark(10, f_out + lip + 12, U - B['guide_w'] / 2.0, f_out + B['sb'] + 9 * S, U - 9 * S)
    if P['stove']:
        s_ = P['stove']
        T.rect(s_['v'][0], s_['u'][0], s_['v'][1] - s_['v'][0], s_['u'][1] - s_['u'][0], 'equip', 'stove')
        T.text((s_['v'][0] + s_['v'][1]) / 2.0, (s_['u'][0] + s_['u'][1]) / 2.0, 'Печь', h=2.4, layer='equip')
    yb = -fin - wt
    pts = [0, D] + ([B['f_out'] + B['lip']] if B else []) + ([P['stove']['v'][0]] if P['stove'] else []) + [V]
    sh.chain(pts, yb, -9)
    T.dim(-fin - wt, 0, -fin - wt, U, 9)
    if B:
        T.dim(V + fin + wt, B['eg'], V + fin + wt, B['eg'] + B['Lb'], -7, text='лавка %d' % B['Lb'])
    ucut = U * 0.36
    T.line(-fin - wt - 7 * S, ucut, -fin - wt - 1 * S, ucut, 'frame')
    T.line(V + fin + wt + 1 * S, ucut, V + fin + wt + 6 * S, ucut, 'frame')
    T.text(-fin - wt - 4 * S, ucut - 3 * S, 'А', h=3.0)
    T.text(V + fin + wt + 3.5 * S, ucut - 3 * S, 'А', h=3.0)
    T.text(V / 2.0, yb - 22 * S, 'План парной (М 1:%g)' % S, h=3.2)

    # ---- разрез А–А в масштабе 1:10 (v — вправо, z — вверх) ----
    k = S / 10.0
    pm = S / k                                          # миллиметр бумаги в мм детали
    zmax = Hp + 330.0
    far = (B['f_out'] + B['sb'] + 250.0) if B else D + 500.0
    stv = P['stove'] if P['stove'] and P['stove']['v'][0] <= far + 300 else None    # печь далеко — в разрез не входит
    vcut = min(V, (stv['v'][0] + 260.0) if stv else far)
    A = _K(sh, V + fin + wt + 38 * S + k * (fin + wt), U + fin + wt - k * zmax, k)
    A.rect(-fin - wt, -160, wt, zmax + 160, 'frame', 'wall')
    A.rect(-fin, 25, fin, zmax - 25, 'thin', 'light')
    A.rect(0, -28, vcut, 28, 'frame', 'deck')
    A.poly([(vcut, -70), (vcut + 12, 200), (vcut - 12, 500), (vcut, zmax)], 'thin', False)
    if stv:
        s_ = stv
        hh = min(s_['h'], zmax - 150)
        A.rect(s_['v'][0] + 30, 0, 40, 110, 'equip', 'metal')
        A.poly([(vcut, 110), (s_['v'][0], 110), (s_['v'][0], 110 + hh), (vcut, 110 + hh)], 'equip', False)
        A.text((s_['v'][0] + vcut) / 2.0, 110 + hh / 2.0, 'Печь', h=2.6, layer='equip')
    A.text(vcut - 130, -62, 'чистый пол ±0', h=1.9, layer='thin')
    # за разрезом: опорный брусок балки, направляющая и упоры на торцевой стене
    A.rect(D - bt - P['bar_len'], zt - bh - rh, P['bar_len'], rh, 'frame', 'extra')
    if B:
        gt = B['g_top']
        A.rect(0, gt - B['guide_h'], B['guide_len'], B['guide_h'], 'frame', 'beam')
        A.rect(B['f_out'], gt, B['sb'], 200, 'frame', 'king')
        if B['back0'] is not None:
            A.rect(B['back0'], gt, 100, 50, 'frame', 'king')
    A.rect(0, zt - rh, rb, rh, 'frame', 'king')
    A.rect(D - bt - bb, zt - bh, bb, bh, 'frame', 'header')
    A.rect(10, zt, D - bt - 10, bt, 'frame', 'deck')
    for i in range(P['n_f']):
        A.rect(D - bt, Hp - (i + 1) * bw, bt, bw, 'frame', 'sill')
    xl = -fin - wt
    A.dim(xl, 0, xl, Hp, 20, text='+%d' % Hp)
    A.dim(0, Hp, D, Hp, 6, text='полок %d' % D)
    if stv:
        A.dim(D, Hp, stv['v'][0], Hp, 6)
    A.text(D * 0.5, Hp + 290, 'до потолка %d' % (P['clear'] - Hp), h=2.0, layer='dim')
    zrow = Hp + 170
    A.mark(1, rb / 2.0, zt - rh / 2.0, 90, zrow)
    A.mark(4, D * 0.4, zt + bt / 2.0, 230, zrow)
    A.mark(2, D - bt - bb / 2.0, zt - bh * 0.3, D - 200, zrow)
    A.mark(5, D - bt / 2.0, Hp - bw * 1.5, D + 170, Hp - 250)
    A.mark(3, D - bt - P['bar_len'] + 40, zt - bh - rh / 2.0, 140, zt - bh - rh / 2.0 - 25)
    zt_y = -28 - 34 * pm
    if B:
        f_in, f_out, Db, lip, gt, top = B['f_in'], B['f_out'], B['Db'], B['lip'], B['g_top'], B['top']
        _bench_side(A, P, f_out, 'hidden', False)
        _bench_side(A, P, f_in)
        A.dim(xl, 0, xl, gt, 6, text='+%d' % gt)
        A.dim(xl, 0, xl, top, 13, text='+%d' % top)
        A.dim(0, -28, B['guide_len'], -28, -7, text='направляющая %d' % B['guide_len'])
        A.dim(D, -28, f_out + lip, -28, -14, text='%d' % B['expose'])
        if stv:
            A.dim(f_out + lip, -28, stv['v'][0], -28, -14)
        A.dim(f_in + lip, top, f_out + lip, top, 5, text='ход %d' % B['travel'])
        z_pl = gt + B['wh']
        zbr = top + 9 * pm
        A.mark(9, f_in - Db + 70, top - bt / 2.0, f_in - Db - 50, zbr)
        A.mark(7, f_in - Db / 2.0 - 20, z_pl + B['kb'] + B['ch'] * 0.6, f_in - Db / 2.0 - 30, zbr)
        A.mark(6, f_in - B['cb'] / 2.0, z_pl + B['kb'] + B['ch'] * 0.6, f_in - 70, zbr)
        A.mark(11, f_out + B['sb'] / 2.0, gt + 150, f_out + B['sb'] + 110, gt + 300)
        zr = -28 - 25 * pm
        if B['back0'] is not None:
            A.mark(12, B['back0'] + 40, gt + 25, 40, zr)
        A.mark(13, f_in - Db + B['wpl'][0] / 2.0, gt + B['wd'] / 2.0, 170, zr)
        A.mark(8, f_in - Db * 0.45, z_pl + B['kb'] / 2.0, 300, zr)
        A.mark(10, f_in + 80, gt - B['guide_h'] / 2.0, 450, zr)
    A.text((vcut - fin - wt) / 2.0, zt_y, 'Разрез А–А (М 1:10): лавка задвинута, пунктиром — выдвинута' if B
           else 'Разрез А–А (М 1:10)', h=3.0)
    lg = _legend(P, short=True)
    half = (len(lg) + 1) // 2
    A.legend(-fin - wt, zt_y - 9 * pm, lg[:half], h=2.0)
    A.legend(-fin - wt + 90 * pm, zt_y - 9 * pm, lg[half:], h=2.0)
    return sh


def sheet_nodes(M, S):
    """Узлы лавки: торец у стены (колёса, направляющая) и вид на торец с упорами."""
    P = M.polok
    B = P['bench']
    fin, bt, bw, rb = P['fin'], P['bt'], P['bw'], P['rb']
    gt, top, wd, wh, wpl = B['g_top'], B['top'], B['wd'], B['wh'], B['wpl']
    cb, ch, kb, kw, eg, play, e_off, u_w = B['cb'], B['ch'], B['kb'], B['kw'], B['eg'], B['play'], B['e_off'], B['u_w']
    Db, lip, f_in, f_out, sb, gl = B['Db'], B['lip'], B['f_in'], B['f_out'], B['sb'], B['guide_len']
    z_pl = gt + wh
    zb = z_pl + kb
    zc = zb + ch / 2.0
    sh = Sheet('Узлы выдвижной лавки: колёса, направляющая, упор', S, notes=[
        'Опорные колёса (13) — под подколёсной доской, катятся по бруску. Боковые (14) — на торцевой поперечине осью вертикально, '
        'катятся по стене.',
        'Боковые колёса не дают лавке заклинить, если тянуть за один край: зазор до стены %d мм, перекос до %d мм, углы рамы '
        'стены не касаются.' % (play, round(B['skew'])),
        'Упор (11): брусок 50×50×200 на стене над концом направляющей, 2 самореза 6×140 в закладные. В него упирается рама — '
        'лавка не падает с брусков.',
        'Колёса: неповоротные Ø%d в стальной обойме, высота %d мм, полиамид или термостойкая резина, от 80 кг. Другая высота — '
        'сдвинуть направляющую.' % (wd, wh),
        'Направляющие — по уровню, обе на отметке +%d, выше заведения гидроизоляции. Длину балок лавки снять по месту: между '
        'стенами минус %d мм.' % (gt, 2 * eg),
        'Лавка весит около %d кг, рассчитана на троих (300 кг): прогиб балок %s в середине ≈ %d мм.'
        % (round(B['mass']), sec_str(cb, ch), max(1, round(B['d_b']))),
    ])
    wt = 100.0
    # ---- Б: торец лавки у стены (u — вправо, z — вверх) ----
    T = _K(sh, 0, 0)
    z0, z1 = gt - 95, top + 45
    ue = 345.0
    T.rect(-fin - wt, z0, wt, z1 - z0, 'frame', 'wall')
    T.rect(-fin - M.t, gt - rb / 2.0 - M.d / 2.0, M.t, M.d, 'frame', 'king')
    T.rect(-fin, z0, fin - 15, z1 - z0, 'thin')
    T.rect(-15, z0, 15, z1 - z0, 'thin', 'light')
    T.rect(0, gt - rb, B['guide_w'], rb, 'frame', 'beam')
    T.screw(B['guide_w'], gt - rb / 2.0, -fin - M.t + 4, gt - rb / 2.0)
    # балка (вид), поперечина (сечение), подколёсная доска (сечение), настил (сечение)
    T.poly([(ue, zb), (eg, zb), (eg, zb + ch), (ue, zb + ch)], 'frame', False)
    T.rect(e_off, zb, cb, ch, 'frame', 'header')
    T.rect(eg, z_pl, kw, kb, 'frame', 'plate')
    i = 0
    while eg + i * (bw + B['g_b']) + bw <= ue + 1:
        T.rect(eg + i * (bw + B['g_b']), zb + ch, bw, bt, 'frame', 'deck')
        i += 1
    T.poly([(ue, z_pl - 8), (ue + 8, zc - 20), (ue - 8, zc + 20), (ue, top + 8)], 'thin', False)
    # опорное колесо: ось вдоль u, видно с ребра
    T.rect(u_w - wpl[1] / 2.0, z_pl - 3, wpl[1], 3, 'equip', 'metal')
    for dx in (-16, 16):
        T.line(u_w + dx, z_pl - 3, u_w + dx, gt + wd / 2.0 - 4, 'equip')
    T.rect(u_w - 11, gt, 22, wd, 'equip', 'metal')
    T.line(u_w - 18, gt + wd / 2.0, u_w + 18, gt + wd / 2.0, 'axis')
    # боковое колесо: ось вертикально, катится по стене
    T.rect(e_off - 3, zc - wpl[1] / 2.0, 3, wpl[1], 'equip', 'metal')
    for dz in (-16, 16):
        T.line(e_off - 3, zc + dz, play + wd / 2.0 + 4, zc + dz, 'equip')
    T.rect(play, zc - 11, wd, 22, 'equip', 'metal')
    T.line(play + wd / 2.0, zc - 18, play + wd / 2.0, zc + 18, 'axis')
    # размеры
    T.dim(0, gt - rb, B['guide_w'], gt - rb, -6)
    T.dim(0, top, eg, top, 6, text='%d' % eg, h=1.9)
    T.dim(0, top, e_off, top, 13, text='%d' % e_off)
    xr = ue + 12 * S
    T.dim(xr, gt, xr, z_pl, -1, text='%d' % wh)
    T.dim(xr, z_pl, xr, zb, -1, text='%d' % kb, h=1.9)
    T.dim(xr, zb, xr, zb + ch, -1, text='%d' % ch)
    T.dim(xr, zb + ch, xr, top, -1, text='%d' % bt, h=1.9)
    T.text(xr + 5 * S, top, '+%d' % top, h=2.2, layer='dim', ha='left')
    T.text(xr + 5 * S, gt, '+%d' % gt, h=2.2, layer='dim', ha='left')
    xm = -fin - wt - 9 * S
    T.mark(14, play + wd * 0.3, zc, xm, zc + 30)
    T.mark(13, u_w, gt + wd * 0.35, xm, z_pl + 15)
    T.mark(15, -fin - M.t / 2.0, gt - rb / 2.0 + 30, xm, gt + 5)
    T.mark(10, 22, gt - rb * 0.6, xm, gt - 70)
    T.mark(8, eg + kw * 0.75, z_pl + kb / 2.0, ue - 60, z0 + 40)
    T.mark(7, e_off + cb / 2.0, zb + ch * 0.22, e_off + 95, zb + ch * 0.22)
    T.text(ue - 95, zb + ch * 0.62, 'балка (6)', h=1.9, layer='thin')
    T.mark(9, eg + bw * 1.5 + B['g_b'], top - bt / 2.0, eg + bw * 1.5 + B['g_b'] + 40, top + 40 + 6 * S)
    ty = gt - rb - 36 * S
    T.text((ue - fin - wt) / 2.0, ty, 'Б. Торец лавки у стены (разрез вдоль лавки)', h=3.0)

    # ---- В: вид на торец со стороны стены, лавка выдвинута до упора (v — вправо, z — вверх) ----
    R = _K(sh, ue + 36 * S, 0)
    R.rect(0, gt - rb, gl, rb, 'frame', 'beam')
    n_scr = up(gl / 150.0)
    for j in range(n_scr):
        R.circle(60 + j * (gl - 120) / max(1, n_scr - 1), gt - rb / 2.0 + (8 if j % 2 else -8), 3.5, 'equip', 'metal')
    R.rect(f_out, gt, sb, 200, 'frame', 'king')
    for dz in (45, 150):
        R.circle(f_out + sb / 2.0, gt + dz, 3.5, 'equip', 'metal')
    if B['back0'] is not None:
        R.rect(B['back0'], gt, 100, 50, 'frame', 'king')
    R.rect(f_in - Db, z_pl, Db, kb + ch, 'hidden')
    R.rect(f_in - Db, zb + ch, Db + lip, bt, 'hidden')
    back = f_out - Db
    R.rect(back + cb, zb, Db - 2 * cb, ch, 'frame', 'light')
    R.rect(back, zb, cb, ch, 'frame', 'joist')
    R.rect(f_out - cb, zb, cb, ch, 'frame', 'joist')
    R.rect(back, z_pl, Db, kb, 'frame', 'plate')
    R.rect(back, zb + ch, Db + lip, bt, 'frame', 'deck')
    for c in (back + wpl[0] / 2.0, f_out - wpl[0] / 2.0):
        R.rect(c - wpl[0] / 2.0, z_pl - 3, wpl[0], 3, 'equip', 'metal')
        R.line(c - 16, z_pl - 3, c - 5, gt + wd / 2.0, 'equip')
        R.line(c + 16, z_pl - 3, c + 5, gt + wd / 2.0, 'equip')
        R.circle(c, gt + wd / 2.0, wd / 2.0, 'equip', 'metal')
        R.circle(c, gt + wd / 2.0, 4, 'equip', 'light')
    for c in (back + cb + wpl[0] / 2.0, f_out - cb - wpl[0] / 2.0):
        R.rect(c - wpl[0] / 2.0, zc - wpl[1] / 2.0, wpl[0], wpl[1], 'equip', 'light')
        R.rect(c - wd / 2.0, zc - 11, wd, 22, 'equip', 'metal')
    R.dim(0, gt - rb, gl, gt - rb, -7, text='направляющая %d' % gl)
    R.dim(0, gt - rb, f_out, gt - rb, -14, text='до упора %d' % f_out)
    R.dim(back, top, f_out, top, 6, text='рама %d' % Db)
    R.dim(f_out, top, f_out + lip, top, 6, text='%d' % lip, h=1.9)
    R.dim(f_in + lip, top, f_out + lip, top, 13, text='ход %d' % B['travel'])
    R.dim(gl, gt, gl, gt + 200, -5, text='200')
    R.dim(f_out, gt + 200, f_out + sb, gt + 200, 3, text='%d' % sb, h=1.9)
    R.text(f_in - Db + 70, zb + ch * 0.5, 'задвинута', h=1.9, layer='thin')
    zm = top + 24 * S
    R.mark(11, f_out + sb * 0.5, gt + 100, f_out + sb + 16 * S, gt + 120)
    if B['back0'] is not None:
        R.mark(12, B['back0'] + 50, gt + 25, B['back0'] + 50, zm)
    R.mark(6, back + cb / 2.0, zb + ch * 0.8, back - 60, zm)
    R.mark(14, back + cb + wpl[0] / 2.0, zc, back + cb + wpl[0] / 2.0 + 20, zm)
    R.mark(7, back + Db / 2.0, zb + ch * 0.25, back + Db / 2.0 + 30, zm)
    zd = gt - rb - 25 * S
    R.mark(10, 130, gt - rb / 2.0, 130, zd)
    R.mark(8, back + Db * 0.5, z_pl + kb / 2.0, back + Db * 0.5, zd)
    R.mark(13, f_out - wpl[0] / 2.0, gt + wd * 0.5, f_out - wpl[0] / 2.0, zd)
    R.text(gl / 2.0, ty, 'В. Вид на торец лавки со стороны стены: лавка выдвинута до упора', h=3.0)
    lg = _legend(P)
    yl = ty - 9 * S
    half = (len(lg) + 1) // 2
    T.legend(-fin - wt - 9 * S, yl, lg[:half])
    R.legend(40, yl, lg[half:])
    return sh


def sheets(M):
    P = getattr(M, 'polok', None)
    if not P:
        return []

    def fit(builder, scales):
        sh = None
        for S in scales:
            sh = builder(S)
            if sh.fits():
                break
        return sh

    out = [fit(lambda S: sheet_main(M, S), (10, 12, 15, 20, 25))]
    if P['bench']:
        out.append(fit(lambda S: sheet_nodes(M, S), (4, 5, 6, 8, 10)))
    return out
