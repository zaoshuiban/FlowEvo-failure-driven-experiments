def promote(p0,p1,r,c0,c1,complete=True):
    if not complete:return False
    if any(type(x)!=int for x in (p0,p1,r)) or not 0<=r<=min(p0,p1)<=24 or max(p0,p1)>24 or c0<0 or c1<0:raise ValueError('AGGREGATE')
    if p0==0:return p1>=1
    delta=p1-p0
    return (delta>=2 and 5*r>=4*p0) or (delta==1 and 10*r>=9*p0) or (delta==0 and 10*r>=9*p0 and 100*c1<=85*c0)
def select(candidates,revision_used=False):
    valid=sorted((c for c in candidates if c['offline_pass']),key=lambda c:(c['rank'],c['effective_config_sha']))
    return {'selected':valid[:1],'may_revise':not valid and not revision_used}
