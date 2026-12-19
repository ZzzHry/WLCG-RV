"""Dispatch to the existing, sealed implementations without editing them."""
import importlib.util
from pathlib import Path
import sys

FIVE=Path(__file__).resolve().parent.parent/'fig8_five_20261128'
sys.path.insert(0,str(FIVE))
spec=importlib.util.spec_from_file_location('sealed_five_adapter',FIVE/'adapter.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def solve(data,method,seed,deadline,origin):
    implementation=module.previous if method in ('soa','dmshoa') else module
    return implementation.solve(data,method,seed,deadline,origin)
