# -*- coding: utf-8 -*-
"""Раскрой пиломатериала из хлыстов стандартной длины (по умолчанию 6 м) с минимальным отходом.

Три вида потребности:
  fixed — точные заготовки (детали каркаса, опорный брусок): длина и количество;
  rows  — ряды тёса, которые можно стыковать только на опорах (подшивка пола — на лагах, обрешётка — на
          стропилах): для каждого ряда подбирается схема стыков, при которой уходит меньше хлыстов;
  runs  — погонаж, лежащий на опоре по всей длине (рейка по лаге, контробрешётка по стропилу): стыкуется
          где угодно, поэтому добирает остатки от других заготовок.

build(M, items) возвращает план: разделы по материалам с картами раскроя, марки заготовок, остатки и
список погонажа, который режется по месту. render_pdf рисует «Раскрой.pdf».
"""
import datetime
import itertools
import math
import random
import re
import time
from collections import Counter, OrderedDict

LETTERS = 'АБВГДЕЖИКЛМНПРСТУФХЦШЭЮЯ'
WALL_GROUPS = ('Каркас наружных стен', 'Каркас перегородок')
PPB = 20.0     # сколько лишних кусков в рядах тёса оправдывает один сэкономленный хлыст


def up(v):
    return int(math.ceil(v - 1e-9))


# ------------------------------------------------------------------ укладка заготовок в хлысты

def _fill(counts, cap, kerf):
    """Набор заготовок с наибольшей суммой (длина + пропил) не больше cap. Точное решение (битовая маска)."""
    if cap <= 0:
        return []
    items = []
    for ln in sorted(counts, reverse=True):
        c = min(counts[ln], cap // (ln + kerf))
        k = 1
        while c > 0:
            t = min(k, c)
            items.append((ln, t))
            c -= t
            k *= 2
    if not items:
        return []
    mask = (1 << (cap + 1)) - 1
    reach = [1]
    for ln, t in items:
        r = reach[-1]
        reach.append((r | (r << ((ln + kerf) * t))) & mask)
    s = reach[-1].bit_length() - 1
    res = []
    for i in range(len(items) - 1, -1, -1):
        if not (reach[i] >> s) & 1:
            ln, t = items[i]
            res += [ln] * t
            s -= (ln + kerf) * t
    return res


def _pack(lengths, stock, kerf, rng=None):
    """Хлыст за хлыстом: самая длинная из оставшихся заготовок + лучшее заполнение остатка."""
    counts = Counter(lengths)
    cap = stock + kerf
    bins = []
    while counts:
        keys = sorted(counts, reverse=True)
        seed = keys[0]
        if rng is not None and len(keys) > 1 and rng.random() < 0.35:
            seed = keys[int(rng.random() * min(len(keys), 6))]
        counts[seed] -= 1
        if not counts[seed]:
            del counts[seed]
        rest = _fill(counts, cap - seed - kerf, kerf)
        for ln in rest:
            counts[ln] -= 1
            if not counts[ln]:
                del counts[ln]
        bins.append(sorted([seed] + rest, reverse=True))
    return bins


def _ffd(lengths, stock, kerf):
    """Первый подходящий по убыванию длины — простой раскрой, с которым сравнивается основной."""
    bins = []
    for pc in sorted(lengths, reverse=True):
        for b in bins:
            if b[0] >= pc:
                b[1].append(pc)
                b[0] -= pc + kerf
                break
        else:
            bins.append([stock - pc - kerf, [pc]])
    return [b[1] for b in bins]


def _rest(b, stock, kerf):
    return max(0, stock - sum(b) - kerf * len(b))


def _score(bins, stock, kerf):
    # меньше хлыстов; при равенстве — остатки собраны в длинные куски, а не размазаны по всем доскам
    return (len(bins), -sum(_rest(b, stock, kerf) ** 2 for b in bins))


def _best_pack(lengths, stock, kerf, tries=60, budget=4.0):
    if not lengths:
        return []
    lb = up(sum(l + kerf for l in lengths) / float(stock + kerf))
    best = _pack(lengths, stock, kerf)
    bs = _score(best, stock, kerf)
    alt = _ffd(lengths, stock, kerf)
    if _score(alt, stock, kerf) < bs:
        best, bs = alt, _score(alt, stock, kerf)
    rng = random.Random(20240)
    t0 = time.time()
    for i in range(tries):
        if (len(best) <= lb and i >= 12) or time.time() - t0 > budget:
            break
        b = _pack(lengths, stock, kerf, rng)
        s = _score(b, stock, kerf)
        if s < bs:
            best, bs = b, s
    return best


# ------------------------------------------------------------------ ряды со стыками на опорах

def _schemes(row, stock, extra=2):
    """Варианты деления ряда на куски: стыки только в разрешённых точках, каждый кусок лежит на двух опорах."""
    Lr = int(row['length'])
    minp = row.get('minp', 400)
    sup = sorted(set(int(round(s)) for s in row.get('sup') or [] if 0 < s < Lr))
    split = sorted(set(int(round(s)) for s in (row.get('split') if row.get('split') is not None else sup)
                       if minp <= s <= Lr - minp))
    ends = row.get('ends', (True, True))
    pts_sup = set(sup) | set(split)
    need = max(0, up(Lr / float(stock)) - 1)
    out = []
    for k in range(need, min(len(split), need + extra) + 1):
        for comb in itertools.combinations(split, k):
            pts = [0] + list(comb) + [Lr]
            ok = True
            pcs = []
            for a, b in zip(pts, pts[1:]):
                ln = b - a
                n_sup = len([s for s in pts_sup if a <= s <= b])
                if a == 0 and ends[0]:
                    n_sup += 1
                if b == Lr and ends[1]:
                    n_sup += 1
                if ln > stock or (k and ln < minp) or n_sup < 2:
                    ok = False
                    break
                pcs.append((a, b))
            if ok:
                out.append((comb, pcs))
    return out


def _row_pieces(row, pair):
    """Заготовки ряда: нечётные ряды по схеме A, чётные — по схеме B (стыки вразбежку)."""
    a, b = pair
    n = int(row['n'])
    res = []
    for sch, cnt in ((a, (n + 1) // 2), (b, n // 2)):
        for (p0, p1) in sch[1]:
            if len(sch[1]) == 1:
                use = row['use']
            else:
                use = '%s — часть ряда %d…%d мм' % (row['use'], p0, p1)
            res += [(p1 - p0, use)] * cnt
    return res


def _scheme_text(row, pair):
    a, b = pair
    what = row.get('sup_name', 'опоре')
    org = row.get('origin', 'от начала ряда')

    def one(sch):
        if not sch[0]:
            return 'без стыков'
        return 'стык на %s в %s мм %s' % (what, ' и '.join('%d' % s for s in sch[0]), org)

    head = '%s: %d %s по %d мм — ' % (row['use'], row['n'], _plural(row['n'], 'ряд', 'ряда', 'рядов'), row['length'])
    if a[0] == b[0] or row['n'] < 2:
        return head + one(a) + '.'
    return head + 'нечётные ряды: %s; чётные ряды: %s.' % (one(a), one(b))


def _plural(n, one, few, many):
    n = abs(int(n)) % 100
    if 10 < n < 20:
        return many
    n %= 10
    return one if n == 1 else few if 2 <= n <= 4 else many


def _choose_rows(fixed_len, rows, stock, kerf):
    """Последовательно, от самого большого объёма: для каждой позиции — схема стыков с минимумом хлыстов."""
    order = sorted(range(len(rows)), key=lambda i: -rows[i]['length'] * rows[i]['n'])
    sch = {}
    chosen = {}
    for i in order:
        sch[i] = _schemes(rows[i], stock)
        if sch[i]:
            first = sch[i][0]
            chosen[i] = (first, first)
    for i in order:
        if not sch[i]:
            continue
        row = rows[i]
        base = list(fixed_len)
        for j in chosen:
            if j != i:
                base += [ln for ln, _ in _row_pieces(rows[j], chosen[j])]

        def cost(pair):
            pcs = [ln for ln, _ in _row_pieces(row, pair)]
            bins = _pack(base + pcs, stock, kerf)
            # лишний стык — это лишний рез и крепёж: схема со стыками должна экономить хлыст на каждые PPB кусков
            return (len(bins) + max(0, len(pcs) - row['n'] * (need_ + 1)) / PPB, len(pcs),
                    -sum(_rest(b, stock, kerf) ** 2 for b in bins))

        need_ = max(0, up(row['length'] / float(stock)) - 1)

        singles = sorted(((cost((s, s)), s) for s in sch[i]), key=lambda t: t[0])
        best_c, best_s = singles[0]
        best = (best_s, best_s)
        if row.get('stagger') and row['n'] >= 2:
            # стыки соседних рядов не на одной опоре
            split = [s for _, s in singles if s[0]][:12]
            pairs = [(a, b) for a, b in itertools.combinations(split, 2) if not set(a[0]) & set(b[0])]
            scored = sorted(((cost(pr), pr) for pr in pairs), key=lambda t: t[0])
            whole = [(c, s) for c, s in singles if not s[0]]
            if scored and (not whole or scored[0][0] < whole[0][0]):
                best_c, best = scored[0]
            elif whole:
                best_c, best = whole[0][0], (whole[0][1], whole[0][1])
        chosen[i] = best
    return chosen, [i for i in order if not sch[i]]


# ------------------------------------------------------------------ свободный погонаж добирает остатки

def _split_into(rests, ln, minp, maxparts, kerf):
    """Разложить кусок погонажа длиной ln по остаткам других хлыстов: не больше maxparts частей, каждая не короче minp.
    Возвращает [(номер остатка, длина части)] или None; rests уменьшается."""
    fit = [i for i, r in enumerate(rests) if r >= ln]
    if fit:
        i = min(fit, key=lambda i: rests[i])
        rests[i] = max(0, rests[i] - ln - kerf)
        return [(i, ln)]
    for k in range(2, maxparts + 1):
        trial = list(rests)
        need, parts, used = ln, [], set()
        for j in range(k):
            last = (j == k - 1)
            if last:
                c = [i for i, r in enumerate(trial) if r >= need and i not in used]
                if not c:
                    parts = None
                    break
                i = min(c, key=lambda i: trial[i])
                piece = need
            else:
                c = [i for i, r in enumerate(trial) if r >= minp and i not in used]
                if not c:
                    parts = None
                    break
                i = max(c, key=lambda i: trial[i])
                piece = min(trial[i], need - minp * (k - 1 - j))
                if piece < minp:
                    parts = None
                    break
            parts.append((i, int(piece)))
            used.add(i)
            trial[i] = max(0, trial[i] - piece - kerf)
            need -= piece
        if parts:
            rests[:] = trial
            return parts
    return None


def _dissolve(bins, stock, kerf):
    """Хлысты, занятые только погонажом со свободным стыком, распускаются по остаткам других хлыстов."""
    tried = set()
    while True:
        cands = [b for b in bins if id(b) not in tried and b['p'] and all(pc[2] is not None for pc in b['p'])]
        if not cands:
            return
        b = min(cands, key=lambda x: sum(pc[0] for pc in x['p']))
        others = [x for x in bins if x is not b]
        rests = [x['rest'] for x in others]
        moves = []
        for ln, use, run in b['p']:
            parts = _split_into(rests, ln, run['minp'], run['maxparts'], kerf)
            if parts is None:
                moves = None
                break
            moves.append((use, parts))
        if moves is None:
            tried.add(id(b))
            continue
        for use, parts in moves:
            for i, piece in parts:
                tag = use if len(parts) == 1 else use + ' — кусок, стык по длине'
                others[i]['p'].append((piece, tag, None if len(parts) > 1 else b['p'][0][2]))
        for x, r in zip(others, rests):
            x['rest'] = r
        bins.remove(b)


# ------------------------------------------------------------------ раздел: один материал

def _solve(sec):
    stock, kerf = int(sec['stock']), int(sec['kerf'])
    fixed, notes, splices = [], [], 0
    for ln, use in sec['fixed']:
        ln = int(ln)
        while ln > stock:                     # деталь длиннее хлыста — составная
            fixed.append((stock, use + ' — составная, стык'))
            ln -= stock
            splices += 1
        if ln > 0:
            fixed.append((ln, use))
    rows = sec['rows']
    runs = list(sec['runs'])
    chosen, loose = _choose_rows([ln for ln, _ in fixed], rows, stock, kerf)
    for i in loose:                          # подходящих опор для стыка нет — стык по месту, на подкладке
        runs.append(dict(use=rows[i]['use'], length=rows[i]['length'], n=rows[i]['n'], minp=rows[i].get('minp', 400),
                         maxparts=max(2, up(rows[i]['length'] / float(stock)) + 1)))
    for i in sorted(chosen):
        fixed += _row_pieces(rows[i], chosen[i])
        notes.append(_scheme_text(rows[i], chosen[i]))
    free = []                                # (длина, назначение, run)
    for run in runs:
        run = dict(run, minp=int(run.get('minp', 600)), maxparts=int(run.get('maxparts', 3)))
        full = int(run['length'])
        for _ in range(int(run['n'])):
            rem = full
            while rem > stock:               # длиннее хлыста — заранее составной
                piece = stock if rem - stock >= run['minp'] else rem - run['minp']
                fixed.append((piece, run['use'] + ' — кусок, стык по длине'))
                rem -= piece
            if rem == full:
                free.append((rem, run['use'], run))
            elif rem > 0:
                fixed.append((rem, run['use'] + ' — кусок, стык по длине'))
        notes.append('%s: %d × %d мм — лежит на опоре по всей длине, поэтому стыкуется в любом месте и добирает '
                     'остатки (не больше %d кусков, каждый не короче %d мм).'
                     % (run['use'], run['n'], full, run['maxparts'], run['minp']))
    packed = _best_pack([ln for ln, _ in fixed] + [ln for ln, _, _ in free], stock, kerf)
    pool = {}
    for ln, use, run in free:
        pool.setdefault(ln, []).append((use, run))
    need_fixed = Counter(ln for ln, _ in fixed)
    bins = []
    for b_ in packed:
        ps = []
        for ln in b_:
            if need_fixed.get(ln, 0) > 0:
                need_fixed[ln] -= 1
                ps.append((ln, None, None))
            else:
                use, run = pool[ln].pop()
                ps.append((ln, use, run))
        bins.append(dict(p=ps, rest=_rest(b_, stock, kerf)))
    # погонаж — в хлысты без точных заготовок: одинаковые длины взаимозаменяемы, собираем его вместе
    _dissolve(bins, stock, kerf)
    uses = OrderedDict()
    for ln, use in fixed:
        uses.setdefault(ln, Counter())[use] += 1
    for b in bins:
        for ln, use, _ in b['p']:
            if use is not None:
                uses.setdefault(ln, Counter())[use] += 1
    marks = OrderedDict()
    for i, ln in enumerate(sorted(uses, reverse=True), 1):
        marks[ln] = dict(mark='%s%d' % (sec['letter'], i), length=ln, qty=sum(uses[ln].values()),
                         uses=sorted(uses[ln].items(), key=lambda kv: (-kv[1], kv[0])))
    boards = [[pc[0] for pc in b['p']] for b in bins]
    used = float(sum(sum(b) for b in boards))
    rests = sorted((_rest(b, stock, kerf) for b in boards), reverse=True)
    if boards and sec['cls'] != 'frame' and (1.0 - used / (len(boards) * stock)) >= 0.15:
        lens = [ln for b in boards for ln in b]
        best = None
        for alt in (3000, 4000, 4500, 5000):
            if alt >= stock or max(lens) > alt:
                continue
            nb = len(_best_pack(lens, alt, kerf, tries=20))
            w = 1.0 - used / (nb * alt)
            if w <= 0.08 and nb * alt <= 0.85 * len(boards) * stock and (best is None or w < best[2]):
                best = (alt, nb, w)
        if best:
            notes.append('Отход большой из-за длины заготовок. Если поставщик возит этот материал длиной %s м, его нужно %d шт, '
                         'отход %d %% вместо %d %%.' % (('%g' % (best[0] / 1000.0)).replace('.', ','), best[1],
                                                       round(best[2] * 100), round((1.0 - used / (len(boards) * stock)) * 100)))
    sec.update(marks=marks, boards=boards, patterns=Counter(tuple(b) for b in boards), n_boards=len(boards),
               n_pieces=sum(len(b) for b in boards), used=used, notes=notes, splices=splices,
               waste=(1.0 - used / (len(boards) * stock)) if boards else 0.0,
               rests=[r for r in rests if r >= 300])
    return sec


def _section(secs, title, cls, stock, kerf, b=None, h=None):
    if title not in secs:
        secs[title] = dict(title=title, cls=cls, stock=stock, kerf=kerf, b=b, h=h, fixed=[], rows=[], runs=[])
    return secs[title]


# ------------------------------------------------------------------ потребность: каркас

def _lc(name):
    return name[:1].lower() + name[1:] if name[1:2].islower() else name


def _use(group, name):
    """«Куда идёт» для детали каркаса: без повторов вида «Лаги пола: Лага…»."""
    if group in WALL_GROUPS:
        return '%s: %s (место — по развёртке стены)' % ('Наружные стены' if group == WALL_GROUPS[0] else 'Перегородки',
                                                        _lc(name))
    if group == 'Терраса' and 'террас' not in name.lower():
        return 'Терраса: %s' % _lc(name)
    if group == 'Фронтоны':
        return 'Фронтон: %s' % _lc(name)
    return name


def _frame_demand(M, secs):
    stock, kerf = int(M.p['stock']['length']), int(M.p['stock']['kerf'])
    raw = {}

    def add(b, h, ln, use, q):
        raw.setdefault((b, h), []).extend([(ln, use)] * q)

    seen = Counter()
    for w in M.walls.values():
        for name, sec, ln, q in w.members:
            n, b, h = sec
            ln = int(math.ceil(ln - 0.01))
            cnt = int(q) * n
            if ln <= 0 or cnt <= 0:
                continue
            add(b, h, ln, '%s: %s' % (w.title.split(' (')[0], _lc(name)), cnt)
            seen[(name, b, h, ln)] += cnt
    for m in M.members:
        q = m['qty']
        if m['group'] in WALL_GROUPS:
            k = (m['name'], m['b'], m['h'], m['length'])
            d = min(q, seen.get(k, 0))
            q -= d
            seen[k] -= d
        if q > 0:
            add(m['b'], m['h'], m['length'], _use(m['group'], m['name']), q)
    for (b, h) in sorted(raw, key=lambda k: (-k[0] * k[1], k)):
        s = _section(secs, '%s %d×%d' % ('Брус' if min(b, h) >= 100 else 'Доска', b, h), 'frame', stock, kerf, b, h)
        s['fixed'] += raw[(b, h)]


# ------------------------------------------------------------------ потребность: тёс, бруски, доска пола

def _wh(name):
    m = re.search(r'(\d+)\s*[×xх]\s*(\d+)', name or '')
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def _short(name):
    return (name or '').split(',')[0].strip()


def _extra_demand(M, secs):
    """Тёс и бруски, длины которых однозначно следуют из модели. Возвращает список покрытых строк спецификации."""
    p, N, F, R = M.p, M.p['norms'], M.p['finish'], M.roof
    fl = p['floor']
    stock, kerf = int(p['stock']['length']), int(p['stock']['kerf'])
    cov = []
    rot, terr = getattr(M, 'rot', None), getattr(M, 'terr', None)
    rows_y = list(getattr(M, 'rows', []) or [])
    gb = float(getattr(M, 'gb', 80))
    ybays = [(a + gb / 2.0, b - gb / 2.0) for a, b in zip(rows_y, rows_y[1:])]

    # --- подшивка пола по низу лаг (лаги в уровне обвязки) ---
    cross = getattr(M, 'cross', None)
    if fl.get('subfloor_under') and getattr(M, 'flush', False) and cross and ybays:
        s = _section(secs, 'Доска 25×100', 'extra', stock, kerf, 25, 100)
        bw = 100.0
        for ca, cb_ in zip(cross, cross[1:]):
            if cb_['x'] > M.L + 1:
                continue
            x0, x1 = ca['b'], cb_['a']
            if rot and abs(rot['bay'][0] - x0) < 1:
                width = rot['x1'] - rot['x0'] - (2 * rot['led_b'] if rot.get('flush', True) else 0)
                for ya, yb in ybays:
                    ya_, yb_ = max(ya, rot['y0'] - 20), min(yb, rot['y1'] + 20)
                    s['rows'].append(dict(
                        use='Подшивка пола под лагами, «%s», y = %d…%d' % (rot['room'], ya_, yb_), length=up(yb_ - ya_),
                        n=up(width / bw),
                        sup=[y - ya_ for y in rot['ys'] if ya_ < y < yb_], ends=(False, False), minp=500,
                        sup_name='лаге', origin='от южного конца ряда'))
            else:
                e = min(40.0, (ca['b'] - ca['a']) / 2.0, (cb_['b'] - cb_['a']) / 2.0)
                xs = sorted(set(sg[0] for sg in getattr(M, 'joist_segs', []) if sg[3] == 'reg' and x0 < sg[0] < x1))
                n = sum(up((yb - ya) / bw) for ya, yb in ybays)
                s['rows'].append(dict(
                    use='Подшивка пола под лагами, пролёт x = %d…%d' % (x0, x1), length=up(x1 - x0 + 2 * e), n=n,
                    sup=[x - (x0 - e) for x in xs], ends=(True, True), minp=400,
                    sup_name='лаге', origin='от западного конца ряда'))
        cov.append(('Доска 25×100', 'подшивка пола', 'подшивка пола под лагами'))

    # --- обрешётка ---
    planes = [dict(pl) for pl in (R.get('planes') or [])]
    names = Counter(pl['name'] for pl in planes)
    seen_n = Counter()
    for pl in planes:                         # два ската с одним названием — нумеруем
        if names[pl['name']] > 1:
            seen_n[pl['name']] += 1
            pl['name'] = '%s №%d' % (pl['name'], seen_n[pl['name']])
    rxs = sorted(R.get('xs') or [])
    org = 'от южного края' if R.get('axis') == 'x' else 'от западного края'
    if planes and rxs:
        covg = R.get('covering')
        bstep = (N['batten_step_mm'] if covg == 'metal_tile' else N.get('batten_step_profnastil_mm', 500)) \
            if covg in ('metal_tile', 'profnastil') else 300
        s = _section(secs, 'Доска 25×100', 'extra', stock, kerf, 25, 100)
        for pl in planes:
            a0 = (rxs[0] + rxs[-1]) / 2.0 - pl['run'] / 2.0
            s['rows'].append(dict(
                use='Обрешётка кровли, %s' % pl['name'], length=up(pl['run']), n=up(pl['raf_len'] / float(bstep)) + 1,
                sup=[x - a0 for x in rxs], ends=(False, False), minp=500, stagger=True,
                sup_name='стропиле', origin=org))
        cov.append(('Доска 25×100', 'обрешётка', 'обрешётка кровли'))

        # --- лобовая и ветровая доска ---
        s = _section(secs, 'Доска 25×150', 'extra', stock, kerf, 25, 150)
        run0 = planes[0]['run']
        n_e = int(round((R['eave_len'] + R['top_len']) * 1000.0 / run0))
        if n_e > 0:
            a0 = (rxs[0] + rxs[-1]) / 2.0 - run0 / 2.0
            s['rows'].append(dict(
                use='Лобовая доска (карниз и верхний край ската)', length=up(run0), n=n_e,
                sup=[x - a0 for x in rxs], ends=(False, False), minp=600,
                sup_name='торце стропила', origin=org))
        edge = R['edge_len'] * 1000.0
        tot = 2 * sum(pl['raf_len'] for pl in planes)
        if edge > 1:
            k = max(1, int(round(edge / tot))) if tot > 0 else 1
            for pl in planes:
                s['runs'].append(dict(use='Ветровая доска (торец кровли), %s' % pl['name'], length=up(pl['raf_len']),
                                      n=2 * k, minp=800, maxparts=2))
        cov.append(('Доска 25×150', 'лобовая', 'лобовая и ветровая доска'))

        if p['roof'].get('counter_batten', True):
            s = _section(secs, 'Брусок 50×50', 'extra', stock, kerf, 50, 50)
            for pl in planes:
                s['runs'].append(dict(use='Контробрешётка по стропилам, %s' % pl['name'], length=up(pl['raf_len']),
                                      n=int(pl['n_raf']), minp=800, maxparts=3))
            cov.append(('Брусок 50×50', 'контробрешётка', 'контробрешётка по стропилам'))

    # --- опорный брусок под лаги ---
    q_ = rot or terr
    if q_ and fl.get('ledger') and (q_.get('led_b') and q_.get('led_h')):
        title = 'Брусок %d×%d' % (q_['led_b'], q_['led_h'])
        s = _section(secs, title, 'extra', stock, kerf, int(q_['led_b']), int(q_['led_h']))
        if rot and rot.get('ledger'):
            for ya, yb in ybays:
                ln = min(yb, rot['y1']) - max(ya, rot['y0'])
                if ln > 0:
                    s['fixed'] += [(up(ln), 'Опорный брусок под лаги, «%s»' % rot['room'])] * 2
        if terr and terr.get('ledger'):
            if terr.get('dir') == 'x':
                for ya, yb in ybays:
                    s['fixed'] += [(up(yb - ya), 'Опорный брусок под лаги террасы')] * 2
            else:
                ln = terr['bay'][1] - terr['bay'][0]
                n = int(round(terr['ledger'] * 1000.0 / ln)) if ln > 0 else 0
                s['fixed'] += [(up(ln), 'Опорный брусок под лаги террасы')] * n
        cov.append((title, 'опорный брусок под лаги', 'опорный брусок под лаги'))

    # --- основание печи ---
    sb = getattr(M, 'stove_base', None)
    if sb and sb.get('kind') == 'sheet':
        s = _section(secs, 'Брусок 50×50', 'extra', stock, kerf, 50, 50)
        s['fixed'] += [(up(sb['y1'] - sb['y0']), 'Основание печи: брусок по лагам под ЦСП')] * 5
        cov.append(('Брусок 50×50', 'основание печи', 'основание печи под ЦСП'))

    # --- рейки ---
    tongue = str(fl.get('dry_floor') or '') == 'tongue'
    if rot and tongue:
        title = 'Рейка %d×50' % rot['kb']
        s = _section(secs, title, 'extra', stock, kerf, int(rot['kb']), 50)
        s['runs'].append(dict(use='Рейка по лагам под шпунтованный пол, «%s»' % rot['room'],
                              length=up(rot['x1'] - rot['x0']), n=len(rot['ys']), minp=600, maxparts=2))
        cov.append((title, 'по лагам поверх пароизоляции', 'рейка по лагам под шпунтованный пол'))
    G = getattr(M, 'gutter', None)
    if G and G.get('sup'):
        n_lath = len([s_ for s_ in G['sup'].values() if s_.get('kind') == 'lath'])
        if n_lath:
            s = _section(secs, 'Рейка 25×50', 'extra', stock, kerf, 25, 50)
            for g_ in G['segs']:
                s['runs'].append(dict(use='Опорная рейка края ОСП проливного пола (на выступе балки)',
                                      length=up(g_['len']), n=n_lath, minp=600, maxparts=2))
            cov.append(('Рейка 25×50', 'проливной пол: опорная рейка', 'опорная рейка ОСП проливного пола'))

    # --- шпунтованный пол в комнате с развёрнутыми лагами ---
    cover, blen = float(fl.get('tongue_cover') or 0), float(fl.get('tongue_len') or 0)
    if rot and tongue and cover > 0 and blen > 0 and getattr(M, 'drain', None):
        r = [q for q in M.rooms if q['name'] == rot['room']]
        if r:
            r = r[0]
            tname = F.get('floor_tongue') or 'Доска пола шпунтованная %d×135, хвоя' % rot['bt']
            s = _section(secs, _short(tname), 'extra', int(blen), kerf, *_wh(tname))
            y0 = r['y0'] + 10.0
            s['rows'].append(dict(
                use='Шпунтованный пол, «%s»' % rot['room'], length=up(r['y1'] - r['y0'] - 20),
                n=up((r['x1'] - r['x0'] - 20) / cover), sup=[y - y0 for y in rot['ys']], ends=(False, False),
                split=([y - y0 for y in rot['ys']] if fl.get('tongue_end_joint') else []), minp=700, stagger=True,
                sup_name='лаге', origin='от южной стены'))
            cov.append((tname, 'чистовой пол: комнаты', 'чистовой пол'))

    # --- настил террасы ---
    if terr and M.T > 0 and F.get('decking'):
        dname = F['decking']
        useful = float(N.get('decking_useful_mm', 145))
        s = _section(secs, _short(dname), 'extra', stock, kerf, *_wh(dname))
        if terr.get('dir') == 'x':
            ys = sorted(terr['ys'])
            # стык — на оси любой лаги (у сдвоенной — между досками пары), соседние ряды вразбежку
            dbl = [(a, b) for a, b in zip(ys, ys[1:]) if b - a <= 3 * M.jb + 1]
            paired = set(y for ab in dbl for y in ab)
            split = [y for y in ys if y not in paired] + [(a + b) / 2.0 for a, b in dbl]
            s['rows'].append(dict(
                use='Настил террасы', length=up(M.W), n=up(M.T / useful), sup=ys, split=split, ends=(False, False),
                minp=1000, stagger=True, sup_name='лаге', origin='от южного края'))
        else:
            s['fixed'] += [(up(M.T), 'Настил террасы')] * up(M.W / useful)
        cov.append((dname, 'настил террасы', 'настил террасы'))

    # --- проливной настил мокрых зон ---
    DP = getattr(M, 'drain_plan', None)
    if DP and F.get('floor_wet'):
        wname = F['floor_wet']
        _, face = _wh(wname)
        if face:
            s = _section(secs, _short(wname), 'extra', stock, kerf, *_wh(wname))
            rmap = dict((r['name'], r) for r in M.rooms)
            for q in DP['rooms']:
                r = rmap.get(q['name'])
                if not r:
                    continue
                dx, dy = r['x1'] - r['x0'], r['y1'] - r['y0']
                if q['dir'] in ('S', 'N'):
                    ln, n = dx - 20, up(dy / (face + 7.0))
                else:
                    ln, n = dy - 20, up(dx / (face + 7.0))
                s['fixed'] += [(up(ln), 'Проливной настил, «%s»' % r['name'])] * n
            cov.append((wname, 'проливной настил', 'проливной настил'))

    # --- полок парной и выдвижная лавка: липа и бруски (каркас из досок 40 мм идёт с каркасом бани) ---
    from . import polok
    cov += polok.demand(M, secs, _section, kerf)
    return cov


def _inplace(items, cov, stock):
    """Погонаж из спецификации, который режется по месту: сколько хлыстов привезти."""
    out = []
    pref = ('Рейка', 'Брусок', 'Доска', 'Контрбрус', 'Контрлага', 'Клин')
    for sec, rows in items.items():
        if sec == 'Пиломатериал':
            continue
        for it in rows:
            if not it['name'].startswith(pref) or it['qty'] is None:
                continue
            if any(it['name'] == c[0] and c[1] in it['spec'] for c in cov):
                continue
            if it['unit'] == 'п.м':
                run = float(it['qty'])
            elif it['unit'] == 'м³':
                b, h = _wh(it['name'])
                if not b:
                    continue
                run = float(it['qty']) / (b * h / 1e6)
            else:
                continue
            out.append(dict(name=it['name'], spec=it['spec'], run=run, boards=up(run * 1000.0 / stock)))
    return out


# ------------------------------------------------------------------ сборка плана

def frame_plan(M):
    """Раскрой досок каркаса (нужен спецификации до расчёта остальных материалов)."""
    secs = OrderedDict()
    _frame_demand(M, secs)
    for i, s in enumerate(secs.values()):
        s['letter'] = LETTERS[i % len(LETTERS)]
        _solve(s)
    M._rk_frame = secs
    return secs


def build(M, items):
    stock, kerf = int(M.p['stock']['length']), int(M.p['stock']['kerf'])
    secs = OrderedDict(getattr(M, '_rk_frame', None) or frame_plan(M))
    n0 = len(secs)
    extra = OrderedDict()
    cov = _extra_demand(M, extra)
    for i, (title, s) in enumerate(extra.items()):
        if not (s['fixed'] or s['rows'] or s['runs']):
            continue
        s['letter'] = LETTERS[(n0 + i) % len(LETTERS)]
        secs[title if title not in secs else title + ' (тёс)'] = _solve(s)
    titles = set(s['title'] for s in extra.values() if s.get('boards'))
    covered = [(n, c, lb, n if n in titles else _short(n)) for n, c, lb in cov
               if (n if n in titles else _short(n)) in titles]
    return dict(stock=stock, kerf=kerf, sections=list(secs.values()), inplace=_inplace(items, cov, stock), covered=covered,
                reserve=float(M.p['norms'].get('reserve_lumber', 0)), name=M.p['name'])


def pattern_text(sec, pat):
    """«2 × А3 2130 + А7 1420» — как распилить один хлыст."""
    parts, seen = [], []
    for ln in pat:
        if ln not in seen:
            seen.append(ln)
    for ln in seen:
        k = pat.count(ln)
        mk = sec['marks'][ln]['mark']
        parts.append(('%d × %s %d' % (k, mk, ln)) if k > 1 else '%s %d' % (mk, ln))
    return ' + '.join(parts)


def sorted_patterns(sec):
    return sorted(sec['patterns'].items(), key=lambda kv: (-kv[1], tuple(-x for x in kv[0])))


def uses_text(m):
    return '; '.join('%s — %d шт' % (u, q) if len(m['uses']) > 1 else u for u, q in m['uses'])


# ------------------------------------------------------------------ PDF

PW, PH = 210.0, 297.0
ML, MR, MT, MB = 14.0, 12.0, 14.0, 14.0
TINTS = ['#dfeaf7', '#fde9d2', '#e2f2df', '#f6e0ea', '#ece6f6', '#fbf3c9', '#d9f0f0', '#eeeeee']


class _Doc(object):
    def __init__(self):
        self.pages = []
        self.new()

    def new(self):
        self.ops = []
        self.pages.append(self.ops)
        self.y = PH - MT

    def need(self, h):
        if self.y - h < MB + 6:
            self.new()
            return True
        return False

    def text(self, x, y, s, size=8, weight='normal', ha='left', va='baseline', color='#111111', rot=0):
        self.ops.append(('t', x, y, s, dict(fontsize=size, weight=weight, ha=ha, va=va, color=color, rotation=rot)))

    def rect(self, x, y, w, h, fc='none', ec='#111111', lw=0.5, hatch=None):
        self.ops.append(('r', x, y, w, h, dict(fc=fc, ec=ec, lw=lw, hatch=hatch)))

    def line(self, x0, y0, x1, y1, lw=0.4, color='#111111'):
        self.ops.append(('l', x0, y0, x1, y1, dict(lw=lw, color=color)))


def _wrap(s, width_mm, size):
    """Перенос по словам: ширина знака DejaVu Sans ≈ 0,55 кегля."""
    cw = 0.55 * size * 0.3528
    n = max(8, int(width_mm / cw))
    out, cur = [], ''
    for w in s.split(' '):
        if cur and len(cur) + 1 + len(w) > n:
            out.append(cur)
            cur = w
        else:
            cur = (cur + ' ' + w) if cur else w
    if cur:
        out.append(cur)
    return out or ['']


def _para(d, s, size=8, x=ML, width=None, lead=None, weight='normal', color='#111111'):
    width = width or (PW - MR - x)
    lead = lead or size * 0.3528 * 1.38
    for ln in _wrap(s, width, size):
        d.need(lead)
        d.text(x, d.y - lead * 0.75, ln, size=size, weight=weight, color=color)
        d.y -= lead


def _table_head(d, cols, size=7.5, h=6.0):
    x = ML
    d.rect(ML, d.y - h, sum(w for _, w in cols), h, fc='#dde7f3', lw=0.5)
    for t, w in cols:
        d.text(x + w / 2.0, d.y - h / 2.0, t, size=size, weight='bold', ha='center', va='center')
        d.line(x, d.y - h, x, d.y, lw=0.4)
        x += w
    d.y -= h


def _table_row(d, cols, vals, size=7.5, aligns=None, pad=1.2, on_break=None):
    lead = size * 0.3528 * 1.32
    cells = [_wrap(str(v), w - 2 * pad, size) for (t, w), v in zip(cols, vals)]
    h = max(len(c) for c in cells) * lead + 1.6
    if d.need(h) and on_break:
        on_break()
    x = ML
    tot = sum(w for _, w in cols)
    for i, ((t, w), c) in enumerate(zip(cols, cells)):
        al = (aligns or {}).get(i, 'left')
        for k, ln in enumerate(c):
            ty = d.y - 0.8 - lead * (k + 0.75)
            if al == 'center':
                d.text(x + w / 2.0, ty, ln, size=size, ha='center')
            else:
                d.text(x + pad, ty, ln, size=size)
        d.line(x, d.y - h, x, d.y, lw=0.3, color='#888888')
        x += w
    d.line(ML + tot, d.y - h, ML + tot, d.y, lw=0.3, color='#888888')
    d.line(ML, d.y - h, ML + tot, d.y - h, lw=0.3, color='#888888')
    d.y -= h


def _num(v):
    return ('%.1f' % v).replace('.', ',')


def _layout(plan):
    d = _Doc()
    stock, kerf = plan['stock'], plan['kerf']
    secs = plan['sections']
    today = datetime.date.today().strftime('%d.%m.%Y')

    # ---------- титул: сводка и правила ----------
    d.text(ML, d.y - 6, 'Раскрой пиломатериала', size=17, weight='bold')
    d.y -= 9
    _para(d, plan['name'], size=10.5, weight='bold')
    _para(d, 'Составлен по согласованным чертежам %s. Исходная доска — %d мм, пропил — %d мм. Все размеры в миллиметрах.'
          % (today, stock, kerf), size=8.5, color='#333333')
    d.y -= 3
    d.text(ML, d.y - 4, 'Сколько досок купить', size=11, weight='bold')
    d.y -= 7
    cols = [('Материал', 60), ('Длина, мм', 18), ('Заготовок, шт', 22), ('Досок, шт', 22), ('Деталей, п.м', 22),
            ('Отход, %', 18), ('Листы карты', 22)]
    _table_head(d, cols)
    sum_at = len(d.ops), d.y
    d.sum_rows = []
    for s in secs:
        d.sum_rows.append((s, d.y))
        _table_row(d, cols, ['%s. %s' % (s['letter'], s['title']), s['stock'], s['n_pieces'], s['n_boards'],
                             _num(s['used'] / 1000.0), '%d' % round(s['waste'] * 100), ''],
                   aligns={1: 'center', 2: 'center', 3: 'center', 4: 'center', 5: 'center', 6: 'center'})
    d.y -= 2
    _para(d, 'Количество — ровно по раскрою, без запаса на брак. В спецификации эти же доски и бруски даны в штуках '
          'с запасом %d %% (с округлением вверх).' % round(plan['reserve'] * 100),
          size=7.5, color='#333333')
    d.y -= 4
    d.text(ML, d.y - 4, 'Как пилить', size=11, weight='bold')
    d.y -= 7
    rules = [
        'Каждая строка карты раскроя — одна целая доска: слева число таких досок, на полосе — заготовки по порядку '
        'реза, заштрихован остаток. Под полосой то же записано строкой.',
        'Марка заготовки — буква материала и номер по убыванию длины (А1 — самая длинная заготовка из доски 40×150). '
        'Заготовки одной марки одинаковые и взаимозаменяемые; куда идёт каждая марка — в ведомости заготовок после карт.',
        'Перед началом замерьте доски. Карты «без остатка» и с остатком меньше 30 мм пилите только из полномерных '
        'досок %d мм с целыми торцами; доску короче или с трещиной на торце пустите по карте с большим остатком.' % stock,
        'Торец сначала подрежьте под угольник, потом отмеряйте. Каждую заготовку отмеряйте от свежего реза, а не всю '
        'разметку сразу: на каждый пропил заложено %d мм.' % kerf,
        'Сразу после реза подписывайте марку на пласти у торца и складывайте стопками по маркам. У стен под '
        'скатом у каждой стойки своя длина — не путайте соседние марки.',
        'Сначала пилите карты с самыми длинными заготовками (обвязка, стропила, балки): если длинная деталь '
        'испорчена, её ещё можно заменить из запаса, а короткие выйдут из любого остатка.',
        'Остатки длиннее 300 мм перечислены под картами. Не выбрасывайте: из них выходят перемычки, подкладки, '
        'бобышки под крепёж и временные раскосы.',
        'Ряды тёса (подшивка пола, обрешётка) и доска пола стыкуются только на опоре — лаге или стропиле; где именно, '
        'написано под картой материала. Погонаж, лежащий на опоре по всей длине, стыкуется где удобно.',
    ]
    for i, r in enumerate(rules, 1):
        d.text(ML, d.y - 8 * 0.3528 * 1.38 * 0.75, '%d.' % i, size=8, weight='bold')
        _para(d, r, size=8, x=ML + 5)
        d.y -= 1.2

    # ---------- карты раскроя ----------
    BX, BW, BH = ML + 15.0, PW - MR - (ML + 15.0), 7.6
    for s in secs:
        d.new()
        s['_page0'] = len(d.pages)

        def head(cont=False, s=s):
            d.rect(ML, d.y - 8, PW - MR - ML, 8, fc='#dde7f3', lw=0.6)
            d.text(ML + 2, d.y - 4, '%s. %s%s' % (s['letter'], s['title'], ' (продолжение)' if cont else ''),
                   size=11, weight='bold', va='center')
            d.text(PW - MR - 2, d.y - 4, 'досок %d шт по %d мм · заготовок %d шт · отход %d %%'
                   % (s['n_boards'], s['stock'], s['n_pieces'], round(s['waste'] * 100)), size=8, ha='right', va='center')
            d.y -= 11

        head()
        sc = BW / float(s['stock'])
        tint = dict((ln, TINTS[i % len(TINTS)]) for i, ln in enumerate(s['marks']))
        for pat, n in sorted_patterns(s):
            if d.need(BH + 6.5):
                head(True)
            y0 = d.y - BH
            d.text(ML, y0 + BH / 2.0, '× %d' % n, size=10, weight='bold', va='center')
            x = BX
            for ln in pat:
                w = ln * sc
                mk = s['marks'][ln]['mark']
                d.rect(x, y0, w, BH, fc=tint[ln], lw=0.5)
                if w >= 11:
                    d.text(x + w / 2.0, y0 + BH * 0.64, mk, size=6.8, weight='bold', ha='center', va='center')
                    d.text(x + w / 2.0, y0 + BH * 0.27, '%d' % ln, size=6.3, ha='center', va='center')
                elif w >= 3.2:
                    d.text(x + w / 2.0, y0 + BH / 2.0, mk, size=5.6, weight='bold', ha='center', va='center', rot=90)
                x += w + kerf * sc
            rest = _rest(pat, s['stock'], kerf)
            xr = min(x, BX + BW)
            if BX + BW - xr > 0.3:
                d.rect(xr, y0, BX + BW - xr, BH, fc='#ffffff', ec='#777777', lw=0.4, hatch='////')
            line = pattern_text(s, pat) + ('   ·   остаток %d' % rest if rest >= 10 else '   ·   без остатка')
            for k, ln_ in enumerate(_wrap(line, BW, 6.6)[:2]):
                d.text(BX, y0 - 2.9 - k * 2.9, ln_, size=6.6, color='#222222')
            d.y = y0 - 6.2 - (2.9 if len(_wrap(line, BW, 6.6)) > 1 else 0)
        d.y -= 1
        if s['rests']:
            c = Counter(s['rests'])
            txt = ', '.join(('%d × %d' % (c[r], r)) if c[r] > 1 else '%d' % r for r in sorted(c, reverse=True))
            if d.need(10):
                head(True)
            _para(d, 'Остатки длиннее 300 мм: %s.' % txt, size=7.5, color='#333333')
        for nt in s['notes']:
            if d.need(8):
                head(True)
            _para(d, '• ' + nt, size=7.5, color='#333333')
        s['_page1'] = len(d.pages)

    # номера листов карт — в сводную таблицу на титуле
    for s, y in d.sum_rows:
        pg = '%d' % s['_page0'] if s['_page0'] == s['_page1'] else '%d–%d' % (s['_page0'], s['_page1'])
        x = ML + sum(w for _, w in cols[:-1]) + cols[-1][1] / 2.0
        d.pages[0].append(('t', x, y - 0.8 - 7.5 * 0.3528 * 1.32 * 0.75, pg,
                           dict(fontsize=7.5, weight='normal', ha='center', va='baseline', color='#111111', rotation=0)))

    # ---------- ведомость заготовок ----------
    d.new()
    d.text(ML, d.y - 5, 'Ведомость заготовок', size=14, weight='bold')
    d.y -= 9
    _para(d, 'Марка — что написать на заготовке. «Куда идёт» — узел или стена по чертежам; если марка идёт в '
          'несколько мест, количество указано для каждого.', size=8, color='#333333')
    d.y -= 2
    vcols = [('Марка', 15), ('Длина, мм', 19), ('Кол-во, шт', 19), ('Куда идёт', PW - MR - ML - 53)]
    for s in secs:
        if d.need(22):
            pass

        def vhead(s=s, cont=False):
            d.text(ML, d.y - 4.5, '%s. %s%s' % (s['letter'], s['title'], ' (продолжение)' if cont else ''),
                   size=10, weight='bold')
            d.y -= 6.5
            _table_head(d, vcols)

        vhead()
        for ln, m in s['marks'].items():
            _table_row(d, vcols, [m['mark'], ln, m['qty'], uses_text(m)], aligns={0: 'center', 1: 'center', 2: 'center'},
                       on_break=lambda s=s: vhead(s, True))
        d.y -= 4

    # ---------- погонаж по месту ----------
    if plan['inplace']:
        if d.need(30):
            pass
        d.text(ML, d.y - 5, 'Погонаж, который режется по месту', size=12, weight='bold')
        d.y -= 8
        _para(d, 'Длины этих деталей зависят от фактических размеров после сборки каркаса, поэтому заранее их не '
              'пилят — только завозят целыми досками и рейками. Количество — по спецификации, с запасом.', size=8, color='#333333')
        d.y -= 2
        icol = [('Материал', 52), ('Назначение', PW - MR - ML - 52 - 22 - 22), ('Всего, п.м', 22), ('Досок 6 м, шт', 22)]
        _table_head(d, icol)
        for it in plan['inplace']:
            _table_row(d, icol, [it['name'], it['spec'], '%d' % up(it['run']), it['boards']],
                       aligns={2: 'center', 3: 'center'}, on_break=lambda: _table_head(d, icol))
        d.y -= 2
        _para(d, 'Вагонка, фасадная доска и листовые материалы в раскрой не входят: они подгоняются по месту, '
              'количество — в спецификации.', size=7.5, color='#333333')
    return d.pages


def render_pdf(plan, path, png_dir=None):
    import os
    import warnings
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Rectangle

    warnings.filterwarnings('ignore')
    plt.rcParams['font.family'] = 'DejaVu Sans'
    plt.rcParams['hatch.linewidth'] = 0.3
    pages = _layout(plan)
    total = len(pages)
    pngs = []
    with PdfPages(path) as pdf:
        for i, ops in enumerate(pages, 1):
            fig = plt.figure(figsize=(PW / 25.4, PH / 25.4))
            ax = fig.add_axes([0, 0, 1, 1])
            ax.set_xlim(0, PW)
            ax.set_ylim(0, PH)
            ax.axis('off')
            for op in ops:
                if op[0] == 't':
                    ax.text(op[1], op[2], op[3], **op[4])
                elif op[0] == 'r':
                    kw = op[5]
                    ax.add_patch(Rectangle((op[1], op[2]), op[3], op[4], facecolor=kw['fc'], edgecolor=kw['ec'],
                                           linewidth=kw['lw'], hatch=kw['hatch']))
                else:
                    ax.plot([op[1], op[3]], [op[2], op[4]], color=op[5]['color'], lw=op[5]['lw'])
            ax.plot([ML, PW - MR], [MB, MB], color='#888888', lw=0.4)
            ax.text(ML, MB - 4, 'Раскрой пиломатериала · %s' % plan['name'], fontsize=7, color='#555555')
            ax.text(PW - MR, MB - 4, 'лист %d из %d' % (i, total), fontsize=7, color='#555555', ha='right')
            pdf.savefig(fig)
            if png_dir:
                os.makedirs(png_dir, exist_ok=True)
                fn = os.path.join(png_dir, 'raskroy_%02d.png' % i)
                fig.savefig(fn, dpi=110)
                pngs.append(fn)
            plt.close(fig)
    return pngs
