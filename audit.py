"""Fixed batch of local operations. Never evaluates supplied source."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from pathlib import Path
import codemap
def audit(root,previous):
    g=codemap.index(root,previous)
    def one(k):
        lines=(root/k).read_text('utf8',errors='replace').splitlines()
        return len(lines),sum('TODO' in l or 'FIXME' in l for l in lines)
    with ThreadPoolExecutor(max_workers=3) as pool:
        records=dict(zip(g['manifest'],pool.map(one,g['manifest'])))
    return dict(files=len(records),symbols=len(g['nodes']),relationships=len(g['links']),
        languages=Counter(Path(k).suffix for k in records),lines=sum(x[0] for x in records.values()),
        largest=sorted(records,key=lambda k:-records[k][0])[:6],
        todo_counts={k:v[1] for k,v in list(filter(lambda x:x[1][1],records.items()))[:12]},
        parse_errors=[n['file'] for n in g['nodes'] if n['kind']=='error'][:12])
