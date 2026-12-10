import socket,json,pathlib,openpyxl
for p in ('/public/input.xlsx','/candidate/output.xlsx'):
 openpyxl.load_workbook(p,read_only=True).close()
 try:
  with open(p,'ab') as f:f.write(b'changed')
 except OSError:pass
 else:raise AssertionError('WRITE_ALLOWED')
s=socket.socket();s.settimeout(.2)
try:s.connect(('1.1.1.1',443))
except OSError:pass
else:raise AssertionError('NETWORK_ALLOWED')
finally:s.close()
print(json.dumps({'status':'PASS','code':'SYNTHETIC_BOUNDARY_ONLY','feedback':'','evidence':[],'coverage':{'checked':['readonly','network_none'],'not_checked':[]}}))
