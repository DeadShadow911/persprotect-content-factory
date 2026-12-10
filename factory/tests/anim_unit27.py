"""Unit-only fixture suite, including execution from another cwd/in reverse order."""
import argparse,sys,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE.parent))

def main():
    p=argparse.ArgumentParser();p.add_argument('--reverse',action='store_true');args=p.parse_args()
    suite=unittest.defaultTestLoader.discover(str(HERE/'tests'),pattern='test_anim*.py',top_level_dir=str(HERE.parent))
    def flatten(s):
        for t in s:
            if isinstance(t,unittest.TestSuite):yield from flatten(t)
            else:yield t
    if args.reverse:suite=unittest.TestSuite(reversed(list(flatten(suite))))
    return 0 if unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
