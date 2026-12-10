def conservative(records,denominator):
    if len(records)>denominator or denominator<=0:raise ValueError('DENOMINATOR')
    return {'pass':sum(r.get('official_outcome')=='PASS' for r in records),'denominator':denominator,'not_executed':denominator-len(records),'unverified':sum(r.get('official_outcome') in (None,'UNVERIFIED') for r in records)}
