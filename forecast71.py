"""Heuristic ranges. Budgets are checkpoints, never provider quotas."""
import statistics
import harness as h
import metrics71 as metrics

def forecast(p,t,action='run',refs=''):
    import engine7
    risk=t.get('risk') or engine7.route(p,t)
    stages=list(risk['stages'])
    if action=='continue':stages=t.get('checkpoint',{}).get('remaining',[])
    if action=='review':stages=['review']
    if action=='repair':stages=['repair',*stages[stages.index('verify'):]]
    usage=engine7.usage(p,t)
    remaining=max(0,usage['limit']-usage['reported'])
    cap=max(0,p['limit']-p['runs'])
    planned=[x for x in stages if x not in ('baseline','verify')]
    weights={'architecture':10,'design':10,'builder':55,'repair':25,'review':20,'qa':10,'browser':10}
    reserve=5 if t['kind']=='Build' and t.get('attempt',0)<{'Economy':1,'Balanced':2,'Thorough':3}[p.get('depth','Economy')] else 0
    divisor=sum(weights.get(x,10) for x in planned)+reserve or 1
    target=p.get('targets',{}).get(risk['level'],metrics.TARGETS.get(risk['level'],6000))
    estimatedExcerpts=min(target,len(refs.splitlines())*200)
    estimates=[]
    for stage in planned:
        history=[r['tokens']['total'] for r in p.get('executions',[]) if r['stage']==stage and r['type']=='independent' and r.get('tokens',{}).get('total')][-10:]
        center=statistics.median(history) if history else (target+estimatedExcerpts)*(10 if stage in ('builder','repair') else 4)
        estimates.append(dict(stage=stage,agent=h.ROLES.get(stage,t['role']),allocation=remaining*weights.get(stage,10)//divisor,
                              low=int(center*.5),high=int(center*2),samples=len(history)))
    low=sum(x['low'] for x in estimates)
    high=sum(x['high'] for x in estimates)
    return dict(estimatedExcerptCeiling=estimatedExcerpts,stages=stages,plan=estimates,estimatedRaw=[low,high],confidence='moderate' if estimates and all(x['samples']>=4 for x in estimates) else 'low',
                availableLaunches=cap,remainingReportedBudget=remaining,missingTelemetry=usage['missing'],repairReserve=remaining*reserve//divisor,
                approval='written owner evidence' if risk['level']=='HIGH' else 'owner',warning='Likely checkpoint before completion' if low>remaining or cap<len(planned) else 'Possible overrun' if high>remaining else 'Between-launch checks only')
