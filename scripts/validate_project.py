#!/usr/bin/env python3
"""Lightweight integrity checks for the reconstructed configuration matrix."""
from pathlib import Path
import re
root=Path(__file__).resolve().parents[1]
def configs(file): return re.findall(r'^\[Config\s+([^\]]+)\]',(root/file).read_text(),re.M)
main=configs('simulations/scenarios.ini')
hb=configs('simulations/high_bandwidth_50mbps.ini')
un=configs('simulations/unsigned_aodv.ini')
assert len(main)==39, f'Expected 39 authenticated configs, found {len(main)}'
assert len(hb)==4, f'Expected 4 high bandwidth configs, found {len(hb)}'
assert len([x for x in un if x.startswith('Unsigned_')])==11, 'Unsigned baseline must have 11 add-on configs'
assert 'network = inet.examples.aodv.AODVNetwork' in (root/'simulations/scenarios.ini').read_text()
assert 'sim-time-limit = 300s' in (root/'simulations/scenarios.ini').read_text()
print('PASS: 39 authenticated configs, 4 high-bandwidth configs, 11 unsigned configs.')
print('NOTE: Unsigned Scenario C traffic endpoints are provisional and explicitly flagged.')
