"""exp019 诊断：why 题 L-struct / -noacc 标准化系数前 6（runs f1-coef）。用法：cd _build/loadbear; python coef.py"""
import sys; sys.path.insert(0,'.')
import numpy as np
from lr import build, vectorize, load
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
for split,kind in (("dev","struct"),("dev1","struct"),("dev1","struct-noacc")):
    rows,y,_,_=build(load(split),"why",kind)
    keys=sorted({k for r in rows for k in r})
    X=np.array([[r.get(k,0.) for k in keys] for r in rows]); X=StandardScaler().fit_transform(X)
    c=LogisticRegression(max_iter=2000).fit(X,y).coef_[0]
    o=np.argsort(-abs(c))[:6]
    print(split,kind,[(keys[i],round(c[i],2)) for i in o])
