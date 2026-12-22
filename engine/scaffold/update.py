#!/usr/bin/env python3
"""関数の関連図を、今のコードに合わせて更新する。使い方は README.md か --help を見る。"""
import os
import sys

MAP_FOLDER = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(MAP_FOLDER, "engine"))

from function_map import run_command  # noqa: E402

if __name__ == "__main__":
    run_command(root=os.path.dirname(os.path.dirname(MAP_FOLDER)))
