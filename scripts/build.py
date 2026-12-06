# -*- coding: utf-8 -*-
"""Каркасная баня: чертежи (PDF + DXF), спецификация (XLSX) и раскрой пиломатериала (PDF) по файлу проекта.

    python build.py project.json --out <папка> [--png] [--no-dxf]

На выходе в папке: Чертежи.pdf, Чертежи.dxf, Спецификация.xlsx, Раскрой.pdf, Сводка.json,
а с ключом --png ещё preview/list_NN.png и preview/raskroy_NN.png — картинки листов для быстрой проверки.
"""
import argparse
import json
import os
import sys

sys.dont_write_bytecode = True   # не оставлять __pycache__ в папке скилла
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from karkas import draw, frame, params, polok, quant, raskroy, sheets, xlsx  # noqa: E402

DISCLAIMER = ('Эскизный рабочий чертёж. Сечения и пролёты приняты по упрощённым таблицам — '
              'несущую способность подтверждает инженер-конструктор.')


def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding='utf-8')
        except Exception:
            pass
    ap = argparse.ArgumentParser(description='Чертежи, спецификация и раскрой каркасной бани')
    ap.add_argument('project', help='путь к project.json')
    ap.add_argument('--out', default=None, help='папка для результатов (по умолчанию рядом с проектом)')
    ap.add_argument('--png', action='store_true', help='сохранить PNG-превью листов')
    ap.add_argument('--no-dxf', action='store_true', help='не формировать DXF')
    a = ap.parse_args()

    out = a.out or os.path.dirname(os.path.abspath(a.project))
    os.makedirs(out, exist_ok=True)
    try:
        p = params.load(a.project)
        M = frame.build(p)
    except (ValueError, KeyError) as e:
        print('ОШИБКА в проекте: %s' % (e if isinstance(e, ValueError) else 'не задан параметр %s' % e))
        sys.exit(2)

    cut = quant.cut_plan(M)
    items, info = quant.build_items(M, cut)
    rk = raskroy.build(M, items)       # раскрой всего пиломатериала: каркас + тёс + бруски
    quant.apply_cutting(M, items, rk)  # тёс, бруски и доска пола в спецификации — в штуках по раскрою
    prices = quant.apply_prices(M, items)
    shs = sheets.all_sheets(M)

    pdf = os.path.join(out, 'Чертежи.pdf')
    pngs = draw.render_pdf(shs, pdf, p['name'], os.path.join(out, 'preview') if a.png else None, DISCLAIMER)
    files = [pdf]
    if not a.no_dxf:
        dxf = os.path.join(out, 'Чертежи.dxf')
        draw.render_dxf(shs, dxf, p['name'])
        files.append(dxf)
    xl = os.path.join(out, 'Спецификация.xlsx')
    xlsx.write_xlsx(xl, M, items, info, cut, rk)
    files.append(xl)
    rpdf = os.path.join(out, 'Раскрой.pdf')
    pngs += raskroy.render_pdf(rk, rpdf, os.path.join(out, 'preview') if a.png else None)
    files.append(rpdf)

    summary = dict(
        name=p['name'], files=files, previews=pngs,
        sheets=[dict(n=i, title=s.title, scale='1:%d' % s.S) for i, s in enumerate(shs, 1)],
        info=dict((k, round(v, 2) if isinstance(v, float) else v) for k, v in info.items()),
        rooms=[dict(name=r['name'], type=r['type'], area=round(r['area'], 2)) for r in M.rooms],
        roof=dict(type=M.roof['type'], pitch=M.roof['pitch'], rafter_len=round(M.roof['raf_len']),
                  rafters=M.roof['n_raf'], ridge_z=round(M.roof['ridge_z'])),
        chimney=(dict(top=round(M.chimney['top']), length=round(M.chimney['length']), rule=M.chimney['rule'])
                 if M.chimney else None),
        lumber=[dict(section='%dx%d' % k, boards=c['boards'], waste_pct=round(c['waste'] * 100))
                for k, c in cut.items()],
        cutting=[dict(material=s_['title'], stock=s_['stock'], boards=s_['n_boards'], pieces=s_['n_pieces'],
                      waste_pct=round(s_['waste'] * 100)) for s_ in rk['sections']],
        polok=polok.summary(M), prices=prices, splices=M.splices, warnings=M.warnings)
    sp = os.path.join(out, 'Сводка.json')
    with open(sp, 'w', encoding='utf-8') as fjs:
        json.dump(summary, fjs, ensure_ascii=False, indent=2)

    print('Готово: %s' % p['name'])
    for fpath in files + [sp]:
        print('  ' + fpath)
    print('Листов: %d; свай: %d; пиломатериал каркаса: %.2f м³; кровля: %.1f м²'
          % (len(shs), info['piles'], info['lumber_m3'], info['roof_area']))
    print('Раскрой: ' + '; '.join('%s — %d шт' % (s_['title'], s_['n_boards']) for s_ in rk['sections']))
    if prices:
        print('Цены: %s — с ценой %d из %d позиций, сумма по ним %s ₽' % (
            prices['source'], prices['priced'], prices['rows'], '{:,.0f}'.format(prices['total']).replace(',', ' ')))
        if prices['unused']:
            print('  правила цен без совпадений: ' + '; '.join(prices['unused']))
    if M.warnings:
        print('ПРОВЕРИТЬ:')
        for w in M.warnings:
            print('  - ' + w)


if __name__ == '__main__':
    main()
