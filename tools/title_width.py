"""Влезают ли крупные надписи на экран. Заголовок игра рисует вчетверо, а подзаголовок вдвое крупнее обычного текста и ничего не переносит:
длинное молча обрезается с обеих сторон. Самый узкий из обычных экранов — 427 точек интерфейса (окно по умолчанию, 2560×1440, 4K),
на Full HD их 480. Надписи берутся из вызовов ThreatManager.title(…), тексты — из трёх файлов перевода.
Запуск: python3 tools/title_width.py — не влезло хоть одно, код выхода 1 (в CI сборка красная); с ключом -a показывает все."""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LANG = ROOT / 'src/main/resources/assets/bpla_threat/lang'
SCREEN = 427
# Ширина букв стандартного шрифта вместе с пробелом после буквы; остальные — 6. Сверено со снимками: «НАВЧАЛЬНИЙ ЦЕНТР» занимает
# 375 точек (здесь 376), «Your term has not changed: 1 d 11 h left» — 415 (414), «⚠ УГРОЗА БПЛА ⚠» — 424 (424).
W = {' ': 4, '!': 2, "'": 2, ',': 2, '.': 2, ':': 2, ';': 2, 'i': 2, 'і': 2, 'l': 3, '(': 4, ')': 4, '[': 4, ']': 4, '"': 4, 'I': 4, 'І': 4,
     'ї': 4, 'Ї': 4, 't': 4, 'f': 5, 'k': 5, '<': 5, '>': 5, '@': 7, 'Д': 7, 'д': 7, 'Ц': 7, 'ц': 7, 'Щ': 7, 'щ': 7, 'Ю': 7, 'ю': 7, 'Ы': 7,
     'ы': 7, 'Ж': 8, 'ж': 8, '«': 7, '»': 7, '…': 8, '—': 9, '№': 9, '⚠': 10}
SHELTER = {'bpla.shelter.inside', 'bpla.shelter.arrow'}      # подсказка об укрытии первые 10 секунд тоже подзаголовок (ShelterManager.show)


def width(text, bold, scale):
    return (sum(W.get(c, 6) + bold for c in text) - 1) * scale


def titles():
    """Ключ перевода → (крупность, жирный ли) по всем вызовам title(игрок, заголовок, подзаголовок)."""
    src = '\n'.join(p.read_text(encoding='utf-8') for p in (ROOT / 'src/main/java').rglob('*.java'))
    out = {k: (2, False) for k in SHELTER}
    for title, style, sub in re.findall(r'title\(p, Component\.translatable\("([^"]+)"\)((?:\.withStyle\([^)]*\))?),\s*(.*?)\);', src, re.S):
        out[title] = 4, 'BOLD' in style
        for key in re.findall(r'"(bpla\.[a-z_.]+)"', sub):
            out[key] = 2, 'BOLD' in sub
    return out


def main():
    keys, bad = titles(), 0
    if len(keys) < 25:
        sys.exit(f'надписей найдено {len(keys)} — вызовы title(…) изменились, поправь поиск в title_width.py')
    for lang in ('ru_ru', 'uk_ua', 'en_us'):
        d = json.loads((LANG / f'{lang}.json').read_text(encoding='utf-8'))
        left = d['bpla.camp.left'].replace('%s', '2', 1).replace('%s', '23')
        for key, (scale, bold) in sorted(keys.items()):
            arg = {'bpla.camp.sub': left, 'bpla.camp.revived.sub': left}.get(key, '20')
            w = width(d[key].replace('%s', arg), bold, scale)
            bad += w > SCREEN
            if w > SCREEN or '-a' in sys.argv:
                print(f'{"ОБРЕЖЕТСЯ" if w > SCREEN else "влезает"} {w} из {SCREEN}: {lang} {key} «{d[key]}»')
    print(f'крупных надписей {len(keys)} на трёх языках, не влезает {bad}')
    sys.exit(1 if bad else 0)


main()
