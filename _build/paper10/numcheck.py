import re
t=open('docs/research/024_arxiv/main.tex').read()
m=open('docs/research/024_paper1-draft.md').read()
t=re.split(r'\\section\*\{Appendix A',t)[0]
t=t[t.index('\\begin{abstract}'):]
m=m[m.index('Higher-order theory-of-mind tests ask'):]
m=re.split(r'\n## Appendix A|\n## References',m)[0]
m=re.sub(r'〔中文〕.*','',m)
pat=r'(?<![\w.])-?\d*\.\d+(?!\w)|(?<![\w.])\d{2,}(?![\w.])'
def S(x): return set(n.replace('−','-') for n in re.findall(pat,x.replace('−','-').replace('–','-')))
a,b=S(t),S(m)
print("tex-only:",sorted(a-b)); print("md-only:",sorted(b-a))
