"""Public abstract benchmark. Keep all inputs and hypotheses outside version control."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile

from . import lean

ARCHIVE = "73d1510f7f04872605a57269615b8db4cc65d07ec1be524d6ebc1f7f94a35785"


def first_pair(english, japanese):
    en = re.split(r"(?<=[.!?])\s+(?=[A-Z])"," ".join(english.strip().splitlines()[2:]))
    ja = re.findall(r"[^。！？]+[。！？]","".join(japanese.strip().splitlines()[2:]))
    if not en[0].strip() or len(en)!=len(ja):
        return None
    return en[0].strip(),ja[0].strip()


def sample(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=ARCHIVE:
        raise ValueError("unexpected ParaNatCom release")
    pairs=[]
    with ZipFile(path) as z:
        for filename in sorted(z.namelist()):
            if "/abstracts/" not in filename or not filename.endswith(".txt"):
                continue
            pair=first_pair(z.read(filename).decode(),z.read(filename.replace("/abstracts/","/abstracts-ja-1/")).decode())
            if pair:
                pairs.append({"pmid":int(Path(filename).stem),"source":pair[0],"reference":pair[1]})
    if len(pairs)!=181 or len({p["pmid"] for p in pairs})!=181:
        raise ValueError("unexpected sample")
    return pairs


def paired(ids,left,right,a,b):
    rows=[[i,[x,y]] for i,x,y in zip(left,a,b,strict=True)]
    result=lean([ids,[right,rows]],"paired")
    if not result:
        raise ValueError("incomplete or misaligned pairs")
    return result


def generate_public(archive,work):
    from .glossary import Glossary
    from .model import high_quality,local_model
    from .quality import generate

    pairs=sample(archive)
    inputs=[{"source":p["source"]} for p in pairs]
    glossary=Glossary(Path("examples/terms.tsv").read_text(encoding="utf8"))
    for name,model in [("baseline",lambda texts:local_model(Path(".model/m2m"),texts)),("high",high_quality(Path(".model/m2m")))]:
        texts,kept=generate(inputs,model,glossary)
        data=[{"pmid":p["pmid"],"text":t} for p,t in zip(pairs,texts,strict=True)]
        (work/f"{name}.json").write_text(json.dumps(data,ensure_ascii=False),encoding="utf8")
        print(name,len(data),kept,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    parser.add_argument("work",type=Path)
    args=parser.parse_args()
    args.work.mkdir(parents=True,exist_ok=True)
    generate_public(args.archive,args.work)
