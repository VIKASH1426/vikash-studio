"""Accounting for visible CLI events and Studio material only."""
from collections import Counter
import re
import harness as h

TARGETS=dict(TRIVIAL=1500,LOW=3000,NORMAL=6000,COMPLEX=12000,HIGH=16000)
def estimate(chars):return (chars+3)//4

def documents(root):
    stamp=h.fingerprint(root)
    seen={}
    rows=[]
    for path,key in stamp.items():
        if not path.lower().endswith('.md'):continue
        file=root/path
        rows.append(dict(file=path,bytes=file.stat().st_size,estimated=estimate(len(file.read_text('utf8',errors='replace'))),duplicateOf=seen.get(key)))
        seen.setdefault(key,path)
    return sorted(rows,key=lambda row:-row['estimated'])

class Events:
    def __init__(self,entry):
        self.entry=entry
        self.seen=set()
        self.turn=0
        self.totals={}
        self.reads=set()
    def feed(self,r):
        typ=r.get('type')
        item=r.get('item') or {}
        ident=r.get('event_id') or item.get('id') or r.get('turn_id')
        if typ=='turn.started':
            if ident and (typ,ident) in self.seen:return False
            self.turn+=1
        if typ=='turn.completed' and not r.get('event_id') and not r.get('turn_id'):
            ident=('completed',self.turn,h.digest(r))
        key=(typ,ident or (self.turn,h.digest(r)))
        if key in self.seen:return False
        self.seen.add(key)
        e=self.entry
        if typ=='turn.completed':
            cumulative=r.get('total_usage')
            usage=cumulative if isinstance(cumulative,dict) else r.get('usage')
            if isinstance(usage,dict):
                raw={k:v for k,v in usage.items() if k.endswith('_tokens') and type(v)==int and v>=0}
                if isinstance(cumulative,dict) or r.get('cumulative') is True:
                    self.totals=raw
                elif not self.totals:self.totals=raw
                else:self.totals={k:v+self.totals[k] for k,v in raw.items() if k in self.totals}
                e.update(raw=self.totals,tokens=h.tokens(self.totals))
            e['completedTurns']=e.get('completedTurns',0)+1
        if typ=='item.completed' and item.get('type')=='command_execution':
            e['toolChars']=e.get('toolChars',0)+len(item.get('aggregated_output') or '')
            for path in re.findall(r'(?i)(?:get-content|cat|type)\s+["\x27]?([\w./\\-]+)',item.get('command','')):
                tag=h.digest(path)
                e['repeatReads']=e.get('repeatReads',0)+int(tag in self.reads)
                self.reads.add(tag)
                if path.endswith('.md'):e['markdownReadCommands']=e.get('markdownReadCommands',0)+1
        return True

def totals(rows):
    rows=list({r['id']:r for r in rows}.values())
    launches=[r for r in rows if r.get('type') in ('independent','simulation')]
    values=[r.get('tokens',{}) for r in launches]
    result={}
    for k in ('input','cached','uncached','cacheWrite','output','reasoning','total'):
        vals=[t[k] for t in values if t.get(k) is not None]
        result[k]=sum(vals) if vals else None
    paired=[x for x in values if x.get('cached') is not None and x.get('input')]
    result.update(cachePercent=round(100*sum(x['cached'] for x in paired)/sum(x['input'] for x in paired),1) if paired else None,
        missing=sum(t.get('total') is None for t in values),executions=len(launches),simulations=sum(r['type']=='simulation' for r in launches),
        tools=sum(len(r.get('tools',[])) for r in rows),seconds=round(sum(r['finished']-r['started'] for r in rows if r.get('finished')),2))
    return result

def summary(rows):
    seen=set()
    repeated=0
    rows=[r for r in rows if all(k in r for k in ('id','agent','stage','task','type'))]
    for r in rows:
        key=r.get('contextHash')
        if key and key in seen:repeated+=r['characters']
        seen.add(key)
    built={r['task'] for r in rows if r['stage']=='builder'}
    accepted={r['task'] for r in rows if r['stage']=='accept' and r['task'] in built}
    acceptedRows=totals([r for r in rows if r['task'] in accepted])
    return dict(totals=totals(rows),agents={k:totals([r for r in rows if r['agent']==k]) for k in sorted(set(r['agent'] for r in rows))},
        rawPerAcceptedFeature=round(acceptedRows['total']/len(accepted)) if accepted and acceptedRows['total'] and not acceptedRows['missing'] else None,
        estimates=dict(repeatedWholePrompts=estimate(repeated),omittedConversation=estimate(sum(r.get('omittedChars',0) for r in rows))),
        attribution='MEASURED reported input/cache/output/reasoning when present. DERIVED raw=input+output, fresh=input-cached. ESTIMATED text at 4 characters/token, overlapping views. UNAVAILABLE null, hidden initialization, internal calls and subscription balance.')

