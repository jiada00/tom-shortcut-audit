"""核 refs.bib：每条 arXiv 号 / DOI 对应的公开页题名，与 bib 题名比对。只发公开 ID。"""
import re,sys,html,json,urllib.request,difflib
bib=open(sys.argv[1]).read()
ents=re.split(r'\n@',bib)
def norm(t): return re.sub(r'[^a-z0-9]+',' ',html.unescape(t).lower()).strip()
def get(u):
    r=urllib.request.Request(u,headers={'User-Agent':'bibcheck/1.0'})
    return urllib.request.urlopen(r,timeout=30).read().decode('utf8','ignore')
for e in ents:
    key=re.search(r'\{(\w+),',e); title=re.search(r'title = \{+(.*?)\}+,\n',e,re.S)
    if not key or not title: continue
    t=re.sub(r'[{}]','',title.group(1))
    ax=re.search(r'arXiv:(\d{4}\.\d{4,5})',e); doi=re.search(r'doi:(10\.[^\s,;}]+)',e)
    res=[]
    if ax:
        try:
            pg=get('https://arxiv.org/abs/'+ax.group(1)); m=re.search(r'name="citation_title" content="(.*?)"',pg,re.S)
            res.append(('arxiv',ax.group(1),m.group(1) if m else None))
        except Exception as x: res.append(('arxiv',ax.group(1),'ERR '+str(x)[:40]))
    if doi:
        try:
            m=json.loads(get('https://api.crossref.org/works/'+doi.group(1).rstrip('.')))['message']
            res.append(('doi',doi.group(1),m['title'][0]))
        except Exception as x: res.append(('doi',doi.group(1),'ERR '+str(x)[:40]))
    if not res: print(f"{key.group(1):14s} NOID (网页/期刊无 arXiv 号或 DOI，未核)"); continue
    for kind,i,pt in res:
        r=difflib.SequenceMatcher(None,norm(t),norm(pt or '')).ratio() if pt else 0
        print(f"{key.group(1):14s} {kind:5s} {i:34s} sim={r:.2f} {'OK' if r>=.85 else 'CHECK: '+str(pt)[:90]}")
