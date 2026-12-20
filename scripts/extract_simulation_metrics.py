#!/usr/bin/env python3
"""Extract per-repetition network and cryptographic metrics from OMNeT++ .sca files.
Missing scalars are left blank/NaN; they are not silently converted to zero.
"""
from __future__ import annotations
import argparse, csv, math, re
from pathlib import Path
from collections import defaultdict

NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
SCALAR_RE = re.compile(rf'^scalar\s+(\S+)\s+(?:"([^"]+)"|(\S+))\s+({NUMBER})\s*$')
STATISTIC_RE = re.compile(r'^statistic\s+(\S+)\s+(?:"([^"]+)"|(\S+))\s*$')
FIELD_RE = re.compile(rf'^field\s+(\S+)\s+({NUMBER})\s*$')
CONFIG_RE = re.compile(r'(?P<scenario>Scenario[ABC])_(?P<level>\d+)_(?P<crypto>ECDSA|Dilithium2|Dilithium3)')
UNSIGNED_RE = re.compile(r'Unsigned_(?P<scenario>Scenario[ABC])_(?P<level>\d+)')
HIGHBW_RE = re.compile(r'HighBW50_(?P<crypto>ECDSA|MLDSA44|MLDSA65|Unsigned)')
def parse_file(path: Path) -> dict:
    scalars = defaultdict(list)
    residual = []
    module_counts = defaultdict(float)
    statistic_rtt_means_ms = []
    current_statistic = None

    for raw in path.read_text(errors='ignore').splitlines():
        line = raw.strip()

        stat_match = STATISTIC_RE.match(line)
        if stat_match:
            module, quoted_name, plain_name = stat_match.groups()
            statistic_name = quoted_name if quoted_name is not None else plain_name
            current_statistic = (module, statistic_name)
            continue

        field_match = FIELD_RE.match(line)
        if field_match and current_statistic is not None:
            field_name, field_value = field_match.groups()
            module, statistic_name = current_statistic
            if field_name == 'mean' and statistic_name == 'rtt' and module.endswith('app[0]'):
                # INET 4.6 PingApp records the RTT statistic in seconds.
                statistic_rtt_means_ms.append(float(field_value) * 1000.0)
            continue

        scalar_match = SCALAR_RE.match(line)
        if not scalar_match:
            continue
        current_statistic = None
        module, quoted_name, plain_name, value = scalar_match.groups()
        name = quoted_name if quoted_name is not None else plain_name
        val = float(value)
        scalars[name].append(val)
        if name == 'residualEnergyCapacity:last':
            residual.append(val)
        if name.startswith('routing.') or name.startswith('pqc.'):
            module_counts[name] += val

    sent = sum(scalars.get('Pings sent', [])) if scalars.get('Pings sent') else math.nan
    received = sum(scalars.get('pingRxSeq:count', [])) if scalars.get('pingRxSeq:count') else math.nan

    # Prefer the manuscript's historical convenience scalar when available;
    # otherwise use INET 4.6's native statistic block (rtt mean is in seconds).
    if scalars.get('rttMeanMs'):
        rtt = sum(scalars['rttMeanMs']) / len(scalars['rttMeanMs'])
    elif statistic_rtt_means_ms:
        rtt = sum(statistic_rtt_means_ms) / len(statistic_rtt_means_ms)
    elif scalars.get('rtt:mean'):
        rtt = sum(scalars['rtt:mean']) / len(scalars['rtt:mean']) * 1000.0
    else:
        rtt = math.nan

    energy = 100.0 - (sum(residual) / len(residual)) if residual else math.nan
    rreq = module_counts.get('routing.totalRreqSent', 0.0)
    rrep = module_counts.get('routing.totalRrepSent', 0.0)
    rerr = module_counts.get('routing.totalRerrSent', 0.0)
    sign_count = module_counts.get('pqc.totalSignCount', 0.0)
    verify_count = module_counts.get('pqc.totalVerifyCount', 0.0)
    sign_us = module_counts.get('pqc.totalSignTimeUs', 0.0)
    verify_us = module_counts.get('pqc.totalVerifyTimeUs', 0.0)
    return {
        'pings_sent': sent, 'pings_received': received,
        'PDR_pct': (received / sent * 100.0) if sent and not math.isnan(sent) else math.nan,
        'rtt_mean_ms': rtt,
        'throughput_bps': (received * 56 * 8 / 300.0) if not math.isnan(received) else math.nan,
        'avg_energy_consumed': energy,
        'routing_rreq_sent': rreq, 'routing_rrep_sent': rrep, 'routing_rerr_sent': rerr,
        'routing_overhead_ratio': ((rreq+rrep+rerr)/received) if received and not math.isnan(received) else math.nan,
        'pqc_sign_count': sign_count, 'pqc_verify_count': verify_count,
        'pqc_verify_failures': module_counts.get('pqc.totalVerifyFailures', 0.0),
        'pqc_total_sign_time_us': sign_us, 'pqc_total_verify_time_us': verify_us,
        'pqc_avg_sign_us': (sign_us/sign_count) if sign_count else math.nan,
        'pqc_avg_verify_us': (verify_us/verify_count) if verify_count else math.nan,
        'pqc_total_crypto_energy_j': module_counts.get('pqc.totalCryptoEnergyJ', math.nan),
        'node_count_energy_samples': len(residual),
    }

def metadata(path: Path):
    stem = path.stem
    m = CONFIG_RE.search(stem)
    if m:
        d = m.groupdict(); d['crypto'] = {'Dilithium2':'ML-DSA-44','Dilithium3':'ML-DSA-65'}.get(d['crypto'],d['crypto'])
        return d
    m = UNSIGNED_RE.search(stem)
    if m:
        d=m.groupdict(); d['crypto']='Unsigned'; return d
    m = HIGHBW_RE.search(stem)
    if m: return {'scenario':'HighBW50','level':'50Mbps@10mps','crypto':m.group('crypto')}
    # Also tolerate run output organised as raw/<configuration>/<file>.
    folder=path.parent.name
    m=CONFIG_RE.search(folder) or UNSIGNED_RE.search(folder) or HIGHBW_RE.search(folder)
    if m:
        d=m.groupdict()
        if 'crypto' not in d: d['crypto']='Unsigned'
        if d.get('crypto') in ('Dilithium2','Dilithium3'): d['crypto']={'Dilithium2':'ML-DSA-44','Dilithium3':'ML-DSA-65'}[d['crypto']]
        return d
    return {'scenario':'Unknown','level':'','crypto':'Unknown'}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--input', default='results/main_authenticated/raw')
    ap.add_argument('--output', default='results/analysis/main_per_repetition.csv')
    ap.add_argument('--expected-runs', type=int, default=None,
                    help='require this exact number of scalar files')
    ap.add_argument('--allow-partial', action='store_true',
                    help='allow a smoke-test subset while still validating every file')
    args=ap.parse_args()
    files=sorted(Path(args.input).rglob('*.sca'))
    if not files:
        raise SystemExit(f'No .sca files found under {args.input}')
    if args.expected_runs is not None and len(files) != args.expected_runs and not args.allow_partial:
        raise SystemExit(f'Expected {args.expected_runs} scalar files under {args.input}; found {len(files)}')

    rows=[]
    for f in files:
        meta=metadata(f)
        metrics=parse_file(f)
        if meta['scenario'] == 'Unknown':
            raise SystemExit(f'{f}: cannot identify scenario/configuration')
        if not math.isfinite(metrics['pings_sent']) or metrics['pings_sent'] <= 0:
            raise SystemExit(f'{f}: missing/invalid PingApp "Pings sent" scalar')
        if not math.isfinite(metrics['pings_received']):
            raise SystemExit(f'{f}: missing PingApp pingRxSeq:count scalar')
        expected_nodes = int(meta['level']) if meta['scenario'] == 'ScenarioA' else 50
        if metrics['node_count_energy_samples'] != expected_nodes or not math.isfinite(metrics['avg_energy_consumed']):
            raise SystemExit(
                f'{f}: expected {expected_nodes} final energy samples, '
                f'found {metrics["node_count_energy_samples"]}'
            )
        if not (0.0 <= metrics['PDR_pct'] <= 100.0):
            raise SystemExit(f'{f}: implausible PDR {metrics["PDR_pct"]}')
        if meta['crypto'] in ('ECDSA', 'ML-DSA-44', 'ML-DSA-65'):
            for field in ('pqc_sign_count', 'pqc_verify_count',
                          'pqc_total_sign_time_us', 'pqc_total_verify_time_us',
                          'pqc_total_crypto_energy_j'):
                if not math.isfinite(metrics[field]):
                    raise SystemExit(f'{f}: authenticated run is missing {field}')
            if metrics['pqc_sign_count'] <= 0 or metrics['pqc_verify_count'] <= 0:
                raise SystemExit(f'{f}: authenticated run has no sign/verify operations')
            if metrics['pqc_avg_sign_us'] <= 0 or metrics['pqc_avg_verify_us'] <= 0:
                raise SystemExit(f'{f}: invalid mean sign/verify timing')
        # RTT is undefined if no response was received; retain NaN rather than inventing zero.
        if metrics['pings_received'] > 0 and not math.isfinite(metrics['rtt_mean_ms']):
            raise SystemExit(f'{f}: PingApp received replies but neither rttMeanMs nor INET rtt statistic mean was found')
        rep_m=re.search(r'_rep(\d+)', f.stem)
        rows.append({
            'sca_file': str(f),
            **meta,
            'config': f.parent.name,
            'rep': int(rep_m.group(1)) if rep_m else '',
            **metrics
        })

    out=Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', newline='') as fp:
        writer=csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f'Extracted {len(rows)} .sca files -> {out}')
if __name__=='__main__': main()
)
STATISTIC_RE = re.compile(r'^statistic\s+(\S+)\s+(?:"([^"]+)"|(\S+))\s*
CONFIG_RE = re.compile(r'(?P<scenario>Scenario[ABC])_(?P<level>\d+)_(?P<crypto>ECDSA|Dilithium2|Dilithium3)')
UNSIGNED_RE = re.compile(r'Unsigned_(?P<scenario>Scenario[ABC])_(?P<level>\d+)')
HIGHBW_RE = re.compile(r'HighBW50_(?P<crypto>ECDSA|MLDSA44|MLDSA65|Unsigned)')

def parse_file(path: Path) -> dict:
    scalars = defaultdict(list)
    residual = []
    module_counts = defaultdict(float)
    for raw in path.read_text(errors='ignore').splitlines():
        m = SCALAR_RE.match(raw.strip())
        if not m: continue
        module, quoted_name, plain_name, value = m.groups()
        name = quoted_name if quoted_name is not None else plain_name
        val = float(value)
        scalars[name].append(val)
        if name == 'residualEnergyCapacity:last': residual.append(val)
        if name.startswith('routing.') or name.startswith('pqc.'):
            module_counts[name] += val
    sent = sum(scalars.get('Pings sent', [])) if scalars.get('Pings sent') else math.nan
    received = sum(scalars.get('pingRxSeq:count', [])) if scalars.get('pingRxSeq:count') else math.nan
    rtt_values = scalars.get('rttMeanMs', [])
    rtt = sum(rtt_values) / len(rtt_values) if rtt_values else math.nan
    energy = 100.0 - (sum(residual) / len(residual)) if residual else math.nan
    rreq = module_counts.get('routing.totalRreqSent', 0.0)
    rrep = module_counts.get('routing.totalRrepSent', 0.0)
    rerr = module_counts.get('routing.totalRerrSent', 0.0)
    sign_count = module_counts.get('pqc.totalSignCount', 0.0)
    verify_count = module_counts.get('pqc.totalVerifyCount', 0.0)
    sign_us = module_counts.get('pqc.totalSignTimeUs', 0.0)
    verify_us = module_counts.get('pqc.totalVerifyTimeUs', 0.0)
    return {
        'pings_sent': sent, 'pings_received': received,
        'PDR_pct': (received / sent * 100.0) if sent and not math.isnan(sent) else math.nan,
        'rtt_mean_ms': rtt,
        'throughput_bps': (received * 56 * 8 / 300.0) if not math.isnan(received) else math.nan,
        'avg_energy_consumed': energy,
        'routing_rreq_sent': rreq, 'routing_rrep_sent': rrep, 'routing_rerr_sent': rerr,
        'routing_overhead_ratio': ((rreq+rrep+rerr)/received) if received and not math.isnan(received) else math.nan,
        'pqc_sign_count': sign_count, 'pqc_verify_count': verify_count,
        'pqc_verify_failures': module_counts.get('pqc.totalVerifyFailures', 0.0),
        'pqc_total_sign_time_us': sign_us, 'pqc_total_verify_time_us': verify_us,
        'pqc_avg_sign_us': (sign_us/sign_count) if sign_count else math.nan,
        'pqc_avg_verify_us': (verify_us/verify_count) if verify_count else math.nan,
        'pqc_total_crypto_energy_j': module_counts.get('pqc.totalCryptoEnergyJ', math.nan),
        'node_count_energy_samples': len(residual),
    }

def metadata(path: Path):
    stem = path.stem
    m = CONFIG_RE.search(stem)
    if m:
        d = m.groupdict(); d['crypto'] = {'Dilithium2':'ML-DSA-44','Dilithium3':'ML-DSA-65'}.get(d['crypto'],d['crypto'])
        return d
    m = UNSIGNED_RE.search(stem)
    if m:
        d=m.groupdict(); d['crypto']='Unsigned'; return d
    m = HIGHBW_RE.search(stem)
    if m: return {'scenario':'HighBW50','level':'50Mbps@10mps','crypto':m.group('crypto')}
    # Also tolerate run output organised as raw/<configuration>/<file>.
    folder=path.parent.name
    m=CONFIG_RE.search(folder) or UNSIGNED_RE.search(folder) or HIGHBW_RE.search(folder)
    if m:
        d=m.groupdict()
        if 'crypto' not in d: d['crypto']='Unsigned'
        if d.get('crypto') in ('Dilithium2','Dilithium3'): d['crypto']={'Dilithium2':'ML-DSA-44','Dilithium3':'ML-DSA-65'}[d['crypto']]
        return d
    return {'scenario':'Unknown','level':'','crypto':'Unknown'}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--input', default='results/main_authenticated/raw')
    ap.add_argument('--output', default='results/analysis/main_per_repetition.csv')
    ap.add_argument('--expected-runs', type=int, default=None,
                    help='require this exact number of scalar files')
    ap.add_argument('--allow-partial', action='store_true',
                    help='allow a smoke-test subset while still validating every file')
    args=ap.parse_args()
    files=sorted(Path(args.input).rglob('*.sca'))
    if not files:
        raise SystemExit(f'No .sca files found under {args.input}')
    if args.expected_runs is not None and len(files) != args.expected_runs and not args.allow_partial:
        raise SystemExit(f'Expected {args.expected_runs} scalar files under {args.input}; found {len(files)}')

    rows=[]
    for f in files:
        meta=metadata(f)
        metrics=parse_file(f)
        if meta['scenario'] == 'Unknown':
            raise SystemExit(f'{f}: cannot identify scenario/configuration')
        if not math.isfinite(metrics['pings_sent']) or metrics['pings_sent'] <= 0:
            raise SystemExit(f'{f}: missing/invalid PingApp "Pings sent" scalar')
        if not math.isfinite(metrics['pings_received']):
            raise SystemExit(f'{f}: missing PingApp pingRxSeq:count scalar')
        expected_nodes = int(meta['level']) if meta['scenario'] == 'ScenarioA' else 50
        if metrics['node_count_energy_samples'] != expected_nodes or not math.isfinite(metrics['avg_energy_consumed']):
            raise SystemExit(
                f'{f}: expected {expected_nodes} final energy samples, '
                f'found {metrics["node_count_energy_samples"]}'
            )
        if not (0.0 <= metrics['PDR_pct'] <= 100.0):
            raise SystemExit(f'{f}: implausible PDR {metrics["PDR_pct"]}')
        if meta['crypto'] in ('ECDSA', 'ML-DSA-44', 'ML-DSA-65'):
            for field in ('pqc_sign_count', 'pqc_verify_count',
                          'pqc_total_sign_time_us', 'pqc_total_verify_time_us',
                          'pqc_total_crypto_energy_j'):
                if not math.isfinite(metrics[field]):
                    raise SystemExit(f'{f}: authenticated run is missing {field}')
            if metrics['pqc_sign_count'] <= 0 or metrics['pqc_verify_count'] <= 0:
                raise SystemExit(f'{f}: authenticated run has no sign/verify operations')
            if metrics['pqc_avg_sign_us'] <= 0 or metrics['pqc_avg_verify_us'] <= 0:
                raise SystemExit(f'{f}: invalid mean sign/verify timing')
        # RTT is undefined if no response was received; retain NaN rather than inventing zero.
        if metrics['pings_received'] > 0 and not math.isfinite(metrics['rtt_mean_ms']):
            raise SystemExit(f'{f}: PingApp received replies but rttMeanMs is missing')
        rep_m=re.search(r'_rep(\d+)', f.stem)
        rows.append({
            'sca_file': str(f),
            **meta,
            'config': f.parent.name,
            'rep': int(rep_m.group(1)) if rep_m else '',
            **metrics
        })

    out=Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', newline='') as fp:
        writer=csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f'Extracted {len(rows)} .sca files -> {out}')
if __name__=='__main__': main()
)
FIELD_RE = re.compile(rf'^field\s+(\S+)\s+({NUMBER})\s*
CONFIG_RE = re.compile(r'(?P<scenario>Scenario[ABC])_(?P<level>\d+)_(?P<crypto>ECDSA|Dilithium2|Dilithium3)')
UNSIGNED_RE = re.compile(r'Unsigned_(?P<scenario>Scenario[ABC])_(?P<level>\d+)')
HIGHBW_RE = re.compile(r'HighBW50_(?P<crypto>ECDSA|MLDSA44|MLDSA65|Unsigned)')

def parse_file(path: Path) -> dict:
    scalars = defaultdict(list)
    residual = []
    module_counts = defaultdict(float)
    for raw in path.read_text(errors='ignore').splitlines():
        m = SCALAR_RE.match(raw.strip())
        if not m: continue
        module, quoted_name, plain_name, value = m.groups()
        name = quoted_name if quoted_name is not None else plain_name
        val = float(value)
        scalars[name].append(val)
        if name == 'residualEnergyCapacity:last': residual.append(val)
        if name.startswith('routing.') or name.startswith('pqc.'):
            module_counts[name] += val
    sent = sum(scalars.get('Pings sent', [])) if scalars.get('Pings sent') else math.nan
    received = sum(scalars.get('pingRxSeq:count', [])) if scalars.get('pingRxSeq:count') else math.nan
    rtt_values = scalars.get('rttMeanMs', [])
    rtt = sum(rtt_values) / len(rtt_values) if rtt_values else math.nan
    energy = 100.0 - (sum(residual) / len(residual)) if residual else math.nan
    rreq = module_counts.get('routing.totalRreqSent', 0.0)
    rrep = module_counts.get('routing.totalRrepSent', 0.0)
    rerr = module_counts.get('routing.totalRerrSent', 0.0)
    sign_count = module_counts.get('pqc.totalSignCount', 0.0)
    verify_count = module_counts.get('pqc.totalVerifyCount', 0.0)
    sign_us = module_counts.get('pqc.totalSignTimeUs', 0.0)
    verify_us = module_counts.get('pqc.totalVerifyTimeUs', 0.0)
    return {
        'pings_sent': sent, 'pings_received': received,
        'PDR_pct': (received / sent * 100.0) if sent and not math.isnan(sent) else math.nan,
        'rtt_mean_ms': rtt,
        'throughput_bps': (received * 56 * 8 / 300.0) if not math.isnan(received) else math.nan,
        'avg_energy_consumed': energy,
        'routing_rreq_sent': rreq, 'routing_rrep_sent': rrep, 'routing_rerr_sent': rerr,
        'routing_overhead_ratio': ((rreq+rrep+rerr)/received) if received and not math.isnan(received) else math.nan,
        'pqc_sign_count': sign_count, 'pqc_verify_count': verify_count,
        'pqc_verify_failures': module_counts.get('pqc.totalVerifyFailures', 0.0),
        'pqc_total_sign_time_us': sign_us, 'pqc_total_verify_time_us': verify_us,
        'pqc_avg_sign_us': (sign_us/sign_count) if sign_count else math.nan,
        'pqc_avg_verify_us': (verify_us/verify_count) if verify_count else math.nan,
        'pqc_total_crypto_energy_j': module_counts.get('pqc.totalCryptoEnergyJ', math.nan),
        'node_count_energy_samples': len(residual),
    }

def metadata(path: Path):
    stem = path.stem
    m = CONFIG_RE.search(stem)
    if m:
        d = m.groupdict(); d['crypto'] = {'Dilithium2':'ML-DSA-44','Dilithium3':'ML-DSA-65'}.get(d['crypto'],d['crypto'])
        return d
    m = UNSIGNED_RE.search(stem)
    if m:
        d=m.groupdict(); d['crypto']='Unsigned'; return d
    m = HIGHBW_RE.search(stem)
    if m: return {'scenario':'HighBW50','level':'50Mbps@10mps','crypto':m.group('crypto')}
    # Also tolerate run output organised as raw/<configuration>/<file>.
    folder=path.parent.name
    m=CONFIG_RE.search(folder) or UNSIGNED_RE.search(folder) or HIGHBW_RE.search(folder)
    if m:
        d=m.groupdict()
        if 'crypto' not in d: d['crypto']='Unsigned'
        if d.get('crypto') in ('Dilithium2','Dilithium3'): d['crypto']={'Dilithium2':'ML-DSA-44','Dilithium3':'ML-DSA-65'}[d['crypto']]
        return d
    return {'scenario':'Unknown','level':'','crypto':'Unknown'}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--input', default='results/main_authenticated/raw')
    ap.add_argument('--output', default='results/analysis/main_per_repetition.csv')
    ap.add_argument('--expected-runs', type=int, default=None,
                    help='require this exact number of scalar files')
    ap.add_argument('--allow-partial', action='store_true',
                    help='allow a smoke-test subset while still validating every file')
    args=ap.parse_args()
    files=sorted(Path(args.input).rglob('*.sca'))
    if not files:
        raise SystemExit(f'No .sca files found under {args.input}')
    if args.expected_runs is not None and len(files) != args.expected_runs and not args.allow_partial:
        raise SystemExit(f'Expected {args.expected_runs} scalar files under {args.input}; found {len(files)}')

    rows=[]
    for f in files:
        meta=metadata(f)
        metrics=parse_file(f)
        if meta['scenario'] == 'Unknown':
            raise SystemExit(f'{f}: cannot identify scenario/configuration')
        if not math.isfinite(metrics['pings_sent']) or metrics['pings_sent'] <= 0:
            raise SystemExit(f'{f}: missing/invalid PingApp "Pings sent" scalar')
        if not math.isfinite(metrics['pings_received']):
            raise SystemExit(f'{f}: missing PingApp pingRxSeq:count scalar')
        expected_nodes = int(meta['level']) if meta['scenario'] == 'ScenarioA' else 50
        if metrics['node_count_energy_samples'] != expected_nodes or not math.isfinite(metrics['avg_energy_consumed']):
            raise SystemExit(
                f'{f}: expected {expected_nodes} final energy samples, '
                f'found {metrics["node_count_energy_samples"]}'
            )
        if not (0.0 <= metrics['PDR_pct'] <= 100.0):
            raise SystemExit(f'{f}: implausible PDR {metrics["PDR_pct"]}')
        if meta['crypto'] in ('ECDSA', 'ML-DSA-44', 'ML-DSA-65'):
            for field in ('pqc_sign_count', 'pqc_verify_count',
                          'pqc_total_sign_time_us', 'pqc_total_verify_time_us',
                          'pqc_total_crypto_energy_j'):
                if not math.isfinite(metrics[field]):
                    raise SystemExit(f'{f}: authenticated run is missing {field}')
            if metrics['pqc_sign_count'] <= 0 or metrics['pqc_verify_count'] <= 0:
                raise SystemExit(f'{f}: authenticated run has no sign/verify operations')
            if metrics['pqc_avg_sign_us'] <= 0 or metrics['pqc_avg_verify_us'] <= 0:
                raise SystemExit(f'{f}: invalid mean sign/verify timing')
        # RTT is undefined if no response was received; retain NaN rather than inventing zero.
        if metrics['pings_received'] > 0 and not math.isfinite(metrics['rtt_mean_ms']):
            raise SystemExit(f'{f}: PingApp received replies but rttMeanMs is missing')
        rep_m=re.search(r'_rep(\d+)', f.stem)
        rows.append({
            'sca_file': str(f),
            **meta,
            'config': f.parent.name,
            'rep': int(rep_m.group(1)) if rep_m else '',
            **metrics
        })

    out=Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', newline='') as fp:
        writer=csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f'Extracted {len(rows)} .sca files -> {out}')
if __name__=='__main__': main()
)
CONFIG_RE = re.compile(r'(?P<scenario>Scenario[ABC])_(?P<level>\d+)_(?P<crypto>ECDSA|Dilithium2|Dilithium3)')
UNSIGNED_RE = re.compile(r'Unsigned_(?P<scenario>Scenario[ABC])_(?P<level>\d+)')
HIGHBW_RE = re.compile(r'HighBW50_(?P<crypto>ECDSA|MLDSA44|MLDSA65|Unsigned)')

def parse_file(path: Path) -> dict:
    scalars = defaultdict(list)
    residual = []
    module_counts = defaultdict(float)
    for raw in path.read_text(errors='ignore').splitlines():
        m = SCALAR_RE.match(raw.strip())
        if not m: continue
        module, quoted_name, plain_name, value = m.groups()
        name = quoted_name if quoted_name is not None else plain_name
        val = float(value)
        scalars[name].append(val)
        if name == 'residualEnergyCapacity:last': residual.append(val)
        if name.startswith('routing.') or name.startswith('pqc.'):
            module_counts[name] += val
    sent = sum(scalars.get('Pings sent', [])) if scalars.get('Pings sent') else math.nan
    received = sum(scalars.get('pingRxSeq:count', [])) if scalars.get('pingRxSeq:count') else math.nan
    rtt_values = scalars.get('rttMeanMs', [])
    rtt = sum(rtt_values) / len(rtt_values) if rtt_values else math.nan
    energy = 100.0 - (sum(residual) / len(residual)) if residual else math.nan
    rreq = module_counts.get('routing.totalRreqSent', 0.0)
    rrep = module_counts.get('routing.totalRrepSent', 0.0)
    rerr = module_counts.get('routing.totalRerrSent', 0.0)
    sign_count = module_counts.get('pqc.totalSignCount', 0.0)
    verify_count = module_counts.get('pqc.totalVerifyCount', 0.0)
    sign_us = module_counts.get('pqc.totalSignTimeUs', 0.0)
    verify_us = module_counts.get('pqc.totalVerifyTimeUs', 0.0)
    return {
        'pings_sent': sent, 'pings_received': received,
        'PDR_pct': (received / sent * 100.0) if sent and not math.isnan(sent) else math.nan,
        'rtt_mean_ms': rtt,
        'throughput_bps': (received * 56 * 8 / 300.0) if not math.isnan(received) else math.nan,
        'avg_energy_consumed': energy,
        'routing_rreq_sent': rreq, 'routing_rrep_sent': rrep, 'routing_rerr_sent': rerr,
        'routing_overhead_ratio': ((rreq+rrep+rerr)/received) if received and not math.isnan(received) else math.nan,
        'pqc_sign_count': sign_count, 'pqc_verify_count': verify_count,
        'pqc_verify_failures': module_counts.get('pqc.totalVerifyFailures', 0.0),
        'pqc_total_sign_time_us': sign_us, 'pqc_total_verify_time_us': verify_us,
        'pqc_avg_sign_us': (sign_us/sign_count) if sign_count else math.nan,
        'pqc_avg_verify_us': (verify_us/verify_count) if verify_count else math.nan,
        'pqc_total_crypto_energy_j': module_counts.get('pqc.totalCryptoEnergyJ', math.nan),
        'node_count_energy_samples': len(residual),
    }

def metadata(path: Path):
    stem = path.stem
    m = CONFIG_RE.search(stem)
    if m:
        d = m.groupdict(); d['crypto'] = {'Dilithium2':'ML-DSA-44','Dilithium3':'ML-DSA-65'}.get(d['crypto'],d['crypto'])
        return d
    m = UNSIGNED_RE.search(stem)
    if m:
        d=m.groupdict(); d['crypto']='Unsigned'; return d
    m = HIGHBW_RE.search(stem)
    if m: return {'scenario':'HighBW50','level':'50Mbps@10mps','crypto':m.group('crypto')}
    # Also tolerate run output organised as raw/<configuration>/<file>.
    folder=path.parent.name
    m=CONFIG_RE.search(folder) or UNSIGNED_RE.search(folder) or HIGHBW_RE.search(folder)
    if m:
        d=m.groupdict()
        if 'crypto' not in d: d['crypto']='Unsigned'
        if d.get('crypto') in ('Dilithium2','Dilithium3'): d['crypto']={'Dilithium2':'ML-DSA-44','Dilithium3':'ML-DSA-65'}[d['crypto']]
        return d
    return {'scenario':'Unknown','level':'','crypto':'Unknown'}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--input', default='results/main_authenticated/raw')
    ap.add_argument('--output', default='results/analysis/main_per_repetition.csv')
    ap.add_argument('--expected-runs', type=int, default=None,
                    help='require this exact number of scalar files')
    ap.add_argument('--allow-partial', action='store_true',
                    help='allow a smoke-test subset while still validating every file')
    args=ap.parse_args()
    files=sorted(Path(args.input).rglob('*.sca'))
    if not files:
        raise SystemExit(f'No .sca files found under {args.input}')
    if args.expected_runs is not None and len(files) != args.expected_runs and not args.allow_partial:
        raise SystemExit(f'Expected {args.expected_runs} scalar files under {args.input}; found {len(files)}')

    rows=[]
    for f in files:
        meta=metadata(f)
        metrics=parse_file(f)
        if meta['scenario'] == 'Unknown':
            raise SystemExit(f'{f}: cannot identify scenario/configuration')
        if not math.isfinite(metrics['pings_sent']) or metrics['pings_sent'] <= 0:
            raise SystemExit(f'{f}: missing/invalid PingApp "Pings sent" scalar')
        if not math.isfinite(metrics['pings_received']):
            raise SystemExit(f'{f}: missing PingApp pingRxSeq:count scalar')
        expected_nodes = int(meta['level']) if meta['scenario'] == 'ScenarioA' else 50
        if metrics['node_count_energy_samples'] != expected_nodes or not math.isfinite(metrics['avg_energy_consumed']):
            raise SystemExit(
                f'{f}: expected {expected_nodes} final energy samples, '
                f'found {metrics["node_count_energy_samples"]}'
            )
        if not (0.0 <= metrics['PDR_pct'] <= 100.0):
            raise SystemExit(f'{f}: implausible PDR {metrics["PDR_pct"]}')
        if meta['crypto'] in ('ECDSA', 'ML-DSA-44', 'ML-DSA-65'):
            for field in ('pqc_sign_count', 'pqc_verify_count',
                          'pqc_total_sign_time_us', 'pqc_total_verify_time_us',
                          'pqc_total_crypto_energy_j'):
                if not math.isfinite(metrics[field]):
                    raise SystemExit(f'{f}: authenticated run is missing {field}')
            if metrics['pqc_sign_count'] <= 0 or metrics['pqc_verify_count'] <= 0:
                raise SystemExit(f'{f}: authenticated run has no sign/verify operations')
            if metrics['pqc_avg_sign_us'] <= 0 or metrics['pqc_avg_verify_us'] <= 0:
                raise SystemExit(f'{f}: invalid mean sign/verify timing')
        # RTT is undefined if no response was received; retain NaN rather than inventing zero.
        if metrics['pings_received'] > 0 and not math.isfinite(metrics['rtt_mean_ms']):
            raise SystemExit(f'{f}: PingApp received replies but rttMeanMs is missing')
        rep_m=re.search(r'_rep(\d+)', f.stem)
        rows.append({
            'sca_file': str(f),
            **meta,
            'config': f.parent.name,
            'rep': int(rep_m.group(1)) if rep_m else '',
            **metrics
        })

    out=Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', newline='') as fp:
        writer=csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f'Extracted {len(rows)} .sca files -> {out}')
if __name__=='__main__': main()
