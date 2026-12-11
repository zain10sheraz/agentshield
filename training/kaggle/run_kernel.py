"""Entry point of the Kaggle kernel: runs one named run of train.py on the attached dataset.

__RUN__ is replaced with the run name when kaggle_run.py pushes the kernel."""

import glob
import os
import subprocess
import sys

hits = glob.glob("/kaggle/input/**/train.py", recursive=True)  # mount layout varies
root = os.path.dirname(hits[0])
print("data dir:", root, os.listdir(root), flush=True)
subprocess.check_call(
    [
        sys.executable,
        f"{root}/train.py",
        "--config",
        f"{root}/train.yaml",
        "--data",
        f"{root}/dataset.parquet",
        "--run",
        "__RUN__",
        "--out",
        "/kaggle/working",
    ]
)
