"""Run once from the authorized Quest MCP. No plan or configuration changes."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from fem.channel import receive

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('slot')
    cli.add_argument('--seconds',type=int,default=600)
    a=cli.parse_args()
    receive(a.slot,a.seconds)
