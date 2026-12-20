#!/usr/bin/env python3
"""Verify manuscript-aligned scenario counts and core experimental parameters."""
from pathlib import Path
import os
import re

ROOT = Path(__file__).resolve().parents[1]
def read(path): return (ROOT / path).read_text()
def configs(path): return re.findall(r'^\[Config\s+([^\]]+)\]', read(path), re.M)

main = configs("simulations/scenarios.ini")
unsigned = configs("simulations/unsigned_aodv.ini")
highbw = configs("simulations/high_bandwidth_50mbps.ini")

expected_unsigned = (
    [f"Unsigned_ScenarioA_{n}" for n in (25, 50, 75, 100)] +
    [f"Unsigned_ScenarioB_{v:02d}" for v in (0, 5, 15, 20)] +
    [f"Unsigned_ScenarioC_{v:02d}" for v in (1, 2, 8)]
)
expected_main = [
    f"ScenarioA_{nodes}_{algorithm}"
    for nodes in (25, 50, 75, 100)
    for algorithm in ("ECDSA", "Dilithium2", "Dilithium3")
] + [
    f"ScenarioB_{speed:02d}_{algorithm}"
    for speed in (0, 5, 10, 15, 20)
    for algorithm in ("ECDSA", "Dilithium2", "Dilithium3")
] + [
    f"ScenarioC_{rate:02d}_{algorithm}"
    for rate in (1, 2, 4, 8)
    for algorithm in ("ECDSA", "Dilithium2", "Dilithium3")
]
assert main == expected_main, (
    "Authenticated A/B/C configuration matrix differs from dissertation design. "
    f"Expected {expected_main}; found {main}"
)
assert len(set(main)) == 39, "Authenticated configuration names are not unique"
assert unsigned == expected_unsigned, (
    "Unsigned baseline does not match final Appendix D.2 conditions. "
    f"Expected {expected_unsigned}; found {unsigned}"
)
assert len(highbw) == 4, f"Expected 4 high-bandwidth configurations, found {len(highbw)}"
assert highbw == ["HighBW50_ECDSA", "HighBW50_MLDSA44", "HighBW50_MLDSA65", "HighBW50_Unsigned"]

main_ini = read("simulations/scenarios.ini")
unsigned_ini = read("simulations/unsigned_aodv.ini")
high_ini = read("simulations/high_bandwidth_50mbps.ini")
for label, body in [("authenticated", main_ini), ("unsigned", unsigned_ini), ("high-bandwidth", high_ini)]:
    assert "network = inet.examples.aodv.AODVNetwork" in body, f"{label}: network NED path mismatch"
    assert "sim-time-limit = 300s" in body, f"{label}: simulation duration must be 300s"
    assert "*.host[0].app[0].packetSize = 56B" in body, f"{label}: PingApp packet size must be 56 B"
    assert (
        "**.app[0].rtt.result-recording-modes = +stats" in body
        or "*.host[0].app[0].rtt.result-recording-modes = +stats" in body
    ), f"{label}: PingApp RTT statistic recording missing"
    assert "**.energyStorage.nominalCapacity = 100 J" in body, f"{label}: 100 J budget missing"
    assert "**.energyManagement.nodeShutdownCapacity = 0J" in body, f"{label}: zero shutdown threshold missing"
    assert '**.wlan[*].radio.energySourceModule = "^.^.energyStorage"' in body, f"{label}: radio energy source not linked to node storage"
    assert '**.wlan[*].radio.energyConsumer.typename = "StateBasedEpEnergyConsumer"' in body, f"{label}: radio-state energy consumer missing"
    assert '**.wlan[*].radio.typename = "GenericRadio"' in body, f"{label}: INET 4.6 GenericRadio type missing"
    assert '**.wlan[*].radio.signalAnalogRepresentation = "unitDisk"' in body, f"{label}: unit-disk signal representation missing"
    assert "**.wlan[*].radio.transmitter.analogModel.communicationRange = 250m" in body, f"{label}: 250 m communication range missing"
    assert "**.wlan[*].radio.transmitter.communicationRange" not in body, f"{label}: invalid legacy radio range path"
    assert '"UnitDiskRadio"' not in body, f"{label}: non-existent UnitDiskRadio NED type"
    for parameter, value in {
        "offPowerConsumption":"0mW",
        "sleepPowerConsumption":"1mW",
        "switchingPowerConsumption":"1mW",
        "receiverIdlePowerConsumption":"2mW",
        "receiverBusyPowerConsumption":"5mW",
        "receiverReceivingPowerConsumption":"10mW",
        "transmitterIdlePowerConsumption":"2mW",
        "transmitterTransmittingPowerConsumption":"100mW",
    }.items():
        assert f"**.wlan[*].radio.energyConsumer.{parameter} = {value}" in body, f"{label}: incorrect/missing {parameter}"
    assert "**.energyConsumer.typename" not in body, f"{label}: node-level energy consumer is misconfigured"

assert "repeat = 10" in main_ini and "repeat = 10" in unsigned_ini
assert "repeat = 3" in high_ini
assert "**.wlan[*].bitrate = 2Mbps" in main_ini and "**.wlan[*].bitrate = 2Mbps" in unsigned_ini
assert "**.wlan[*].bitrate = 50Mbps" in high_ini
assert "pqcEnabled = false" in unsigned_ini
assert not re.search(r"\*\*\.pqcEnabled\s*=\s*true", unsigned_ini), "Unsigned baseline enables signatures"
assert "**.cryptoAlgorithm = \"Dilithium2\"" in main_ini
assert "**.cryptoAlgorithm = \"Dilithium3\"" in main_ini
def config_block(body, name):
    match = re.search(
        rf"^\[Config {re.escape(name)}\](.*?)(?=^\[Config |\Z)",
        body,
        re.M | re.S,
    )
    if not match:
        raise AssertionError(f"Missing configuration block: {name}")
    return match.group(1)

# Signed/unsigned density cases must use the same last-node destination.
for nodes in (25, 50, 75, 100):
    main_block = config_block(main_ini, f"ScenarioA_{nodes}_ECDSA")
    unsigned_block = config_block(unsigned_ini, f"Unsigned_ScenarioA_{nodes}")
    destination_pattern = re.compile(
        r'\*\.host\[0\]\.app\[0\]\.destAddr\s*=\s*"host\[(\d+)\]\(ipv4\)"'
    )
    main_match = destination_pattern.search(main_block)
    unsigned_match = destination_pattern.search(unsigned_block)
    assert main_match and unsigned_match, f"{nodes}-node density run must explicitly set destination"
    main_destination = int(main_match.group(1))
    unsigned_destination = int(unsigned_match.group(1))
    expected_destination = 24 if nodes == 25 else 49
    assert main_destination == expected_destination, (
        f"Authenticated ScenarioA_{nodes} must target host[{expected_destination}]; "
        f"found host[{main_destination}]"
    )
    assert unsigned_destination == main_destination, (
        f"Unsigned ScenarioA_{nodes} targets host[{unsigned_destination}], "
        f"but authenticated targets host[{main_destination}]"
    )

for speed in (0, 5, 10, 15, 20):
    main_block = config_block(main_ini, f"ScenarioB_{speed:02d}_ECDSA")
    if speed == 10:
        unsigned_block = config_block(unsigned_ini, "Unsigned_ScenarioA_50")
    elif speed == 0:
        unsigned_block = config_block(unsigned_ini, "Unsigned_ScenarioB_00")
    else:
        unsigned_block = config_block(unsigned_ini, f"Unsigned_ScenarioB_{speed:02d}")
    assert 'destAddr = "host[49](ipv4)"' in main_block
    assert 'destAddr = "host[49](ipv4)"' in unsigned_block

for rate in (1, 2, 4, 8):
    main_block = config_block(main_ini, f"ScenarioC_{rate:02d}_ECDSA")
    if rate == 4:
        unsigned_block = config_block(unsigned_ini, "Unsigned_ScenarioA_50")
    else:
        unsigned_block = config_block(unsigned_ini, f"Unsigned_ScenarioC_{rate:02d}")
    assert 'destAddr = "host[49](ipv4)"' in main_block
    assert 'destAddr = "host[49](ipv4)"' in unsigned_block

assert "UdpBasicApp" in high_ini and "UdpSink" in high_ini
assert '*.host[1].app[0].messageLength = 512B' in high_ini
assert '*.host[1].app[0].sendInterval = 0.125s' in high_ini
assert '*.host[1].app[0].startTime = 5s' in high_ini
assert '*.host[1].app[0].stopTime = 295s' in high_ini
assert '*.host[49].app[0].localPort = 5000' in high_ini

missing_exec = [
    str(path.relative_to(ROOT))
    for path in (ROOT / "scripts").glob("*.sh")
    if not os.access(path, os.X_OK)
]
assert not missing_exec, f"Shell scripts must have executable Git mode: {missing_exec}"
print("PASS: all shell scripts have executable Git mode")
print("PASS: authenticated AODV = 39 configs x 10 reps = 390 runs")
print("PASS: unsigned AODV = 11 Appendix D.2 conditions x 10 reps = 110 runs")
print("PASS: 50 Mbps experiment = 4 configs x 3 reps = 12 runs")
print("PASS: 300 s, PingApp RTT statistics, 100 J budget, 0 J shutdown, Table 4.5 radio-state power draws")
print("PASS: 2 Mbps and 50 Mbps channels; INET 4.6 GenericRadio/unitDisk and radio consumer wiring")
print("NOTE: Table 3.10 workload arithmetic and Appendix D.2 condition rows differ;")
print("      configuration set follows the 11 conditions actually tabulated in Appendix D.2.")
