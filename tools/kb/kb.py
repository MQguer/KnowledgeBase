#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from kbcli.cli import main
except ModuleNotFoundError as e:
    raise SystemExit('缺少依赖 %s；请先运行 bash tools/install.sh' % e.name)

if __name__ == '__main__':
    sys.exit(main())
