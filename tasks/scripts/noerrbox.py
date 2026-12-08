"""Run a module with Windows crash dialogs disabled, so an unattended chain never blocks.

Usage: python tasks/scripts/noerrbox.py -m package.module [args...]
SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX)
applies to this process and its children only; system settings are unchanged.
"""
import ctypes
import runpy
import sys
from pathlib import Path

ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if len(sys.argv) < 3 or sys.argv[1] != '-m':
    raise SystemExit(__doc__)
module = sys.argv[2]
sys.argv = [module] + sys.argv[3:]
runpy.run_module(module, run_name='__main__', alter_sys=True)
