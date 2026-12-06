# -*- coding: utf-8 -*-
"""Листы узлов и порядок сборки.

Узлы рисуются для «стандартной» конфигурации: обвязка из пакета двух досок с перевязкой углов
(foundation.lap_joints), лаги в уровне обвязки (floor.flush), проливной пол мокрых зон (floor.drain).
Для остальных вариантов листы узлов не выпускаются.
"""
from .draw import Sheet
from .params import sec_str


class _T(object):
    """Фрагмент листа со своим началом координат."""

    def __init__(self, sh, ox, oy):
        self.sh, self.ox, self.oy, self.S = sh, float(ox), float(oy), sh.S

    def rect(self, x, y, w, h, layer='frame', fill=None):
        self.sh.rect(x + self.ox, y + self.oy, w, h, layer, fill)

    def line(self, x1, y1, x2, y2, layer='frame'):
        self.sh.line(x1 + self.ox, y1 + self.oy, x2 + self.ox, y2 + self.oy, layer)

    def poly(self, pts, layer='frame', closed=True, fill=None):
        self.sh.poly([(x + self.ox, y + self.oy) for x, y in pts], layer, closed, fill)

    def circle(self, x, y, r, layer='frame', fill=None):
        self.sh.circle(x + self.ox, y + self.oy, r, layer, fill)

    def text(self, x, y, s, **kw):
        self.sh.text(x + self.ox, y + self.oy, s, **kw)

    def dim(self, x1, y1, x2, y2, off, **kw):
        self.sh.dim(x1 + self.ox, y1 + self.oy, x2 + self.ox, y2 + self.oy, off, **kw)

    def mark(self, n, x, y, tx, ty):
        """Выноска с номером позиции."""
        S = self.S
        self.line(x, y, tx, ty, 'thin')
        self.circle(x, y, 0.5 * S, 'thin', 'metal')
        self.circle(tx, ty, 2.4 * S, 'thin', 'light')
        self.text(tx, ty, str(n), h=2.4)

    def title(self, x, y, s):
        self.text(x, y, s, h=3.2, ha='left')

    def legend(self, x, y, lines, h=2.1):
        for i, s in enumerate(lines):
            self.text(x, y - i * 1.9 * h * self.S, s, h=h, ha='left')

    def screw(self, x1, y1, x2, y2):
        """Ось самореза / гвоздя / глухаря: шляпка в точке 1."""
        S = self.S
        self.line(x1, y1, x2, y2, 'equip')
        dx, dy = x2 - x1, y2 - y1
        ln = (dx * dx + dy * dy) ** 0.5 or 1.0
        nx, ny = -dy / ln * 1.0 * S, dx / ln * 1.0 * S
        self.line(x1 - nx, y1 - ny, x1 + nx, y1 + ny, 'equip')


def _cap(M):
    try:
        return float(str(M.p['foundation']['cap']).replace('x', '×').split('×')[0])
    except Exception:
        return 200.0


def _angle(T, x, y, sx, sy, leg=105.0, th=5.0):
    """Крепёжный уголок в плане/разрезе: вершина в (x, y), полки вдоль +sx и +sy."""
    T.poly([(x, y), (x + sx * leg, y), (x + sx * leg, y + sy * th), (x + sx * th, y + sy * th),
            (x + sx * th, y + sy * leg), (x, y + sy * leg)], 'equip', True, 'metal')


# --------------------------------------------------------------------------- #
#  Лист «Узлы обвязки по сваям»
# --------------------------------------------------------------------------- #
def sheet_nodes_grillage(M, S):
    gn, t, gh = M.gsec
    cap, pr = _cap(M), M.p['foundation']['pile_d'] / 2.0
    d = M.d
    n3 = [c for c in M.cross if c['n'] > gn and not any(abs(c['x'] - q) < 100 for q in M.bear_x)]
    nbr = max([c['n'] for c in M.cross if any(abs(c['x'] - q) < 100 for q in M.bear_x)] or [gn])
    notes = [
        'Обвязка — пакет из двух досок %s на ребро. Углы и средний ряд — с перевязкой: стык одной доски перекрыт соседней.'
        % sec_str(t, gh),
        'Цифры в кружках — очерёдность укладки досок. В торец каждой доски — по 3 конструкционных самореза 6×100.',
        'Пакет сшивается гвоздями 3,5×70 в шахматном порядке через 300 мм.',
        'Поперечные балки под перегородкой (%d доски)%s — встык между рядами, на уголках 105×105×90, торец на оголовке.'
        % (nbr, ' и под стеной В (%d доски)' % n3[0]['n'] if n3 else ''),
        'Под обвязку на оголовки — рубероид в 2 слоя; к оголовку — 4 глухаря 10×100 снизу. До крепления проверить диагонали (до 5 мм).',
    ]
    sh = Sheet('Узлы обвязки по сваям', S, notes=notes)
    Ln = 470.0

    # ---- А. угол, план ----
    T = _T(sh, 0, 620)
    T.title(0, Ln + 60, 'А. Угол обвязки (план)')
    T.rect(t - cap / 2.0, t - cap / 2.0, cap, cap, 'hidden')
    T.rect(t, t, Ln - t, t, 'frame', 'plate')            # 1 ряд, внутренняя
    T.rect(t, 2 * t, t, Ln - 2 * t, 'frame', 'plate')    # 2 торец, внутренняя
    T.rect(0, t, t, Ln - t, 'frame', 'beam')             # 3 торец, наружная
    T.rect(0, 0, Ln, t, 'frame', 'beam')                 # 4 ряд, наружная
    T.circle(t, t, pr, 'pile')
    T.screw(1.5 * t, t, 1.5 * t, t + 100)                # через 1 в торец 2
    T.screw(0, 1.5 * t, 100, 1.5 * t)                    # через 3 в торец 1
    T.screw(0.5 * t, 0, 0.5 * t, 100)                    # через 4 в торец 3
    T.mark(1, Ln - 60, 1.5 * t, Ln + 45, 1.5 * t + 55)
    T.mark(4, Ln - 60, 0.5 * t, Ln + 45, 0.5 * t - 35)
    T.mark(2, 1.5 * t, Ln - 60, 1.5 * t + 75, Ln + 10)
    T.mark(3, 0.5 * t, Ln - 60, 0.5 * t - 75, Ln + 10)
    T.dim(0, 0, 2 * t, 0, -6, text='%d' % (2 * t), h=2.0)
    T.dim(0, 0, 0, 2 * t, 6, text='%d' % (2 * t), h=2.0)
    T.text(Ln / 2.0 + 60, -22 * S / 5.0, 'ряд свай (вдоль бани) →', h=2.0)
    T.text(-16 * S / 5.0 - 30, Ln / 2.0 + 40, 'торец', h=2.0, rot=90)
    T.legend(Ln + 110, Ln - 20, [
        '1 — внутренняя доска ряда: до наружной',
        '     доски торца (короче ряда на %d мм' % t,
        '     с каждого конца);',
        '2 — внутренняя доска торца: упирается',
        '     в доску 1, саморезы через доску 1;',
        '3 — наружная доска торца: закрывает',
        '     торец доски 1, саморезы в торец 1;',
        '4 — наружная доска ряда на всю длину:',
        '     закрывает торец доски 3.',
        'Пунктир — оголовок сваи %d×%d.' % (cap, cap),
    ])

    # ---- Б. средний ряд к торцевой балке, план ----
    T = _T(sh, 1010, 620 + 250)
    hb = 250.0
    T.title(0, hb + 60 - 20, 'Б. Средний ряд — торцевая балка (план)')
    T.rect(t - cap / 2.0, -cap / 2.0, cap, cap, 'hidden')
    T.rect(t, -hb, t, hb - t, 'frame', 'plate')          # 1 нижний отрезок внутренней доски торца
    T.rect(t, -t, Ln - t, t, 'frame', 'beam')            # 2 доска ряда, до наружной доски торца
    T.rect(t, 0, t, hb, 'frame', 'plate')                # 3 верхний отрезок
    T.rect(2 * t, 0, Ln - 2 * t, t, 'frame', 'beam')     # 4 вторая доска ряда
    T.rect(0, -hb, t, 2 * hb, 'frame', 'beam')           # 5 наружная доска торца
    T.circle(t, 0, pr, 'pile')
    T.screw(0, -0.5 * t, 100, -0.5 * t)                  # через 5 в торец 2
    T.screw(1.5 * t, 0, 1.5 * t, -t - 90)                # через 2 в торец 1
    T.screw(t, 0.5 * t, 2 * t + 90, 0.5 * t)             # через 3 в торец 4
    T.mark(1, 1.5 * t, -hb + 70, 1.5 * t + 90, -hb + 40)
    T.mark(2, Ln - 60, -0.5 * t, Ln + 45, -0.5 * t - 45)
    T.mark(3, 1.5 * t, hb - 50, 1.5 * t + 80, hb - 20)
    T.mark(4, Ln - 60, 0.5 * t, Ln + 45, 0.5 * t + 45)
    T.mark(5, 0.5 * t, hb - 50, 0.5 * t - 75, hb - 20)
    T.legend(Ln + 110, hb - 20, [
        '1, 3 — внутренняя доска торца из двух',
        '     отрезков (разрыв под доску 2);',
        '2 — доска среднего ряда: проходит',
        '     до наружной доски торца;',
        '4 — вторая доска ряда: упирается',
        '     в отрезок 3;',
        '5 — наружная доска торца, цельная:',
        '     закрывает торец доски 2.',
        'Схема та же, что в углу: каждый стык',
        'перекрыт соседней доской.',
    ])

    # ---- В. поперечная балка встык к ряду, план ----
    T = _T(sh, 280, 0)
    hv = 430.0
    T.title(-280, hv + 55, 'В. Поперечная балка под стеной / перегородкой — к ряду (план)')
    T.rect(-cap / 2.0, t - cap / 2.0, cap, cap, 'hidden')
    T.rect(-280, 0, 560, t, 'frame', 'beam')
    T.rect(-280, t, 560, t, 'frame', 'plate')
    hwb = nbr * t / 2.0
    for k in range(nbr):
        T.rect(-hwb + k * t, 2 * t, t, hv - 2 * t, 'frame', 'plate')
    T.circle(0, t, pr, 'pile')
    _angle(T, -hwb, 2 * t, -1, 1)
    _angle(T, hwb, 2 * t, 1, 1)
    T.mark(1, -200, t, -330, -40)
    T.mark(2, 0.5 * t, hv - 60, 150, hv - 20)
    T.mark(3, hwb + 70, 2 * t + 3, hwb + 150, 2 * t + 110)
    T.dim(-cap / 2.0, 2 * t, -cap / 2.0, t + cap / 2.0, 7, text='%d' % (cap / 2.0 - t), h=2.0)
    T.legend(330, hv - 20, [
        '1 — ряд обвязки (обе доски неразрезные);',
        '2 — поперечная балка: %d доски под несущей' % nbr,
        '     перегородкой' + ('; под стеной В — %d доски,' % n3[0]['n'] if n3 else ','),
        '     наружная грань пакета — по грани каркаса;',
        '3 — уголок усиленный 105×105×90, по 2 шт',
        '     на торец, саморезы 4×40 во все отверстия.',
        'Торец балки опирается на оголовок',
        '(%d мм) — нагрузка идёт прямо на сваю.' % (cap / 2.0 - t),
    ])

    # ---- Г. разрез: обвязка на оголовке ----
    T = _T(sh, 1180, 300)
    T.title(-170, 285, 'Г. Обвязка на оголовке сваи, лага на опоре бруса (разрез)')
    T.rect(t - pr, -gh - 8 - 230, 2 * pr, 230, 'pile', 'pile')
    T.rect(t - cap / 2.0, -gh - 8, cap, 8, 'pile', 'metal')
    T.line(t - cap / 2.0 - 12, -gh + 1.5, t + cap / 2.0 + 12, -gh + 1.5, 'roof')
    T.rect(0, -gh, t, gh, 'frame', 'beam')
    T.rect(t, -gh, t, gh, 'frame', 'plate')
    T.rect(2 * t, -M.jh, 420, M.jh, 'frame', 'joist')
    T.poly([(2 * t, -40), (2 * t, -M.jh - 3), (2 * t + 70, -M.jh - 3)], 'equip', False)
    T.rect(0, 0, d, M.t, 'frame', 'reg')
    T.rect(0, M.t, d, 200, 'thin', 'reg')
    T.screw(0.5 * t, -gh - 8 - 6, 0.5 * t, -gh + 85)
    T.screw(1.5 * t, -gh - 8 - 6, 1.5 * t, -gh + 85)
    T.text(d / 2.0, M.t + 100, 'стойка', h=1.9, rot=90)
    T.mark(1, t, -gh - 120, -130, -gh - 160)
    T.mark(2, t + cap / 2.0 - 15, -gh - 4, t + cap / 2.0 + 110, -gh - 70)
    T.mark(3, t - cap / 2.0 - 8, -gh + 1.5, -130, -gh - 40)
    T.mark(4, 0.5 * t, -gh / 2.0, -130, -gh / 2.0 + 30)
    T.mark(5, 0.5 * t, -gh - 14, -40, -gh - 250)
    T.mark(6, 2 * t + 250, -M.jh / 2.0, 2 * t + 250, 90)
    T.mark(7, 2 * t + 55, -M.jh - 3, 2 * t + 150, -M.jh - 90)
    T.mark(8, d - 15, M.t / 2.0, d + 110, M.t + 70)
    T.dim(0, 0, 0, -gh, 9, text='%d' % gh, h=2.0)
    T.legend(560, 260, [
        '1 — свая Ø%d; 2 — оголовок %d×%d;' % (2 * pr, cap, cap),
        '3 — рубероид в 2 слоя;',
        '4 — обвязка 2×%s;' % sec_str(t, gh),
        '5 — глухари 10×100, 4 шт на сваю;',
        '6 — лага %s в уровне обвязки;' % sec_str(M.jb, M.jh),
        '7 — опора бруса раскрытая, анкерные',
        '     гвозди / саморезы 4×40;',
        '8 — нижняя обвязка стены %s.' % sec_str(M.t, d),
    ])
    return sh


# --------------------------------------------------------------------------- #
#  Лист «Узлы пола»
# --------------------------------------------------------------------------- #
def sheet_nodes_floor(M, S):
    D, rot = M.drain, M.rot
    jb, jh = M.jb, M.jh
    gn, t, gh = M.gsec
    step = float(M.p['floor']['step'])
    ins = float(M.p['floor'].get('insulation') or 100)
    sk = 25.0 if jh - ins - 25 < 40 else 40.0
    under = bool(M.p['floor'].get('subfloor_under'))
    top = D['top']
    rz, kb, bt = rot['rise'], rot['kb'], rot['bt']
    rtop = rot.get('top', top)
    lb, lh = rot['led_b'], rot['led_h']
    ledn = '%d×%d' % (lb, lh)
    dz = rtop - top
    terr = getattr(M, 'terr', None)
    notes = [
        ('Отметка 0 — верх обвязки и лаг мокрых зон. Чистый пол всех помещений +%d мм — без порога.' % top) if dz < 0.5 else
        ('Отметка 0 — верх обвязки и лаг мокрых зон. Чистый пол: мокрые зоны +%d мм, %s +%d мм (выше на %d мм — решение заказчика).'
         % (top, rot['room'].lower(), rtop, dz)),
        '%s: лаги %s поперёк бани на опорном бруске %s, подняты на %d мм: %d (подъём) + %d (рейка) + %d (шпунт) = %d мм.'
        % (rot['room'], sec_str(jb, jh), ledn, rz, rz, kb, bt, rtop),
        ('Опорный брусок — заподлицо с низом обвязки; саморезы 6×100: 3 шт под каждой лагой и через 300 мм.%s'
         % ((' Лаги террасы — на таком же бруске по балке под стеной В и торцевой балке.' if (getattr(M, 'terr', None) or {}).get('dir') == 'x' else ' Лаги террасы — на таком же бруске по рядам обвязки.') if terr else '')) if rot.get('flush') else
        ('Опорный брусок — саморезы 6×100: 3 шт под каждой лагой и через 300 мм. Верх бруска выставлять от верха обвязки (%d мм).' % (jh - rz)),
        ('Низ пола одинаков везде: сетка от грызунов, подшивка доской 25 мм прямо по низу лаг, ветровлагозащита, утеплитель %d мм, пароизоляция.' % ins)
        if under else
        ('Низ пола одинаков везде: сетка от грызунов, черепной брусок %d×40, подшивка 25 мм, ветрозащита, утеплитель %d мм.' % (sk, ins)),
        'Шпунтованная доска: сборка всухую, саморез в шип под 45°, торцевые стыки на шип-паз вразбежку, зазор у стен 10 мм.',
    ]
    sh = Sheet('Узлы пола', S, notes=notes)

    def base(T, x, z0):
        """Лага с черепными брусками (сечение), верх лаги на отметке z0."""
        T.rect(x, z0 - jh, jb, jh, 'frame', 'joist')
        if not under:
            T.rect(x + jb, z0 - jh, 40, sk, 'thin', 'king')
            T.rect(x - 40, z0 - jh, 40, sk, 'thin', 'king')

    def fill(T, xa, xb, z0):
        """Подшивка, ветрозащита и утеплитель между лагами."""
        if under:
            T.rect(xa - jb - 60, z0 - jh - 25, xb - xa + 2 * jb + 120, 25, 'frame', 'plate')
            T.line(xa, z0 - jh + 2, xb, z0 - jh + 2, 'equip')
            T.rect(xa, z0 - jh + 4, xb - xa, ins - 2, 'thin', 'light')
            T.text((xa + xb) / 2.0, z0 - jh + 4 + ins / 2.0, 'утеплитель %d' % ins, h=2.0)
            return
        T.rect(xa, z0 - jh + sk, xb - xa, 25, 'thin', 'plate')
        T.line(xa, z0 - jh + sk + 27, xb, z0 - jh + sk + 27, 'equip')
        T.rect(xa, z0 - jh + sk + 29, xb - xa, ins - 2, 'thin', 'light')
        T.text((xa + xb) / 2.0, z0 - jh + sk + 29 + ins / 2.0, 'утеплитель %d' % ins, h=2.0)

    # ---- А. пол комнаты отдыха поперёк лаг ----
    T = _T(sh, 60, 1010)
    xe = step + jb + 60
    yb = rz - jh - 26 * S
    T.title(-60, top + 30 * S, 'А. Пол комнаты отдыха — разрез поперёк лаг')
    for k in range(2):
        base(T, k * step, rz)
    fill(T, jb, step, rz)
    if under:
        T.line(-60, rz + 1.5, xe, rz + 1.5, 'equip')
        for k in range(2):
            T.rect(k * step + jb / 2.0 - 25, rz + 3, 50, kb - 3, 'frame', 'king')
        T.rect(-60, rz + kb, xe + 60, bt, 'frame', 'deck')
        zb = rz - jh - 25
        yb = zb - 24 * S
        T.dim(jb, zb, step, zb, -6, text='%d в свету' % (step - jb), h=2.0)
        T.dim(jb / 2.0, zb, step + jb / 2.0, zb, -13, text='%d' % step, h=2.0)
        T.dim(xe, rz, xe, rz + kb, -7, text='%d' % kb, h=1.9)
        T.dim(xe, rz + kb, xe, rz + kb + bt, -7, text='%d' % bt, h=1.9)
        T.dim(-60, zb, -60, rz - jh, 7, text='25', h=1.9)
        T.dim(-60, rz - jh, -60, rz, 7, text='%d' % jh, h=1.9)
        for k in range(2):                                   # саморезы подшивки снизу в лагу
            T.screw(k * step + jb / 2.0, zb, k * step + jb / 2.0, zb + 45)
        T.screw(jb / 2.0, rz + kb, jb / 2.0, rz + kb - 70)   # рейка к лаге
        T.mark(2, 150, zb + 12, 150, yb)
        T.mark(3, jb + 12, rz - jh, 260, yb)
        T.mark(4, 380, rz - jh + 2, 380, yb)
        T.mark(1, step + jb / 2.0, rz - jh / 2.0, step - 110, yb)
        T.mark(9, step + jb / 2.0, zb + 22, step + jb + 30, yb)
        T.mark(5, 250, rz - jh + 4 + ins * 0.75, 110, top + 16 * S)
        T.mark(6, 330, rz + 1.5, 220, top + 16 * S)
        T.mark(7, step + jb / 2.0, rz + kb / 2.0 + 2, step - 110, top + 16 * S)
        T.mark(8, 420, rz + kb + bt / 2.0, 420, top + 16 * S)
        T.mark(10, jb / 2.0, rz - 20, 0, top + 16 * S)
        T.legend(xe + 22 * S, top + 14 * S, [
            '1 — лага %s (поперёк бани);' % sec_str(jb, jh),
            '2 — подшивка, доска 25×100: сплошь',
            '     по низу лаг, поперёк лаг;',
            '3 — сетка от грызунов между лагой',
            '     и подшивкой;',
            '4 — ветровлагозащитная мембрана;',
            '5 — утеплитель %d мм между лагами;' % ins,
            '6 — пароизоляция поверх лаг;',
            '7 — рейка %d×50 по каждой лаге;' % kb,
            '8 — шпунтованная доска %d мм' % bt,
            '     вдоль комнаты, поперёк реек;',
            '9 — саморезы 4×45 снизу: 2 шт',
            '     в каждую лагу с каждой доски;',
            '10 — саморез 4×70 сверху через',
            '     рейку в лагу, шаг 300 мм.',
        ])
    else:
        T.line(-60, rz - jh - 2, xe, rz - jh - 2, 'hidden')
        T.line(-60, rz + 1.5, xe, rz + 1.5, 'equip')
        for k in range(2):
            T.rect(k * step + jb / 2.0 - 25, rz + 3, 50, kb - 3, 'frame', 'king')
        T.rect(-60, rz + kb, xe + 60, bt, 'frame', 'deck')
        T.dim(jb, rz - jh, step, rz - jh, -7, text='%d в свету' % (step - jb), h=2.0)
        T.dim(jb / 2.0, rz - jh, step + jb / 2.0, rz - jh, -14, text='%d' % step, h=2.0)
        T.dim(xe, rz, xe, rz + kb, -7, text='%d' % kb, h=1.9)
        T.dim(xe, rz + kb, xe, rz + kb + bt, -7, text='%d' % bt, h=1.9)
        T.mark(5, 60, rz - jh - 2, 60, yb)
        T.mark(2, jb + 20, rz - jh + sk / 2.0, 170, yb)
        T.mark(3, 280, rz - jh + sk + 12, 280, yb)
        T.mark(4, 390, rz - jh + sk + 27, 390, yb)
        T.mark(1, step + jb / 2.0, rz - jh / 2.0, step - 110, yb)
        T.mark(6, 200, rz + 1.5, 200, top + 16 * S)
        T.mark(7, step + jb / 2.0, rz + kb / 2.0 + 2, step - 110, top + 16 * S)
        T.mark(8, 420, rz + kb + bt / 2.0, 420, top + 16 * S)
        zs = rz - jh + sk / 2.0
        T.screw(step - 40, zs, step + 30, zs)                    # черепной брусок к лаге
        T.screw(jb + 40, zs, jb - 30, zs)
        T.screw(jb / 2.0, rz + kb, jb / 2.0, rz + kb - 70)       # рейка к лаге
        T.mark(9, step - 30, zs, step + jb + 40, yb)
        T.mark(10, jb / 2.0, rz - 20, 40, top + 16 * S)
        T.legend(xe + 22 * S, top + 14 * S, [
            '1 — лага %s (поперёк бани);' % sec_str(jb, jh),
            '2 — черепной брусок %d×40 плашмя;' % sk,
            '3 — подшивка, доска 25×100;',
            '4 — ветрозащитная мембрана;',
            '5 — сетка от грызунов по низу лаг;',
            '6 — пароизоляция поверх лаг;',
            '7 — рейка %d×50 по каждой лаге' % kb,
            '     (прямо на лагу, поверх плёнки);',
            '8 — шпунтованная доска %d мм' % bt,
            '     вдоль комнаты, поперёк реек;',
            '9 — саморез 4×70 сбоку через черепной',
            '     брусок в лагу, шаг 300 мм;',
            '10 — саморез 4×70 сверху через рейку',
            '     в лагу, шаг 300 мм.',
        ])

    # ---- Б. опирание поднятой лаги на балку под стеной В ----
    cE = rot['beams'][1]
    bw = cE['b'] - cE['a']
    cap, pr = _cap(M), M.p['foundation']['pile_d'] / 2.0
    T = _T(sh, 640, 330)
    T.title(-640, top + 34 * S, 'Б. Лага комнаты отдыха на опорном бруске у балки под стеной В (разрез вдоль лаги)')
    px = bw - t                                             # ось сваи от внутренней грани балки
    T.rect(px - pr, -gh - 8 - 150, 2 * pr, 150, 'pile', 'pile')
    T.rect(px - cap / 2.0, -gh - 8, cap, 8, 'pile', 'metal')
    for k in range(cE['n']):
        T.rect(k * t, -gh, t, gh, 'frame', 'beam' if k % 2 == 0 else 'plate')
    T.rect(-lb, rz - jh - lh, lb, lh, 'frame', 'king')
    T.rect(-560, rz - jh, 560, jh, 'frame', 'joist')
    if under:
        T.rect(-560, rz - jh - 25, 560 - lb, 25, 'thin', 'plate')
    T.line(-560, rz + 1.5, 0, rz + 1.5, 'equip')
    T.rect(-560, rz + 3, 560, kb - 3, 'frame', 'king')
    wl = 37.0                                               # рейка 20 + обшивка 17
    x = bw - M.d - wl - 10
    while x - 108 > -560:
        T.rect(x - 108, rz + kb, 108, bt, 'frame', 'deck')
        x -= 110
    T.rect(bw - M.d, 0, M.d, M.t, 'frame', 'reg')
    T.rect(bw - M.d, M.t, M.d, 150, 'thin', 'reg')
    T.rect(bw - M.d - wl, rz + kb + bt + 12, 17, 120, 'thin', 'deck')
    T.screw(-lb, rz - jh - lh / 2.0, 45, rz - jh - lh / 2.0)
    T.screw(-70, rz - 30, 30, rz - 95)
    T.dim(-560, 0, -560, rz, 7, text='%d' % rz, h=1.9)
    T.dim(-560, 0, -560, rz - jh, 16, text='%d' % (jh - rz), h=1.9)
    T.line(-560 - 16 * S, 0, 0, 0, 'hidden')
    sh.level(T.ox + bw + 40, T.oy + 0, label='0 — верх обвязки')
    sh.level(T.ox + bw + 40, T.oy + rtop, label='+%d — чистый пол' % rtop)
    ym = rz - jh - lh - 22 * S
    T.mark(1, t * 1.5, -gh / 2.0, bw + 20 * S, -gh / 2.0 - 30)
    T.mark(2, -25, rz - jh - 30, -150, ym)
    T.mark(3, -300, rz - jh / 2.0, -300, ym)
    T.mark(4, -15, rz - jh - 20, -40, ym - 6 * S)
    T.mark(5, -30, rz - 55, -450, ym)
    T.mark(6, -420, rz + kb / 2.0 + 2, -560 - 22 * S, rz + kb + 60)
    T.mark(7, -200, rz + kb + bt / 2.0, -200, top + 16 * S)
    xs_ = bw - M.d - wl - 10 - 2 * 110 - 108                # кромка третьей доски (шип)
    T.screw(xs_, rz + kb + bt / 2.0, xs_ + 49, rz + kb + bt / 2.0 - 49)
    T.mark(8, xs_ + 12, rz + kb + bt / 2.0 - 12, xs_ - 40, top + 16 * S)
    T.legend(bw + 68 * S, top + 2 * S, [
        '1 — балка под стеной В: %d×%s;' % (cE['n'], sec_str(t, gh)),
        '2 — опорный брусок %s,' % ledn,
        ('     низ заподлицо с низом обвязки;' if rot.get('flush') else '     верх на %d мм ниже верха обвязки;' % (jh - rz)),
        '3 — лага %s, верх +%d мм;' % (sec_str(jb, jh), rz),
        '4 — саморезы 6×100 в брусок: 3 шт',
        '     под лагой и через 300 мм;',
        '5 — 2 самореза 6×100 наискось;',
        '6 — рейка %d×50 по лаге;' % kb,
        '7 — шпунтованная доска %d мм;' % bt,
        '8 — саморез 4×70 в шип под 45°,',
        '     в каждую рейку.',
        'У балки под перегородкой — так же.',
    ])

    # ---- В. дверной проём между мокрой зоной и комнатой отдыха ----
    T = _T(sh, 1735, 1010)
    zo = 20.0                                               # клин в середине уклона
    hy = zo + 12
    cP = rot['beams'][0]
    hw = (cP['b'] - cP['a']) / 2.0                          # полуширина балки под перегородкой
    xl = -hw - jb - 260
    T.title(xl - 60, top + 44 * S, 'В. Проём душевая — комната отдыха' + (': без порога' if dz < 0.5 else ''))
    T.text(xl - 60, top + 37 * S, '(разрез поперёк балки под перегородкой)', h=2.4, ha='left')
    for k in range(cP['n']):
        T.rect(-hw + k * t, -gh, t, gh, 'frame', 'beam' if k % 2 == 0 else 'plate')
    xj = -hw - jb                                           # лага мокрой зоны вплотную к балке
    T.rect(xj, -jh, jb, jh, 'frame', 'joist')
    T.rect(xj, 0, jb + hw, zo, 'thin', 'extra')
    T.rect(xj, hy + 4, jb, top - 28 - hy - 4, 'frame', 'joist')
    T.rect(xl, zo, -xl, 12, 'frame', 'plate')
    T.rect(0, 0, 40, top - 28, 'frame', 'king')             # брусок-бортик в проёме, он же опора настила
    T.poly([(xl, hy), (0, hy), (0, hy + 24), (-4, hy + 24), (-4, hy + 4), (xl, hy + 4)], 'roof', True, 'metal')
    T.rect(xl, top - 28, -xl + 40, 28, 'frame', 'deck')
    T.rect(hw, rz - jh - lh, lb, lh, 'frame', 'king')
    T.rect(hw, rz - jh, 360, jh, 'frame', 'joist')
    T.rect(hw, rz + 3, 360, kb - 3, 'frame', 'king')
    x = 45.0
    while x + 108 < hw + 365:
        T.rect(x, rz + kb, 108, bt, 'frame', 'deck')
        x += 110
    T.rect(-25, rtop + 12, 50, 110, 'hidden')
    T.text(0, rtop + 70, 'дверь', h=1.8, rot=90)
    if dz > 0.5:
        T.dim(45, top, 45, rtop, -40, text='%d' % dz, h=2.0)
    yb = -jh - 14 * S
    T.mark(1, xl + 120, hy + 2, xl + 120, yb)
    T.mark(2, 20, hy + 6, 150, yb)
    T.mark(3, xl + 60, top - 14, xl + 60, rtop + 16 * S)
    T.mark(4, hw + 220, rz + kb + bt / 2.0, hw + 220, rtop + 16 * S)
    T.mark(5, 42, top - 6, 130, rtop + 16 * S)
    T.legend(xl - 60, yb - 9 * S, [
        '1 — гидроизоляция по ОСП (уклон идёт вдоль балки,',
        '     к низкой стене);',
        '2 — брусок-бортик по обвязке в проёме: гидроизоляция',
        '     заведена на него на 20 мм, сверху лежит настил;',
        '3 — настил мокрой зоны 28 мм на контрлагах, +%d мм;' % top,
        '4 — шпунтованная доска %d мм на рейке %d×50, +%d мм;' % (bt, kb, rtop),
        ('5 — стык настилов под дверным полотном, зазор 5 мм.' if dz < 0.5 else
         '5 — стык под дверным полотном: комната отдыха выше'),
        ('Оба пола на отметке +%d мм.' % top if dz < 0.5 else
         '     на %d мм, кромку шпунта снять фаской.' % dz),
    ])
    return sh


# --------------------------------------------------------------------------- #
#  Лист «Примыкание проливного пола к стене»
# --------------------------------------------------------------------------- #
def sheet_nodes_upturn(M, S):
    D = M.drain
    jh, d, t = M.jh, M.d, M.t
    gn, gt, gh = M.gsec
    up_ = float(D.get('upturn', 100))
    top = D['top']
    zo = 20.0                       # высота клина в месте разреза (по уклону меняется)
    z1 = zo + 12                    # верх ОСП
    zh = z1 + 4                     # верх гидроизоляции на полу
    lo = zh + 25                    # низ вагонки
    cut = 70.0                      # показанная часть лаги и обвязки
    notes = [
        'Гидроизоляция пола — сплошной «поддон»: заводится на стены на %d мм от пола по всему периметру парной и душевой.' % up_,
        'Заведение — ПОД вагонкой: вагонка опускается ниже его верха и перекрывает на %d мм; вода со стены стекает в поддон.'
        % (zh + up_ - lo),
        'Порядок: полоса ОСП по стойкам → галтель → праймер → гидроизоляция пола с заведением → контрольный пролив →',
        'пароизоляция стены внахлёст на заведение → рейка → вагонка. Крепёж через заведение гидроизоляции не ставить.',
        'Низ вагонки на 20–30 мм выше гидроизоляции пола, торцы пропитать. Настил не доводится до вагонки на 10–15 мм.',
        ('У стен вдоль лаг край ОСП лежит на поднятой доске обвязки или на рейке по балке (лист «Узел проливного пола»); высота подкладки на чертеже условная.'
         if D.get('mode') == 'gutter' else 'Высота клина под ОСП на чертеже условная — меняется по уклону %g мм/м.' % D['slope']),
    ]
    sh = Sheet('Узел: заведение гидроизоляции пола на стену под вагонку', S, notes=notes)
    T = _T(sh, 0, 0)
    xr = 330.0
    zt = 330.0
    # каркас
    T.rect(-d, -cut, gn * gt, cut, 'frame', 'beam')
    T.rect(-d + gn * gt, -cut, xr + d - gn * gt, cut, 'frame', 'joist')
    T.line(-d - 8, -cut, xr + 8, -cut, 'hidden')
    T.rect(-d, 0, d, t, 'frame', 'reg')
    T.rect(-d, t, d, zt - t, 'thin', 'reg')
    T.text(-d / 2.0, (t + zt) / 2.0, 'стойка каркаса, утеплитель', h=2.0, rot=90)
    # пол
    T.rect(0, 0, xr, zo, 'thin', 'extra')
    T.rect(0, zo, xr, 12, 'frame', 'plate')
    T.rect(0, z1, 12, up_ + 50, 'frame', 'plate')                    # полоса ОСП по стойкам
    T.poly([(12, z1), (42, z1), (12, z1 + 30)], 'thin', True, 'king')  # галтель
    T.poly([(xr, z1), (42, z1), (12, z1 + 30), (12, zh + up_), (16, zh + up_), (16, z1 + 32), (44, zh), (xr, zh)],
           'roof', True, 'metal')
    # пароизоляция стены: по стойкам, затем внахлёст на заведение
    T.poly([(0, zt), (0, z1 + up_ + 50), (18, z1 + up_ + 50), (18, zh + up_ - 50)], 'equip', False)
    # рейки и вагонка
    T.rect(0, z1 + up_ + 62, 20, 40, 'frame', 'king')
    T.rect(20, lo, 14, zt - lo, 'frame', 'deck')
    # контрлага и настил
    T.rect(34 + 45, zh, xr - 79, top - 28 - zh, 'frame', 'joist')
    x = 34 + 12.0
    while x + 120 <= xr + 1:
        T.rect(x, top - 28, 120, 28, 'frame', 'deck')
        x += 127
    # размеры
    T.dim(xr, zh, xr, zh + up_, -24, text='%d' % up_, h=2.6)
    T.line(16, zh + up_, xr + 24 * S, zh + up_, 'dim')
    T.dim(xr, zh, xr, lo, -9, text='%d' % (lo - zh), h=2.2)
    T.line(34, lo, xr + 9 * S, lo, 'dim')
    T.dim(xr, lo, xr, zh + up_, -9, text='%d' % (zh + up_ - lo), h=2.2)
    T.text(xr + 30 * S, zh + up_ / 2.0, 'заведение на стену', h=2.2, ha='left')
    T.text(xr + 30 * S, zh + up_ / 2.0 - 5 * S, '%d — вагонка перекрывает заведение,' % (zh + up_ - lo), h=2.0, ha='left')
    T.text(xr + 30 * S, zh + up_ / 2.0 - 9 * S, '%d — зазор от низа вагонки до гидроизоляции' % (lo - zh), h=2.0, ha='left')
    T.dim(34, top, 34 + 12, top, 4, text='10–15', h=1.9)
    T.dim(-d - 30, 0, -d - 30, top, 6, text='%d' % top, h=2.0)
    T.line(-d - 30, top, 34 + 12, top, 'dim')
    T.line(-d - 30, 0, -d, 0, 'dim')
    # позиции
    lx = -d - 32 * S
    yb = -cut - 14 * S
    T.mark(1, -d + gt, -cut / 2.0, lx, -cut / 2.0)
    T.mark(2, 150, -cut / 2.0, 150, yb)
    T.mark(3, 215, zo / 2.0, 215, yb)
    T.mark(4, 280, zo + 6, 280, yb)
    T.mark(6, 22, z1 + 8, lx, z1 - 5)
    T.mark(7, 14, zh + up_ - 30, lx, zh + up_ - 55)
    T.mark(5, 6, z1 + up_ + 35, lx, z1 + up_ + 5)
    T.mark(9, 10, z1 + up_ + 82, lx, z1 + up_ + 60)
    T.mark(8, 3, zt - 60, lx, zt - 40)
    T.mark(10, 27, zt - 40, 34 + 22 * S, zt - 20)
    T.mark(11, 215, (zh + top - 28) / 2.0, 215, top + 16 * S)
    T.mark(12, 34 + 12 + 60, top - 14, 34 + 12 + 60, top + 16 * S)
    T.legend(xr + 30 * S, zt + 6 * S, [
        '1 — обвязка по сваям 2×%s;  2 — лага пола %s;' % (sec_str(gt, gh), sec_str(M.jb, jh)),
        ('3 — опора края ОСП (уклон к жёлобу);  4 — ОСП 12 мм;' if D.get('mode') == 'gutter' else
         '3 — клин-подкладка (уклон %g мм/м);  4 — ОСП 12 мм;' % D['slope']),
        '5 — полоса ОСП 12 мм высотой %d мм по стойкам —' % (up_ + 50),
        '     основание под заведение гидроизоляции;',
        '6 — галтель 30×30 в угол пол–стена;',
        '7 — рулонная битумная гидроизоляция: по полу',
        '     и на стену на %d мм, швы нахлёстом 100 мм;' % up_,
        '8 — пароизоляция стены (в парной — фольга): опущена',
        '     поверх заведения, нахлёст 50 мм, проклейка лентой;',
        '9 — рейка 20×40, нижняя — выше заведения;',
        '10 — вагонка: перекрывает заведение;',
        '11 — контрлага клиновидная вдоль стока, на герметик;',
        '12 — настил 28 мм с зазорами 6–8 мм.',
    ], h=2.2)
    return sh


# --------------------------------------------------------------------------- #
#  Лист «Узлы каркаса стен и кровли»
# --------------------------------------------------------------------------- #
def sheet_nodes_frame(M, S):
    p, R = M.p, M.roof
    t, d = M.t, M.d
    step = float(p['walls']['step'])
    notes = [
        'Стены Ю и С идут на всю длину и заканчиваются сдвоенной стойкой; стены З и В встают между ними.',
        'Углы и примыкания перегородок: уголки 105×105×90 внизу и вверху, гвозди 3,5×90 через 300 мм; вторая верхняя обвязка — с перевязкой.',
        'Стойки %s, шаг %d мм по осям (в свету %d) — утеплитель встаёт враспор. Жёсткость каркаса — укосины и уголки.'
        % (sec_str(t, d), step, step - t),
        'Пароизоляция изнутри — сплошная, швы проклеены; в парной — фольгированная термостойкая, швы алюминиевым скотчем.',
        'Балки перекрытия и стропила лежат на обвязках и ригеле; уголок 90×90×65 на каждой опоре только фиксирует, саморезы 4×40 во все отверстия.',
    ]
    sh = Sheet('Узлы каркаса стен и кровли', S, notes=notes)

    # ---- А. угол каркаса, план ----
    T = _T(sh, 130, 860)
    Ln = 420.0
    T.title(-60, Ln + 75, 'А. Угол каркаса: стены Ю и З (план)')
    T.rect(0, 0, Ln, d, 'hidden')
    T.rect(0, d, d, Ln - d, 'hidden')
    T.rect(0, 0, t, d, 'frame', 'end')
    T.rect(t, 0, t, d, 'frame', 'end')
    T.rect(Ln - 60, 0, t, d, 'frame', 'reg')
    T.rect(0, d, d, t, 'frame', 'reg')
    T.rect(0, Ln - 60, d, t, 'frame', 'reg')
    _angle(T, d, d, 1, 1)
    T.rect(-45, -45, Ln + 45, 20, 'thin', 'facade')
    T.rect(-45, -25, 20, Ln + 25, 'thin', 'facade')
    T.dim(0, 0, 2 * t, 0, -12, text='2×%d' % t, h=2.0)
    T.dim(Ln, 0, Ln, d, -6, text='%d' % d, h=2.0)
    T.mark(1, t, d / 2.0, 190, d + 150)
    T.mark(2, d / 2.0, d + t / 2.0, -120, d + 60)
    T.mark(3, d + 40, d + 3, 260, d + 80)
    T.mark(4, 300, -35, 300, -35 - 12 * S)
    T.text(Ln / 2.0 + 80, d / 2.0, 'стена Ю', h=2.0)
    T.text(d / 2.0, Ln / 2.0 + 60, 'стена З', h=2.0, rot=90)
    T.legend(Ln + 90, Ln - 10, [
        '1 — сдвоенная крайняя стойка стены Ю;',
        '2 — крайняя стойка стены З, прибивается',
        '     к сдвоенной стойке гвоздями 3,5×90',
        '     через 300 мм;',
        '3 — уголок 105×105×90 по нижней',
        '     и верхней обвязкам;',
        '4 — фасадная обшивка по рейке 25×50',
        '     (вентзазор), углы — накладки 20×95.',
        'Пунктир — нижняя обвязка стен.',
    ])

    # ---- Б. пирог стены, горизонтальный разрез ----
    T = _T(sh, 1330, 1000)
    wlen = step + t + 140
    T.title(-70, d + 37 + 34 * S, 'Б. Пирог наружной стены (горизонтальный разрез)')
    T.rect(-70, -45, wlen + 70, 20, 'frame', 'facade')
    for x in (0, step):
        T.rect(x + t / 2.0 - 25, -25, 50, 25, 'thin', 'king')
        T.rect(x, 0, t, d, 'frame', 'reg')
    T.line(-70, 0, wlen, 0, 'equip')
    T.rect(t, 2, step - t, d - 4, 'thin', 'light')
    T.text(t + (step - t) / 2.0, d / 2.0, 'утеплитель %d мм, в свету %d' % (p['walls']['insulation'], step - t), h=2.0)
    T.line(-70, d + 1.5, wlen, d + 1.5, 'equip')
    T.rect(-70, d + 3, wlen + 70, 20, 'thin', 'king')
    T.rect(-70, d + 23, wlen + 70, 14, 'frame', 'deck')
    T.dim(t / 2.0, -45, step + t / 2.0, -45, -7, text='%d' % step, h=2.0)
    T.text(wlen + 4 * S, -35, '← улица', h=2.0, ha='left')
    T.text(wlen + 4 * S, d + 20, '← помещение', h=2.0, ha='left')
    T.mark(1, 250, -35, 250, -45 - 11 * S)
    T.mark(2, step + t / 2.0, -12, step + 150, -45 - 11 * S)
    T.mark(3, 420, 0, 420, -45 - 11 * S)
    T.mark(4, t / 2.0, d / 2.0, -120, d / 2.0)
    T.mark(5, 200, d + 1.5, 200, d + 37 + 22 * S)
    T.mark(6, 330, d + 13, 330, d + 37 + 22 * S)
    T.mark(7, 460, d + 30, 460, d + 37 + 22 * S)
    T.legend(-70, -45 - 30 * S, [
        '1 — фасадная доска (имитация бруса 20 мм); 2 — рейка 25×50 по стойкам (вентзазор);',
        '3 — ветро-влагозащитная мембрана; 4 — стойка %s; 5 — пароизоляция (в парной — фольга);' % sec_str(t, d),
        '6 — рейка 20×40 (вентзазор, шаг 500); 7 — вагонка / имитация бруса.',
    ])

    # ---- В. карниз у низкой стены ----
    if M.rx:
        H, ch = M.H, M.ch
        zb, ztp = R['z_bot'], R['z_top']
        eo = min(float(R['eo']), 420.0)
        xr = 560.0
        T = _T(sh, 480, -H + 220)
        T.title(-420, zb(xr) + R['rv'] + 30 * S, 'В. Балки и стропила на низкой стене З (разрез)')
        T.rect(0, H - 200, d, 200 - 2 * t, 'thin', 'reg')
        T.rect(0, H - 2 * t, d, t, 'frame', 'plate')
        T.rect(0, H - t, d, t, 'frame', 'plate')
        T.rect(0, H, xr, ch, 'frame', 'joist')
        T.poly([(-eo, zb(-eo)), (xr, zb(xr)), (xr, ztp(xr)), (-eo, ztp(-eo))], 'roof', True, 'roof')
        tn = M.rtan
        for xb in (-eo + 30, -eo + 380, -eo + 730):
            if xb + 100 > xr:
                continue
            z0 = ztp(xb) + 3
            T.poly([(xb, z0), (xb + 100, z0 + 100 * tn), (xb + 100, z0 + 100 * tn + 25), (xb, z0 + 25)], 'frame', True, 'king')
        T.line(-eo, ztp(-eo) + 1.5, xr, ztp(xr) + 1.5, 'equip')
        T.line(-eo - 30, ztp(-eo - 30) + 34, xr, ztp(xr) + 34, 'roof')
        _angle(T, d, H, 1, 1, leg=90.0)
        T.mark(1, d / 2.0, H - t, -200, H - 110)
        T.mark(2, 400, H + ch / 2.0, 640, H + ch / 2.0 - 40)
        T.mark(3, 300, (zb(300) + ztp(300)) / 2.0, 640, (zb(300) + ztp(300)) / 2.0 + 60)
        T.mark(4, d + 60, H + 3, d + 300, H - 50)
        T.mark(5, -eo + 80, ztp(-eo + 80) + 16, -eo + 20, ztp(-eo) + 130)
        T.mark(6, 120, ztp(120) + 34, 200, ztp(120) + 150)
        T.legend(d + 70, H - 105, [
            '1 — двойная верхняя обвязка стены 2×%s;' % sec_str(t, d),
            '2 — балка перекрытия %s, шаг %d;' % (sec_str(M.cb, ch), p['ceiling']['step']),
            '3 — стропило %s, шаг %d, рядом с балкой;' % (sec_str(R['rb'], R['rh']), R['step']),
            '4 — уголок 90×90×65: только фиксация,',
            '     балка и стропило лежат на обвязке;',
            '5 — подкровельная плёнка и обрешётка 25×100;',
            '6 — профнастил, карнизная планка.',
            'Чердак холодный, вентилируемый.',
        ])
        rib = getattr(M, 'ribbon', None)
        if rib:
            # ---- Г. опирание балок на высокую стену В: врезной ригель ----
            nt, rb_, rh_ = rib['notch'], rib['b'], rib['h']
            T = _T(sh, 1560, -H + 250)
            T.title(-330, H + ch + 150, 'Г. Опирание балок на высокую стену В: врезной ригель')
            T.rect(0, H - 250, d, 250 + ch + 110, 'frame', 'reg')
            T.text(d / 2.0, H + ch + 60, 'стойка', h=1.9, rot=90)
            T.rect(nt - rb_, H - rh_, rb_, rh_, 'frame', 'beam')
            T.rect(-330, H, 330 + nt, ch, 'frame', 'joist')
            T.screw(-rb_ + nt - 30, H - 30, d - 15, H - 30)
            T.screw(-rb_ + nt - 30, H - 70, d - 15, H - 70)
            T.screw(-60, H + 45, nt - 10, H - 35)
            T.dim(0, H - rh_, nt, H - rh_, -9, text='%d' % nt, h=2.0)
            T.dim(nt - rb_, H + ch, nt, H + ch, 8, text='опора %d' % rb_, h=2.0)
            T.dim(nt - rb_, H - rh_, nt - rb_, H, 14, text='%d' % rh_, h=2.0)
            T.text(-200, H + ch / 2.0, 'балка перекрытия', h=1.9)
            T.text(d + 4 * S, H - 150, 'улица →', h=1.9, ha='left')
            T.mark(1, d / 2.0, H - 190, d + 90, H - 230)
            T.mark(2, nt - rb_ / 2.0, H - rh_ / 2.0, -150, H - 150)
            T.mark(3, -250, H + ch - 15, -300, H + ch + 70)
            T.mark(4, -25, H + 10, -120, H - 230)
            T.legend(d + 150, H + ch + 60, [
                '1 — стойка стены В %s: паз %d×%d мм' % (sec_str(t, d), nt, rh_),
                '     с внутренней стороны, верх паза +%d;' % round(H),
                '2 — ригель %s на ребро, вложен в пазы,' % sec_str(rb_, rh_),
                '     в каждую стойку 2 гвоздя 3,5×90;',
                '3 — балка лежит на ригеле всей его',
                '     толщиной (%d мм), конец в плоскости стены;' % rb_,
                '4 — саморез 5×90 наискось в ригель:',
                '     фиксация, а не опора.',
                'Над дверью и окном — опорная доска',
                'плашмя на стойках проёма (лист стены В).',
                'Крайние балки пришиты к стойкам',
                'стен Ю и С гвоздями 3,5×90.',
            ])
    return sh


# --------------------------------------------------------------------------- #
#  Лист «Узел основания печи»
# --------------------------------------------------------------------------- #
def _sheet_stove_base_plate(M, S):
    """Постамент без кирпича: брусок по лагам, ЦСП, базальтовый картон, 2 слоя огнестойкой плиты, нержавеющий лист."""
    sb, st, D = M.stove_base, M.stove, M.drain
    jb, jh, gh = M.jb, M.jh, M.gh
    a, b = [float(v) for v in st['size']]
    sx, sy = st['x'], st['y']
    top = D['top']
    topb = top - 28
    rise = D['rise']
    tp, ts = sb['plate_t'], sb['steel_t']
    stack = 20 + 10 + 2 * tp + ts
    lift = 50.0 if top - stack >= 45 else float(rise)
    G = getattr(M, 'gutter', None) if D.get('mode') == 'gutter' else None
    xw = float(st['room']['x1'])
    xs = sorted(set(round(x, 1) for x, y0, y1, k in M.joist_segs
                    if y0 <= sy <= y1 and sb['x0'] - 330 <= x <= xw + 40))
    under = [x for x in xs if x < xw - 30]
    sup = [x for x in under if sb['x0'] - jb - 5 <= x]
    xl = min([sb['x0']] + [x - jb / 2.0 for x in sup])          # край постамента — по грани крайней лаги
    z1 = lift + 20                                              # верх ЦСП
    z2 = z1 + 10                                                # верх картона
    ztop = z2 + 2 * tp + ts
    d_top = int(round(ztop - top))
    lvl = ('в уровень чистого пола' if abs(d_top) <= 3 else
           ('на %d мм выше чистого пола' % d_top if d_top > 0 else 'на %d мм ниже чистого пола' % -d_top))
    sh = Sheet('Узел основания печи: негорючий постамент', S, notes=[
        'Печь стоит не на дереве: под ней нержавеющий лист, 2 слоя огнестойкой плиты, базальтовый картон 10 мм и ЦСП 20 мм — %d мм негорючих слоёв.' % round(stack),
        'Постамент %d×%d мм выставлен в горизонт бруском по лагам; верх +%d мм — %s (+%d).'
        % (sb['x1'] - xl, sb['y1'] - sb['y0'], round(ztop), lvl, top),
        'Под ножки печи — стальные пластины 100×100×5: плита на мягком картоне точечную нагрузку не держит. От низа печи до листа — не менее 100 мм.',
        'Листовое основание вместо кирпича допустимо, если его разрешает паспорт печи. Кирпич плашмя даёт больший запас по нагреву (stove.base: "brick").',
        'Перед топочной дверцей — предтопочный лист 500×700 по минериту поверх настила. Расстояния от печи до стен и экранов — по паспорту печи.',
        'Экран стены: минерит 8 мм на втулках 30 мм (воздушный зазор) + нержавеющий лист; низ и верх экрана открыты для продуха.',
    ])
    T = _T(sh, 0, 0)
    T.rect(xw, 0, 100, ztop + 560, 'frame', 'wall')
    T.text(xw + 50, ztop + 300, 'стена', h=2.0, rot=90)
    T.rect(xw - 30, -gh, 160, gh, 'frame', 'beam')
    for x in under:
        T.rect(x - jb / 2.0, -jh, jb, jh, 'frame', 'joist')
    x_sub = (under[0] - jb / 2.0 - 60) if under else xl - 100
    if getattr(M, 'subfloor_under', False):
        T.rect(x_sub, -jh - 25, xw - 30 - x_sub, 25, 'thin', 'deck')
    # брусок по лагам и у стены
    for x in sup:
        T.rect(x - 25, 0, 50, lift, 'frame', 'king')
    T.rect(xw - 50, 0, 50, lift, 'frame', 'king')
    # слои постамента
    wd = sb['x1'] - xl
    T.rect(xl, lift, wd, 20, 'frame', 'metal')
    T.rect(xl, z1, wd, 10, 'frame', 'light')
    T.rect(xl, z2, wd, tp, 'frame', 'wall')
    T.rect(xl, z2 + tp, wd, tp, 'frame', 'wall')
    T.rect(xl - 3, ztop - 3, wd + 3, 3, 'equip', 'metal')
    T.rect(xl - 3, ztop - 28, 3, 28, 'equip', 'metal')
    # жёлоб, гидроизоляция, настил слева
    if G and abs((G['pair'][1] - jb / 2.0) - xl) < 1:
        T.circle(G['x'], -62, 55, 'equip')
        T.poly([(xl - 6, z2 + 4), (xl - 6, -30)], 'roof', False)
        xg0 = G['pair'][0] + jb / 2.0
        T.rect(xg0 - 6, topb, xl - xg0 + 2, 28, 'thin', 'deck')
        T.text((xg0 + xl) / 2.0 - 4, topb + 14, 'съёмная доска', h=1.5)
        T.text(G['x'], -62, 'жёлоб', h=1.8, layer='equip')
        mem_pt = (xl - 6, 20)
    else:
        xa = xl - 300
        T.rect(xa, 0, 300, 12, 'frame', 'plate')
        T.poly([(xa, 14), (xl - 6, 14), (xl - 6, z2 + 4)], 'roof', False)
        T.rect(xl - 152, topb, 140, 28, 'frame', 'deck')
        mem_pt = (xl - 6, 40)
    # печь на ножках и пластины под ножки
    leg = 100.0
    for xx in (sx - a / 2.0 + 30, sx + a / 2.0 - 70):
        T.rect(xx - 30, ztop, 100, 5, 'equip', 'metal')
        T.rect(xx, ztop + 5, 40, leg, 'equip', 'metal')
    T.rect(sx - a / 2.0, ztop + 5 + leg, a, 420, 'equip', 'stove')
    T.text(sx, ztop + leg + 215, 'печь', h=2.6, layer='equip')
    T.rect(xw - 38, ztop + 20, 8, 520, 'equip', 'metal')
    # размеры
    yt = ztop + leg + 425
    T.dim(xl, yt, sb['x1'], yt, 16, text='постамент %d' % (sb['x1'] - xl))
    T.dim(sx - a / 2.0, yt, sx + a / 2.0, yt, 8, text='печь %d' % a)
    T.dim(sx + a / 2.0, ztop + leg + 200, xw, ztop + leg + 200, 0.01, text='%d' % (xw - sx - a / 2.0), h=2.0)
    T.dim(sx + a / 2.0 + 60, ztop, sx + a / 2.0 + 60, ztop + 5 + leg, -6, text='≥100', h=2.0)
    T.dim(xw + 100, 0, xw + 100, top, -8, text='пол +%d' % top, h=2.0)
    T.dim(xw + 100, 0, xw + 100, ztop, -17, text='верх +%d' % round(ztop), h=2.0)
    if len(under) > 1:
        sh.chain([x - jb / 2.0 for x in under] + [xw - 30], -jh - 25 - 8 * S, -4, h=1.8)
    yb = -jh - 25 - 24 * S
    xm = (xl + sb['x1']) / 2.0
    jm = sup[len(sup) // 2] if sup else xm
    yu = ztop + 190
    T.mark(1, jm, -jh * 0.6, jm - 40, yb)
    T.mark(2, jm + 10, lift / 2.0, jm + 90, yb)
    T.mark(3, xm + 190, lift + 10, xm + 220, yb)
    T.mark(4, xl + 50, z1 + 5, xl - 190, ztop + 70)
    T.mark(5, xl + 110, z2 + tp, xl - 190, ztop + 150)
    T.mark(6, xl + 170, ztop - 1.5, xl - 190, ztop + 230)
    T.mark(7, mem_pt[0], mem_pt[1], xl - 260, -jh * 0.45)
    T.mark(8, xw - 34, ztop + 420, xw - 170, ztop + 475)
    T.mark(9, sx - a / 2.0 + 85, ztop + 2.5, sx - a / 2.0 + 150, ztop + 60)
    T.legend(xw + 190, ztop + 480, [
        '1 — лаги %s под постаментом' % sec_str(jb, jh),
        '     (рядовые и лаги усиления);',
        '2 — брусок 50×%d по лагам и у стены:' % lift,
        '     основание в горизонт, саморезы 5×90;',
        '3 — ЦСП 20 мм, саморезы 4×45 в брусок;',
        '4 — базальтовый картон 10 мм;',
        '5 — плита огнестойкая (минерит,',
        '     Флама) %d мм, 2 слоя со смещением' % tp,
        '     швов, саморезы впотай в ЦСП;',
        '6 — лист нержавеющий %g мм, кромки' % ts,
        '     отогнуты вниз на 20–30 мм;',
        '7 — гидроизоляция пола заведена',
        '     на бок постамента, под кромку листа;',
        '8 — экран стены: минерит + нерж. лист;',
        '9 — пластина 100×100×5 под ножку.',
    ])
    sh.text(xm, yb - 12 * S, 'Разрез поперёк лаг через ось печи', h=3.0)
    return sh


def sheet_stove_base(M, S):
    """Разрез поперёк лаг через печь: негорючий постамент на усиленных лагах."""
    if M.stove_base.get('kind') == 'sheet':
        return _sheet_stove_base_plate(M, S)
    sb, st, D = M.stove_base, M.stove, M.drain
    jb, jh, gh = M.jb, M.jh, M.gh
    a, b = [float(v) for v in st['size']]
    sx, sy = st['x'], st['y']
    top = D['top']
    topb = top - 28
    rise = D['rise']
    G = getattr(M, 'gutter', None) if D.get('mode') == 'gutter' else None
    room = st['room']
    xw = float(room['x1'])                                  # внутренняя грань стены/перегородки у печи
    xs = sorted(set(round(x, 1) for x, y0, y1, k in M.joist_segs
                    if y0 <= sy <= y1 and sb['x0'] - 330 <= x <= xw + 40))
    x_left = (G['x'] + 15.0) if G and G['x'] > sb['x0'] - 600 else sb['x0'] - 300
    if G:
        pr = G['pair'][1]
        zo = lambda x: rise * (x - pr) / (G['bay'][1] - 25.0 - pr)
    else:
        zo = lambda x: rise / 2.0
    zc = lambda x: zo(x)                                    # низ листового основания
    bed = 10.0
    zb0 = max(zc(sb['x0']), zc(sb['x1'])) + 20 + 10 + bed    # низ кирпича (горизонт)
    ztop = zb0 + sb['h']
    n_under = len([x for x in xs if sb['x0'] - 20 <= x <= sb['x1'] + 20])
    sh = Sheet('Узел основания печи: негорючий постамент', S, notes=[
        'Печь стоит на кирпиче, а не на дереве: между печью и лагами — кирпич %d мм, раствор, базальтовый картон 10 мм и ЦСП 20 мм.' % sb['h'],
        'Постамент %d×%d мм: выступает за печь на 150 мм, до стены доведён вплотную. Верх постамента на %d мм выше чистого пола.'
        % (sb['x1'] - sb['x0'], sb['y1'] - sb['y0'], round(ztop - top)),
        'Под постаментом %d лаги %s: печь с камнями и постаментом (около 350 кг) даёт прогиб лаг менее 3 мм.' % (n_under, sec_str(jb, jh)),
        'Перед топочной дверцей — предтопочный лист 500×700 по минериту поверх настила. Расстояния от печи до стен и экранов — по паспорту печи.',
        'Экран стены: минерит 8 мм на втулках 30 мм (воздушный зазор) + нержавеющий лист; низ и верх экрана открыты для продуха.',
        'Если нужно, чтобы под печью дерева не было совсем: отдельные сваи под печь (stove.pile), рама из швеллера и плита — постамент не связан с полом.',
    ])
    T = _T(sh, 0, 0)
    # стена / перегородка и балка под ней
    T.rect(xw, 0, 100, ztop + 560, 'frame', 'wall')
    T.text(xw + 50, ztop + 300, 'стена', h=2.0, rot=90)
    T.rect(xw - 30, -gh, 160, gh, 'frame', 'beam')
    for x in xs:
        if x < xw - 30:
            T.rect(x - jb / 2.0, -jh, jb, jh, 'frame', 'joist')
    if getattr(M, 'subfloor_under', False):
        T.rect(x_left - 40, -jh - 25, xw - 30 - x_left + 40, 25, 'thin', 'deck')
    if G:
        T.rect(xw - 50, 0, 50, rise, 'frame', 'king')
    # ОСП до постамента, ЦСП под постаментом
    T.poly([(x_left, zo(x_left)), (sb['x0'], zo(sb['x0'])), (sb['x0'], zo(sb['x0']) + 12), (x_left, zo(x_left) + 12)], 'frame', True, 'plate')
    T.poly([(sb['x0'], zc(sb['x0'])), (sb['x1'], zc(sb['x1'])), (sb['x1'], zc(sb['x1']) + 20), (sb['x0'], zc(sb['x0']) + 20)], 'frame', True, 'metal')
    T.poly([(sb['x0'], zc(sb['x0']) + 20), (sb['x1'], zc(sb['x1']) + 20), (sb['x1'], zc(sb['x1']) + 30), (sb['x0'], zc(sb['x0']) + 30)], 'frame', True, 'light')
    T.poly([(sb['x0'], zc(sb['x0']) + 30), (sb['x1'], zc(sb['x1']) + 30), (sb['x1'], zb0), (sb['x0'], zb0)], 'thin', True, 'wall')
    # кирпич плашмя
    T.rect(sb['x0'], zb0, sb['x1'] - sb['x0'], sb['h'], 'frame', 'header')
    x = sb['x0'] + 260
    while x < sb['x1'] - 20:
        T.line(x, zb0, x, ztop, 'thin')
        x += 260
    # гидроизоляция пола: по ОСП и на бок постамента
    T.poly([(x_left, zo(x_left) + 14), (sb['x0'] - 2, zo(sb['x0']) + 14), (sb['x0'] - 2, zb0 + 40)], 'roof', False)
    # контрлаги и настил слева от постамента
    xa, xb = x_left + 10, sb['x0'] - 12
    if xb - xa > 60:
        T.poly([(xa, zo(xa) + 16), (xb, zo(xb) + 16), (xb, topb), (xa, topb)], 'frame', True, 'joist')
        x = xb - 140
        for _ in range(2):
            T.rect(x, topb, 140, 28, 'frame', 'deck')
            x -= 147
    # печь на ножках
    leg = 90.0
    T.rect(sx - a / 2.0 + 30, ztop, 40, leg, 'equip', 'metal')
    T.rect(sx + a / 2.0 - 70, ztop, 40, leg, 'equip', 'metal')
    T.rect(sx - a / 2.0, ztop + leg, a, 420, 'equip', 'stove')
    T.text(sx, ztop + leg + 210, 'печь', h=2.6, layer='equip')
    # экран
    T.rect(xw - 38, zb0 + 40, 8, 520, 'equip', 'metal')
    # размеры
    T.dim(sb['x0'], ztop + leg + 420, sb['x1'], ztop + leg + 420, 16, text='постамент %d' % (sb['x1'] - sb['x0']))
    T.dim(sx - a / 2.0, ztop + leg + 420, sx + a / 2.0, ztop + leg + 420, 8, text='печь %d' % a)
    T.dim(sx + a / 2.0, ztop + leg + 200, xw, ztop + leg + 200, 0.01, text='%d' % (xw - sx - a / 2.0), h=2.0)
    T.dim(sb['x0'], zb0, sb['x0'], ztop, 9, text='%d' % sb['h'], h=2.0)
    T.dim(xw + 100, 0, xw + 100, top, -8, text='пол +%d' % top, h=2.0)
    T.dim(xw + 100, 0, xw + 100, ztop, -17, text='верх +%d' % round(ztop), h=2.0)
    under = [x for x in xs if x < xw - 30]
    if len(under) > 1:
        sh.chain([x - jb / 2.0 for x in under] + [xw - 30], -jh - 25 - 8 * S, -4, h=1.8)
    yb = -jh - 25 - 24 * S
    xm = (sb['x0'] + sb['x1']) / 2.0
    T.mark(1, under[len(under) // 2] if under else xm, -jh * 0.6, (under[len(under) // 2] if under else xm) - 50, yb)
    T.mark(2, xm + 150, zc(xm + 150) + 10, xm + 150, yb)
    T.mark(3, xm + 60, zc(xm + 60) + 25, xm + 60, yb + 0 * S)
    T.mark(4, sb['x0'] + 60, (zc(sb['x0'] + 60) + 30 + zb0) / 2.0, sb['x0'] - 150, zb0 + 150)
    T.mark(5, sb['x0'] + 130, zb0 + sb['h'] / 2.0, sb['x0'] - 150, ztop + 110)
    T.mark(6, sb['x0'] - 2, zb0 + 20, sb['x0'] - 260, zb0 + 60)
    T.mark(7, xw - 34, zb0 + 400, xw - 170, ztop + leg + 330 if False else zb0 + 470)
    if xb - xa > 60:
        T.mark(8, xb - 70, topb + 14, xb - 200, top + 110)
    T.legend(xw + 190, ztop + 480, [
        '1 — лаги %s под постаментом' % sec_str(jb, jh),
        '     (рядовые и лаги усиления);',
        '2 — ЦСП 20 мм вместо ОСП в зоне',
        '     постамента, саморезы 4×45 в лаги;',
        '3 — базальтовый картон 10 мм;',
        '4 — жаростойкий раствор: постель',
        '     от 10 мм, выравнивает уклон пола;',
        '5 — кирпич полнотелый плашмя, %d мм;' % sb['h'],
        '6 — гидроизоляция пола заведена',
        '     на бок постамента на 40–50 мм,',
        '     край — на термостойкий герметик;',
        '7 — экран стены: минерит + нерж. лист;',
        '8 — настил пола, +%d мм.' % top,
    ])
    sh.text(xm, yb - 12 * S, 'Разрез поперёк лаг через ось печи', h=3.0)
    return sh


# --------------------------------------------------------------------------- #
#  Лист «Порядок сборки»
# --------------------------------------------------------------------------- #
def assembly_steps(M):
    p = M.p
    f, fl = p['foundation'], p['floor']
    gn, t, gh = M.gsec
    D, rot = M.drain, M.rot
    R = M.roof
    step = float(fl['step'])
    wstep = float(p['walls']['step'])
    n3 = [c for c in M.cross if c['n'] > gn and not any(abs(c['x'] - q) < 100 for q in M.bear_x)]
    nbr = max([c['n'] for c in M.cross if any(abs(c['x'] - q) < 100 for q in M.bear_x)] or [gn])
    terr = getattr(M, 'terr', None)
    up_ = D.get('upturn', 100)
    st = []
    st.append(('Свайное поле',
               ['Разбить оси по листу «План свайного поля», завернуть %d свай Ø%d, срезать в один уровень (%d мм над грунтом),'
                % (len(M.piles), f['pile_d'], f['head_above_ground']),
                'приварить оголовки %s, сварные швы и срезы закрасить.' % f['cap']]))
    st.append(('Обвязка по сваям 2×%s (лист «Узлы обвязки по сваям»)' % sec_str(t, gh),
               ['На оголовки — рубероид в 2 слоя. Сначала внутренние доски рядов и торцов, затем наружные: каждый стык перекрыт соседней доской.',
                'В торец доски — 3 самореза 6×100, пакет сшить гвоздями 3,5×70 через 300 мм. Средний ряд заводится в торцевые балки так же.']))
    st.append(('Поперечные балки и крепление обвязки',
               ['Балки под несущей перегородкой (%d доски)%s — встык между рядами, на уголках 105×105×90, торцы на оголовках.'
                % (nbr, ' и под стеной террасы (%d доски)' % n3[0]['n'] if n3 else ''),
                'Проверить диагонали (разница до 5 мм), притянуть обвязку к оголовкам глухарями 10×100 — по 4 на сваю.']))
    Gt = getattr(M, 'gutter', None)
    ln = ['%s: отрезки лаг между рядами в уровне обвязки, на опорах бруса%s; под печь — лаги усиления.'
          % ('Парная и душевая' if terr else 'Мокрые зоны и терраса',
             (', по оси — пара лаг с просветом %d мм под жёлоб' % Gt['gap']) if Gt else ', в свету %d мм' % (step - M.jb))]
    if rot:
        ln.append('%s: опорный брусок %d×%d на грани поперечных балок (%s), на него %d лаг поперёк бани — верх лаг +%d мм.'
                  % (rot['room'], rot['led_b'], rot['led_h'],
                     'заподлицо с низом обвязки' if rot.get('flush') else 'верх на %d мм ниже верха обвязки' % (M.jh - rot['rise']),
                     len(rot['ys']), rot['rise']))
    if terr:
        if terr.get('dir') == 'x':
            ln.append('Терраса: такой же брусок на грани балки под стеной В и торцевой балки, на него %d лаг поперёк террасы — верх лаг +%d мм, без утепления.'
                      % (terr['n'], terr['rise']))
        else:
            ln.append('Терраса: такой же брусок на грани рядов обвязки, на него %d отрезков лаг — верх лаг +%d мм, крайние лаги у стены и у торца.'
                      % (terr['n'], terr['rise']))
    ln.append('Между лагами — перемычки под лист утеплителя.')
    st.append(('Лаги пола %s (лист «План обвязки и лаг пола», «Узлы пола»)' % sec_str(M.jb, M.jh), ln))
    st.append(('Низ пола',
               ['Сетка от грызунов и подшивка доской 25×100 прямо по низу лаг (саморезы 4×45, по 2 шт в лагу) — сразу после лаг, пока нет стен.',
                'Сверху между лагами — ветровлагозащитная мембрана. Утеплитель пола и пароизоляция — после кровли.']
               if p['floor'].get('subfloor_under') else
               ['Сетка от грызунов по низу лаг, черепной брусок, подшивка доской 25×100, ветрозащитная мембрана. Утеплитель пола — после кровли.']))
    st.append(('Каркас стен %s, шаг %d мм (листы развёрток стен)' % (sec_str(M.t, M.d), wstep),
               ['Стены собирать на платформе и поднимать: сначала Ю и С (со сдвоенными крайними стойками), затем З и В между ними, потом перегородки.',
                'Углы и примыкания — уголки 105×105×90, укосины по развёрткам; вторая верхняя обвязка — с перевязкой углов.']))
    st.append(('Балки перекрытия и стропила',
               ['Балки перекрытия %s: на обвязку стены З, несущую перегородку и %s; стропила %s с шагом %d мм; фиксация уголками 90×90×65.'
                % (sec_str(M.cb, M.ch), 'врезной ригель стены В (пазы в стойках выбрать до подъёма стены)' if getattr(M, 'ribbon', None)
                   else 'ригель стены В', sec_str(R['rb'], R['rh']), R['step']),
                'Столбы и прогон террасы; подкровельная плёнка, обрешётка, профнастил, карнизные планки на З и В%s. Коробка закрыта от дождя.'
                % (', торцевые (ветровые) — на Ю и С' if R.get('og', 1) == 0 else ', ветровые — по торцам')]))
    st.append(('Наружный контур',
               ['Ветрозащитная мембрана по стойкам, рейка 25×50 (вентзазор), окна и входная дверь, фасадная доска, окраска.']))
    st.append(('Утепление и пароизоляция',
               ['Утеплитель: пол %d, стены %d, потолок %d мм — в два слоя со смещением швов. Пароизоляция изнутри сплошная,'
                % (fl['insulation'], p['walls']['insulation'], p['ceiling']['insulation']),
                'швы проклеить; в парной — фольгированная термостойкая, швы алюминиевым скотчем.']))
    st.append(('Проливной пол парной и душевой (листы «Узел проливного пола», «Узел примыкания…»)',
               (['Жёлоб Ø110 с прорезью — на перфоленте между парой лаг; отвод, сухой затвор, выпуск. Опора ОСП: доски к балке у стены, рейка на балке у перегородки,',
                 'полоса ОСП на средней лаге; ОСП 12 мм двумя плоскостями; по низу стен полоса ОСП %d мм, галтель; праймер, гидроизоляция на стены на %d мм и в прорезь. Пролив.' % (up_ + 50, up_)]
                if D.get('mode') == 'gutter' else
                ['Клинья по лагам (уклон %g мм/м), ОСП 12 мм; по низу стен — полоса ОСП %d мм и галтель; праймер, рулонная гидроизоляция'
                 % (D['slope'], up_ + 50),
                 'сплошным слоем с заведением на стены на %d мм; воронки и выпуск. Контрольный пролив — вода стоит сутки без протечек.' % up_])))
    st.append(('Обшивка стен мокрых зон',
               ['Пароизоляцию стены опустить поверх заведения гидроизоляции (нахлёст 50 мм, проклеить). Рейка 20×40, вагонка: низ вагонки',
                'на 20–30 мм выше гидроизоляции пола — вагонка перекрывает заведение. Крепёж через заведение гидроизоляции не ставить.']))
    st.append(('Настил мокрых зон',
               ['Клиновидные контрлаги вдоль стока на герметик, настил 28 мм с зазорами 6–8 мм, у стен 10–15 мм, над %s — съёмная доска.'
                % ('жёлобом' if D.get('mode') == 'gutter' else 'воронкой')]))
    if rot:
        st.append(('Шпунтованный пол: %s' % rot['room'].lower(),
                   ['Пароизоляция по лагам, рейка %d×50 по каждой лаге, шпунтованная доска %d мм вдоль комнаты: сборка всухую, саморез в шип,'
                    % (rot['kb'], rot['bt']),
                    'торцевые стыки на шип-паз вразбежку, зазор у стен 10 мм; масло с твёрдым воском в 2 слоя.']))
    st.append(('Внутренняя отделка',
               ['Обшивка стен и потолков по рейке 20×40, полок, внутренние двери, наличники, плинтус; настил террасы.']))
    if M.stove:
        st.append(('Печь и дымоход',
                   [(('Постамент (лист «Узел основания печи»): брусок и ЦСП 20 мм по лагам, базальтовый картон, 2 слоя огнестойкой плиты, лист нержавейки; экраны, печь, дымоход;'
                      if M.stove_base.get('kind') == 'sheet' else
                      'Постамент (лист «Узел основания печи»): ЦСП 20 мм по лагам, базальтовый картон, ряд кирпича плашмя; экраны стен, печь, дымоход-сэндвич;')
                     if getattr(M, 'stove_base', None) else
                     'Основание и экраны (минерит + нержавеющий лист), печь, дымоход-сэндвич через потолочную и кровельную разделки;'),
                    'до дерева не менее 130 мм, труба над кровлей не выше 500 мм, искрогаситель.']))
    st.append(('Электрика и вентиляция',
               ['Кабель в негорючей гофре, светильники и выключатели по зонам влажности, УЗО — выполняет электрик. Приток и вытяжка в парной.']))
    return st


def sheet_assembly(M, S=1.0):
    steps = assembly_steps(M)
    sh = Sheet('Порядок сборки бани', S, notes=[
        'Правило мокрых зон: сначала гидроизоляция пола с заведением на стены и контрольный пролив, потом вагонка.',
        'Обвязку, лаги и нижнюю обвязку стен антисептировать до монтажа, торцы — дважды.',
    ])
    y = 0.0
    h1, h2 = 3.0, 2.45
    for n, (title, lines) in enumerate(steps, 1):
        sh.circle(4.2, y, 3.3, 'thin', 'light')
        sh.text(4.2, y, str(n), h=2.6)
        sh.text(10.5, y, title, h=h1, ha='left')
        y -= 5.3
        for s in lines:
            sh.text(10.5, y, s, h=h2, ha='left', layer='thin')
            y -= 4.2
        y -= 2.4
    sh.line(0, 4.5, 372, 4.5, 'thin')
    return sh


# --------------------------------------------------------------------------- #
#  Лист «Схема крепежа»
# --------------------------------------------------------------------------- #
def fastener_rows(M):
    """Группы строк таблицы крепежа: (что крепим, чем, сколько и куда, где показано)."""
    p = M.p
    rot, terr = getattr(M, 'rot', None), getattr(M, 'terr', None)
    ins = float(p['floor'].get('insulation') or 0)
    sk = 25 if M.jh - ins - 25 < 40 else 40
    led = rot or terr
    g = []
    g.append(('Сваи и обвязка', [
        ('Обвязка к оголовкам свай', 'Глухарь 10×100 с шайбой', '4 шт на сваю, снизу через отверстия оголовка', 'Узлы обвязки, Г'),
        ('Замки обвязки: углы и средний ряд', 'Саморез конструкционный 6×100', '3 шт в торец каждой доски, через соседнюю доску', 'Узлы обвязки, А и Б'),
        ('Доски обвязки и поперечных балок в пакет', 'Гвозди 3,5×70', 'в 2 ряда в шахматном порядке, шаг 300 мм; каждую доску к предыдущей', 'Узлы обвязки'),
        ('Поперечные балки к рядам обвязки', 'Уголок 105×105×90, саморезы 4×40', '2 уголка на торец балки, саморезы во все отверстия', 'Узлы обвязки, В'),
        ('Углы обвязки, стяжка', 'Шпилька М12, гайки, шайбы', '1 шт на угол, после проверки диагоналей', '—'),
    ]))
    fl = []
    if getattr(M, 'hangers', 0):
        fl.append(('Лаги %s в уровне обвязки' % ('парной и душевой' if terr else 'пола'), 'Опора бруса раскрытая, 4×40',
                   'опора на каждый торец лаги, саморезы или анкерные гвозди во все отверстия', 'Узлы обвязки, Г'))
    if led:
        who = ' и '.join(w for w in ((rot['room'].lower() if rot else ''), 'терраса' if terr else '') if w)
        fl.append(('Опорный брусок %d×%d к обвязке' % (led['led_b'], led['led_h']), 'Саморез конструкционный 6×100',
                   '3 шт под каждой лагой и через 300 мм между лагами', 'Узлы пола, Б'))
        fl.append(('Лаги на опорном бруске: %s' % who, 'Саморез конструкционный 6×100',
                   '2 шт наискось через торец лаги в балку, с каждого конца', 'Узлы пола, Б'))
    fl.append(('Перемычки между лагами', 'Гвозди 3,5×90', '2 шт в каждый торец через лагу или наискось', 'План обвязки и лаг'))
    if p['floor'].get('subfloor_under'):
        fl.append(('Сетка от грызунов к низу лаг', 'Скобы 10 мм', 'степлером через 150–200 мм, затем прижать подшивкой', 'Узлы пола, А'))
        fl.append(('Подшивка 25×100 снизу лаг', 'Саморез 4×45', '2 шт в каждую лагу с каждой доски, снизу вверх', 'Узлы пола, А'))
    else:
        fl.append(('Черепной брусок %d×40 к лагам' % sk, 'Саморез 4×70', 'сбоку через брусок в лагу, шаг 300 мм', 'Узлы пола, А'))
        fl.append(('Подшивка 25×100 на черепной брусок', 'Гвозди 2,8×60', '2 шт на каждый конец доски', 'Узлы пола, А'))
    if getattr(M, 'drain', None):
        if M.drain.get('mode') == 'gutter':
            fl.append(('Опора высокого края ОСП', 'Гвозди 3,5×70', 'доски — к балке обвязки в 2 ряда через 300 мм; рейка у перегородки — сверху в балку через 300 мм', 'Узел проливного пола, А'))
            fl.append(('Жёлоб Ø110 между парой лаг', 'Перфолента 20 мм, саморез 4×45', 'петля под трубой через 500 мм, концы — в лаги по 2 самореза', 'Узел проливного пола'))
        fl.append(('ОСП проливного пола', 'Саморез 4×45', 'шаг 150 мм по краям листа, 300 мм в поле', 'Узел проливного пола'))
    if rot:
        fl.append(('Рейка %d×50 по лагам: %s' % (rot['kb'], rot['room'].lower()), 'Саморез 4×70',
                   'сверху через рейку в лагу, шаг 300 мм', 'Узлы пола, А'))
        fl.append(('Шпунтованная доска %d мм' % rot['bt'], 'Саморез 4×70',
                   'в шип под 45° в каждую рейку; первый ряд у стены — в пласть под плинтус', 'Узлы пола, Б'))
    if M.T > 0:
        fl.append(('Настил террасы', 'Саморез 5×60 нержавеющий', '2 шт в каждую лагу, 20 мм от кромки доски', '—'))
    g.append(('Лаги и пол', fl))
    fr = [
        ('Нижняя обвязка стен к обвязке и лагам', 'Гвозди 3,5×90', 'в шахматном порядке через 300 мм', 'Узлы каркаса'),
        ('Стойки к нижней и верхней обвязке', 'Гвозди 3,5×90', '2 шт в торец стойки через обвязку', 'Развёртки стен'),
        ('Сдвоенные стойки, перемычки проёмов', 'Гвозди 3,5×90', 'сшивка в шахматном порядке через 300 мм', 'Развёртки стен'),
        ('Углы каркаса, примыкания перегородок', 'Уголок 105×105×90, саморезы 4×40',
         'внизу и вверху угловой стойки; стойки между собой — гвозди 3,5×90 через 300 мм', 'Узлы каркаса, А'),
        ('Вторая верхняя обвязка', 'Гвозди 3,5×90', 'через 300 мм, с перевязкой углов', 'Узлы каркаса'),
    ]
    if p['walls'].get('braces'):
        fr.append(('Укосины', 'Гвозди 3,5×90', '2 шт в каждую стойку и в обвязки', 'Развёртки стен'))
    if any(getattr(w_, 'light_ops', 0) for w_ in M.walls.values()):
        fr.append(('Перемычка окна плашмя (ненесущие стены)', 'Уголок 50×50×35, саморезы 4×40', 'по уголку снизу на каждый конец; подоконная доска — 2 гвоздя в брусок-подкладку', 'Развёртки стен Ю, С'))
    if getattr(M, 'ribbon', None):
        fr.append(('Ригель врезной под балки (стена В)', 'Гвозди 3,5×90', '2 шт в каждую стойку через ригель, в пазу', 'Узлы каркаса, Г'))
        fr.append(('Балки перекрытия на ригеле', 'Саморез 5×90', '1 шт наискось в ригель; крайние балки — гвоздями 3,5×90 к стойкам стен Ю и С', 'Узлы каркаса, Г'))
    fr.append(('Балки перекрытия и стропила к обвязке', 'Уголок 90×90×65, саморезы 4×40',
               'по уголку на каждую опору (фиксация), саморезы во все отверстия', 'Узлы каркаса, В'))
    if getattr(M, 'terrace_posts', None):
        fr.append(('Столбы террасы', 'Глухарь 10×100 с шайбой', '4 шт на столб', '—'))
    g.append(('Каркас стен и кровли', fr))
    g.append(('Кровля, плёнки, обшивка', [
        ('Обрешётка и контробрешётка', 'Гвозди 2,8×60', '2 шт на каждое пересечение со стропилом', '—'),
        ('Торцевая (ветровая) планка, карнизная планка', 'Кровельный саморез 4,8×35', 'шаг 300–350 мм, нахлёст планок 100 мм', 'План стропил'),
        ('Кровельное покрытие', 'по разделу «Кровля» спецификации', 'профнастил — кровельный саморез 4,8×35 с ЭПДМ в нижнюю волну, около 8 шт на м²', '—'),
        ('Мембраны и пароизоляция', 'Скобы 10 мм', 'степлером через 200–300 мм, швы проклеить, затем прижать рейкой', 'Узлы каркаса, Б'),
        ('Рейки вентзазора и обшивки по стойкам', 'Гвозди 2,8×60', 'шаг 300–400 мм', 'Узлы каркаса, Б'),
        ('Фасадная доска', 'Саморез оцинкованный 4×50', '2 шт в каждую рейку', '—'),
        ('Вагонка', 'Кляймер №4–5 с гвоздём', 'в каждую рейку; через заведение гидроизоляции пола крепёж не ставить', 'Узел заведения гидроизол.'),
    ]))
    from . import polok
    pg = polok.fastener_group(M)
    if pg:
        g.append(pg)
    return g


def sheet_fasteners(M, S=1.0):
    groups = fastener_rows(M)
    sh = Sheet('Схема крепежа: что, чем и с каким шагом', S, notes=[
        'Таблица повторяет раздел «Крепёж» спецификации. Размеры и шаг крепежа — типовые, приняты проектом; увеличивать можно, уменьшать — нет.',
        'В несущих узлах — только конструкционные саморезы и ершёные (анкерные) гвозди; чёрные саморезы по гипсокартону не применять.',
    ])
    cols = (0.0, 8.0, 106.0, 186.0, 322.0, 372.0)
    heads = ('№', 'Что крепим', 'Чем', 'Сколько и куда', 'Где показано')
    h, pitch = 2.2, 5.3
    y = 0.0
    sh.line(cols[0], y + pitch / 2.0, cols[-1], y + pitch / 2.0, 'frame')
    for k, s in enumerate(heads):
        sh.text((cols[k] + cols[k + 1]) / 2.0, y, s, h=2.5)
    y -= pitch
    sh.line(cols[0], y + pitch / 2.0, cols[-1], y + pitch / 2.0, 'frame')
    n = 0
    for title, rows in groups:
        sh.rect(cols[0], y - pitch / 2.0, cols[-1] - cols[0], pitch, 'thin', 'light')
        sh.text(cols[1] + 1.5, y, title, h=2.5, ha='left')
        y -= pitch
        for r in rows:
            n += 1
            sh.line(cols[0], y + pitch / 2.0, cols[-1], y + pitch / 2.0, 'thin')
            sh.text((cols[0] + cols[1]) / 2.0, y, str(n), h=h)
            for k, s in enumerate(r):
                sh.text(cols[k + 1] + 1.5, y, s, h=h, ha='left', layer='thin' if k else 'text')
            y -= pitch
    yb = y + pitch / 2.0
    sh.line(cols[0], yb, cols[-1], yb, 'frame')
    for x in cols:
        sh.line(x, pitch / 2.0, x, yb, 'frame' if x in (cols[0], cols[-1]) else 'thin')
    return sh


def node_sheets(M):
    """Листы узлов и порядка сборки (пустой список, если конфигурация не стандартная)."""
    if not (getattr(M, 'lap', False) and getattr(M, 'flush', False) and getattr(M, 'drain', None)):
        return []

    def fit(builder, scales):
        sh = None
        for S in scales:
            sh = builder(S)
            if sh.fits():
                break
        return sh

    out = [fit(lambda S: sheet_nodes_grillage(M, S), (5, 6, 8, 10))]
    if getattr(M, 'rot', None):
        out.append(fit(lambda S: sheet_nodes_floor(M, S), (6, 8, 10)))
    out.append(fit(lambda S: sheet_nodes_upturn(M, S), (2, 2.5, 3, 4, 5)))
    out.append(fit(lambda S: sheet_nodes_frame(M, S), (6, 8, 10)))
    if M.stove and getattr(M, 'stove_base', None):
        out.append(fit(lambda S: sheet_stove_base(M, S), (5, 6, 8, 10)))
    out.append(sheet_fasteners(M, 1.0))
    out.append(sheet_assembly(M, 1.0))
    return out
