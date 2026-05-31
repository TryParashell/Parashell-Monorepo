import subprocess
import sys
import os

proc = subprocess.Popen(
    [sys.executable, os.path.join(os.path.dirname(__file__), "main.py")],
)
proc.wait()