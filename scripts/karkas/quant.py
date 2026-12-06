# -*- coding: utf-8 -*-
"""Спецификация материалов: раскрой досок и все разделы «под ключ»."""
import math
from collections import Counter, OrderedDict

SECTIONS = [
    'Фундамент', 'Пиломатериал', 'Утепление и плёнки', 'Обшивка и отделка',
    'Кровля', 'Окна и двери', 'Крепёж', 'Печь и дымоход', 'Электрика', 'Вентиляция и прочее',
]


def up(x):
    return int(math.ceil(x - 1e-9))


def r1(x):
    return round(x + 1e-9, 1)


def r2(x):
    return round(x + 1e-9, 2)


def _door_base(M, o):
    """На сколько низ дверного блока выше верха лаг: у комнаты с поднятым полом — выше на разницу уровней."""
    base = float(getattr(M, 'door_base', 0) or 0)
    rot = getattr(M, 'rot', None)
    if rot and any(r.get('name') == rot['room'] for r in (o.get('rooms') or [])):
        base += max(0.0, rot.get('top', M.floor_bu) - M.floor_bu)
    return base


def cut_plan(M):
    """Раскрой досок каркаса. Считает karkas.raskroy — тот же расчёт идёт в «Раскрой.pdf»."""
    from . import raskroy
    res = OrderedDict()
    splices = 0
    for s in raskroy.frame_plan(M).values():
        key = (s['b'], s['h'])
        stock = float(s['stock'])
        res[key] = dict(
            boards=s['n_boards'], pieces=s['n_pieces'],
            patterns=Counter(tuple(int(v) for v in b_) for b_ in s['boards']),
            used_m=s['used'] / 1000.0,
            m3_net=s['used'] * key[0] * key[1] / 1e9,
            m3_stock=s['n_boards'] * stock * key[0] * key[1] / 1e9,
            waste=s['waste'])
        splices += s['splices']
    M.splices = splices
    return res


def build_items(M, cut):
    p, N, F, R = M.p, M.p['norms'], M.p['finish'], M.roof
    L, W, H, T, Lt = M.L, M.W, M.H, M.T, M.Lt
    Hm = H / 1000.0
    stock = float(p['stock']['length'])
    items = OrderedDict((s, []) for s in SECTIONS)

    def it(sec, name, spec, unit, qty, note=''):
        items[sec].append(dict(name=name, spec=spec, unit=unit, qty=qty, note=note))

    # ---------------- Фундамент ----------------
    f = p['foundation']
    npile = len(M.piles)
    nst = len([q for q in M.piles if q['kind'] == 'stove'])
    it('Фундамент', 'Свая винтовая', 'Ø%d мм, длина %d мм, стенка %s мм' % (f['pile_d'], f['pile_len'], '3,5' if f['pile_d'] < 89 else '4'),
       'шт', npile, ', '.join(s for s in [
           'в т.ч. %d под печь' % nst if nst else '',
           'в т.ч. %d под несущей перегородкой' % len([q for q in M.piles if q['kind'] == 'mid'])
           if any(q['kind'] == 'mid' for q in M.piles) else '',
           'макс. расчётная нагрузка на сваю ≈ %.1f т' % (M.bearing['pile_max'][1] / 9.81)
           if getattr(M, 'bearing', None) else '']
           if s))
    it('Фундамент', 'Оголовок сваи', '%s мм' % f['cap'], 'шт', npile)
    vol = math.pi * ((f['pile_d'] - 8) / 1000.0) ** 2 / 4.0 * f['pile_len'] / 1000.0 * npile
    it('Фундамент', 'Пескобетон М300', 'мешок 40 кг, бетонирование стволов свай', 'мешок',
       up(vol * 1900 / 40.0), 'объём стволов %.2f м³' % vol)
    it('Фундамент', 'Грунт-эмаль по металлу или битумная мастика', 'защита оголовков и сварных швов',
       'л', max(1, up(npile * 0.1)))
    it('Фундамент', 'Рубероид РКП-350', 'гидроизоляция под обвязку, 2 слоя', 'рулон', 1)

    # ---------------- Пиломатериал ----------------
    res = N['reserve_lumber']
    for (b, h), c in cut.items():
        buy = up(c['boards'] * (1 + res))
        kind = 'Брус' if min(b, h) >= 100 else 'Доска'
        it('Пиломатериал', '%s %d×%d мм' % (kind, b, h),
           'длина %g м, хвоя, сорт 1–2, сухая' % (stock / 1000.0), 'шт', buy,
           'по раскрою %d шт + запас %d%%; %.2f м³' % (c['boards'], round(res * 100), buy * stock * b * h / 1e9))
    surf = sum(2 * (m['b'] + m['h']) * m['length'] * m['qty'] for m in M.members) / 1e6
    it('Пиломатериал', 'Антисептик / огнебиозащита', 'обработка всего каркаса в 1–2 слоя', 'л',
       up(surf * N['antiseptic_l_m2']), 'поверхность каркаса ≈ %.0f м²' % surf)

    # ---------------- Площади ----------------
    ext_open = sum(o['w'] * o['h'] for o in M.openings if o['exterior']) / 1e6
    wall_gross = 2 * (L + W) / 1000.0 * Hm
    wall_net = wall_gross - ext_open
    part_gross = sum(w.length for w in M.walls.values() if not w.exterior) / 1000.0 * Hm
    part_open = sum(o['w'] * o['h'] for o in M.openings if not o['exterior']) / 1e6
    part_net = max(0.0, part_gross - part_open)
    floor_area = L * W / 1e6
    terr_area = T * W / 1e6
    steam = [r for r in M.rooms if r['type'] == 'steam']
    wash = [r for r in M.rooms if r['type'] == 'wash']
    dry = [r for r in M.rooms if r['type'] not in ('steam', 'wash')]

    def walls_of(rooms):
        return sum(max(0.0, r['perim'] * Hm - r['open_area']) for r in rooms)

    def area_of(rooms):
        return sum(r['area'] for r in rooms)

    # ---------------- Утепление и плёнки ----------------
    wi = N['waste_insulation']
    pack = N['insulation_pack_m3']

    def ins(name, area, thick):
        if area <= 0 or thick <= 0:
            return
        v = area * thick / 1000.0 * (1 + wi)
        it('Утепление и плёнки', F.get('insulation') or 'Утеплитель базальтовый, плиты, 35–45 кг/м³',
           '%s, толщина %d мм' % (name, thick),
           'м³', r2(v), '%.1f м²; ≈ %d упак. по %s м³' % (area, up(v / pack), str(pack).replace('.', ',')))

    ins('наружные стены', wall_net, p['walls']['insulation'])
    ins('перегородки', part_net, M.pd)
    ins('пол', floor_area, p['floor']['insulation'])
    ins('потолок', floor_area, p['ceiling']['insulation'])
    wm = N['waste_membrane']
    a_mem = wall_gross + 2 * floor_area
    it('Утепление и плёнки', 'Мембрана ветро-влагозащитная паропроницаемая',
       'стены снаружи, низ пола, верх утеплителя перекрытия; рулон %d м²' % N['membrane_roll_m2'],
       'рулон', up(a_mem * (1 + wm) / N['membrane_roll_m2']), '%.1f м² + нахлёсты' % a_mem)
    a_vap = walls_of(dry + wash) + area_of(dry + wash) + floor_area
    it('Утепление и плёнки', 'Пароизоляция',
       'тип B; стены и потолки (кроме парной), пол; рулон %d м²' % N['membrane_roll_m2'],
       'рулон', up(a_vap * (1 + wm) / N['membrane_roll_m2']), '%.1f м² + нахлёсты' % a_vap)
    a_foil = walls_of(steam) + area_of(steam)
    if a_foil > 0:
        it('Утепление и плёнки', 'Пароизоляция фольгированная для парной',
           'термостойкая для парных (типа «Терма» / фольга на крафт-бумаге), стены и потолок парной; рулон %d м²'
           % N['foil_roll_m2'],
           'рулон', up(a_foil * (1 + wm) / N['foil_roll_m2']), '%.1f м² + нахлёсты' % a_foil)
        it('Утепление и плёнки', 'Скотч алюминиевый', '50 мм × 50 м, проклейка швов фольги', 'рулон',
           max(1, up(a_foil / 1.2 * 1.2 / 50.0)))
    it('Утепление и плёнки', 'Лента соединительная для плёнок', 'двусторонняя бутилкаучуковая, 25 м', 'рулон',
       max(2, up((a_mem + a_vap) / 60.0)))

    # ---------------- Обшивка и отделка ----------------
    ws, wl = N['waste_sheet'], N['waste_lining']
    sec = 'Обшивка и отделка'
    step_m = float(p['walls']['step']) / 1000.0
    osb_sheets = 0
    if p['walls'].get('osb'):
        osb_sheets = up(wall_gross * (1 + ws) / N['osb_sheet_m2'])
        it(sec, 'ОСП-3 9 мм', '1250×2500 мм, наружная обшивка стен (жёсткость каркаса)', 'лист', osb_sheets,
           '%.1f м² стен' % wall_gross)
    elif not p['walls'].get('braces'):
        M.warn('Обшивка ОСП отключена (walls.osb=false) — предусмотрите укосины или ленты для жёсткости каркаса.')
    vent_len = (2 * (L + W) / 1000.0 / step_m * Hm + R['gable_area'] / step_m) * 1.1
    it(sec, 'Рейка 25×50', 'вентзазор под фасадную доску, по стойкам', 'п.м', up(vent_len))
    facade_area = wall_net + R['gable_area']
    fa = facade_area * (1 + wl)
    it(sec, F['facade'], 'обшивка фасада и фронтонов', 'м²', r1(fa),
       '≈ %d досок по 6 м' % up(fa * 1000.0 / N['facade_useful_mm'] / 6.0))
    trim = 8 * Hm + sum(2 * (o['w'] + o['h']) for o in M.openings if o['exterior']) / 1000.0
    it(sec, 'Доска строганая 20×95', 'угловые накладки и наружные наличники', 'п.м', up(trim * 1.1))
    paint_area = facade_area * 1.05 + trim * 0.1
    it(sec, 'Грунт-антисептик для фасада', '1 слой', 'л', up(paint_area * N['primer_l_m2']),
       '%.1f м² фасада' % paint_area)
    it(sec, 'Краска фасадная по дереву', '%d слоя' % N['paint_layers'], 'л',
       up(paint_area * N['paint_l_m2_layer'] * N['paint_layers']),
       'расход %s л/м² на слой' % str(N['paint_l_m2_layer']).replace('.', ','))
    if getattr(M, 'flush', False):
        # лаги в уровне обвязки: брусок по обеим сторонам каждого отрезка лаги и по граням поперечных балок
        skull = 2 * M.joist_run_house + M.beam_faces_house
    else:
        nj = len([x for x in M.joists_x if x <= L + 1])
        skull = 2 * nj * W / 1000.0
    # подшивка прямо по низу лаг (без черепного бруска) — floor.subfloor_under
    under = bool(p['floor'].get('subfloor_under'))
    M.subfloor_under = under
    # высота черепного бруска: в лаге должны поместиться брусок + подшивка 25 мм + утеплитель
    sk_h = M.jh - float(p['floor'].get('insulation') or 0) - 25
    if under:
        skull = 0.0
    elif sk_h >= 40:
        it(sec, 'Брусок 40×40', 'черепной брусок под черновой пол', 'п.м', up(skull * 1.05))
    else:
        if sk_h < 25:
            M.warn('Утеплитель пола %d мм не помещается в лагу %d мм вместе с черепным бруском и черновым полом — подшейте доску '
                   'прямо по низу лаг (floor.subfloor_under), увеличьте лагу или уменьшите утеплитель.'
                   % (p['floor'].get('insulation') or 0, M.jh))
        it(sec, 'Брусок 25×40', 'черепной брусок под черновой пол, плашмя (25 мм по высоте) по низу лаг', 'п.м',
           up(skull * 1.05), 'брусок 25 + подшивка 25 + утеплитель %d = лага %d мм; брусок 40×40 съел бы 15 мм утеплителя'
           % (p['floor'].get('insulation') or 0, M.jh))
    rot_, terr_ = getattr(M, 'rot', None), getattr(M, 'terr', None)
    led_len = (rot_['ledger'] if rot_ else 0.0) + (terr_['ledger'] if terr_ else 0.0)
    if led_len > 0:
        q_ = rot_ or terr_
        where = ' и '.join(w_ for w_ in (('комнаты «%s»' % rot_['room']) if rot_ else '', 'террасы' if terr_ else '') if w_)
        how = ('низ бруска заподлицо с низом обвязки' if q_.get('flush', True)
               else 'верх бруска на %d мм ниже верха обвязки' % (M.jh - q_['rise']))
        it(sec, 'Брусок %d×%d' % (q_['led_b'], q_['led_h']), 'опорный брусок под лаги %s: на боковые грани балок обвязки, %s'
           % (where, how), 'п.м', up(led_len * 1.1),
           'вместо опор бруса; конструкционные саморезы 6×100: по 3 шт под каждой лагой и через 300 мм; лаги выше обвязки на %d мм'
           % q_['rise'])
    if under:
        it(sec, 'Доска 25×100', 'подшивка пола: сплошь по низу лаг, поперёк лаг (черепной брусок не нужен)', 'м³',
           r2(floor_area * 0.025 * 1.05), '%.1f м² + 5%% на обрезь; саморезы 4×45 — по 2 шт в каждую лагу' % floor_area)
    else:
        it(sec, 'Доска 25×100', 'черновой пол (подшивка под утеплитель)', 'м³', r2(floor_area * 0.025 * 0.9),
           '%.1f м²' % floor_area)
    fl = p['floor']
    if fl.get('rodent_mesh'):
        it(sec, 'Сетка от грызунов', 'оцинкованная, ' + ('по низу лаг, прижимается подшивкой' if under
                                                          else 'по низу лаг под черновой пол'), 'м²', r1(floor_area * 1.1))
    DP = getattr(M, 'drain_plan', None)
    wet = steam + wash
    jst = float(fl['step']) / 1000.0
    osb_t = int(fl.get('subfloor_osb') or 0)
    dry_mode = str(fl.get('dry_floor') or 'osb')
    if DP:
        # ---- проливной пол в мокрых зонах; чистый пол всех комнат в одном уровне (без порога) ----
        slope, level = DP['slope'], DP['level']
        topz = M.floor_bu if level else DP['min_bu'] + DP['rise']     # чистый пол над верхом лаг
        cb_low = topz - 16 - 28                                        # высота контрлаги у низкой стороны
        wet_area, dry_area = area_of(wet), area_of(dry)
        osb_t = osb_t or 12
        osb_area = floor_area if (dry_mode == 'osb' and fl.get('subfloor_osb')) else wet_area
        upt0 = float(fl.get('drain_upturn') or 100)
        strip = sum(r['perim'] for r in wet) * (upt0 + 50) / 1000.0
        it(sec, 'ОСП-3 %d мм' % osb_t, '1250×2500 мм, основание пола' + ('' if osb_area > wet_area else ' мокрых зон')
           + '; полоса %d мм по низу стен мокрых зон — основание под заведение гидроизоляции' % (upt0 + 50),
           'лист', up((osb_area + strip) * (1 + ws) / N['osb_sheet_m2']),
           '%.1f м² пола + %.1f м² полосы по стенам' % (osb_area, strip))
        dq = dict((q['name'], q) for q in DP['rooms'])
        names = {'S': 'Ю', 'N': 'С', 'W': 'З', 'E': 'В'}
        shim = cb = gut = wp = 0.0
        along = True
        cbs = float(fl.get('drain_batten_step') or 500) / 1000.0
        upt = float(fl.get('drain_upturn') or 100)
        wet_perim = sum(r['perim'] for r in wet)
        for r in wet:
            q = dq[r['name']]
            dx, dy = (r['x1'] - r['x0']) / 1000.0, (r['y1'] - r['y0']) / 1000.0
            nj = int(dx / jst) + 1
            if q['dir'] == 'G':                        # жёлоб по оси комнаты: два уклона поперёк лаг
                along = False
                shim += 2 * dy                         # опорная рейка у двух стен вдоль лаг
                cb += (int(dy / cbs) + 1) * dx
                wp += r['area'] + r['perim'] * (upt + 50) / 1000.0
                continue
            shim += nj * dy
            if q['dir'] in ('S', 'N'):                 # уклон вдоль лаг: контрлаги над лагами
                cb += nj * dy
                gut += dx
            else:                                      # уклон поперёк лаг: контрлаги с шагом cbs
                along = False
                cb += (int(dy / cbs) + 1) * dx
                gut += dy
            wp += r['area'] + r['perim'] * (upt + 50) / 1000.0
        rise = DP['rise']
        def low_side(r, d):
            """Куда выходит низкая сторона: наружная стена или перегородка с соседним помещением."""
            for o in wet + dry:
                if o['name'] == r['name']:
                    continue
                if d in ('S', 'N'):
                    lap = min(r['x1'], o['x1']) - max(r['x0'], o['x0'])
                    gap = (r['y0'] - o['y1']) if d == 'S' else (o['y0'] - r['y1'])
                else:
                    lap = min(r['y1'], o['y1']) - max(r['y0'], o['y0'])
                    gap = (r['x0'] - o['x1']) if d == 'W' else (o['x0'] - r['x1'])
                if lap > 200 and 0 < gap < 300:
                    return 'к перегородке, в сторону помещения «%s»' % o['name']
            return 'к стене %s' % names[d]

        rmap = dict((r['name'], r) for r in wet)
        G = getattr(M, 'gutter', None) if DP.get('mode') == 'gutter' else None
        if G:
            dirs = 'к жёлобу по оси комнат (%s) — от наружной стены и от перегородки' % ', '.join(n_.lower() for n_ in G['rooms'])
            n_lath = len([s_ for s_ in G.get('sup', {}).values() if s_['kind'] == 'lath']) if G.get('sup') else 2
            if n_lath:
                it(sec, 'Рейка 25×50', 'проливной пол: опорная рейка под высокий край ОСП — плашмя на выступе балки обвязки, '
                   'прибита сверху в балку; верх +%d мм' % rise, 'п.м', up(shim * 1.1 * n_lath / 2.0),
                   'на средней лаге — полоса ОСП 12 мм из обрези, у жёлоба ОСП лежит прямо на лагах; уклон ≈ %g мм/м' % slope)
        else:
            dirs = '; '.join('%s — %s' % (q['name'], low_side(rmap[q['name']], q['dir']))
                             for q in DP['rooms'] if q['name'] in rmap)
            it(sec, 'Клин-подкладка под ОСП 40 мм', 'проливной пол: по лагам, высота 0→%d мм, уклон %g мм/м (%s)'
               % (rise, slope, dirs), 'п.м', up(shim * 1.1))
        wp_dry = 0.0
        if level and dry_mode == 'osb':
            wp_dry = sum(r['area'] + r['perim'] * (upt + 50) / 1000.0 for r in dry)
        roll = float(N.get('bitumen_roll_m2', 15))
        it(sec, 'Гидроизоляция рулонная битумная (Бикрост или самоклеящийся аналог)',
           'сплошной слой по ОСП, заведение на стены %d мм — под вагонку: вагонка перекрывает заведение; рулон %s м²'
           % (upt, '%g' % roll), 'рулон',
           up((wp + wp_dry) * 1.15 / roll),
           'мокрые зоны %.1f м²%s; по дереву — без горелки: на мастику или самоклеящаяся'
           % (wp, ', сухие комнаты %.1f м²' % wp_dry if wp_dry else ''))
        it(sec, 'Праймер битумный', 'под рулонную гидроизоляцию', 'л', up((wp + wp_dry) * 0.3))
        it(sec, 'Рейка треугольная (галтель) 30×30', 'мокрые зоны: в угол пол–стена под рулонную гидроизоляцию, '
           'чтобы не ломать рулон под 90°', 'п.м', up(wet_perim * 1.05))
        it(sec, 'Контрлага клиновидная 40 мм', 'проливной пол: опоры настила над гидроизоляцией вдоль стока воды, %s; '
           'высота %d→%d мм, верх в горизонт' % ('над лагами' if along else 'шаг %d мм' % (cbs * 1000),
                                                  cb_low, cb_low - rise), 'п.м', up(cb * 1.1),
           'вода идёт между контрлагами к низкой стороне')
        it(sec, 'Герметик полиуретановый / мастика битумная', 'посадка контрлаг и крепёж через гидроизоляцию', 'шт',
           max(2, up(cb / 8.0)))
        if G:
            ng = len(G['segs'])
            gs_ = float(fl.get('gutter_slope') or 10)
            it(sec, 'Труба канализационная ПП Ø110, 3 м', 'жёлоб проливного пола: по верху прорезь 20–25 мм, лежит между парой лаг '
               '(просвет %d мм), уклон %g мм/м к выпуску' % (G['gap'], gs_), 'шт', ng,
               'отрезки: %s м; края гидроизоляции заведены в прорезь' % ', '.join('%.2f' % ((g_['len'] - G.get('elbow', 0)) / 1000.0) for g_ in G['segs']))
            it(sec, 'Заглушка канализационная Ø110', 'верхний конец жёлоба', 'шт', ng)
            it(sec, 'Отвод канализационный 87° Ø110', 'нижний конец жёлоба — вниз, под обвязку', 'шт', ng)
            it(sec, 'Переход канализационный 110/50', 'после отвода, перед сухим затвором', 'шт', ng)
            it(sec, 'Сухой затвор Ø50 (мембранный, вертикальный)', 'на каждом выпуске: не пускает холодный воздух и запах, '
               'не замерзает', 'шт', ng)
            if ng > 1:
                it(sec, 'Тройник канализационный Ø50 косой 45°', 'объединение выпусков под обвязкой', 'шт', ng - 1)
            it(sec, 'Лента монтажная перфорированная 20 мм', 'подвес жёлоба к лагам, шаг 500 мм — ею же задаётся уклон', 'м',
               up(sum(g_['len'] for g_ in G['segs']) / 500.0 * 0.6 + 1))
            it(sec, 'Труба канализационная Ø50 с отводами', 'от тройника до точки сброса за пределами бани, уклон от 30 мм/м',
               'м', None, 'уточнить по месту; для зимы — утеплитель-скорлупа и греющий кабель')
        else:
            it(sec, 'Жёлоб водосборный', 'проливной пол: вдоль низкой стороны, в толщине пирога', 'п.м', r1(gut))
            it(sec, 'Воронка / трап Ø50 с сухим затвором', 'между лагами у низкой стороны', 'шт', len(wet))
            it(sec, 'Труба канализационная Ø50 с отводами', 'от воронок до выпуска за пределы бани', 'м', None,
               'уточнить по месту; для зимы — утепление или греющий кабель')
        it(sec, F['floor_wet'], 'проливной настил с зазорами 6–8 мм: парная и душевая/мойка', 'м²',
           r1(wet_area * (1 + wl)))
        M.drain = dict(slope=slope, rise=rise, batten_step=(jst if along else cbs) * 1000, along=along, top=topz,
                       cb_low=cb_low, level=level, rooms=[r['name'] for r in wet], dirs=dirs, upturn=upt,
                       mode=DP.get('mode', 'slope'), gutter=G, gutter_slope=float(fl.get('gutter_slope') or 10))
        if dry_area > 0 and level:
            kb = sum((int((r['x1'] - r['x0']) / 1000.0 / jst) + 1) * (r['y1'] - r['y0']) / 1000.0 for r in dry)
            if dry_mode == 'tongue':
                bt = float(fl.get('tongue_t') or 36)
                # Доска пола идёт вдоль длинной стороны комнаты ('auto') либо по tongue_dir. Если лаги комнаты
                # развёрнуты (M.rot) — рейка лежит прямо на лагах, доска поперёк лаг. Иначе лаги идут вдоль Y:
                # доска вдоль X — на контрбрус над лагами, доска вдоль Y — на контрбрус поперёк лаг.
                tdir = str(fl.get('tongue_dir') or 'auto').lower()
                tb = float(fl.get('tongue_batten_step') or 600)
                cover, blen = float(fl.get('tongue_cover') or 0), float(fl.get('tongue_len') or 0)
                joint = bool(fl.get('tongue_end_joint'))
                rot = getattr(M, 'rot', None)
                kb_len, nb, ok, across, how, run_total, rot_len = 0.0, 0, True, 0, [], 0.0, 0.0
                for r in dry:
                    dx, dy = float(r['x1'] - r['x0']), float(r['y1'] - r['y0'])
                    if rot and rot['room'] == r['name']:
                        rot_len += len(rot['ys']) * (rot['x1'] - rot['x0']) / 1000.0
                        piece, width = dy - 20.0, dx - 20.0
                    else:
                        along_y = (dy >= dx) if tdir == 'auto' else (tdir == 'y')
                        if along_y:
                            across += 1
                            kb_len += (up(dy / tb) + 1) * dx / 1000.0
                            piece, width = dy - 20.0, dx - 20.0
                        else:
                            kb_len += (int(dx / 1000.0 / jst) + 1) * dy / 1000.0
                            piece, width = dx - 20.0, dy - 20.0
                    how.append('%s — доска вдоль стороны %s м' % (r['name'], ('%.2f' % ((piece + 20) / 1000.0)).replace('.', ',')))
                    if cover > 0 and blen > 0:
                        rows_n = up(width / cover)
                        run_total += rows_n * piece / 1000.0
                        per = int(blen // piece) if piece > 0 else 0
                        if per < 1:
                            ok = False
                        else:
                            nb += up(rows_n / float(per))
                n_plain = len(dry) - (1 if rot_len else 0)
                notes_f = []
                if rot_len:
                    it(sec, 'Рейка %d×50' % rot['kb'], 'комната «%s»: по лагам поверх пароизоляции (вентзазор под доской), '
                       'под шпунтованную доску' % rot['room'], 'п.м', up(rot_len * 1.1),
                       'лаги развёрнуты поперёк бани и подняты на %d мм над обвязкой: %d + %d + %d = %d мм — %s'
                       % (rot['rise'], rot['rise'], rot['kb'], bt, rot['top'],
                          'общий уровень пола' if abs(rot['top'] - topz) < 0.5
                          else 'на %d мм выше пола мокрых зон (по решению заказчика)' % (rot['top'] - topz)))
                    notes_f.append('%s%s: лаги на опорном бруске %d×%d, выше обвязки на %d мм. В комнате — рейка %d×50 и шпунт %d мм, пол +%d мм.'
                                   % (rot['room'], ' и терраса' if getattr(M, 'terr', None) else '', rot['led_b'], rot['led_h'],
                                      rot['rise'], rot['kb'], bt, rot['top']))
                if n_plain > 0:
                    if across == n_plain:
                        kb_how = 'поперёк лаг, шаг %d мм' % tb
                    elif across == 0:
                        kb_how = 'над лагами'
                    else:
                        kb_how = 'поперёк лаг с шагом %d мм или над лагами — по направлению доски' % tb
                    it(sec, 'Контрбрус 40×%d' % (topz - bt), 'сухие комнаты: %s, поверх пароизоляции, под шпунтованную доску'
                       % kb_how, 'п.м', up(kb_len * 1.1), '; '.join(how))
                    notes_f.append('Сухие комнаты: контрбрус 40×%d %s, шпунтованная доска %d мм поперёк контрбруса (%s).'
                                   % (topz - bt, kb_how, bt, '; '.join(how)))
                M.dry_floor_note = ' '.join(notes_f)
                tname = F.get('floor_tongue') or 'Доска пола шпунтованная %d×135, хвоя' % bt
                tspec = 'чистовой пол: комнаты; сборка всухую, крепёж в шип, зазор у стен 10 мм'
                if cover > 0 and blen > 0 and joint:
                    # доски стыкуются по длине (шип-паз на торцах фрезеруется на месте): считаем по погонажу
                    nbj = up(run_total * 1.05 * 1000.0 / blen)
                    it(sec, tname, tspec + '; стыки по длине — на шип-паз, вразбежку, по возможности на лаге', 'шт', nbj,
                       '%s; %s п.м рядов (рабочая ширина %d мм) + 5%% на обрезь; доска %s м стыкуется по длине; ≈ %s м² пола'
                       % ('; '.join(how), ('%.1f' % run_total).replace('.', ','), cover, '%g' % (blen / 1000.0),
                          ('%.1f' % dry_area).replace('.', ',')))
                else:
                    note = ''
                    if cover > 0 and blen > 0:
                        if ok:
                            note = ('заказывать по раскрою: %d досок по %s м цельными отрезками (рабочая ширина %d мм) + 1 в запас; площадь в колонке — без обрези по длине'
                                    % (nb, "%g" % (blen / 1000.0), cover))
                        else:
                            note = 'доска %s м короче комнаты — нужна стыковка на контрбрусе' % ("%g" % (blen / 1000.0))
                    it(sec, tname, tspec, 'м²', r1(dry_area * (1 + wl)), note)
                it(sec, F.get('floor_oil') or 'Масло с твёрдым воском для пола',
                   'шпунтованный пол: 2 слоя, около 0,15 л/м² на оба слоя', 'л', up(dry_area * 0.15))
            else:
                it(sec, 'Контрбрус 40×%d' % rise, 'сухие комнаты: по лагам поверх пароизоляции, под ОСП', 'п.м',
                   up(kb * 1.1))
                it(sec, 'Рейка %d×40' % (cb_low - rise), 'сухие комнаты: опоры настила над гидроизоляцией, над лагами',
                   'п.м', up(kb * 1.1))
                if F.get('floor_board'):
                    it(sec, F['floor_board'], 'чистовой пол: комнаты', 'м²', r1(dry_area * (1 + wl)))
        elif dry_area > 0:
            if F.get('floor_board'):
                it(sec, F['floor_board'], 'чистовой пол: комнаты', 'м²', r1(dry_area * (1 + wl)))
            M.warn('Проливной пол: чистый пол мокрых зон примерно на %d мм выше пола комнат — нужен порог '
                   'либо включите floor.level_floor.' % (topz - float(F.get('floor_buildup', 45))))
        board_area = dry_area + wet_area
        wa = 0.0
    else:
        if osb_t:
            it(sec, 'ОСП-3 %d мм' % osb_t, '1250×2500 мм, настил пола по лагам', 'лист',
               up(floor_area * (1 + ws) / N['osb_sheet_m2']), '%.1f м² пола' % floor_area)
        if F.get('floor_wet'):
            board_area = area_of(dry)
            wet_area = area_of(wet)
            wa = 0.0
            if wet_area > 0:
                it(sec, F['floor_wet'], 'чистовой пол: парная и душевая/мойка', 'м²', r1(wet_area * (1 + wl)))
        else:
            board_area = area_of(dry) + area_of(steam)
            wet_area = 0.0
            wa = area_of(wash)
        if not F.get('floor_board'):
            board_area = 0.0
        if board_area > 0:
            it(sec, F['floor_board'], 'чистовой пол: комнаты' + ('' if F.get('floor_wet') else ' и парная'), 'м²',
               r1(board_area * (1 + wl)))
        board_area += wet_area
    if wa > 0:
        wperim = sum(r['perim'] for r in wash)
        it(sec, 'ЦСП 20 мм', 'основание пола в мойке под плитку', 'м²', r1(wa * (1 + ws)))
        it(sec, 'Гидроизоляция обмазочная', 'пол мойки и стены на 200 мм, 2 слоя', 'кг',
           up((wa + wperim * 0.2) * 3.0))
        it(sec, 'Плитка напольная / керамогранит', 'мойка, противоскользящая', 'м²', r1(wa * 1.1))
        it(sec, 'Клей плиточный эластичный', 'мешок 25 кг', 'мешок', up(wa * 5 / 25.0))
        it(sec, 'Затирка влагостойкая', '', 'кг', max(1, up(wa * 0.5)))
    if terr_area > 0:
        it(sec, F['decking'], 'настил террасы', 'м²', r1(terr_area * (1 + wl)),
           '≈ %d п.м' % up(terr_area * (1 + wl) * 1000.0 / N['decking_useful_mm']))
    lin_steam = walls_of(steam) + area_of(steam)
    terr_ceil = terr_area if (p.get('terrace') or {}).get('ceiling_lining', True) else 0.0
    w_other = walls_of(dry + wash)
    c_other = area_of(dry + wash) + terr_ceil
    lin_other = w_other + c_other
    it(sec, 'Рейка 20×40', 'обрешётка под вагонку (вентзазор), шаг 500', 'п.м',
       up((lin_steam + lin_other) / 0.5 * 1.1))
    if lin_steam > 0:
        it(sec, F['lining_steam'], 'стены и потолок парной', 'м²', r1(lin_steam * (1 + wl)))
    if F.get('lining_walls'):
        wa_l = w_other * (1 + wl)
        it(sec, F['lining_walls'], 'стены душевой/мойки и комнат', 'м²', r1(wa_l),
           '≈ %d досок по 6 м' % up(wa_l * 1000.0 / N['facade_useful_mm'] / 6.0))
        it(sec, F['lining_other'], 'потолки душевой/мойки и комнат' + (', потолок террасы' if terr_ceil else ''),
           'м²', r1(c_other * (1 + wl)))
    else:
        it(sec, F['lining_other'], 'стены и потолки мойки и комнат' + (', потолок террасы' if terr_ceil else ''),
           'м²', r1(lin_other * (1 + wl)))
    it(sec, 'Плинтус и галтель деревянные', 'пол и потолок по периметру помещений', 'п.м',
       up(sum(r['perim'] for r in M.rooms) * 2 * 1.1))
    if getattr(M, 'polok', None):
        from . import polok
        polok.spec_rows(M, it, sec)
    else:
        for r in steam:
            bl = max(r['w'], r['h']) / 1000.0
            it(sec, F['polok'], 'полок в 2 яруса, глубина 600 мм (ориентировочно)', 'п.м', up(2 * 0.6 * bl / 0.095 * 1.1))
            it(sec, 'Брусок 50×70, липа/осина', 'каркас полка', 'п.м', up(bl * 8))
    if lin_steam > 0:
        it(sec, 'Масло для парной', 'полок и вагонка парной', 'л', max(1, up(lin_steam * 0.08)))
    it(sec, 'Пропитка / лак для вагонки', 'мойка и комнаты, 2 слоя', 'л', max(1, up(lin_other * 0.2)))

    # ---------------- Кровля ----------------
    sec = 'Кровля'
    A = R['area']
    planes = R['planes']
    run = R['run'] / 1000.0
    raf_total = sum(pl['n_raf'] * pl['raf_len'] for pl in planes) / 1000.0
    it(sec, 'Плёнка гидро-ветрозащитная подкровельная', 'тип D; рулон %d м²' % N['membrane_roll_m2'], 'рулон',
       up(A * (1 + wm) / N['membrane_roll_m2']), 'кровля %.1f м²' % A)
    if p['roof'].get('counter_batten', True):
        it(sec, 'Брусок 50×50', 'контробрешётка по стропилам', 'п.м', up(raf_total * 1.05))
    cov = R['covering']

    def battens(bstep):
        rows = [(up(pl['raf_len'] / float(bstep)) + 1, pl) for pl in planes]
        return (sum(n * pl['run'] for n, pl in rows) / 1000.0 * 1.05,
                sum(n * pl['n_raf'] for n, pl in rows) * 2)

    if cov in ('metal_tile', 'profnastil'):
        bstep = N['batten_step_mm'] if cov == 'metal_tile' else N.get('batten_step_profnastil_mm', 500)
        bl, batten_nails = battens(bstep)
        it(sec, 'Доска 25×100', 'обрешётка, шаг %d мм' % bstep, 'п.м', up(bl), '%.2f м³' % (bl * 0.0025))
        useful = N['metal_sheet_useful_mm']
        smax = N.get('roof_sheet_max_mm')
        name = F.get('roofing') or ('Металлочерепица' if cov == 'metal_tile' else 'Профнастил кровельный С21 / НС35')
        by_len = OrderedDict()
        for pl in planes:
            cols = up(pl['run'] / float(useful))
            k = up(pl['raf_len'] / (smax - 150.0)) if smax and pl['raf_len'] > smax else 1
            ln = up((pl['raf_len'] + 150 * (k - 1)) / k / 50.0) * 50 + (50 if k == 1 else 0)
            by_len.setdefault(ln, [0, []])
            by_len[ln][0] += cols * k
            by_len[ln][1].append('%s: %d рядов × %d' % (pl['name'], cols, k) if k > 1 else '%s: %d шт' % (pl['name'], cols))
            if not smax and ln > 4500:
                M.warn('Лист кровли длиной %d мм — уточните у поставщика максимальную длину или делите скат '
                       'на два листа.' % ln)
        for ln, (q, where) in by_len.items():
            it(sec, name, 'лист длиной %d мм, полимерное покрытие, 0,45–0,5 мм' % ln, 'лист', q,
               '%s; полезная ширина листа %d мм' % ('; '.join(where), useful))
        it(sec, 'Саморезы кровельные 4,8×35 с ЭПДМ', 'в цвет кровли', 'шт', up(A * 8 / 50.0) * 50)
    else:
        bl, batten_nails = battens(300)
        it(sec, 'Доска 25×100', 'разреженная обрешётка под ОСП, шаг 300 мм', 'п.м', up(bl), '%.2f м³' % (bl * 0.0025))
        it(sec, 'ОСП-3 12 мм', 'сплошное основание под гибкую черепицу', 'лист', up(A * (1 + ws) / N['osb_sheet_m2']))
        it(sec, 'Подкладочный ковёр', 'рулон 15 м²', 'рулон', up(A * 1.1 / 15.0))
        it(sec, 'Гибкая черепица', 'упаковка 3 м²', 'упак', up(A * 1.05 / 3.0), '%.1f м²' % A)
        it(sec, 'Гвозди кровельные ершёные 3×30', '', 'кг', r1(A * 0.08))
        it(sec, 'Мастика битумная', 'проклейка примыканий', 'кг', max(1, up(A * 0.1)))
    if R['ridge_len'] > 0:
        it(sec, 'Планка конька', '2 м', 'шт', up(R['ridge_len'] / 1.9))
        it(sec, 'Уплотнитель конька', 'самоклеящийся', 'п.м', up(R['ridge_len'] * 2))
    if R['top_len'] > 0:
        it(sec, 'Планка верхняя (примыкания / торцевая верхняя)', '2 м', 'шт', up(R['top_len'] / 1.9))
    it(sec, 'Планка карнизная', '2 м', 'шт', up(R['eave_len'] / 1.9))
    it(sec, 'Планка торцевая (ветровая)', '2 м', 'шт', up(R['edge_len'] / 1.9))
    fascia = R['eave_len'] + R['edge_len'] + R['top_len']
    it(sec, 'Доска 25×150', 'лобовая и ветровая доска', 'п.м', up(fascia * 1.05))
    soffit = (R['eave_len'] + R['top_len']) * R['eo'] / 1000.0 + R['edge_len'] * R['og'] / 1000.0
    it(sec, 'Подшивка свесов', 'вагонка или софит', 'м²', r1(soffit * (1 + wl)))
    if p['roof'].get('gutters', True):
        ne = R['slopes']
        funnels = ne * (1 if run <= 10 else 2)
        drop = H + M.fb + f['head_above_ground']
        pipes = funnels * up(drop / 3000.0)
        it(sec, 'Желоб водосточный', '3 м', 'шт', up(run / 3.0) * ne)
        it(sec, 'Соединитель желоба', '', 'шт', max(0, up(run / 3.0) - 1) * ne)
        it(sec, 'Заглушка желоба', '', 'шт', 2 * ne)
        it(sec, 'Кронштейн желоба', 'шаг 600 мм', 'шт', (up(run / 0.6) + 1) * ne)
        it(sec, 'Воронка водосточная', '', 'шт', funnels)
        it(sec, 'Труба водосточная', '3 м', 'шт', pipes)
        it(sec, 'Колено трубы', '', 'шт', 2 * funnels)
        it(sec, 'Отвод сливной', '', 'шт', funnels)
        it(sec, 'Хомут трубы', '', 'шт', 2 * pipes)
    it(sec, 'Решётка вентиляционная чердачная', 'вентиляция холодного чердака', 'шт', 2)

    # ---------------- Окна и двери ----------------
    sec = 'Окна и двери'
    groups = OrderedDict()
    for o in M.openings:
        to_steam = any(r['type'] == 'steam' for r in o.get('rooms', []))
        if o['type'] == 'window':
            kind = 'Окно для парной (деревянное, стеклопакет)' if to_steam else 'Окно, двухкамерный стеклопакет'
            bw, bh = o['w'] - 30, o['h'] - 40
        elif o['exterior']:
            kind = 'Дверь входная утеплённая'
            bw, bh = o['w'] - 20, o['h'] - 15 - int(_door_base(M, o))
        elif to_steam:
            kind = 'Дверь для парной (стекло 8 мм или липа)'
            bw, bh = o['w'] - 20, o['h'] - 15 - int(_door_base(M, o))
        else:
            kind = 'Дверь межкомнатная влагостойкая'
            bw, bh = o['w'] - 20, o['h'] - 15 - int(_door_base(M, o))
        if o.get('kind'):
            kind = o['kind']
        key = (kind, 'проём в каркасе %d×%d мм, блок ≈ %d×%d мм' % (o['w'], o['h'], bw, bh))
        groups.setdefault(key, []).append(o['name'])
    for (kind, spec), names in groups.items():
        it(sec, kind, spec, 'шт', len(names), 'на чертежах: ' + ', '.join(names))
    wins = [o for o in M.openings if o['type'] == 'window']
    doors = [o for o in M.openings if o['type'] == 'door']
    if wins:
        wl_m = sum(o['w'] + 100 for o in wins) / 1000.0
        it(sec, 'Подоконник', 'деревянный или ПВХ', 'п.м', r1(wl_m))
        it(sec, 'Отлив оконный', 'оцинкованный с полимерным покрытием', 'п.м', r1(wl_m))
    nal = sum((2 * o['h'] + o['w']) / 1000.0 * (1 if o['exterior'] else 2) for o in M.openings)
    if nal > 0:
        it(sec, 'Наличник внутренний', 'по периметру проёмов', 'п.м', up(nal * 1.1))
    if M.openings:
        it(sec, 'Пена монтажная', 'баллон 750 мл', 'шт', up(len(M.openings) / 3.0))
    if doors:
        it(sec, 'Комплект фурнитуры двери', 'ручки, петли, защёлка/замок', 'компл', len(doors))

    # ---------------- Крепёж ----------------
    sec = 'Крепёж'
    pieces = sum(m['qty'] for m in M.members)
    it(sec, 'Гвозди 3,5×90', 'сборка каркаса (в узлах — ершёные)', 'кг',
       r1(pieces * 8 * 1.1 / N['nails_90_per_kg']), '%d деталей каркаса' % pieces)
    n60 = batten_nails + raf_total * 1000.0 / 300.0 + floor_area * 30 + vent_len / 0.4
    it(sec, 'Гвозди 2,8×60', 'обрешётка, контробрешётка, черновой пол, рейки', 'кг', r1(n60 * 1.1 / N['nails_60_per_kg']))
    if osb_sheets:
        it(sec, 'Гвозди ершёные 2,8×50 или саморезы 3,5×45', 'крепление ОСП', 'шт', up(osb_sheets * 60 / 100.0) * 100)
    fstep = float(p['floor']['step']) / 1000.0
    under = bool(getattr(M, 'subfloor_under', False))
    n45 = floor_area * 25 if fl.get('subfloor_osb') else 0.0
    n45u = floor_area / 0.1 / fstep * 2 * 1.1 if under else 0.0      # подшивка: 2 шт на каждое пересечение доски с лагой
    if n45 + n45u > 0:
        it(sec, 'Саморезы 4×45', '; '.join(w_ for w_ in ('ОСП пола к лагам' if n45 else '',
                                                        'подшивка 25×100 снизу лаг — по 2 шт в каждую лагу' if n45u else '') if w_),
           'шт', up((n45 + n45u) / 100.0) * 100)
    n70 = board_area / (N['floor_board_useful_mm'] / 1000.0 * fstep) * 1.1 if board_area > 0 else 0.0
    rot0 = getattr(M, 'rot', None)
    rail = len(rot0['ys']) * (rot0['x1'] - rot0['x0']) / 1000.0 if rot0 else 0.0
    n70 += (skull + rail) / 0.3 * 1.1
    if n70 > 0:
        it(sec, 'Саморезы 4×70', '; '.join(w_ for w_ in ('доска пола — в шип под 45°' if board_area > 0 else '',
                                                        'черепной брусок к лагам — сбоку, шаг 300 мм' if skull else '',
                                                        'рейка по лагам — шаг 300 мм' if rail else '') if w_),
           'шт', up(n70 / 50.0) * 50, ', '.join(w_ for w_ in ('черепной брусок %.0f п.м' % skull if skull else '',
                                                              'рейка %.0f п.м' % rail if rail else '') if w_))
    it(sec, 'Саморезы оцинкованные 4×50 или гвозди финишные', 'фасадная доска', 'шт',
       up(facade_area / (N['facade_useful_mm'] / 1000.0 * step_m) * 2 * 1.1 / 100.0) * 100)
    if terr_area > 0:
        it(sec, 'Саморезы для террасной доски 5×60, нерж.', 'настил террасы', 'шт',
           up(terr_area / (N['decking_useful_mm'] / 1000.0 * fstep) * 2 * 1.1 / 50.0) * 50)
    lin_total = (lin_steam + lin_other) * (1 + wl)
    it(sec, 'Кляймеры для вагонки', '№4–5, с гвоздями', 'шт', up(lin_total * 20 / 100.0) * 100)
    angles = 2 * R['n_raf_all'] + 2 * len(M.cjoists_x)
    it(sec, 'Уголок крепёжный усиленный 90×90×65', 'стропила и балки перекрытия к обвязке (фиксация; опора — на обвязку и ригель)'
       if getattr(M, 'ribbon', None) else 'стропила и балки перекрытия к обвязке', 'шт', angles)
    n_lw = sum(getattr(w_, 'light_ops', 0) for w_ in M.walls.values())
    if n_lw:
        it(sec, 'Уголок крепёжный 50×50×35', 'перемычки окон плашмя в ненесущих стенах — по 2 шт на окно', 'шт', 2 * n_lw)
    if getattr(M, 'ribbon', None):
        it(sec, 'Саморезы конструкционные 5×90', 'балки перекрытия к врезному ригелю — наискось, по 1 шт', 'шт',
           up(len(M.cjoists_x) * 1.5 / 10.0) * 10)
    n_corner = 0
    n_xb = 0
    if getattr(M, 'lap', False):
        # поперечные балки обвязки под стенами стоят встык между рядами: по 2 уголка на торец
        n_xb = sum(4 * (len(M.rows) - 1) for c in M.cross if not c['end'])
    if p['walls'].get('braces'):
        n_corner = 4 * 4 + 4 * len(M.parts)
        n_br = sum(len(w.braces) for w in M.walls.values())
        it(sec, 'Уголок крепёжный усиленный 105×105×90', 'углы каркаса (низ и верх угловых стоек), примыкания перегородок'
           + ('; торцы поперечных балок обвязки к рядам — по 2 шт' if n_xb else ''),
           'шт', n_corner + n_xb, 'жёсткость каркаса: уголки + %d укосин' % n_br
           + ('; на обвязку — %d шт' % n_xb if n_xb else ''))
    elif n_xb:
        it(sec, 'Уголок крепёжный усиленный 105×105×90', 'торцы поперечных балок обвязки к рядам — по 2 шт', 'шт', n_xb)
    n_corner += n_xb
    if getattr(M, 'lap', False):
        gl = sum(m['length'] * m['qty'] for m in M.members if m['group'] == 'Обвязка по сваям') / 1000.0
        it(sec, 'Гвозди 3,5×70', 'сшивка досок обвязки в пакет: в шахматном порядке, шаг 300 мм', 'кг',
           r1(max(1.0, gl / 2.0 / 0.3 * 2 * 1.1 / 180.0)), '%.0f п.м досок обвязки' % gl)
    rot = getattr(M, 'rot', None)
    n6 = 0
    if getattr(M, 'lap', False):
        n6 += (4 * 2 + 2 * 2 * max(0, len(M.rows) - 2)) * 3      # угловые и Т-образные замки обвязки: по 3 в торец
    if rot:
        n6 += len(rot['ys']) * 2 * 3 + int(rot['ledger'] / 0.3) + len(rot['ys']) * 2 * 2
    terr = getattr(M, 'terr', None)
    if terr:
        n6 += terr['n'] * 2 * 3 + int(terr['ledger'] / 0.3) + terr['n'] * 2 * 2
    rot = rot or terr
    if n6:
        it(sec, 'Саморезы конструкционные 6×100 (потай или шестигранник)',
           ('замки обвязки — по 3 шт в торец доски' if getattr(M, 'lap', False) else '')
           + ('; ' if getattr(M, 'lap', False) and rot else '')
           + ('опорный брусок под лаги — по 3 шт под лагой и через 300 мм; лаги к балкам — по 2 шт наискось' if rot else ''),
           'шт', up(n6 * 1.1 / 10.0) * 10)
    hangers = int(getattr(M, 'hangers', 0) or 0)
    if hangers:
        it(sec, 'Опора бруса раскрытая под лагу %d×%d' % (M.jb, M.jh), 'торцы лаг к обвязке (лаги в одном уровне с обвязкой)',
           'шт', hangers, 'либо по два усиленных уголка 90×90×65 на торец')
    it(sec, 'Саморезы 4×40 / гвозди анкерные 4×40', 'крепление уголков, опор бруса и пластин', 'шт',
       up(((angles + n_corner) * 8 + hangers * 12) / 100.0) * 100)
    if R['type'] == 'gable':
        it(sec, 'Болт М12×140 с гайкой и шайбами', 'стропильные пары в коньке', 'компл', len(R['xs']))
    it(sec, 'Пластина перфорированная 100×200', 'сращивание досок по длине', 'шт', max(4, M.splices * 2),
       'стыков по длине: %d' % M.splices)
    it(sec, 'Глухарь 10×100 с шайбой', 'обвязка к оголовкам свай' + (', столбы террасы' if T > 0 else ''),
       'шт', (npile + len(M.terrace_posts)) * 4)
    it(sec, 'Шпилька М12 с гайками и шайбами', 'стяжка углов обвязки, 1 м', 'шт', 4)
    it(sec, 'Скобы для степлера 10 мм', 'упаковка 1000 шт', 'упак', up((a_mem + a_vap + a_foil + A) * 25 / 1000.0))

    # ---------------- Печь и дымоход ----------------
    if getattr(M, 'polok', None):
        from . import polok
        polok.fastener_spec(M, it, 'Крепёж')

    sec = 'Печь и дымоход'
    if M.stove and M.chimney:
        st, ch = M.stove, M.chimney
        room = st['room']
        vol_s = room['area'] * (Hm - 0.25) if room else 0.0
        cats = [(8, 'до 8 м³', 40), (12, '6–12 м³', 60), (18, '8–18 м³', 80), (24, '12–24 м³', 100), (30, '18–30 м³', 120)]
        cat = cats[-1]
        for c in cats:
            if vol_s * 1.2 <= c[0]:
                cat = c
                break
        it(sec, 'Печь банная дровяная', 'на объём парной %s%s' % (
            cat[1], ', с выносным топливным каналом' if st['remote'] else ''), 'шт', 1,
           'объём парной ≈ %.1f м³, с запасом 20%% на дверь и окно — %.1f м³' % (vol_s, vol_s * 1.2))
        it(sec, 'Камни для каменки', 'жадеит, габбро-диабаз или талькохлорит', 'кг', cat[2])
        sb = getattr(M, 'stove_base', None)
        if sb:
            it(sec, 'ЦСП 20 мм, лист 3200×1250', 'основание печи: вместо ОСП в зоне постамента %d×%d мм, по лагам'
               % (sb['x1'] - sb['x0'], sb['y1'] - sb['y0']), 'лист', 1, 'негорючий слой между лагами и постаментом')
            sheet_base = sb.get('kind') == 'sheet'
            it(sec, 'Картон базальтовый 10 мм', 'основание печи: по ЦСП под %s' % ('огнестойкую плиту' if sheet_base else 'кирпич'),
               'м²', r1(sb['area'] * 1.1))
            if sheet_base:
                npl = int(math.ceil(sb['area'] * 2 * 1.1 / 0.72))
                it(sec, 'Брусок 50×50', 'основание печи: по лагам под ЦСП, выставляет постамент в горизонт', 'п.м',
                   r1((sb['y1'] - sb['y0']) / 1000.0 * 5 * 1.1))
                it(sec, 'Плита огнестойкая (минерит или Флама) 1200×600×%d' % sb['plate_t'],
                   'постамент печи: 2 слоя со смещением швов, по базальтовому картону', 'шт', npl,
                   'вместо кирпича; до лаг — сталь + 2 плиты + базальт 10 + ЦСП 20 мм')
                it(sec, 'Лист нержавеющий %g мм' % sb['steel_t'], 'верх постамента печи %d×%d мм, кромки отогнуть вниз на 20–30 мм'
                   % (sb['x1'] - sb['x0'], sb['y1'] - sb['y0']), 'м²', r1(sb['area'] * 1.2))
                it(sec, 'Пластина стальная 100×100×5', 'под ножки печи: распределяет нагрузку на плиту', 'шт', 4)
            else:
              it(sec, 'Кирпич керамический полнотелый', 'постамент печи: один ряд плашмя (65 мм) на жаростойком растворе, '
               '%d×%d мм' % (sb['x1'] - sb['x0'], sb['y1'] - sb['y0']), 'шт', sb['bricks'],
               'печь стоит на кирпиче; до лаг — кирпич 65 + базальт 10 + ЦСП 20 мм')
              it(sec, 'Смесь кладочная жаростойкая', 'мешок 25 кг: постель под кирпич и швы', 'мешок', 2)
        it(sec, 'Плита огнестойкая (минерит) 1200×600×8', ('экраны на стены у печи' if sb else 'основание под печь и экраны на стены'),
           'шт', 4 if sb else 6)
        it(sec, 'Лист нержавеющий 0,5–0,8 мм', ('отражающий экран на минерит: стены у печи' if sb else 'отражающий экран на минерит, основание'), 'м²', 3)
        it(sec, 'Предтопочный лист 500×700', 'сталь', 'шт', 1)
        if st['remote']:
            it(sec, 'Кирпич печной полнотелый', 'разделка топливного канала в стене', 'шт', 60)
            it(sec, 'Смесь кладочная жаростойкая', 'мешок 25 кг', 'мешок', 2)
        d_in = st['d'].split('/')[0]
        it(sec, 'Труба одностенная нерж. 1 м', 'Ø%s, сталь 0,8–1 мм, первый метр от печи' % d_in, 'шт', 1)
        it(sec, 'Шибер (задвижка)', 'Ø%s' % d_in, 'шт', 1)
        it(sec, 'Адаптер стартовый моно → сэндвич', 'Ø%s' % st['d'], 'шт', 1)
        sand = max(0.5, ch['length'] / 1000.0 - 1.2)
        n1 = int(sand)
        rem = sand - n1
        n05 = 0
        if rem > 0.5:
            n1 += 1
        elif rem > 0.05:
            n05 = 1
        it(sec, 'Сэндвич-труба 1 м', 'Ø%s, нерж. сталь' % st['d'], 'шт', n1,
           'дымоход %.1f м от печи; верх на %.2f м от пола' % (ch['length'] / 1000.0, ch['top'] / 1000.0))
        if n05:
            it(sec, 'Сэндвич-труба 0,5 м', 'Ø%s, нерж. сталь' % st['d'], 'шт', n05)
        it(sec, 'Проходной узел потолочный (ППУ)', 'с теплоизоляцией', 'шт', 1)
        it(sec, 'Вата базальтовая / каолиновая', 'заполнение ППУ', 'кг', 3)
        it(sec, 'Кровельная проходка (мастер-флеш)', 'угловая, термостойкая', 'шт', 1)
        if st.get('above'):
            it(sec, 'Оголовок дымохода с искрогасителем', 'Ø%s' % st['d'], 'шт', 1,
               'труба на %d мм выше кровли' % round(ch['above_roof']))
        else:
            it(sec, 'Оголовок дымохода (зонт)', 'Ø%s' % st['d'], 'шт', 1)
        it(sec, 'Хомут обжимной', 'на стыки сэндвича', 'шт', n1 + n05 + 1)
        if ch['above_roof'] > 1500:
            it(sec, 'Комплект растяжек / кронштейн дымохода', 'труба выше кровли на %.1f м' % (ch['above_roof'] / 1000.0),
               'компл', 1)
        it(sec, 'Герметик термостойкий', '1200–1500 °C, туба', 'шт', 1)
        it(sec, 'Бак для воды или теплообменник', 'по желанию', 'шт', None)
    else:
        it(sec, 'Печь и дымоход не посчитаны', 'задайте парную (type="steam") и положение печи', '', None)

    # ---------------- Электрика ----------------
    sec = 'Электрика'
    el = p.get('electrics') or {}
    if el.get('enabled', True):
        pr = None
        if el.get('panel_room'):
            pr = next((r for r in M.rooms if r['name'] == el['panel_room']), None)
        if pr is None:
            pr = next((r for r in M.rooms if r['type'] == 'tambour'), None) \
                or next((r for r in M.rooms if r['type'] == 'rest'), None) \
                or next((r for r in M.rooms if r['type'] != 'steam'), M.rooms[0])
        px, py = (pr['x0'] + pr['x1']) / 2.0, (pr['y0'] + pr['y1']) / 2.0
        lights = {}
        sockets = {}
        for r in M.rooms:
            ty = r['type']
            if ty == 'steam':
                lights[r['name']] = 2 if r['area'] > 6 else 1
            elif ty == 'wash':
                lights[r['name']] = max(1, up(r['area'] / 5.0))
                sockets[r['name']] = 1
            elif ty == 'rest':
                lights[r['name']] = max(1, up(r['area'] / 6.0))
                sockets[r['name']] = max(2, up(r['perim'] / 4.0))
            else:
                lights[r['name']] = 1
                sockets[r['name']] = 1
        n_out = max(1, up(terr_area / 6.0)) if terr_area > 0 else 1
        c15 = c25 = c_thermo = 0.0
        for r in M.rooms:
            dist = (abs((r['x0'] + r['x1']) / 2.0 - px) + abs((r['y0'] + r['y1']) / 2.0 - py)) / 1000.0
            n = lights[r['name']]
            if r['type'] == 'steam':
                c15 += dist + Hm + 2
                c_thermo += n * ((r['w'] + r['h']) / 2000.0 + 2)
            else:
                c15 += dist + Hm + 2 + n * 1.5 + Hm
            if sockets.get(r['name']):
                c25 += dist + r['perim'] / 2.0 + sockets[r['name']] * 1.0 + 2
        c15 += (abs(L - px) + T / 2.0) / 1000.0 + Hm + 2 + n_out * 2
        c25 += (abs(L - px)) / 1000.0 + 4
        c15, c25, c_thermo = c15 * 1.15, c25 * 1.15, c_thermo * 1.15
        n_steam_l = sum(lights[r['name']] for r in steam)
        n_wash_l = sum(lights[r['name']] for r in wash)
        n_dry_l = sum(lights[r['name']] for r in dry)
        n_sock = sum(sockets.values())
        n16 = 2 + (1 if wash else 0)
        modules = 2 + 2 + 1 + n16 + (2 if wash else 0)
        box = next(s for s in (8, 12, 18, 24, 36) if s >= modules * 1.3)
        it(sec, 'Щит распределительный', 'на %d модулей, навесной, IP40' % box, 'шт', 1,
           'размещение: %s' % pr['name'])
        it(sec, 'Автомат вводной 2P C25', '', 'шт', 1, 'номинал уточнить по выделенной мощности')
        it(sec, 'УЗО 2P 40 А / 30 мА', 'тип A, общее', 'шт', 1)
        it(sec, 'Автомат 1P B10 (C10)', 'освещение', 'шт', 1)
        it(sec, 'Автомат 1P C16', 'розеточные группы: комнаты, улица' + (', мойка' if wash else ''), 'шт', n16)
        if wash:
            it(sec, 'УЗО 2P 25 А / 10 мА', 'розетка мойки / водонагреватель', 'шт', 1)
        it(sec, 'Кабель ВВГнг(А)-LS 3×1,5', 'освещение', 'м', up(c15 / 5.0) * 5, 'ориентировочно ±20%')
        it(sec, 'Кабель ВВГнг(А)-LS 3×2,5', 'розетки', 'м', up(c25 / 5.0) * 5, 'ориентировочно ±20%')
        if c_thermo > 0:
            it(sec, 'Кабель термостойкий 3×1,5 (ПРКС / SiHF)', 'проводка в парной, до +180 °C', 'м', up(c_thermo))
        it(sec, 'Кабель-канал / гофротруба не распространяющая горение', 'открытая прокладка по дереву', 'м',
           up((c15 + c25) / 5.0) * 5)
        if n_steam_l:
            it(sec, 'Светильник для парной термостойкий', 'IP54, до +125 °C, с абажуром', 'шт', n_steam_l)
        if n_wash_l:
            it(sec, 'Светильник влагозащищённый', 'IP65, мойка', 'шт', n_wash_l)
        if n_dry_l:
            it(sec, 'Светильник потолочный', 'комнаты, IP20–IP44', 'шт', n_dry_l)
        it(sec, 'Светильник уличный', 'IP54, вход' + (' и терраса' if terr_area else ''), 'шт', n_out)
        it(sec, 'Розетка с заземлением', 'IP44, с крышкой', 'шт', n_sock, 'в парной розетки не ставят')
        it(sec, 'Розетка уличная', 'IP54', 'шт', 1)
        it(sec, 'Выключатель одноклавишный', 'ставить вне парной и мойки', 'шт', len(M.rooms) + 1)
        it(sec, 'Коробка распределительная', 'IP54', 'шт', len(M.rooms))
        it(sec, 'Клеммы Wago / гильзы', '', 'шт', (len(M.rooms) + 1) * 6)
        it(sec, 'Комплект заземления', '3 электрода 2,5 м, полоса 40×4 — 12 м, провод ПуГВ 1×10', 'компл', 1)
        it(sec, 'Кабель ввода ВВГнг(А)-LS 3×6', 'от ввода до щита', 'м', 5, 'СИП от столба — по месту')

    # ---------------- Вентиляция и прочее ----------------
    sec = 'Вентиляция и прочее'
    if steam:
        it(sec, 'Клапан приточный Ø100', 'парная, внизу у печи', 'шт', len(steam))
        it(sec, 'Клапан вытяжной Ø100 с задвижкой', 'парная, под потолком / под полком', 'шт', len(steam))
        it(sec, 'Термометр-гигрометр для парной', '', 'шт', len(steam))
        it(sec, 'Ограждение печи деревянное', 'липа', 'компл', len(steam))
    if dry or wash:
        it(sec, 'Клапан / решётка вентиляционная Ø100', 'мойка и комнаты', 'шт', len(dry) + len(wash))
    it(sec, 'Огнетушитель ОП-4', '', 'шт', 1)
    for name, spec in [
        ('Водоснабжение', 'ввод воды, трубы, смеситель / душ, водонагреватель'),
        ('Канализация', ('выпуск от жёлоба проливного пола' if getattr(M, 'drain', None) else 'трап в мойке')
         + ', трубы 50/110, септик или дренажный колодец'),
        ('Ввод электричества', 'СИП от столба, длина и сечение по ТУ'),
        ('Забирка цоколя', 'зашивка свай по периметру: %.1f п.м' % (2 * (Lt + W) / 1000.0)),
        ('Крыльцо, ступени' + (', ограждение террасы' if T > 0 else ''), 'по месту'),
        ('Снегозадержатели', 'при уклоне от 20° и металлической кровле'),
        ('Доставка, разгрузка, расходники', 'диски, биты, укрывная плёнка'),
    ]:
        it(sec, name, spec, '', None, 'уточнить по месту')

    info = dict(
        floor_area=floor_area, terrace_area=terr_area, wall_area=wall_gross, facade_area=facade_area,
        roof_area=A, piles=npile, lumber_m3=sum(c['m3_stock'] for c in cut.values()),
        lumber_net_m3=sum(c['m3_net'] for c in cut.values()))
    return items, info


def apply_cutting(M, items, rk):
    """Тёс, бруски и доска пола — в штуках по раскрою (karkas.raskroy), а не в п.м и м³ по площади.

    Необрезной погонаж (доска 25×…, брусок, рейка) собирается одной строкой на сечение в раздел пиломатериала:
    раскрой у него общий, по назначениям доски не делятся. Доска пола остаётся в своей строке."""
    import re
    res = float(M.p['norms'].get('reserve_lumber', 0))
    secs = dict((s_['title'], s_) for s_ in rk['sections'] if s_['cls'] != 'frame')
    found = OrderedDict()
    for name, sub, label, title in rk.get('covered', []):
        for sec, rows in items.items():
            for it_ in rows:
                if it_['name'] == name and sub in it_['spec'] and title in secs:
                    found.setdefault(title, []).append((sec, it_, label))
    lum = items['Пиломатериал']
    for title, hits in found.items():
        s_ = secs[title]
        buy = up(s_['n_boards'] * (1 + res))
        note = 'по раскрою %d шт%s; заготовок %s п.м, отход %d%% — карты в «Раскрой.pdf»' % (
            s_['n_boards'], ' + запас %d%%' % round(res * 100) if res else '',
            ('%.1f' % (s_['used'] / 1000.0)).replace('.', ','), round(s_['waste'] * 100))
        ln = ('%g' % (s_['stock'] / 1000.0)).replace('.', ',')
        if re.match(r'^(Доска|Брусок|Рейка) \d+×\d+$', title):
            labels = []
            for sec, it_, label in hits:
                if label not in labels:
                    labels.append(label)
                items[sec].remove(it_)
            pos = next((i for i, r_ in enumerate(lum) if r_['name'].startswith('Антисептик')), len(lum))
            lum.insert(pos, dict(name=title, spec='длина %s м, хвоя: %s' % (ln, ', '.join(labels)), unit='шт', qty=buy,
                                 note=note))
        else:
            sec, it_, label = hits[0]
            was = ('; %s — %s %s' % ('по длине деталей с запасом' if it_['unit'] == 'п.м' else 'по площади',
                                     ('%g' % it_['qty']).replace('.', ','), it_['unit'])
                   if it_['unit'] != 'шт' and it_['qty'] is not None else '')
            it_.update(unit='шт', qty=buy, note=note + was,
                       spec=it_['spec'] + ('' if 'длин' in it_['spec'] or '×%d' % s_['stock'] in it_['name']
                                           else '; %s длиной %s м' % ('брусок' if it_['name'].startswith('Брусок') else 'доска', ln)))
            for sec, extra_, label in hits[1:]:
                items[sec].remove(extra_)


def apply_prices(M, items):
    """Цены из project.json → prices.rules: в колонку «Цена» с указанием, откуда цена.

    Правило: name (точное имя строки; с "match": "contains" — вхождение), необязательные spec (вхождение в
    характеристику) и unit; price — за единицу, либо total — сумма целиком на все подходящие строки."""
    pr = M.p.get('prices') or {}
    rules = pr.get('rules') or []
    if not rules:
        M.price_info = None
        return None
    rows = [it_ for rs in items.values() for it_ in rs]
    unused = []
    for rule in rules:
        nm = rule['name']
        hit = [it_ for it_ in rows if 'price' not in it_
               and (nm in it_['name'] if rule.get('match') == 'contains' else nm == it_['name'])
               and (not rule.get('spec') or rule['spec'] in it_['spec'])
               and (not rule.get('unit') or rule['unit'] == it_['unit'])]
        if not hit:
            unused.append(nm + (' (%s)' % rule['unit'] if rule.get('unit') else ''))
            continue
        if 'total' in rule:
            q = sum(it_['qty'] for it_ in hit if isinstance(it_['qty'], (int, float)))
            if q <= 0:
                unused.append(nm)
                continue
            price = round(float(rule['total']) / q, 2)
        else:
            price = rule['price']
        for it_ in hit:
            it_['price'] = price
            it_['price_src'] = rule.get('src', '')
    priced = [it_ for it_ in rows if 'price' in it_]
    countable = [it_ for it_ in rows if isinstance(it_['qty'], (int, float))]
    M.price_info = dict(
        source=pr.get('source', ''), priced=len([it_ for it_ in priced if isinstance(it_['qty'], (int, float))]),
        rows=len(countable), unused=unused,
        total=round(sum(it_['qty'] * it_['price'] for it_ in priced if isinstance(it_['qty'], (int, float))), 2),
        by_section=OrderedDict((sec, round(sum(it_['qty'] * it_['price'] for it_ in rs
                                               if 'price' in it_ and isinstance(it_['qty'], (int, float))), 2))
                               for sec, rs in items.items() if rs))
    return M.price_info
