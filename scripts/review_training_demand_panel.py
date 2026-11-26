"""Frozen host mathematical review of future references, never model input."""
import prepare_training_demand_transfer as p
from failure_evo.math_acquisition import immutable

NOTES={
'number_theory':{
164:'Euclidean remainder26; a+13 divisible by26 since a odd and13|1183.',
201:'Square exponents:2-exponent2 or4,7-exponent0,2,4,6,8;2*5=10.',
303:'20 multiples of5 in1..100, so20 percent, output numeric percent20.',
816:'k² divides54 and k²>6 forcesk=3;100 mod3=1.',
484:'Smallest12c-2>100 hasc=9, giving106.',
690:'Integer bases>=2: b^4<=100<b^5 onlyb=3.',
97:'Divisor complement8!/d<8; each1..7 divides8!, giving7.',
650:'Balanced ternary8digits gives every integer-3280..3280 once; nonnegative3281.',
693:'Multiples oflcm(8,11)=88 in(100,300) are176,264.',
569:'2^12*5^8=16*10^8, ten digits.',
454:'Digit sum3 withleading2 has only one remainingunit; nextplacement after2010 is2100.',
729:'The sum is identically10, remainder3.',
577:'Plane crossings inclusion-exclusion150+324+375-gcd(150,324)-gcd(324,375)-gcd(375,150)+gcd(all)=768.',
570:'Legendre f(m); increasing at each multiple5. f(7975)=1991, giving1595 positive attained values and1991-1595=396 omitted.',
676:'Carmichael1000 exponent100; pow(3,27,100)=87; pow(3,87,1000)=387.',
610:'720 distinct three-digit blocks including leading0; digits appear72 times in eachposition, total45*72*111/999=360.',
406:'Polynomial moduloa is57;456=8*57, gcd=57 includinga=0.',
273:'Largest multiple12 below500 is492.',
811:'gcd of720/k for1<=k<=6 equals12.',
394:'Euclidean gcd1407,903=21.',
520:'2^3=1mod7, exponent19 gives2.',
128:'Distinct divisor pair2,4 gives8, and all smaller possible products divide36.',
207:'(2+1)(1+1)=6 divisors, one ordered pair per divisor.',
320:'floor(999/13)*13=988.',
789:'Subtract gives83²;83 does not divide83^9+1, gcd1.',
202:'-1111=-1116+5.',
645:'Powers16,32,64 are the only two-digit powers2.',
447:'Cycle enumeration onfinite1..50; multiples3 never reach16 and other residues eventually do;16.',
300:'floor236/5+floor236/25+floor236/125=47+9+1=57.',
779:'Divisor patterns14=14 or7*2; min(2^13,2^6*3)=192.',
646:'Farey neighbors5/9,4/7; minimal denominator16, numerator9, difference7.',
542:'214-floor(sqrt214)=200 and214 is nonsquare.'},
'counting_and_probability':{
692:'Two colors opposite:2*5*6*8=480.',552:'Six labeled choices of two named guides, exclude bothconstantassignments:2^6-2=62.',
298:'C(14,5)=2002.',400:'Assign three distinct pair-intersection elements210ways, remaining4 choose none/A/B/C:210*4^4 mod1000=760.',
571:'Indistinguishable copies within titles,C(7,3)=35.',586:'C(6,4)=15.',
591:'Ordered favorable card pairs1*3+12*4=51 of52*51:1/52.',192:'Complement3 allsame of27 independent fruit triples:8/9.',
156:'C(7,3)*(2sqrt3)^4=35*144=5040.',723:'Five nonzero oddchoices per digit:125.',621:'24*6=144.',
415:'Sum overktiles C(6,k-1)*(3^k-3*2^k+3), k1..7, is8106; remainder106.',
187:'5^4-3^4=544.',248:'C(10,4)-C(6,4)=195.',175:'Row indexing confirmed by examples;2^6-2=62.',
240:'3*C(4,2)*4=72.',707:'2 choicespositive2exponent,2 choices3exponent,3 choices7exponent:12.',
311:'EXCLUDE: nearly verbatim sentence and digit-list template of exposed math-train-counting_and_probability-274; only multiset/length changed. Conservative known exposed template-family exclusion, not an arbitrary shared-algorithm exclusion.',
53:'Squares8²..15² count8.',618:'Two-digit integers10..63 favorable54 of90=3/5.',
615:'Four pairs including1 and(2,4),5 of10=1/2.',734:'Nine terms with6 sqrtx and3(5/x):C(9,3)*125=10500.',
581:'Five equally likely redfaces, four have redreverse:4/5.',178:'Unordered partitions4:4;3+1;2+2;2+1+1.',
344:'Condition(r-b)²=r+b=t<=1991; max squaret44², r=44*45/2=990.',
118:'Mean1..8=4.5; exact scalar accepts4.5 and9/2, no unitconversion.',483:'(n+1)!=720 impliesn5.',
464:'Equal posts are subsetselection:C(16,5)-C(9,5)=4242.',
316:'Independent wordselection probabilities1/6*2/5*1/2=1/30.',
387:'Remove largestcube maintainsvalidity; insert in3locations for eachn>=3;2*3^6 mod1000=458.',
124:'Prime dice sums2,3,5,7,11 have1+2+4+6+2=15 outcomes of36=5/12.',
641:'Oddunits5choices,hundreds8,tens8 =>320.',466:'Lexicographic permutationblocks of6;15th is3214.'},
'intermediate_algebra':{
1120:'Horizontal asymptote iff numerator degree<=5; examplex^5 attains5.',
869:'2001=3*23*29; distinctfactors minimize two smallerfactors1,3 giving667+3+1=671.',
1284:'Minoflines peaks where .5x+1=-.75x+7 atx24/5,value17/5; thirdline above. Public problem needs no solution-onlydiagram.',
1055:'Cauchy reciprocals>=9/(x+y+z)=9, equalatthirds.',
20:'Partialfraction identity1/(n-1)-1/n+(n-1)/(n²+n+1)-(n-2)/(n²-n+1) telescopes to1. Polynomial identity checked independently.',
971:'Partialsum n²;term2008 is2008²-2007²=4015.',
795:'x=y givesf0=0; thenf(-1)=-1; substitutey±1 forcesf(x)=x ands2,n1.',
877:'t=x/y integer;2<(t-1)/(t+1)<5 forces-3<t<-1.5, hence-2.',
47:'Complete squares9(x+3)²-(y-5)²=1;vertexdistance2/3.',
19:'Substitutey=(4-x-z)/2 gives4-((x-2)²+(z-2)²)/2,max4.',
612:'EXCLUDE: problem explicitly asks allk; two values1,9. Existing scalar extraction took lastbox9 and cannot score complete set. No correction to task or scorer.',
1241:'Cauchy onthree summands withsum2b gives>=4/3, attaineda=-1,c=1,b=3. Valid even though naive squaring AM-QM fornegativeb is not.',
1257:'Vieta product=-27/3=-9.',91:'Signed integer factorpairs of100, minimum-1-100=-101.',
768:'Letq=x+4/x; sqrt(q+4)+sqrtq=6 yieldsq64/9; bothpositive roots of9x²-64x+36 satisfy, sum64/9.',
1181:'Centroid0 implies pairwise squaredside sum=3*250; righttriangle gives2h²=750, h²375.',
534:'EXCLUDE: integer-factor signs not normalized. Flipping both linearfactors preservesproduct but changes totalcoefficients30to22, so stated answer notunique.',
1078:'Polynomial remainder theoremf(1)=2.'}}

def write_reviews():
    rows=p.read(p.RUN/'selection/Public_Candidates.json');reviews=[]
    for row in rows:
        idx=row['original_dataset_row'];subject=row['subject']
        if idx not in NOTES[subject]:continue
        note=NOTES[subject][idx]
        reviews.append(dict(task_id=row['task_id'],include=not note.startswith('EXCLUDE'),
            reason=note if note.startswith('EXCLUDE') else 'Complete original dataset record; independent exact reference agrees; no known direct derivative.',
            independent_check=note,lineage_review=('Explicit exposed template match274' if subject=='counting_and_probability' and idx==311
                else 'No exact/number-masked inventory match or near-text flag; source contest identity unavailable. Same mathematical mechanism is retained, not evidence of original identity.'),
            natural_record=True,reviewer='Codex host mathematical review, zero model API',
            outcome_or_candidate_not_used=True,source_or_future_data_not_teacher_input=True))
    immutable(p.RUN/'selection/private/Host_Reviews.json',reviews)
    return reviews

if __name__=='__main__':
    write_reviews()
    import training_demand_panel as panel
    print(panel.freeze_panel())
