# -*- coding: utf-8 -*-
"""Загрузка проекта: значения из defaults.json, поверх них — project.json."""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULTS_PATH = os.path.join(os.path.dirname(HERE), 'defaults.json')


def deep_merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def parse_section(s):
    """'50x150' -> (1, 50, 150); '2x50x200' -> (2, 50, 200). Понимает x, х, ×, *."""
    raw = str(s).lower().replace('х', 'x').replace('×', 'x').replace('*', 'x').replace(' ', '')
    try:
        parts = [int(round(float(v))) for v in raw.split('x')]
    except ValueError:
        raise ValueError('Не понял сечение: %r (ожидается вид 50x150 или 2x50x200)' % (s,))
    if len(parts) == 2:
        return (1, parts[0], parts[1])
    if len(parts) == 3:
        return (parts[0], parts[1], parts[2])
    raise ValueError('Не понял сечение: %r (ожидается вид 50x150 или 2x50x200)' % (s,))


def sec_str(b, h):
    return '%d×%d' % (b, h)


def sec_key(b, h):
    return '%dx%d' % (b, h)


def load(path):
    with open(DEFAULTS_PATH, encoding='utf-8') as f:
        base = json.load(f)
    with open(path, encoding='utf-8-sig') as f:
        proj = json.load(f)
    return deep_merge(base, proj)
