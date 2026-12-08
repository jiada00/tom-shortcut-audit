"""exp016 解析器：Hi-ToM / ExploreToM -> 统一字段。
字段：id, source, story_sentences[], question, order, gold, options, family, meta{}
用法：uv run python _build/pubaudit/parse.py  （写 _build/pubaudit/data/*.jsonl 并打印自检）
"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import csv, json, re, collections, hashlib, os, sys
HITOM = os.path.expanduser(_os.path.join(_TA_CACHE, "evalpack/raw/hitom/Hi-ToM_data/Hi-ToM_data.json"))
EXPL = os.path.expanduser(_os.path.join(_TA_CACHE, "pubaudit/raw/exploretom/ExploreToM-data-sample.csv"))
OUT = os.path.join(os.path.dirname(__file__), 'data')

def sha8(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()[:8]

def skeleton_hitom(sents):
    """去名骨架：人名 N#、容器 C#（含下划线的词）、房间 R#、物体 O# 按首次出现编号；干扰句（likes/saw/lost）归为 D。"""
    mp = {}
    def tok(kind, w):
        return mp.setdefault((kind, w), f'{kind}{sum(1 for k in mp if k[0] == kind) + 1}')
    out = []
    for t in sents:
        if re.search(r' (likes|dislikes) | saw a | lost his ', t): out.append('D'); continue
        t = re.sub(r'\b[a-z]+_[a-z_]+\b', lambda m: tok('C', m.group(0)), t)
        t = re.sub(r'(?<=the )(\w+)(?= (?:is in|to C))', lambda m: tok('O', m.group(0)), t)
        t = re.sub(r'(?<=claimed that )(\w+)', lambda m: tok('O', m.group(0)), t)
        t = re.sub(r'(?<=that the )(\w+)(?= is)', lambda m: tok('O', m.group(0)), t)
        t = re.sub(r'(?<=moved the )(\w+)', lambda m: tok('O', m.group(0)), t)
        t = re.sub(r'\b(entered|exited|in) the (?!waiting_room)([a-z]+)', lambda m: f"{m.group(1)} the {tok('R', m.group(2))}", t)
        t = re.sub(r'\b(?!The\b|C\d|O\d|R\d)[A-Z][a-z]+\b', lambda m: tok('N', m.group(0)), t)
        out.append(t)
    return out

def skeleton_expl(sents):
    mp = {}
    def tok(kind, w):
        return mp.setdefault((kind, w), f'{kind}{sum(1 for k in mp if k[0] == kind) + 1}')
    out = []
    for t in sents:
        t = re.sub(r'\b[A-Z][a-z]+\b', lambda m: tok('N', m.group(0)), t)
        t = re.sub(r'(?<=the )[a-z][a-z\-\' ]*?(?=,| to | in |\.| is | are |$)', lambda m: tok('X', m.group(0)), t)
        out.append(t)
    return out

def fam_hash(sk):
    return hashlib.sha256('\n'.join(sk).encode()).hexdigest()[:12]

def parse_hitom():
    raw = json.load(open(HITOM))['data']
    recs = []
    for d in raw:
        sents = [re.sub(r'^\d+ ', '', l) for l in d['story'].strip().split('\n')
                 if l.strip() and not l.startswith('Read the following')]  # VP 条目开头混有提示词句，剔除
        opts = [re.sub(r'^[A-Z]\. ', '', o.strip()) for o in d['choices'].split(', ')]
        recs.append(dict(id=f"hitom-{d['sample_id']}", source='hitom', story_sentences=sents,
                         question=d['question'], order=d['question_order'], gold=d['answer'], options=opts,
                         family=fam_hash(skeleton_hitom(sents)),
                         meta=dict(deception=d['deception'], story_length=d['story_length'],
                                   prompting_type=d['prompting_type'])))
    return recs

def split_sents(s):
    # story_structure 句子以 '. ' 分隔，句内不含句号分隔的缩写
    return [t.strip() if t.strip().endswith('.') else t.strip() + '.' for t in re.split(r'(?<=\.) (?=[A-Z])', s.strip()) if t.strip()]

def parse_explore():
    csv.field_size_limit(10**9)
    rows = list(csv.DictReader(open(EXPL)))
    recs = []
    for i, r in enumerate(rows):
        params = r['qprop=params']
        m = re.search(r"'([^']*)'\)\s*$", params)
        qtype = m.group(1) if m else params
        order = int(r['qprop=nth_order'])
        gold = r['expected_answer'].strip()
        yn = gold.lower() in ('yes', 'no')
        recs.append(dict(id=f"expl-{i}", source='exploretom', story_sentences=split_sents(r['story_structure']),
                         question=r['question'], order=order, gold=gold,
                         options=['yes', 'no'] if yn else None,
                         family=fam_hash(skeleton_expl(split_sents(r['story_structure']))),
                         meta=dict(qtype=qtype, story_type=r['param=story_type'], people=r['param=num_people'],
                                   moves=r['param=num_moves'], rooms=r['param=num_rooms'], yn=yn,
                                   nontrivial=r['qprop=non_unique_mental_state'])))
    return recs

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    C = collections.Counter
    for name, fn, src in [('hitom', parse_hitom, HITOM), ('exploretom', parse_explore, EXPL)]:
        recs = fn()
        with open(f'{OUT}/{name}.jsonl', 'w') as f:
            for r in recs: f.write(json.dumps(r, ensure_ascii=False) + '\n')
        raw_n = len(set(json.dumps(r['story_sentences']) for r in recs))
        print(f'  去名骨架碰撞：原文不同故事 {raw_n} → 骨架不同 {len(set(r["family"] for r in recs))}')
        print(f'== {name}: {len(recs)} 题, 输入 sha256[:8]={sha8(src)}, 家族数 {len(set(r["family"] for r in recs))}')
        print(' 每阶题数', sorted(C(r['order'] for r in recs).items()))
        if name == 'hitom':
            print(' 阶×欺骗', sorted(C((r['order'], r['meta']['deception']) for r in recs).items()))
            print(' 金标最常见', C(r['gold'] for r in recs).most_common(3))
            bad = [r['id'] for r in recs if r['gold'] not in r['options']]
            print(' 金标不在选项内:', len(bad))
        else:
            print(' 题型', C((r['order'], r['meta']['qtype'].split('>')[0][:30] if r['meta']['yn'] else r['meta']['qtype'][:30]) for r in recs).most_common(8))
            print(' 金标最常见', C(r['gold'] for r in recs).most_common(5))
            print(' yes/no 占比', sum(r['meta']['yn'] for r in recs) / len(recs))
