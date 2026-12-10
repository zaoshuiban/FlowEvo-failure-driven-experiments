"""Build an exclusive Phase2 freeze without opening any task bodies/references."""
import json,sys,hashlib
from pathlib import Path
from .state import digest,atomic
from .binding import H0,HA,harnesses,resource_metadata
SOURCE_SHA='a5a0ee83356cec34a2490f03b2596491548460f5182c6c046506f5a3e9958794'
def main():
    prep=Path(sys.argv[1]).resolve();target=prep/'Phase2_Execution_Freeze.json'
    if target.exists():raise RuntimeError('FREEZE_ALREADY_EXISTS')
    c=json.loads((prep/'Live_Config.json').read_text());harnesses(c);_,resources=resource_metadata(c)
    source=json.loads(Path(c['source_freeze']).read_text())
    if source['freeze_sha']!=SOURCE_SHA or digest({k:v for k,v in source.items() if k!='freeze_sha'})!=SOURCE_SHA:raise ValueError('SOURCE_FREEZE_IDENTITY')
    mirrors=json.loads((prep/'Core_Byte_Mirrors.json').read_text());old=json.loads((prep/'Historical_Immutability_Baseline.json').read_text())
    for path,sha in old.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=sha:raise ValueError('HISTORICAL_DRIFT')
    for x in mirrors:
        if Path(x['source']).read_bytes()!=Path(x['mirror']).read_bytes() or hashlib.sha256(Path(x['mirror']).read_bytes()).hexdigest()!=x['sha256']:raise ValueError('CORE_BYTE_DRIFT')
    code=Path(__file__).parent;paths=set(code.glob('*.py'))|set((code/'safety_runtime').glob('*.py'))
    names=['Live_Config.json','Resources_Binding.json','Protocol.json','Budget_Preview.json','Core_Byte_Mirrors.json','H0_Freeze.json','H_auto_Phase1_Freeze.json','Dev40_Queue_Identity_Freeze.json','Identity_Separation_Audit.json','Bootstrap_Source_Provenance.json','Historical_Immutability_Baseline.json']
    paths|={prep/name for name in names};paths|={Path(x['source']) for x in mirrors};paths|={Path(c['official_scorer']),Path(c['synthetic_input']),Path(c['source_freeze']),Path(resources['index_provenance']['path']),code.parent/'__init__.py'}
    forbidden={resources['manifest']['path']}|{r[k]['path'] for r in resources['records'].values() for k in ('input','golden')}
    if any(str(p) in forbidden or '/Future/' in str(p) or '/Future196/' in str(p) for p in paths):raise PermissionError('BODY_IN_FREEZE_PATHS')
    files=[{'path':str(p.resolve()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(paths)]
    value={'version':'AutoHarness-Evo-v1.2-Phase2-1','source_phase1_freeze_sha':SOURCE_SHA,'h0_sha':H0,'h_auto_sha':HA,'config_sha':digest(c),'files':files,'core_byte_mirrors':mirrors,'resource_content_policy':'Preparation freezes Dev-only index and file metadata, never mixed manifest or real workbook contents. Live validates selected span/input/reference hashes inside scoped workers.'};value['freeze_sha']=digest(value);atomic(target,value)
    atomic(prep/'Historical_Immutability_Audit.json',{'status':'PASS','verified_files':len(old),'unchanged':True,'baseline_sha256':hashlib.sha256((prep/'Historical_Immutability_Baseline.json').read_bytes()).hexdigest()})
    atomic(prep/'Core_Byte_Identity_Check.json',{'status':'PASS','byte_identical_modules':len(mirrors),'h0_sha':H0,'h_auto_sha':HA,'safety_adapter_note':'Phase1 has no standalone safety_adapter.py. New facade only reexports mirrored foundations; phase-specific Accounts adapter is explicit, not a monkeypatch.'})
    template={'status':'TEMPLATE_NOT_AUTHORIZED','phase':2,'freeze_sha_to_review':value['freeze_sha'],'confirmed_sha':None,'ignition':None,'absolute_deadline':None,'absolute_deadline_format':'UTC epoch seconds; fill only after explicit user authorization, also record human Asia/Shanghai time','actor_cap_microusd':8000000,'teacher_cap_microusd':0,'max_teacher_requests':0,'max_episodes':80,'independent_phase2':True,'future196_authorized':False}
    atomic(prep/'Phase2_Ignition_Authorization_TEMPLATE.json',template)
    print(json.dumps({'status':'FROZEN_AWAIT_DRY_RUN','freeze_sha':value['freeze_sha'],'files':len(files)}))
if __name__=='__main__':main()
