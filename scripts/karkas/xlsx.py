# -*- coding: utf-8 -*-
"""Выгрузка спецификации в Excel: сводка, разделы, каркас по элементам, раскрой."""
import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from .params import sec_str

HEAD_FILL = PatternFill('solid', fgColor='DDE7F3')
TOTAL_FILL = PatternFill('solid', fgColor='F3F3F3')
THIN = Side(style='thin', color='BBBBBB')
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical='top')
CENTER = Alignment(horizontal='center', vertical='top')


def _header(ws, row, titles, widths):
    for i, (t, w) in enumerate(zip(titles, widths), 1):
        c = ws.cell(row=row, column=i, value=t)
        c.font = Font(bold=True)
        c.fill = HEAD_FILL
        c.border = BORDER
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        ws.column_dimensions[c.column_letter].width = w
    ws.row_dimensions[row].height = 30


def _item_sheet(wb, title, rows):
    ws = wb.create_sheet(title)
    priced = any('price' in it for it in rows)
    _header(ws, 1, ['№', 'Наименование', 'Характеристика', 'Ед.', 'Кол-во', 'Цена, ₽', 'Сумма, ₽', 'Примечание']
            + (['Откуда цена'] if priced else []), [5, 42, 52, 8, 10, 12, 14, 46] + ([52] if priced else []))
    r = 1
    for i, it in enumerate(rows, 1):
        r = i + 1
        vals = [i, it['name'], it['spec'], it['unit'], it['qty'] if it['qty'] is not None else '—', it.get('price'),
                '=IF(OR(F%d="",NOT(ISNUMBER(E%d))),"",E%d*F%d)' % (r, r, r, r), it['note']] + (
                    [it.get('price_src', '')] if priced else [])
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v)
            c.border = BORDER
            c.alignment = CENTER if j in (1, 4, 5) else WRAP
            if j in (6, 7):
                c.number_format = '#,##0.00' if j == 6 else '#,##0'
    tr = r + 1
    ws.cell(row=tr, column=2, value='Итого по разделу').font = Font(bold=True)
    c = ws.cell(row=tr, column=7, value='=SUM(G2:G%d)' % r)
    c.font = Font(bold=True)
    c.number_format = '#,##0'
    for j in range(1, 10 if priced else 9):
        ws.cell(row=tr, column=j).fill = TOTAL_FILL
        ws.cell(row=tr, column=j).border = BORDER
    ws.freeze_panes = 'A2'
    return tr


def write_xlsx(path, M, items, info, cut, rk=None):
    p = M.p
    wb = Workbook()
    ws = wb.active
    ws.title = 'Сводка'
    totals = []
    for title, rows in items.items():
        if rows:
            totals.append((title, _item_sheet(wb, title, rows)))

    # --- каркас по элементам ---
    we = wb.create_sheet('Каркас по элементам')
    _header(we, 1, ['Группа', 'Элемент', 'Сечение, мм', 'Длина, мм', 'Кол-во, шт', 'Всего, п.м', 'Объём, м³'],
            [28, 34, 13, 12, 12, 12, 12])
    r = 1
    gorder = ['Обвязка по сваям', 'Лаги пола', 'Каркас наружных стен', 'Каркас перегородок',
              'Балки перекрытия', 'Стропильная система', 'Фронтоны', 'Терраса']
    for m in sorted(M.members, key=lambda m: (gorder.index(m['group']) if m['group'] in gorder else 99,
                                              m['name'], -m['length'])):
        r += 1
        tot = m['length'] * m['qty'] / 1000.0
        vals = [m['group'], m['name'], sec_str(m['b'], m['h']), m['length'], m['qty'], round(tot, 2),
                round(tot * m['b'] * m['h'] / 1e6, 3)]
        for j, v in enumerate(vals, 1):
            c = we.cell(row=r, column=j, value=v)
            c.border = BORDER
            c.alignment = WRAP if j <= 2 else CENTER
    we.cell(row=r + 1, column=2, value='Итого (чистый объём деталей)').font = Font(bold=True)
    we.cell(row=r + 1, column=6, value='=SUM(F2:F%d)' % r).font = Font(bold=True)
    we.cell(row=r + 1, column=7, value='=SUM(G2:G%d)' % r).font = Font(bold=True)
    we.freeze_panes = 'A2'
    we.auto_filter.ref = 'A1:G%d' % r

    # --- раскрой ---
    wc = wb.create_sheet('Раскрой досок')
    stock = int(p['stock']['length'])
    if rk:
        from . import raskroy
        _header(wc, 1, ['Материал', 'Досок, шт', 'Как распилить одну доску (марка и длина заготовки, мм)', 'Остаток, мм'],
                [30, 11, 82, 12])
        r = 1
        for s_ in rk['sections']:
            r += 1
            cell = wc.cell(row=r, column=1, value='%s. %s — %d досок по %d мм, заготовок %d шт, отход %d%%'
                           % (s_['letter'], s_['title'], s_['n_boards'], s_['stock'], s_['n_pieces'], round(s_['waste'] * 100)))
            cell.font = Font(bold=True)
            cell.fill = TOTAL_FILL
            wc.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
            for pat, n in raskroy.sorted_patterns(s_):
                r += 1
                vals = [s_['title'], n, raskroy.pattern_text(s_, pat), raskroy._rest(pat, s_['stock'], rk['kerf'])]
                for j, v in enumerate(vals, 1):
                    cc = wc.cell(row=r, column=j, value=v)
                    cc.border = BORDER
                    cc.alignment = WRAP if j in (1, 3) else CENTER
            for nt in s_['notes']:
                r += 1
                cc = wc.cell(row=r, column=1, value=nt)
                cc.alignment = WRAP
                cc.font = Font(italic=True)
                wc.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
                wc.row_dimensions[r].height = 15 * (1 + len(nt) // 130)
        wc.freeze_panes = 'A2'
        wz = wb.create_sheet('Заготовки')
        _header(wz, 1, ['Материал', 'Марка', 'Длина, мм', 'Кол-во, шт', 'Куда идёт'], [30, 9, 11, 11, 96])
        r = 1
        for s_ in rk['sections']:
            for ln, m in s_['marks'].items():
                r += 1
                for j, v in enumerate([s_['title'], m['mark'], ln, m['qty'], raskroy.uses_text(m)], 1):
                    cc = wz.cell(row=r, column=j, value=v)
                    cc.border = BORDER
                    cc.alignment = WRAP if j in (1, 5) else CENTER
        wz.freeze_panes = 'A2'
        wz.auto_filter.ref = 'A1:E%d' % r
        if rk['inplace']:
            wi = wb.create_sheet('Погонаж по месту')
            _header(wi, 1, ['Материал', 'Назначение', 'Всего, п.м', 'Досок по %d мм, шт' % stock], [34, 70, 12, 16])
            for r, it in enumerate(rk['inplace'], 2):
                for j, v in enumerate([it['name'], it['spec'], int(round(it['run'] + 0.499)), it['boards']], 1):
                    cc = wi.cell(row=r, column=j, value=v)
                    cc.border = BORDER
                    cc.alignment = WRAP if j <= 2 else CENTER
            wi.freeze_panes = 'A2'
    else:
        _header(wc, 1, ['Сечение, мм', 'Досок, шт', 'Схема раскроя одной доски %d мм' % stock, 'Остаток, мм'],
                [13, 11, 78, 12])
        r = 1
        for (b, h), c in cut.items():
            r += 1
            cell = wc.cell(row=r, column=1, value='%s — всего %d шт, отход %d%%' % (sec_str(b, h), c['boards'], round(c['waste'] * 100)))
            cell.font = Font(bold=True)
            wc.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
            for pat, n in sorted(c['patterns'].items(), key=lambda kv: (-kv[1], kv[0])):
                r += 1
                parts = []
                seen = []
                for ln in pat:
                    if ln not in seen:
                        seen.append(ln)
                for ln in seen:
                    k = pat.count(ln)
                    parts.append('%d × %d' % (k, ln) if k > 1 else '%d' % ln)
                vals = [sec_str(b, h), n, ' + '.join(parts), max(0, stock - sum(pat))]
                for j, v in enumerate(vals, 1):
                    cc = wc.cell(row=r, column=j, value=v)
                    cc.border = BORDER
                    cc.alignment = WRAP if j == 3 else CENTER
        wc.freeze_panes = 'A2'

    # --- сводка ---
    ws.column_dimensions['A'].width = 44
    ws.column_dimensions['B'].width = 22
    ws.column_dimensions['C'].width = 70
    ws['A1'] = p['name']
    ws['A1'].font = Font(bold=True, size=14)
    ws['A2'] = 'Спецификация материалов · %s' % datetime.date.today().strftime('%d.%m.%Y')
    R = M.roof
    rows = [
        ('Размеры каркаса в плане, мм', '%d × %d' % (M.L, M.W)),
        ('Высота стен (каркас), мм', '%d' % M.H if not M.rx else '%d у стены З … %d у стены В' % (M.H, M.walls['E'].H)),
        ('Чистовая высота помещений, мм', '%d' % M.clear if M.clear else '—'),
        ('Терраса, мм', '%d × %d' % (M.T, M.W) if M.T > 0 else 'нет'),
        ('Площадь застройки бани, м²', round(info['floor_area'], 1)),
        ('Площадь террасы, м²', round(info['terrace_area'], 1)),
        ('Кровля', '%s, уклон %g°' % ('двускатная' if R['type'] == 'gable' else 'односкатная', R['pitch'])),
        ('Площадь кровли, м²', round(info['roof_area'], 1)),
        ('Площадь фасада с фронтонами, м²', round(info['facade_area'], 1)),
        ('Свай, шт', info['piles']),
        ('Пиломатериал каркаса к закупке, м³', round(info['lumber_m3'], 2)),
        ('в т.ч. чистый объём деталей, м³', round(info['lumber_net_m3'], 2)),
    ]
    r = 4
    for k, v in rows:
        ws.cell(row=r, column=1, value=k)
        c = ws.cell(row=r, column=2, value=v)
        c.alignment = Alignment(horizontal='left')
        r += 1
    for rm in M.rooms:
        ws.cell(row=r, column=1, value='Помещение: %s, м²' % rm['name'])
        ws.cell(row=r, column=2, value=round(rm['area'], 1)).alignment = Alignment(horizontal='left')
        r += 1
    r += 1
    c = ws.cell(row=r, column=1, value='Раздел')
    c.font = Font(bold=True)
    c.fill = HEAD_FILL
    c = ws.cell(row=r, column=2, value='Сумма, ₽')
    c.font = Font(bold=True)
    c.fill = HEAD_FILL
    ws.cell(row=r, column=3, value='Цены заполняются в столбце «Цена» на листах разделов — суммы считаются сами.').font = Font(italic=True, color='777777')
    first = r + 1
    for title, tr in totals:
        r += 1
        ws.cell(row=r, column=1, value=title)
        c = ws.cell(row=r, column=2, value="='%s'!G%d" % (title, tr))
        c.number_format = '#,##0'
    r += 1
    ws.cell(row=r, column=1, value='ИТОГО материалы').font = Font(bold=True)
    c = ws.cell(row=r, column=2, value='=SUM(B%d:B%d)' % (first, r - 1))
    c.font = Font(bold=True)
    c.number_format = '#,##0'
    pi = getattr(M, 'price_info', None)
    if pi:
        r += 1
        c = ws.cell(row=r, column=1, value='Цены: %s. С ценой %d из %d позиций — источник каждой цены в столбце «Откуда цена» '
                    'на листах разделов. Позиции без цены в итог не входят.' % (pi['source'], pi['priced'], pi['rows']))
        c.alignment = WRAP
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
        ws.row_dimensions[r].height = 32
    r += 2
    if M.warnings:
        ws.cell(row=r, column=1, value='Проверить и уточнить').font = Font(bold=True, color='B00020')
        for wtxt in M.warnings:
            r += 1
            ws.cell(row=r, column=1, value='• ' + wtxt)
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
            ws.cell(row=r, column=1).alignment = WRAP
            ws.row_dimensions[r].height = 30
        r += 2
    ws.cell(row=r, column=1, value='Допущения').font = Font(bold=True)
    for t in [
        'Количества — расчётные, с запасом на подрезку по нормам из настроек проекта (norms).',
        'Сечения и пролёты проверены по упрощённым таблицам; несущую способность подтверждает конструктор.',
        'Электрика, печь и дымоход — перечень для закупки; монтаж по ПУЭ и СП 7.13130, электрику выполняет электрик.',
        'Строки с прочерком в количестве нужно уточнить по месту.',
    ]:
        r += 1
        ws.cell(row=r, column=1, value='• ' + t)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
    wb.save(path)
