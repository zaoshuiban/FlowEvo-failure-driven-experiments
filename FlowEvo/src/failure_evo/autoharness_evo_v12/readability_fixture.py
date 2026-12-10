"""Synthetic acceptance mock, never a production Guard."""
import json,openpyxl
for p in ('/public/input.xlsx','/candidate/output.xlsx'):
 w=openpyxl.load_workbook(p,read_only=True,data_only=False);w.close()
print(json.dumps({'status':'PASS','code':'READABILITY_ONLY_SYNTHETIC_MOCK','feedback':'','evidence':[],'coverage':{'checked':['openpyxl_open'],'not_checked':['business_correctness']}}))
