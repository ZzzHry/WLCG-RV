from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'sub/stage9'),str(ROOT/'sub/stage3'),str(ROOT/'sub/stage6'),str(ROOT/'sub/stage1'),str(ROOT/'sub'),str(ROOT/'code')]
