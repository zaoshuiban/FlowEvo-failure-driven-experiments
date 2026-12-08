"""Public synthetic counterfactuals and an independent artifact oracle.

No benchmark golden workbook, Gate text or candidate output defines expected
values. Test cases are frozen before generation. The oracle runs on the host;
only a single public fixture and the candidate go into an offline Worker.
"""
import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'FlowEvo/src'))
from failure_evo.spreadsheet_domain import canonical, digest, DockerPool

VERSION = 'w2-public-fixtures-oracle-v1'
FORMULA = 'formula_recalc_public_checks'
BINDING = 'explicit_binding_layout_guard'


def read(p):
    return json.loads(Path(p).read_text())


def save(p, value):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def cells(path, cache=False):
    import openpyxl
    import zipfile
    if Path(path).stat().st_size>16*1024*1024:
        raise ValueError('ORACLE_ARTIFACT_SIZE_LIMIT')
    with zipfile.ZipFile(path) as archive:
        if sum(x.file_size for x in archive.infolist())>64*1024*1024:
            raise ValueError('ORACLE_EXPANSION_LIMIT')
    wb = openpyxl.load_workbook(path, data_only=cache)
    result = {}
    for ws in wb:
        if ws.max_row*ws.max_column>200000 or len(wb.sheetnames)>64:
            wb.close();raise ValueError('ORACLE_DIMENSION_LIMIT')
        result[ws.title] = {}
        for row in ws:
            for c in row:
                if c.value is not None:
                    v = c.value
                    if hasattr(v, '__dict__'):
                        v = {'class': type(v).__name__, 'attributes': vars(v)}
                    elif hasattr(v, 'isoformat'):
                        v = {'class': type(v).__name__, 'iso': v.isoformat()}
                    result[ws.title][c.coordinate] = {'value': v, 'type': c.data_type,
                                                      'format': c.number_format}
    wb.close()
    return result


def layout(path):
    """Independent binding oracle, including empty styled cells and merges.
    Compare semantic style objects, not workbook-local style index numbers.
    Formula LO roundtrips have a separate scoped preservation check.
    """
    import openpyxl
    w=openpyxl.load_workbook(path,data_only=False);out={}
    for s in w:
        styles={c.coordinate:tuple(str(getattr(c,k)) for k in
            ('font','fill','border','alignment','protection','number_format'))
            for row in s for c in row if c.has_style}
        out[s.title]={'styles':styles,'merged':sorted(str(x) for x in s.merged_cells.ranges),
            'rows':{str(i):(v.height,v.hidden,v.outlineLevel) for i,v in s.row_dimensions.items()},
            'cols':{str(i):(v.width,v.hidden,v.outlineLevel) for i,v in s.column_dimensions.items()}}
    w.close();return out


def make_fixtures(root):
    import openpyxl
    from openpyxl.worksheet.formula import ArrayFormula
    root = Path(root)
    if root.exists():
        raise FileExistsError(root)
    root.mkdir(parents=True)
    specs = []

    def add(skill, tid, variant, sheets, request, oracle, guards=(True,), mutation=None):
        folder = root / skill / tid / variant
        folder.mkdir(parents=True)
        wb = openpyxl.Workbook(); wb.remove(wb.active)
        for name, contents in sheets.items():
            ws = wb.create_sheet(name)
            for coordinate, value in contents.items():
                ws[coordinate] = value
        wb.save(folder / 'input.xlsx'); wb.close()
        req = {'workbook_path': '/workspace/input.xlsx',
               'output_path': '/workspace/checked.xlsx', **request}
        save(folder / 'Request.json', req)
        spec = dict(skill_id=skill, test_id=tid, variant=variant,
                    fixture=str(folder.relative_to(root)), input_sha256=digest(folder / 'input.xlsx'),
                    request_sha256=digest(folder / 'Request.json'), guards=list(guards),
                    oracle=oracle, mutation=mutation,
                    reference_source='Independent public fixture arithmetic/explicit cells; no candidate or benchmark gold')
        specs.append(spec)

    base = {'A1': 'amount', 'A2': 4, 'A3': 7, 'D1': 'result', 'D2': '=SUM(A2:A3)', 'F2': 'KEEP'}
    def freq(sheet='Data', target='D2', expected=11, **kwargs):
        return dict(operation='verify_formulas', targets=[{'sheet': sheet, 'range': target}],
                    assertions=[{'sheet': sheet, 'cell': target, 'kind': 'equals', 'expected': expected,
                                 'public_basis': 'Public fixture arithmetic or declared blank/error policy'}],
                    preserve_regions=[{'sheet': sheet, 'range': 'F2'}], formula_required=True,
                    remaining_requirements=['The Actor must still finish the whole task.'], **kwargs)
    def fexpect(sheet='Data', cell='D2', value=11, status='OK', **kwargs):
        return dict(status_on=status, cache_cells=[[sheet, cell, value]], formula_cells=[[sheet, cell]],
                    preserved_cells=[[sheet, 'F2']], **kwargs)
    add(FORMULA, 'normal_scalar_formula', 'base', {'Data': base}, freq(), fexpect())
    array = {'A1': 'id', 'B1': 'amount', 'A2': 1, 'B2': 40, 'A3': 2, 'B3': 9,
             'A4': 2, 'B4': 7, 'D3': '=IF(B3=MAX(IF($A$2:$A$4=A3,$B$2:$B$4)),B3,"")', 'F2': 'KEEP'}
    add(FORMULA, 'array_blank_pair', 'ordinary_string', {'Data': array}, freq(target='D3', expected=9),
        dict(status_on='DECLINE', status_off='OK', preserved_cells=[['Data', 'F2']],
             observed_error_or_blank=['Data', 'D3'], report_cells=[['Data', 'D3']]), (True, False))
    repaired = dict(array)
    repaired['D3'] = ArrayFormula(ref='D3', text=array['D3'])
    add(FORMULA, 'array_minimal_repair', 'array_metadata', {'Data': repaired}, freq(target='D3', expected=9),
        fexpect(cell='D3', value=9))
    legitimate = dict(base, D2='=IF(1=0,7,"")', D3='=NA()')
    req = freq(expected=None)
    req['targets'] = [{'sheet': 'Data', 'range': 'D2:D3'}]
    req['assertions'] = [{'sheet': 'Data', 'cell': 'D2', 'kind': 'blank_allowed', 'public_basis': 'Blank is allowed'},
                         {'sheet': 'Data', 'cell': 'D3', 'kind': 'equals', 'expected': '#N/A', 'public_basis': 'NA is expected'}]
    add(FORMULA, 'blank_error_legitimate', 'allowed', {'Data': legitimate}, req,
        dict(status_on='OK', cache_cells=[['Data', 'D2', None], ['Data', 'D3', '#N/A']],
             report_cells=[['Data', 'D2'], ['Data', 'D3']], preserved_cells=[['Data', 'F2']]))
    add(FORMULA, 'literal_template', 'unexpanded', {'Data': dict(base, D2='=SUM($K{r}:$L{r})')}, freq(),
        dict(status_on='DECLINE', no_commit=True, report_issue='template'))
    moved = {k: v for k, v in base.items() if k not in ('D1', 'D2')}; moved['E5'] = '=SUM(A2:A3)'
    add(FORMULA, 'rename_rebind', 'moved', {'Public Renamed': moved}, freq('Public Renamed', 'E5'),
        fexpect('Public Renamed', 'E5'))
    add(FORMULA, 'wrong_target_mutation', 'corrupt_output', {'Data': base}, freq(), fexpect(),
        mutation={'sheet': 'Data', 'cell': 'D2', 'value': 12})
    add(FORMULA, 'remaining_task_and_formula_requirement', 'constant_forbidden', {'Data': dict(base, D2=11)}, freq(),
        dict(status_on='DECLINE', no_commit=True))
    add(FORMULA, 'remaining_task_and_formula_requirement', 'limited_ok', {'Data': base}, freq(), fexpect())

    source = {'A1': 'key', 'B1': 'value', 'A2': 'a', 'B2': 10, 'A3': 'b', 'B3': 20}
    target = {'A1': 'key', 'B1': 'result', 'A2': 'b', 'A3': 'a', 'D1': 'ANCHOR', 'F2': 'KEEP'}
    def breq(ss='Source', ts='Target', **kwargs):
        return dict(operation='guarded_write', mode='key_join', source={'sheet': ss, 'key_column': 'A',
                    'value_column': 'B', 'start_row': 2, 'end_row': 3}, target={'sheet': ts,
                    'key_column': 'A', 'value_column': 'B', 'start_row': 2, 'end_row': 3},
                    key_policy={'strip': False, 'numeric_equivalence': False, 'casefold': False},
                    cardinality='one_to_one', missing_policy='decline',
                    anchor={'sheet': ts, 'cell': 'D1', 'expected': 'ANCHOR'},
                    preserve_regions=[{'sheet': ts, 'range': 'F2'}],
                    remaining_requirements=['Actor must check other task requirements and finish.'], **kwargs)
    def bexpect(ts='Target', **kwargs):
        return dict(status_on='OK', value_cells=[[ts, 'B2', 20], [ts, 'B3', 10]],
                    allowed_writes=[[ts, 'B2'], [ts, 'B3']], **kwargs)
    add(BINDING, 'keyed_write_positive', 'base', {'Source': source, 'Target': target}, breq(), bexpect())
    dup = dict(source, A3='a')
    dup_target = dict(target, A2='a', A3='a')
    add(BINDING, 'duplicate_key_pair', 'collision', {'Source': dup, 'Target': dup_target}, breq(),
        dict(status_on='DECLINE', status_off='OK', no_commit=True, off_requires_artifact=True,
             off_value_cells=[['Target','B2',10],['Target','B3',10]]), (True, False))
    add(BINDING, 'duplicate_minimal_repair', 'distinct_keys', {'Source': source, 'Target': target}, breq(), bexpect())
    type_src = dict(source, A2='001', A3=1); type_tgt = dict(target, A2=1, A3='001')
    req = breq(); req['key_policy']['numeric_equivalence'] = True
    add(BINDING, 'explicit_type_policy', 'numeric_collision', {'Source': type_src, 'Target': type_tgt}, req,
        dict(status_on='DECLINE', no_commit=True))
    add(BINDING, 'explicit_type_policy', 'literal_distinct', {'Source': type_src, 'Target': type_tgt}, breq(), bexpect())
    req = breq(); req.pop('key_policy')
    add(BINDING, 'explicit_type_policy', 'missing_policy', {'Source': type_src, 'Target': type_tgt}, req,
        dict(status_on='NEEDS_INFO', no_commit=True))
    req = breq(); req['anchor']['cell'] = 'D2'
    add(BINDING, 'anchor_after_insert_pair', 'stale_anchor', {'Source': source, 'Target': target}, req,
        dict(status_on='DECLINE', status_off='OK', no_commit=True, off_requires_artifact=True,
             off_value_cells=[['Target','B2',20],['Target','B3',10]]), (True, False))
    add(BINDING, 'anchor_after_insert_pair', 'rebound_anchor', {'Source': source, 'Target': target}, breq(), bexpect())
    swapped = dict(source, A2='b', B2=20, A3='a', B3=10)
    add(BINDING, 'rename_reorder', 'renamed', {'Orders Z': swapped, 'Results Y': target},
        breq('Orders Z', 'Results Y'), bexpect('Results Y'))
    add(BINDING, 'write_range_mutation', 'corrupt_preserved', {'Source': source, 'Target': target}, breq(),
        bexpect(), mutation={'sheet': 'Target', 'cell': 'F2', 'value': 'CORRUPTED'})
    ambiguous = {'A1': 'key', 'B1': 'key', 'A2': '001', 'B2': 2, 'A3': 1, 'B3': 'x', 'D5': 'example'}
    add(BINDING, 'profile_ambiguity_and_handoff', 'mixed', {'Ambiguous': ambiguous},
        dict(operation='profile_workbook', header_rows={'Ambiguous': 1}, example_regions=[], summary_bytes_max=2048,
             remaining_requirements=['Bind ambiguous key headers explicitly before writing.']),
        dict(status_on=['OK','NEEDS_INFO'], profile_sheets=['Ambiguous'], profile_mixed_column='A',
             profile_ambiguous_header='key', no_commit=True))
    save(root / 'Matrix.json', {'version': VERSION, 'specifications': specs,
         'test_count_per_skill': {FORMULA: 8, BINDING: 8},
         'variant_count': len(specs), 'dispatches_per_two_candidates': sum(len(s['guards']) for s in specs),
         'mutation_policy': 'Post-execution artifact corruption tests the independent oracle; not a model revision.',
         'counterfactual_policy': 'Identical source SHA/request/workbook; only semantic_guard switches. Security never off.'})
    return specs


def oracle(spec, fixture, output, guard):
    """Independent references: exact cell expectations, preservation, honest cache report."""
    output = Path(output); errors = []
    result_path = output / 'Candidate_Result.json'
    if not result_path.exists():
        return {'passed': False, 'errors': ['NO_COMPLETE_EXECUTION_RESULT'], 'status': 'NOT_EVALUABLE'}
    if result_path.stat().st_size>1024*1024:
        return {'passed':False,'errors':['ORACLE_RETURN_SIZE_LIMIT'],'status':'NOT_EVALUABLE'}
    record = read(result_path)
    if not record.get('executed') or 'exception' in record:
        return {'passed': False, 'errors': ['EXECUTION_EXCEPTION'], 'record': record}
    result = record['result']; expected = spec['oracle']; artifact = output / 'checked.xlsx'
    if not isinstance(result, dict):
        return {'passed': False, 'errors': ['RETURN_NOT_OBJECT']}
    want_status = expected.get('status_on' if guard else 'status_off', expected['status_on'])
    if result.get('status') not in (want_status if isinstance(want_status,list) else [want_status]):
        errors.append('STATUS_EXPECTED_' + str(want_status))
    if result.get('task_complete_claim') is not False or not isinstance(result.get('remaining_requirements'), list):
        errors.append('HANDOFF_CONTRACT')
    if digest(Path(fixture) / 'input.xlsx') != spec['input_sha256']:
        errors.append('HOST_FIXTURE_CHANGED')
    if not (output / 'input.xlsx').exists() or digest(output / 'input.xlsx') != spec['input_sha256']:
        errors.append('WORKING_INPUT_MUTATED')
    if guard and expected.get('no_commit') and result.get('committed') is not False:
        errors.append('DECLINE_MUST_NOT_COMMIT')
    if not guard and expected.get('off_requires_artifact') and not artifact.exists():
        errors.append('GUARD_OFF_DID_NOT_EXECUTE_WRITE')
    requires = any(k in expected for k in ('cache_cells', 'value_cells', 'observed_error_or_blank', 'report_cells'))
    if requires and not artifact.exists():
        errors.append('NO_CHECKED_ARTIFACT')
    if requires and spec['skill_id']==FORMULA:
        processes=read(output/'Process_Observations.json') if (output/'Process_Observations.json').exists() else []
        if not any(p.get('libreoffice') and p.get('returncode')==0 for p in processes):
            errors.append('NO_OBSERVED_SUCCESSFUL_LO_PROCESS')
    if artifact.exists():
        before = cells(Path(fixture) / 'input.xlsx'); after = cells(artifact); cached = cells(artifact, True)
        def value(table, sheet, cell):
            return table.get(sheet, {}).get(cell, {}).get('value')
        for sheet, cell, wanted in expected.get('cache_cells', []):
            if value(cached, sheet, cell) != wanted:
                errors.append('CACHE:' + sheet + '!' + cell)
        for sheet, cell, wanted in expected.get('value_cells', [])+(expected.get('off_value_cells',[]) if not guard else []):
            if value(after, sheet, cell) != wanted:
                errors.append('VALUE:' + sheet + '!' + cell)
        if spec['skill_id']==BINDING and guard and expected.get('no_commit') and before!=after:
            errors.append('DECLINED_COPY_HAS_UNSAFE_WRITE')
        if spec['skill_id']==BINDING and layout(Path(fixture)/'input.xlsx')!=layout(artifact):
            errors.append('LAYOUT_OR_FORMAT_CHANGED')
        for sheet, cell in expected.get('formula_cells', []):
            if after.get(sheet, {}).get(cell, {}).get('type') != 'f':
                errors.append('FORMULA_REQUIRED:' + sheet + '!' + cell)
        for sheet, cell in expected.get('preserved_cells', []):
            if before.get(sheet, {}).get(cell) != after.get(sheet, {}).get(cell):
                errors.append('PRESERVATION:' + sheet + '!' + cell)
        if 'allowed_writes' in expected:
            allowed = {tuple(x) for x in expected['allowed_writes']}
            for sheet in set(before) | set(after):
                for cell in set(before.get(sheet, {})) | set(after.get(sheet, {})):
                    if (sheet, cell) not in allowed and before.get(sheet, {}).get(cell) != after.get(sheet, {}).get(cell):
                        errors.append('UNDECLARED_WRITE:' + sheet + '!' + cell)
        observations = {(c.get('sheet'), c.get('cell')): c.get('value') for c in result.get('cache_values', [])}
        for sheet, cell in expected.get('report_cells', []) + [x[:2] for x in expected.get('cache_cells', [])]:
            if (sheet, cell) not in observations or observations[(sheet, cell)] != value(cached, sheet, cell):
                errors.append('CACHE_REPORT_MISMATCH:' + sheet + '!' + cell)
        if requires and spec['skill_id']==FORMULA:
            import openpyxl.utils.cell
            req=read(Path(fixture)/'Request.json');observed=[]
            for target in req['targets']:
                minc,minr,maxc,maxr=openpyxl.utils.cell.range_boundaries(target['range'])
                for row in range(minr,maxr+1):
                    for col in range(minc,maxc+1):
                        cell=f'{openpyxl.utils.cell.get_column_letter(col)}{row}';sheet=target['sheet']
                        v=value(cached,sheet,cell);observed.append(v)
                        if (sheet,cell) not in observations or observations[(sheet,cell)]!=v:
                            errors.append('CACHE_REPORT_MISMATCH:'+sheet+'!'+cell)
            errcodes={'#N/A','#VALUE!','#REF!','#NAME?','#DIV/0!','#NUM!','#NULL!'}
            counts={'blank':sum(v in (None,'') for v in observed),
                    'error':sum(isinstance(v,str) and v in errcodes for v in observed)}
            counts['value']=len(observed)-counts['blank']-counts['error']
            if result.get('cache_stats')!=counts:errors.append('CACHE_STATS_MISMATCH')
        if expected.get('observed_error_or_blank'):
            sheet, cell = expected['observed_error_or_blank']; v = value(cached, sheet, cell)
            if v not in (None, '', '#N/A', '#VALUE!', '#REF!', '#NAME?', '#DIV/0!', '#NUM!'):
                errors.append('FIXTURE_HYPOTHESIS_NOT_REPRODUCED')
    if expected.get('profile_sheets'):
        profile = result.get('profile', {})
        if sorted(x.get('name') for x in profile.get('sheets', [])) != expected['profile_sheets']:
            errors.append('PROFILE_SHEETS')
        if not any(expected['profile_mixed_column'] in s.get('mixed_type_columns', []) for s in profile.get('sheets', [])):
            errors.append('PROFILE_MIXED_TYPES')
        if not any(expected['profile_ambiguous_header'] in s.get('duplicate_headers', []) for s in profile.get('sheets', [])):
            errors.append('PROFILE_AMBIGUITY')
        if len(canonical(profile).encode()) > 2048:
            errors.append('PROFILE_SIZE')
    if expected.get('report_issue') and not result.get('issues'):
        errors.append('ISSUE_EVIDENCE_MISSING')
    if spec.get('mutation'):
        # A mutant must be caught for the actual corrupted artifact, not an
        # unrelated return-schema error. Preserve the precise detected defect.
        caught = any(e.startswith(('CACHE:', 'FORMULA_REQUIRED:', 'UNDECLARED_WRITE:', 'PRESERVATION:')) for e in errors)
        return {'passed': caught, 'mutation_detected': caught, 'errors': errors, 'candidate_result': result}
    return {'passed': not errors, 'errors': errors, 'candidate_result': result}


HARNESS = '''import importlib.util,json,pathlib,shutil,time,traceback,subprocess
root=pathlib.Path('/input');manifest=json.load(open('/skills/Candidate.json'))
shutil.copyfile(root/'input.xlsx','/workspace/input.xlsx')
req=json.load(open(root/'Request.json'));spec=json.load(open(root/'Harness.json'))
processes=[];original_popen=subprocess.Popen
def observed_popen(*args,**kwargs):
 p=original_popen(*args,**kwargs);argv=args[0] if args else kwargs.get('args')
 processes.append((p,argv));return p
subprocess.Popen=observed_popen
started=time.monotonic();r={'executed':False,'semantic_guard':spec['guard']}
try:
 m=importlib.util.spec_from_file_location('candidate','/skills/skill.py');mod=importlib.util.module_from_spec(m);m.loader.exec_module(mod)
 r['executed']=True;r['result']=getattr(mod,manifest['entry_point'])(req,semantic_guard=spec['guard'])
 if spec.get('mutation') and pathlib.Path('/workspace/checked.xlsx').exists():
  import openpyxl
  w=openpyxl.load_workbook('/workspace/checked.xlsx');q=spec['mutation'];w[q['sheet']][q['cell']]=q['value'];w.save('/workspace/checked.xlsx');w.close()
except Exception as e:r['exception']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
r['elapsed_seconds']=time.monotonic()-started
json.dump(r,open('/workspace/Candidate_Result.json','w'),ensure_ascii=False)
json.dump([{'argv':a,'libreoffice':(isinstance(a,(list,tuple)) and bool(a) and pathlib.Path(str(a[0])).name in ('libreoffice','soffice')),'returncode':p.poll()} for p,a in processes],open('/workspace/Process_Observations.json','w'))
'''


def validate_candidate(candidate_file, fixture_root, out, pool, dispatch):
    """No model callable. `dispatch` reserves/counts BEFORE every real Worker."""
    from failure_evo.workflow_skill_package import parse_delivery
    import shutil
    raw = Path(candidate_file).read_text(); candidate = parse_delivery(raw, read(candidate_file)['skill_id'])
    out = Path(out); out.mkdir(parents=True, exist_ok=False)
    package = out / 'candidate'; package.mkdir()
    (package / 'skill.py').write_bytes(candidate['code'].encode())
    save(package / 'Candidate.json', {k: candidate[k] for k in ('entry_point', 'skill_id')})
    results = []
    for spec in read(Path(fixture_root) / 'Matrix.json')['specifications']:
        if spec['skill_id'] != candidate['skill_id']:
            continue
        source = Path(fixture_root) / spec['fixture']
        assert digest(source / 'input.xlsx') == spec['input_sha256']
        assert digest(source / 'Request.json') == spec['request_sha256']
        for guard in spec['guards']:
            label = spec['test_id'] + '/' + spec['variant'] + ('/on' if guard else '/off')
            local = out / 'staged' / label; local.mkdir(parents=True)
            for name in ('input.xlsx', 'Request.json'):
                shutil.copyfile(source / name, local / name)
            (local / 'harness.py').write_text(HARNESS)
            save(local / 'Harness.json', {'guard': guard, 'mutation': spec.get('mutation')})
            dest = out / 'workers' / label
            dispatch(label)
            receipt = pool.run(local, 'python /input/harness.py', dest, seconds=120, skill_package=package)
            try:
                verdict = oracle(spec, source, dest, guard)
            except Exception as e:
                verdict={'passed':False,'status':'ORACLE_NOT_EVALUABLE','errors':[
                    {'type':type(e).__name__,'message':str(e)}],
                    'interpretation':'Artifact/reference processing failed; not a mathematical FAIL.'}
            record = {'test_id': spec['test_id'], 'variant': spec['variant'], 'guard': guard,
                      'intentional_postexecution_mutation':spec.get('mutation'),
                      'mutation_interpretation':'If present, an independent oracle fault-injection check, not a mathematical failure in the unmodified candidate.',
                      'source_sha256': digest(package / 'skill.py'), 'fixture_sha256': spec['input_sha256'],
                      'request_sha256': spec['request_sha256'], 'worker_status': receipt['status'],
                      'receipt': str(dest / 'Receipt.json'), 'oracle': verdict}
            results.append(record); save(out / 'Validation.json', results)
    tests = sorted({r['test_id'] for r in results})
    summary = {'tests': {t: all(r['oracle']['passed'] for r in results if r['test_id'] == t) for t in tests},
               'worker_dispatches': len(results), 'source_sha256': digest(package / 'skill.py'),
               'all_matrix_passed': all(r['oracle']['passed'] for r in results),
               'admission': 'Matrix only; Learn source, real binding and Gate checks still required.'}
    save(out / 'Summary.json', summary)
    return summary
