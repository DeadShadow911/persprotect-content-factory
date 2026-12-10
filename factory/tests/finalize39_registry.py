"""Read-only finalizer. Never promotes statuses or rewrites test docstrings."""
from pathlib import Path
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import lessons

def main():
    errors=lessons.validate()
    if errors:
        print('\n'.join(errors));return 1
    print(json.dumps(lessons.coverage(),ensure_ascii=False,indent=2));return 0

if __name__=='__main__':raise SystemExit(main())
