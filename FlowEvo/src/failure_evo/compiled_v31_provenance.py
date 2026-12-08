"""Pre-lock public provenance: deterministic conservative subset, no execution.
Unsupported or ambiguous checks remain soft; only verified checks persist.
"""
import copy
from decimal import Decimal,InvalidOperation
import json
import posixpath
import re
import xml.etree.ElementTree as E
import zipfile
from . import compiled_v3_checks as base

SPACE=lambda s:' '.join(s.split())
CELL=r'\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6}'
REF=CELL+r'(?::'+CELL+r')?'
NUMBER=r'[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][+-]?\d+)?%?'
ATOM=rf'(?:{NUMBER}|"[^"\n]+"|\x27[^\x27\n]+\x27|true|false)'
ASSIGN=re.compile(rf'^(?:the value in (?:cell )?|cell )?({REF})\s*(?:should automatically update to|should update to|must equal|must be|should be|equals|is|=)\s*({ATOM})[.!]?$',re.I)
NS={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def scalar(v):
    if type(v) is bool or v is None or isinstance(v,str):return v
    if type(v) in (int,float):
        d=Decimal(str(v))
        if not d.is_finite():raise ValueError('NONFINITE')
        return int(d) if d==d.to_integral_value() else float(d)
    raise ValueError('UNSUPPORTED_SCALAR')


def same(a,b):
    if type(a) in (int,float) and type(b) in (int,float):return Decimal(str(a))==Decimal(str(b))
    return type(a)==type(b) and a==b


def literal(s):
    if s[:1] in ('"',"'"):return s[1:-1]
    if s.lower() in ('true','false'):return s.lower()=='true'
    d=Decimal(s.rstrip('%').replace(',',''))/(100 if s.endswith('%') else 1)
    return scalar(float(d)) if d!=d.to_integral_value() else int(d)


def position(s):
    m=re.fullmatch(r'([A-Z]{1,3})([1-9][0-9]{0,6})',s.replace('$','').upper())
    if not m:raise ValueError('INVALID_CELL')
    col=0
    for c in m[1]:col=col*26+ord(c)-64
    row=int(m[2])
    if col>16384 or row>1048576:raise ValueError('INVALID_CELL')
    return row,col


def in_ref(cell,ref):
    r,c=position(cell);parts=ref.split(':');lo=position(parts[0]);hi=position(parts[-1])
    return lo[0]<=r<=hi[0] and lo[1]<=c<=hi[1]


def input_snapshot(path):
    """Read only literal OOXML scalars; formulas/date styles are not trusted caches."""
    result={}
    with zipfile.ZipFile(path) as z:
        if sum(x.file_size for x in z.infolist())>128*1024*1024:raise ValueError('INPUT_ZIP_LIMIT')
        strings=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            strings=[''.join(x.itertext()) for x in E.fromstring(z.read('xl/sharedStrings.xml'))]
        style=E.fromstring(z.read('xl/styles.xml'));formats={int(x.get('numFmtId')):x.get('formatCode','') for x in style.findall('x:numFmts/x:numFmt',NS)}
        xf=[int(x.get('numFmtId','0')) for x in style.findall('x:cellXfs/x:xf',NS)]
        rels={x.get('Id'):x.get('Target') for x in E.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        rid='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
        for sheet in E.fromstring(z.read('xl/workbook.xml')).findall('x:sheets/x:sheet',NS):
            target=rels[sheet.get(rid)];name=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
            cells={};result[sheet.get('name')]=cells
            for cell in E.fromstring(z.read(name)).findall('.//x:c',NS):
                ref=cell.get('r');typ=cell.get('t','n');value=cell.find('x:v',NS)
                fmt=xf[int(cell.get('s','0'))] if xf else 0
                unsupported=cell.find('x:f',NS) is not None or typ in ('e','d') or fmt in set(range(14,23))|{45,46,47} or bool(re.search('[ymdhis]',formats.get(fmt,''),re.I))
                try:
                    if unsupported:raise ValueError('FORMULA_DATE_OR_ERROR')
                    if typ=='inlineStr':v=''.join(cell.find('x:is',NS).itertext())
                    elif value is None or value.text is None:v=None
                    elif typ=='s':v=strings[int(value.text)]
                    elif typ=='b':v=value.text=='1'
                    elif typ=='str':v=value.text
                    else:v=scalar(float(value.text))
                    cells[ref]={'verified_literal':True,'value':v}
                except (ValueError,TypeError,AttributeError,IndexError):cells[ref]={'verified_literal':False}
    return result


def verify_check(check,instruction,snapshot):
    c=copy.deepcopy(check)
    try:
        src=c['source']
        # Reuse exact scalar/check shape rules, but provenance failures are soft.
        candidate_instruction=src.get('quote','') if src.get('kind')=='task_quote' else instruction
        c=base.normalize_checks([c],candidate_instruction)[0]
        position(c['cell']);c['expected']=scalar(c['expected'])
        if c['sheet'] not in snapshot:raise ValueError('TARGET_SHEET_UNVERIFIED')
        if c['atol']!=0:raise ValueError('TOLERANCE_NOT_EXPLICITLY_VERIFIED')
        if src['kind']=='input_cell':
            position(src['cell']);entry=snapshot.get(src['sheet'],{}).get(src['cell'])
            if not entry or not entry.get('verified_literal') or not same(c['expected'],entry['value']):
                return None,{'code':'UNVERIFIED_CHECK_PROVENANCE','id':c['id'],'observed_public_input':entry,'expected':c['expected']}
            if src['sheet']!=c['sheet'] or src['cell']!=c['cell']:raise ValueError('INPUT_TARGET_MAPPING_NOT_EXPLICIT')
        else:
            quote=SPACE(src['quote']);normalized=SPACE(instruction)
            if not quote or quote not in normalized:raise ValueError('QUOTE_NOT_SUBSTRING')
            refs=re.findall(REF,quote)
            if refs and not any(in_ref(c['cell'],ref) for ref in refs):
                return None,{'code':'TARGET_QUOTE_COORD_MISMATCH','id':c['id'],'quoted_refs':refs,'target':c['cell']}
            # Strict direct assignment grammar. Mere membership in a bag of
            # numbers or several coordinates does NOT establish a relation.
            m=ASSIGN.fullmatch(quote)
            if not m or len(refs)!=1:raise ValueError('AMBIGUOUS_QUOTE_BINDING')
            if len(snapshot)!=1:raise ValueError('QUOTE_SHEET_AMBIGUOUS')
            if not same(c['expected'],literal(m[2])):raise ValueError('QUOTE_SCALAR_MISMATCH')
            if not in_ref(c['cell'],m[1]):raise ValueError('TARGET_QUOTE_COORD_MISMATCH')
            # Restore actual original whitespace for unchanged Layer-A parser.
            pattern=r'\s+'.join(re.escape(x) for x in quote.split())
            c['source']['quote']=re.search(pattern,instruction).group(0)
        return c,None
    except (KeyError,TypeError,ValueError,InvalidOperation,base.CheckContractError) as e:
        return None,{'code':'UNVERIFIED_CHECK_PROVENANCE','id':c.get('id') if isinstance(c,dict) else None,'reason':str(e)}


class VerifiedCheckLock:
    def __init__(self,instruction,snapshot):
        self.instruction=instruction;self.snapshot=snapshot;self.value=[];self.soft=[];self.history=[]

    def accept(self,items):
        if not isinstance(items,list) or len(items)>32:raise base.CheckContractError('PUBLIC_CHECK_SCHEMA','/public_checks','list at most32')
        hard=[];soft=[];seen=set()
        for c in items:
            good,why=verify_check(c,self.instruction,self.snapshot)
            ident=c.get('id') if isinstance(c,dict) else None
            if ident in seen:raise base.CheckContractError('PUBLIC_CHECK_SCHEMA','/public_checks','unique check ids')
            seen.add(ident)
            if good:hard.append(good)
            else:soft.append({'tier':'SOFT_DIAGNOSTIC',**why,'blocking':False})
        incoming={c['id']:c for c in hard}
        for old in self.value:
            if incoming.get(old['id'])!=old:
                raise base.CheckContractError('CHECK_TAMPERING','/public_checks','already verified check removed/replaced/relaxed')
        self.value=sorted(hard,key=lambda x:x['id']);self.soft=soft
        self.history.append({'verified_locked_checks':copy.deepcopy(self.value),'soft_diagnostics':copy.deepcopy(soft)})
        return copy.deepcopy(self.value)
