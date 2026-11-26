"""Independent TRAIN references, never candidate code or Actor input.

Enumeration is deliberately small. Candidate interface/algorithm is not defined
here; a later host plan binds public cases to the model's declared interface.
"""
from functools import lru_cache
from math import gcd, isqrt


def tilings(rows,columns,*,monomer=True,horizontal=True,vertical=False,blocked=()):
    if type(rows) is not int or type(columns) is not int or rows<0 or columns<0 or rows*columns>20:
        raise ValueError('SMALL_REFERENCE_BOARD_ONLY')
    cells={(r,c) for r in range(rows) for c in range(columns)}-set(blocked)
    if not set(blocked)<={(r,c) for r in range(rows) for c in range(columns)}:
        raise ValueError('BLOCKED_CELL_OUTSIDE_BOARD')
    @lru_cache(None)
    def cover(unfilled):
        available=set(unfilled)
        if not available:return 1
        r,c=min(available);placements=[]
        if monomer:placements.append({(r,c)})
        if horizontal:placements.append({(r,c),(r,c+1)})
        if vertical:placements.append({(r,c),(r+1,c)})
        return sum(cover(tuple(sorted(available-piece))) for piece in placements if piece<=available)
    return cover(tuple(sorted(cells)))


def lcm_square_members(upper,k):
    if type(upper) is not int or type(k) is not int or not 0<=upper<=10000 or not 1<=k<=10000:
        raise ValueError('SMALL_REFERENCE_INTEGER_RANGE')
    return [n for n in range(1,upper+1) if (lambda z:isqrt(z)**2==z)(n*k//gcd(n,k))]


def reference_facts():
    whole=tilings(2,10);one=tilings(1,10);members=lcm_square_members(1000,9)
    assert whole==7921 and one==89 and len(members)==43
    classes={}
    for n in members:
        a=0;m=n
        while m%3==0:a+=1;m//=3
        classes.setdefault(str(a),[]).append(n)
    assert {a:len(v) for a,v in classes.items()}=={'0':21,'1':12,'2':7,'4':2,'6':1}
    return dict(layout_754=dict(source_answer=str(whole),single_row=one,
        method='Enumerate coverings by allowed pieces of the entire 20-cell board. Independent of learned scalar recurrence.',
        mathematical_explanation='Only horizontal dominoes and monomers occur, so rows cannot interact. Whole-board coverings must include different horizontal layouts in different rows; forcing row alignment omits valid coverings. There are89 layouts per row and7921 whole-board coverings.',
        structural_examples=[dict(rows=1,columns=2,vertical=False,count=tilings(1,2)),
            dict(rows=2,columns=2,vertical=False,count=tilings(2,2)),
            dict(rows=2,columns=2,vertical=True,count=tilings(2,2,vertical=True))],
        limitation='Vertical pieces couple rows; a horizontal-only candidate may honestly reject them. The reference does not require the candidate to implement coupled tilings.'),
      lcm_1216=dict(source_answer=str(len(members)),
        method='For each positive integer n<=1000, compute n*9/gcd(n,9) and test exact integer square. No candidate or private scorer code used.',
        mathematical_explanation='Writing n=3^a*s^2 with3 not dividing s, admissible a are0,1,2,4,6. Each class has its own condition3^a*s^2<=1000. The a=1 class cannot reuse the a=0 bound. Counts are21,12,7,2,1; total43.',
        class_counts={a:len(v) for a,v in classes.items()},
        boundary_examples=[dict(upper=u,k=k,count=len(lcm_square_members(u,k)))
            for u,k in [(0,9),(1,9),(2,9),(3,9),(8,9),(9,9),(10,9),(20,3),(20,9),(20,27)]],
        source_members=members))
