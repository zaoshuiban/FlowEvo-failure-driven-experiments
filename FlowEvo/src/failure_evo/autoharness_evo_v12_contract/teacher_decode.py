"""Lossless transport-envelope normalization only; never repair JSON or candidates."""
import hashlib,re
from .projection import decode,ProjectionError,MAX_BYTES
from .state import digest

REQUIRED=frozenset(('schema_version','parent_harness_sha','operators','mechanism_claim','evidence_refs','synthetic_tests','rank'))
OUTPUT_INSTRUCTION='仅输出原始纯 JSON {"candidates": [...]}，禁止输出 Markdown 代码围栏，候选数量 1 个时也必须放在 candidates 数组中。'

def decode_candidates(content,*,revision=False):
 if not isinstance(content,str) or len(content.encode('utf-8'))>MAX_BYTES:raise ProjectionError('TEACHER_CONTENT_TYPE_OR_SIZE')
 original=content;fence=False;wrapped=False
 # A single complete outer fence only. No prefixes, suffixes, unmatched fences or language guessing.
 match=re.fullmatch(r'\s*```(?:json)?[ \t]*\r?\n(?P<body>.*?)\r?\n```[ \t]*\s*',content,re.DOTALL|re.IGNORECASE)
 if match:content=match.group('body');fence=True
 value=decode(content)
 if isinstance(value,dict) and 'candidates' not in value and REQUIRED<=set(value):
  value={'candidates':[value]};wrapped=True
 if not isinstance(value,dict) or set(value)!={'candidates'} or not isinstance(value['candidates'],list) or not 1<=len(value['candidates'])<=(1 if revision else 2):raise ValueError('TEACHER_CANDIDATE_PACKAGE')
 candidates=value['candidates']
 if any(not isinstance(c,dict) for c in candidates):raise ValueError('CANDIDATE_OBJECT')
 ranks=[c.get('rank') for c in candidates]
 if any(type(r)!=int for r in ranks) or len(set(ranks))!=len(ranks):raise ValueError('CANDIDATE_RANKS')
 audit={'raw_content_sha256':hashlib.sha256(original.encode()).hexdigest(),'normalized_package_sha256':digest(value),'outer_fence_removed':fence,'single_object_wrapped':wrapped,'candidate_count':len(candidates),'candidate_field_values_changed':False}
 return candidates,audit
