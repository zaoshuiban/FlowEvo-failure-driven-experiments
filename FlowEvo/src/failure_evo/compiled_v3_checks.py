"""Host-owned public checks; executable in a separate, networkless worker.

No Actor code, private answers, or scoring imports. Workbook semantics ignore
ZIP/core-property timestamps. This is a conservative admission policy, not an
oracle for task correctness or complete Excel feature equivalence.
"""
import copy
import datetime
import hashlib
import json
import math
import posixpath
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile

VERSION = 'compiled-v3-public-checks-1'
ERRORS = {'#NAME?', '#VALUE!', '#N/A', '#REF!', '#DIV/0!', '#NUM!', '#ERROR!', '#NULL!'}
CHECK_KEYS = {'id', 'sheet', 'cell', 'expected', 'atol', 'source'}


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class CheckContractError(ValueError):
    def __init__(self, code, path, rule):
        self.detail = {'status': code, 'path': path, 'rule': rule}
        super().__init__(canonical(self.detail))


def normalize_checks(checks, instruction):
    if not isinstance(checks, list) or len(checks) > 32:
        raise CheckContractError('PUBLIC_CHECK_SCHEMA', '/public_checks', 'list of at most 32 value checks')
    ids=set(); result=[]
    for i, x in enumerate(checks):
        p=f'/public_checks/{i}'
        if not isinstance(x, dict) or set(x)!=CHECK_KEYS:
            raise CheckContractError('PUBLIC_CHECK_SCHEMA', p, 'exact keys '+','.join(sorted(CHECK_KEYS)))
        if not all(isinstance(x[k], str) and x[k] for k in ['id','sheet','cell']) or x['id'] in ids:
            raise CheckContractError('PUBLIC_CHECK_SCHEMA', p, 'unique id and nonempty sheet/cell')
        if not re.fullmatch(r'[A-Z]{1,3}[1-9][0-9]{0,6}', x['cell']):
            raise CheckContractError('PUBLIC_CHECK_SCHEMA', p+'/cell', 'one uppercase A1 coordinate')
        e=x['expected'];tol=x['atol']
        if type(e) not in (str,int,float,bool,type(None)) or (type(e) is float and not math.isfinite(e)):
            raise CheckContractError('PUBLIC_CHECK_SCHEMA', p+'/expected', 'finite JSON scalar')
        if type(tol) not in (int,float) or not math.isfinite(tol) or tol<0 or (type(e) not in (int,float) and tol!=0):
            raise CheckContractError('PUBLIC_CHECK_SCHEMA', p+'/atol', 'finite nonnegative tolerance; zero for nonnumeric values')
        src=x['source']
        if not isinstance(src,dict):raise CheckContractError('PUBLIC_CHECK_SOURCE',p+'/source','object')
        if src.get('kind')=='task_quote':
            if set(src)!={'kind','quote'} or not isinstance(src['quote'],str) or not src['quote'] or src['quote'] not in instruction:
                raise CheckContractError('PUBLIC_CHECK_SOURCE',p+'/source','exact nonempty quotation from public instruction')
        elif src.get('kind')=='input_cell':
            if set(src)!={'kind','sheet','cell'} or not all(isinstance(src[k],str) and src[k] for k in ['sheet','cell']):
                raise CheckContractError('PUBLIC_CHECK_SOURCE',p+'/source','input sheet/cell whose literal value equals expected')
        else:raise CheckContractError('PUBLIC_CHECK_SOURCE',p+'/source','task_quote or input_cell; no private/derived oracle')
        ids.add(x['id']); result.append(copy.deepcopy(x))
    return sorted(result,key=lambda x:x['id'])


class PublicCheckLock:
    def __init__(self, instruction):
        self.instruction=instruction;self.value=None

    def accept(self, checks):
        new=normalize_checks(checks,self.instruction)
        if self.value is not None and new!=self.value:
            raise CheckContractError('CHECK_TAMPERING','/public_checks',
                'locked targets/expected/tolerance/provenance cannot be removed, replaced or expanded during repair')
        if self.value is None:self.value=new
        return copy.deepcopy(self.value)


def atom(value):
    if isinstance(value,(datetime.datetime,datetime.date,datetime.time)):
        return {'type':type(value).__name__,'iso':value.isoformat()}
    if isinstance(value,datetime.timedelta):return {'seconds':value.total_seconds()}
    if type(value) in (str,int,float,bool,type(None)):
        if type(value) is float and not math.isfinite(value):return {'nonfinite':repr(value)}
        return value
    if hasattr(value,'__dict__'):
        return {'type':type(value).__name__,'fields':{k:atom(v) for k,v in sorted(vars(value).items()) if not k.startswith('_')}}
    raise ValueError('UNSUPPORTED_CELL_VALUE:'+type(value).__name__)


def xml(obj):
    if obj is None:return None
    # Serialize effective style values, never workbook-specific style indices.
    tree=obj.to_tree()
    return ET.canonicalize(ET.tostring(tree,encoding='unicode'))


def load(path, data_only=False):
    import openpyxl
    with zipfile.ZipFile(path) as z:
        if sum(x.file_size for x in z.infolist())>128*1024*1024:raise ValueError('WORKBOOK_EXPANSION_LIMIT')
    w=openpyxl.load_workbook(path,data_only=data_only,keep_links=False)
    if sum(len(s._cells) for s in w)>250000:
        w.close();raise ValueError('WORKBOOK_CELL_LIMIT')
    return w


def semantic(w):
    sheets={}; formulas={}
    for s in w:
        data={};styles={}; occupied=[]
        for (r,c),cell in sorted(s._cells.items()):
            if cell.value is not None:
                occupied.append((r,c));data[cell.coordinate]={'value':atom(cell.value),'type':cell.data_type}
                if cell.data_type=='f':formulas[s.title+'!'+cell.coordinate]=atom(cell.value)
            if cell.has_style:
                styles[cell.coordinate]={k:xml(getattr(cell,k)) for k in ['font','fill','border','alignment','protection']}
                styles[cell.coordinate]['number_format']=cell.number_format
        cf=[]
        for ranges,rules in s.conditional_formatting._cf_rules.items():
            values=[]
            for rule in rules:
                r=copy.copy(rule)
                if r.dxf is None and r.dxfId is not None:
                    r.dxf=copy.copy(w._differential_styles.styles[r.dxfId])
                r.dxfId=None;values.append(xml(r))
            cf.append({'range':str(ranges.sqref),'rules':values})
        dims={}
        for kind,items in [('rows',s.row_dimensions),('columns',s.column_dimensions)]:
            dims[kind]={}
            for key,d in items.items():
                attrs=dict(d);attrs.pop('s',None);attrs.pop('style',None)
                # Ignore loader-created default dimensions.
                if len(attrs)>1 or d.has_style:
                    dims[kind][str(key)]={'attributes':attrs,'style':{k:xml(getattr(d,k)) for k in ['font','fill','border','alignment','protection']} if d.has_style else None,
                                         'number_format':d.number_format if d.has_style else None}
        structure={'bounds':[min(r for r,c in occupied),min(c for r,c in occupied),max(r for r,c in occupied),max(c for r,c in occupied)] if occupied else None,
            'merged':sorted(str(x) for x in s.merged_cells.ranges),'state':s.sheet_state,
            'conditional_formatting':sorted(cf,key=lambda x:x['range']), 'validations':xml(s.data_validations),
            'dimensions':dims,'freeze_panes':str(s.freeze_panes) if s.freeze_panes else None,
            'auto_filter':xml(s.auto_filter),'tables':{n:xml(s._tables[n]) for n in s._tables}}
        sheets[s.title]={'structure':structure,'data':data,'styles':styles}
    return {'sheetnames':w.sheetnames,'sheets':sheets},formulas


def semantic_diff(before,after):
    a,af=semantic(before);b,bf=semantic(after)
    counts={'structure':int(a['sheetnames']!=b['sheetnames']),'data':0,'styles':0};examples=[]
    for name in sorted(set(a['sheets'])|set(b['sheets'])):
        x=a['sheets'].get(name,{});y=b['sheets'].get(name,{})
        if x.get('structure')!=y.get('structure'):counts['structure']+=1
        for layer in ['data','styles']:
            left=x.get(layer,{});right=y.get(layer,{})
            for cell in sorted(set(left)|set(right)):
                if left.get(cell)!=right.get(cell):
                    counts[layer]+=1
                    if len(examples)<32:examples.append({'sheet':name,'cell':cell,'layer':layer})
    return {'changed':any(counts.values()),'counts':counts,'examples':examples,
            'input_semantic_sha256':fingerprint(a),'output_semantic_sha256':fingerprint(b),
            'changed_formulas':[k for k,v in bf.items() if af.get(k)!=v]},af,bf


def has_substantive_change(input_xlsx,output_xlsx):
    a=load(input_xlsx);b=load(output_xlsx)
    try:return semantic_diff(a,b)[0]['changed']
    finally:a.close();b.close()


def cached_values(w):
    return {s.title+'!'+c.coordinate:atom(c.value) for s in w for c in s._cells.values() if c.value is not None}


def explicit_empty_string_caches(path):
    """A typed OOXML string cache is a result, not an absent numeric cache.

    openpyxl maps both to None. Only the recalculated XML can disambiguate.
    No formula evaluation/guessing or actor-provided allow-blank flag is used.
    """
    ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    rid='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
    found=set()
    with zipfile.ZipFile(path) as z:
        rels={x.get('Id'):x.get('Target') for x in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        for sheet in ET.fromstring(z.read('xl/workbook.xml')).findall('x:sheets/x:sheet',ns):
            target=rels[sheet.get(rid)]
            name=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
            for cell in ET.fromstring(z.read(name)).findall('.//x:c',ns):
                v=cell.find('x:v',ns)
                if cell.get('t')=='str' and v is not None and (v.text is None or v.text==''):
                    found.add(sheet.get('name')+'!'+cell.get('r'))
    return found


def matches(actual,expected,tolerance):
    if type(expected) in (int,float):
        return type(actual) in (int,float) and math.isfinite(actual) and abs(actual-expected)<=tolerance
    return type(actual)==type(expected) and actual==expected


def recalc(path,dest,profile):
    dest.mkdir(parents=True,exist_ok=True)
    p=subprocess.run(['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','xlsx',
                      '--outdir',str(dest),str(path)],capture_output=True,timeout=40)
    output=dest/path.name
    if p.returncode or not output.is_file():raise RuntimeError('RECALC_FAILED:'+p.stderr.decode(errors='replace')[-1000:])
    return output


def inspect_workbooks(original,candidate,checks,instruction,workspace):
    original=Path(original);candidate=Path(candidate);workspace=Path(workspace)
    checks=normalize_checks(checks,instruction);a=load(original);b=load(candidate)
    issues=[]
    try:
        for check in checks:
            src=check['source']
            if src['kind']=='input_cell':
                try:v=atom(a[src['sheet']][src['cell']].value)
                except (KeyError,ValueError):v={'missing':True}
                if not matches(v,check['expected'],0):
                    issues.append({'code':'PUBLIC_CHECK_SOURCE_MISMATCH','id':check['id'],'actual_public_input':v})
        diff,af,bf=semantic_diff(a,b)
    finally:a.close();b.close()
    if not diff['changed']:issues.append({'code':'NO_SUBSTANTIVE_CHANGE','detail':'Values, formulas, styles and covered structure equal original; implement the task, not a copy/resave.'})
    if af or bf:
        # Compare both freshly recalculated workbooks; preexisting errors are
        # not relabelled new just because the original cache was absent.
        ap=recalc(original,workspace/'recalc_original',Path('/tmp/lo'))
        bp=recalc(candidate,workspace/'recalc_candidate',Path('/tmp/lo'))
    else:ap,bp=original,candidate
    ac=load(ap,True);bc=load(bp,True)
    try:
        av=cached_values(ac);bv=cached_values(bc)
        empty_strings=explicit_empty_string_caches(bp)
        for key in empty_strings:bv[key]=''
        for key,value in bv.items():
            if isinstance(value,str) and value in ERRORS and av.get(key)!=value:
                issues.append({'code':'NEW_EXCEL_ERROR','cell':key,'actual':value,'input_cached':av.get(key)})
        for key in diff['changed_formulas']:
            if bv.get(key) is None:issues.append({'code':'NEW_FORMULA_EMPTY_CACHE','cell':key,'actual':None})
        for c in checks:
            present=c['sheet'] in bc.sheetnames
            key=c['sheet']+'!'+c['cell']
            actual=('' if key in empty_strings else atom(bc[c['sheet']][c['cell']].value)) if present else {'missing_sheet':True}
            if not matches(actual,c['expected'],c['atol']):
                issues.append({'code':'PUBLIC_CHECK_FAIL','id':c['id'],'cell':c['sheet']+'!'+c['cell'],
                               'expected':c['expected'],'actual':actual,'atol':c['atol']})
    finally:ac.close();bc.close()
    return {'version':VERSION,'status':'PASS' if not issues else 'UNIVERSAL_CHECK_FAIL',
            'issues':issues[:128],'issue_count':len(issues),'issues_truncated':len(issues)>128,
            'semantic_diff':diff,'public_checks_sha256':fingerprint(checks),
            'explicit_empty_string_cache_count':len(empty_strings),
            'recalculated':bool(af or bf),'uses_private_reference':False}


def main():
    spec=json.loads(Path('/input/spec.json').read_text())
    try:result=inspect_workbooks('/input/original.xlsx','/input/candidate.xlsx',spec['checks'],spec['instruction'],Path('/workspace'))
    except Exception as exc:
        result={'version':VERSION,'status':'CHECKER_NOT_EVALUABLE','exception':type(exc).__name__,'detail':str(exc)[:2000]}
    Path('/workspace/Check_Result.json').write_text(canonical(result))


if __name__=='__main__':main()
