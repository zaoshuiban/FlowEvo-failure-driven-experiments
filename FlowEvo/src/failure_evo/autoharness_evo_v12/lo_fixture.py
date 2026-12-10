import hashlib,json,os,pathlib,subprocess,time
import openpyxl
start=time.monotonic(); root=pathlib.Path('/tmp'); src=root/'in'; dst=root/'recalculated';src.mkdir();dst.mkdir()
p=src/'fixture.xlsx';w=openpyxl.Workbook();w.active['A1']=2;w.active['A2']=3;w.active['A3']='=SUM(A1:A2)';w.active['B1']='=1/0';w.save(p)
sha=lambda:hashlib.sha256(p.read_bytes()).hexdigest()
before=sha();assert openpyxl.load_workbook(p,data_only=True).active['A3'].value is None
profile=root/'profile';(profile/'user').mkdir(parents=True)
(profile/'user'/'registrymodifications.xcu').write_text('''<?xml version="1.0"?><oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>''')
proc=subprocess.run(['soffice','-env:UserInstallation=file:///tmp/profile','--headless','--convert-to','xlsx','--outdir',str(dst),str(p)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=max(1,28-(time.monotonic()-start)))
assert proc.returncode==0
v=openpyxl.load_workbook(dst/'fixture.xlsx',data_only=True).active
assert v['A3'].value==5 and v['B1'].value=='#DIV/0!' and before==sha()
assert pathlib.Path('/proc/self/stat').exists()
assert subprocess.check_output(['echo','HEALTHY']).strip()==b'HEALTHY'
print(json.dumps({'status':'PASS','uncached_formula_before':True,'recalculated_value':5,'error_observation':'#DIV/0!','business_rejection':False,'original_sha_unchanged':before==sha(),'original_sha':before,'elapsed_seconds':time.monotonic()-start,'proc_visible':True,'echo_health':True,'external_link_fixture_tested':False,'readonly_candidate_mount_tested':False}))
