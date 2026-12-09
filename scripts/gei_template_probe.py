"""Probe publisher-supplied Word template URLs without publishing template bytes."""
import argparse,hashlib,json,subprocess,tempfile
from pathlib import Path
from datetime import datetime,timezone
URLS=[
"https://www.keaipublishing.com/media/nwxpj2al/7aedc84559fbb0d072259b4158c5d21e_b287338f7f54694e7e29e356f58644c5_8.doc",
"https://www.elsevier.com/__data/promis_misc/GEI%20Template.doc"]
p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);a=p.parse_args()
results=[]
with tempfile.TemporaryDirectory() as td:
    for i,url in enumerate(URLS):
        f=Path(td)/f"template-{i}.doc"
        r=subprocess.run(["curl","--fail","--location","--connect-timeout","8","--max-time","25","--silent","--show-error","--output",str(f),"--write-out","%{http_code} %{content_type}",url],capture_output=True,text=True)
        row={"url":url,"curl_exit":r.returncode,"response":r.stdout.strip(),"error":r.stderr.strip()[:300],"valid_word_signature":False}
        if r.returncode==0 and f.exists():
            raw=f.read_bytes()
            sig="OLE compound" if raw.startswith(bytes.fromhex("d0cf11e0a1b11ae1")) else "ZIP container" if raw.startswith(b"PK\x03\x04") else "other"
            row.update(signature=sig,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),valid_word_signature=sig in ("OLE compound","ZIP container"))
        results.append(row)
report={"checked_utc":datetime.now(timezone.utc).isoformat(),"results":results,"limitations":"Successful retrieval/signature alone does not establish template style conformity. No publisher file retained or distributed; compact edition is based on public author guidance, not applied template."}
a.out.write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
