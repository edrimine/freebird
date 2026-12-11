#!/usr/bin/env python3
"""Run a pre-authored synthetic handoff; this does not perform AI interpretation."""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir',required=True,help='New absolute scratch directory outside the skill')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    data=Path(args.data_dir).resolve()
    if data==root or root in data.parents or data.exists():
        parser.error('Use a new directory outside the skill; demo will not overwrite existing data.')
    data.mkdir(parents=True)
    config=json.loads((root/'config/settings.example.json').read_text())
    config['data_dir']=str(data)
    config_path=data/'demo-settings.json'
    config_path.write_text(json.dumps(config,indent=2),encoding='utf-8')
    prefix=[sys.executable,str(root/'scripts/outlook.py'),'--config',str(config_path)]
    for command in [['init'],['import-fixture','--file',str(root/'examples/messages.json')],
                    ['apply','--file',str(root/'examples/processing-result.json')],['digest','--save']]:
        subprocess.run(prefix+command,check=True)
    print('Synthetic demonstration only; no mailbox accessed. Report: '+str(data/'reports/latest.md'))


if __name__=='__main__': main()
