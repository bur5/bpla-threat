"""ТЦК, учебка, розыск и концерт в русской версии звучат по-украински: значения этих ключей копируются из uk_ua.json
в ru_ru.json. Английский файл (en_us.json) переведён отдельно и НЕ затирается: скрипт только показывает, какие ключи
там забыты или остались на кириллице. Запускать после правки переводов."""
import json, re, collections, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../src/main/resources/assets/bpla_threat/lang/')
PAT = re.compile(r'^(bpla\.(tcc|camp|wanted|say|concert)\.|bpla\.adv\.(tcc_|concert)|entity\.bpla_threat\.(tcc|bus|performer)|death\.attack\.bpla_camp)')
load = lambda n: json.load(open(D + n + '.json'), object_pairs_hook=collections.OrderedDict)
uk = load('uk_ua')
n = 0
for lang in ('ru_ru',):
    d = load(lang)
    for k, v in uk.items():
        if PAT.match(k):
            if d.get(k) != v: n += 1
            d[k] = v
    json.dump(d, open(D + lang + '.json', 'w'), ensure_ascii=False, indent=2)
    open(D + lang + '.json', 'a').write('\n')
print('synced', n)
en = load('en_us')
for k in uk:
    if k not in en: print('en_us: нет ключа', k)
    elif re.search('[А-Яа-яІіЇїЄєҐґ]', en[k]): print('en_us: не переведено', k)
