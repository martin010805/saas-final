import math
FIELDS=['duration','cuts','subtitles','hook','historical']
def validate(row):
    try:
        d,c,s,h,p=[float(row[k]) for k in FIELDS]
    except (KeyError,ValueError,TypeError): raise ValueError('Invalid or missing field')
    if not all(map(math.isfinite,[d,c,s,h,p])) or not (1<=d<=180 and 0<=c<=180 and s in (0,1) and h in (0,1,2) and 0<=p<=100): raise ValueError('Field outside allowed range')
    return [d,c,s,h,p]
def quota(plan): return {'Starter':100,'Studio':500}[plan]
def drift(rows,reference):
    if not rows: return None
    return {k:abs(sum(r[i] for r in rows)/len(rows)-reference[k]['mean'])/max(reference[k]['std'],0.01) for i,k in enumerate(FIELDS)}
