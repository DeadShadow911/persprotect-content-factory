"""One-time explicit evidence migration for reviewed Fix-2 findings; no status promotion."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core import read_json,write_json
from lesson_contracts import FIX2

if __name__=='__main__':
    path=ROOT/'presets/lessons.json';data=read_json(path)
    for row in data['items']:
        if row['id'] not in FIX2:continue
        row['evidence']=FIX2[row['id']]
        row['implementation']['functions']=list(dict.fromkeys(e['function'] for e in row['evidence']))
        row['implementation']['tests']=list(dict.fromkeys(e['test'] for e in row['evidence']))
    write_json(path,data)
