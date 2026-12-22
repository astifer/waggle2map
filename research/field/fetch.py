"""Fetch only the CC BY 4.0 research inputs in the pinned Zenodo record."""
import json,hashlib,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parent
def get(item):
 p=ROOT/'raw'/item['key']
 p.parent.mkdir(exist_ok=True)
 if not p.exists():
  url=item['links']['self']
  data=subprocess.check_output(['curl','--retry','3','--max-time','80','-fsSL',url])
 else:data=p.read_bytes()
 if 'md5:'+hashlib.md5(data).hexdigest()!=item['checksum']:raise ValueError(p)
 if not p.exists():p.write_bytes(data)
 print(p.name,len(data),flush=True)
if __name__=='__main__':
 meta=json.loads((ROOT/'record.json').read_text())
 with ThreadPoolExecutor(4) as pool:
  list(pool.map(get,[i for i in meta['files'] if i['key'].startswith(('01_','02_','Table_II_','Table_VII'))]))
