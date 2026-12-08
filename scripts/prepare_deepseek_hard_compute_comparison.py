"""Bounded natural-task calibration panel; no model calls or Future payload access."""
from pathlib import Path
from html.parser import HTMLParser
import argparse
import ast
import csv
import difflib
import hashlib
import json
import re
import sys

REPO = Path(__file__).resolve().parents[1]
RUN = REPO / 'runs/deepseek_hard_compute_comparison_20261201'
PREP = RUN / 'preparation'
sys.path[:0] = [str(REPO/'FlowEvo/src'), str(REPO/'runs/taco_function_acquisition_20261120/preparation/python_deps')]
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable


def read(p): return json.loads(Path(p).read_text())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


AIME_REVIEW = {
    1: ('number_theory', 'Digit/square compatibility across bases; exact count and minimum-base search.'),
    2: ('number_theory_with_algebra', 'Thirteen-root product reduced to exact recurrence/resultant and modulus.'),
    4: ('counting', 'Enumerate constrained nonnegative triples and symmetric cubic expression.'),
    7: ('number_theory', 'Four-digit search with four independent digit-replacement congruences.'),
    9: ('number_theory', 'Least-multiple recurrence across 1000 powers; count equality events.'),
    10: ('counting', 'Count constrained length144 walks visiting all ordered clock-hand states once.'),
    13: ('number_theory_with_algebra', 'Classify powers satisfying integrality and final-digit conditions.'),
    16: ('counting', 'Count subsets with exactly one adjacent pair, not at least one.'),
    17: ('counting', 'Count size16 pairwise-intersecting families of distinct subsets of a5-element set.'),
    18: ('number_theory', 'Exact floor sum over2023 terms and constrained integer parameter.'),
    19: ('counting', 'Residue-constrained2x6 arrangements then divisors of the complete count.'),
    20: ('counting', 'Classify integer coefficient triples with exactly one additional integer preimage.'),
    24: ('number_theory', 'Simultaneous distinct-remainder constraints for integers below1000.'),
    25: ('counting', 'Enumerate colorings under rectangle constraints on a regular12-gon.'),
    26: ('probability', 'Optimal policy and exact expected reward across remaining-card states.'),
    31: ('number_theory', 'Stamp coverage/minimum-cardinality constraints and search over denominations.'),
    32: ('number_theory', 'Reduce9999 possible fractions, deduplicate numerators, take final modulus.'),
    33: ('counting', 'Exact coefficient extraction via bounded integer-combination counting.'),
}
EULER_ROLES = {
    109:'Darts checkout enumeration with final-double and unordered preliminary throws.',
    113:'Count100-digit monotone sequences with overlap/leading-zero correction.',
    117:'Length50 mixed-tile recurrence with exact large integer output.',
    121:'Exact probability distribution over15 changing-probability draws then prize conversion.',
    145:'Digit/carry classification for reverse-addition up to10^9.',
    164:'Digit DP with overlapping three-digit sum constraints at length20.',
    169:'Count bounded-multiplicity binary-power representations of10^25.',
    172:'Eighteen-digit multiplicity count with per-digit cap and leading-zero exclusion.',
    178:'Pandigital step-number DP up to40 digits.',
    191:'Thirty-day finite-state sequence count with absence/late constraints.',
    215:'Crack-mask compatibility and transfer counting for32x10 walls.',
    225:'Tribonacci modular-state cycle verification and124th qualifying odd integer.',
    250:'250250-element subset-sum residue DP modulo250 and10^16.',
    265:'Cyclic binary-window uniqueness and sum of canonical encodings.',
    301:'XOR/Nim condition counting through2^30.',
    345:'Exact15x15 maximum-weight assignment.',
    173:'Enumerate nested square laminae under one-million tile bound.',
    174:'Classify tile counts by number of lamina representations.',
    203:'Deduplicate Pascal coefficients and verify prime-square divisibility.',
}


class PlainHTML(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.parts=[]; self.images=[]
    def handle_starttag(self, tag, attrs):
        if tag in ('p','div','tr','br','li'): self.parts.append('\n')
        if tag in ('td','th'): self.parts.append('\t')
        if tag=='sup': self.parts.append('^(')
        if tag=='sub': self.parts.append('_(')
        if tag=='img': self.images.append(dict(attrs).get('src'))
    def handle_endtag(self, tag):
        if tag in ('p','div','tr','li'): self.parts.append('\n')
        if tag in ('sup','sub'): self.parts.append(')')
    def handle_data(self, data): self.parts.append(data)
    def text(self): return re.sub(r'\n[ \t]*\n(?:[ \t]*\n)+','\n\n',''.join(self.parts)).strip()


def prepare():
    if (RUN/'Tasks.json').exists():
        return dict(status='ALREADY_PREPARED',tasks=len(read(RUN/'Tasks.json')))
    import pyarrow.parquet as pq
    rules=read(RUN/'Selection_Rules.json');queue=read(PREP/'AIME_Review_Queue.json')
    exposure=read(PREP/'AIME_Exposure_Check.json');exp={x['index']:x for x in exposure['reviewed']}
    references=pq.read_table(PREP/'AI-MO_aimo-validation-aime.parquet').to_pylist()+pq.read_table(PREP/'HuggingFaceH4_aime_2024.parquet').to_pylist()
    def norm(s): return re.sub(r'\s+','',s).replace('$','').replace('\\','')
    tasks=[];scores={};review=[]
    for i,row in enumerate(queue[:60]):
        decision='INCLUDE' if i in AIME_REVIEW else ('OUTSIDE_TOPIC_OR_IMAGE_DEPENDENT' if i!=8 else 'LOW_COMPUTATION_BINARY_DECOMPOSITION')
        if exp[i]['excluded_reason']: decision=exp[i]['excluded_reason']
        record=dict(review_index=i,source_id=row['ID'],decision=decision,
                    selection_basis='Codex-assisted public-structure review, before any model results')
        review.append(record)
        if decision!='INCLUDE': continue
        ref=max(references,key=lambda x:difflib.SequenceMatcher(None,norm(row['Question']),norm(x['problem'])).ratio())
        ratio=difflib.SequenceMatcher(None,norm(row['Question']),norm(ref['problem'])).ratio()
        expected_url='https://artofproblemsolving.com/wiki/index.php/'+row['ID'].replace('-','_AIME_',1).replace('-','_Problems/Problem_')
        assert ref['url']==expected_url and ratio>=.7
        answer=str(int(row['Answer'])); assert answer==str(int(ref['answer'])) and 0<=int(answer)<=999
        tid='aime-'+row['ID'];subject,role=AIME_REVIEW[i]
        original=row['Question']
        # Clock image is illustrative; all12 positions and moves are explicitly specified.
        # Keep original text intact, including its Asymptote source, in both models' wires.
        task=dict(task_id=tid,source='AIME',source_id=row['ID'],year=int(row['Year']),part=row['Part'],
                  problem_number=int(row['Problem Number']),problem=original,source_url=ref['url'],
                  family_id='AIME/'+row['ID'],subject=subject,computational_demand=role,
                  statement_sha256=hashlib.sha256(original.encode()).hexdigest(),
                  natural_original=True,constructed_variant=False,
                  exposure_status='NO_MATCH_IN_CHECKED_HISTORY_OR_280_POOL_METADATA',pretraining_exposure='UNKNOWN')
        tasks.append(task)
        scores[tid]=dict(answer=answer,reference_type='Two public dataset releases with matching original URL and integer answer; not independent solution lineages',
                        primary='gneubig/aime-1983-2024',corroboration_url=ref['url'],text_similarity=ratio,
                        corroboration_record_sha256=fingerprint(ref),solution=ref['solution'])
    assert len(tasks)==18
    er=read(PREP/'Euler_Reference_Execution.json');execution={x['problem']:x for x in er}
    euler=[]
    for n in rules['euler_queue']:
        status=execution[n]['status']
        if status!='PASS' or len(euler)>=18: continue
        folder=PREP/'euler';html=(folder/f'problem_{n}.html').read_text()
        parser=PlainHTML();parser.feed(html);problem=parser.text()
        assert n in EULER_ROLES and problem and '<img' not in problem
        answer=execution[n]['reference_answer']; assert re.fullmatch(r'\d+',answer)
        tid=f'euler-{n}'
        family='square_laminae' if n in (173,174) else f'euler_{n}'
        task=dict(task_id=tid,source='ProjectEuler',source_id=n,problem=problem,
                  source_url=f'https://projecteuler.net/problem={n}',family_id=family,
                  subject='computational_counting_or_number_theory',computational_demand=EULER_ROLES[n],
                  statement_sha256=hashlib.sha256(problem.encode()).hexdigest(),
                  natural_original=True,constructed_variant=False,
                  image_projection='Illustrations omitted; all mathematical definitions and numerical tables retained in text.',
                  original_images=parser.images,original_html_sha256=sha(folder/f'problem_{n}.html'),
                  exposure_status='No ProjectEuler task source in prior experiment manifests; pretraining unknown',pretraining_exposure='UNKNOWN')
        euler.append(task)
        scores[tid]=dict(answer=str(int(answer)),reference_type='Executed pinned public reference implementation; agrees with same authors published Answers.txt; not independent algorithms',
                        source_commit=read(PREP/'Euler_Reference_Commit.json')['sha'],
                        implementation_path=str((folder/f'p{n:03}.py').relative_to(REPO)),
                        implementation_sha256=sha(folder/f'p{n:03}.py'),execution=execution[n])
    assert len(euler)==18
    # Fixed alternating source strata, preserving their preselected order within each.
    tasks=[x for pair in zip(tasks,euler) for x in pair]
    assert len(tasks)==36 and len({x['statement_sha256'] for x in tasks})==36
    immutable(RUN/'Tasks.json',tasks)
    immutable(RUN/'private/Scoring.json',scores)
    immutable(RUN/'Task_Manifest.json',[{k:v for k,v in x.items() if k!='problem'} for x in tasks])
    immutable(RUN/'AIME_Public_Structure_Review.json',dict(full_statements_reviewed=60,review=review,
              selected=18,selection_by='Codex-assisted; not online Agent autonomous selection',model_calls=0))
    schedule=[]
    for i,t in enumerate(tasks):
        for g in (['flash','pro'] if i%2==0 else ['pro','flash']):
            schedule.append(dict(sequence=len(schedule),task_index=i,task_id=t['task_id'],group=g,
                                 request_id=RUN.name+'/'+t['task_id']+'/'+g+'/s0'))
    immutable(RUN/'Schedule.json',schedule)
    return dict(tasks=len(tasks),aime=18,euler=18,episodes=len(schedule),families=len({x['family_id'] for x in tasks}),model_requests=0)


if __name__=='__main__': print(canonical(prepare()))
