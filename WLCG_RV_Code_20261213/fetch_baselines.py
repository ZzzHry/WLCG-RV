"""Fetch only pinned upstream kernels; verify and apply recorded integration edits."""
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT=Path(__file__).resolve().parent
def main():
    for r in json.loads((ROOT/'third_party/recipes.json').read_bytes()):
        target=ROOT/r['target']
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()==r['target_sha256']:
            print('Already verified',target.name);continue
        request=urllib.request.Request(r['url'],headers={'User-Agent':'WLCG-RV-reproduction'})
        with urllib.request.urlopen(request,timeout=45) as response: raw=response.read()
        assert hashlib.sha256(raw).hexdigest()==r['download_sha256'],r['url']
        base=raw.decode('utf-8')
        if r['notebook']:
            base='\n'.join(''.join(c['source']) for c in json.loads(base)['cells'] if c['cell_type']=='code')
        lines=base.splitlines(keepends=True)
        for start,end,replacement in reversed(r['operations']):lines[start:end]=replacement
        content=''.join(lines).encode('utf-8')
        assert hashlib.sha256(content).hexdigest()==r['target_sha256']
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(content)
        print('Fetched and verified',r['repo'],r['commit'])

if __name__=='__main__':main()
