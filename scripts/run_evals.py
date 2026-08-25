#!/usr/bin/env python3
import argparse,subprocess,sys
from pathlib import Path
def main():
 p=argparse.ArgumentParser(); p.add_argument('--validate',action='store_true'); a=p.parse_args()
 if not a.validate: p.error('only --validate is supported')
 root=Path(__file__).resolve().parents[1]; r=subprocess.run([sys.executable,'-m','unittest','discover','-s',str(root/'tests'),'-v'])
 if r.returncode: return r.returncode
 print('VALID'); return 0
if __name__=='__main__': raise SystemExit(main())
