"""Historical inventory reader. The checked-in baseline is immutable provenance.

The one-time pre-39 migration has completed. No sibling audit document, staging
directory or hidden status-promotion logic is needed on an installed factory.
"""
import json
from pathlib import Path

def baseline():
    return json.loads((Path(__file__).parent/'fixtures/lessons39-before.json').read_text(encoding='utf-8-sig'))

if __name__=='__main__':print(json.dumps(baseline(),ensure_ascii=False,indent=2))
