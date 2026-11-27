"""Таблица по трём версиям: python scripts/auto_table3.py renders/auto/before renders/auto/v1 renders/auto/after3 > out.md
Для каждой расстановки: «узко» (как в «Проверке») и «свет не сбоку» — исходная версия / прошлая / новая."""
import json
import os
import sys

dirs = sys.argv[1:4]
names = ["исходная", "прошлая", "новая"]
M = [{(r["room"], r["scen"]): r for r in json.load(open(os.path.join(d, "_metrics.json"), encoding="utf-8"))["rows"]} for d in dirs]
keys = list(M[0])
print("| Комната | Сценарий | Узко: " + " / ".join(names) + " | Свет не сбоку: " + " / ".join(names) + " | Не поместилось (новая) |")
print("|---|---|---|---|---|")
tot = [[0, 0, 0], [0, 0, 0]]
for k in keys:
    rows = [m.get(k) for m in M]
    nar = [r["narrow"] if r else None for r in rows]
    lig = [r["lightNotSide"] if r else None for r in rows]
    for i in range(3):
        tot[0][i] += nar[i] or 0
        tot[1][i] += lig[i] or 0
    fail = len(rows[2]["fail"]) if rows[2] else 0
    f = lambda v: "—" if v is None else str(v)
    print(f"| {k[0]} {rows[0]['roomName']} | {rows[0]['scenName']} | {' / '.join(f(v) for v in nar)} | {' / '.join(f(v) for v in lig)} | {fail or ''} |")
print(f"| **Итого** | {len(keys)} расстановок | **{' / '.join(map(str, tot[0]))}** | **{' / '.join(map(str, tot[1]))}** | |")
