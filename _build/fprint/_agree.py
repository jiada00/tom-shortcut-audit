import json,sys
from collections import defaultdict
from select_set import tv
for dom in sys.argv[1:]:
    cells=defaultdict(list)
    for l in open(f'pool/{dom}.jsonl'):
        r=json.loads(l); cells[r['cell']].append(r)
    for c,its in sorted(cells.items()):
        names=list(its[0]['pred'])
        row=[]
        for s in names[1:]:
            na=sum(it['pred'].get(s) is None for it in its)/len(its)
            d=sum(tv(it['pred']['TRUE'],it['pred'].get(s),it['options'])>=.5 for it in its)/len(its)
            row.append(f"{s[:10]}:{d:.2f}" + (f"(na{na:.2f})" if na else ''))
        print(dom,c,len(its),' '.join(row))
