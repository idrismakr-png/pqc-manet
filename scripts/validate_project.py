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
    assert '*.radioMedium.sameTransmissionStartTimeCheck = "ignore"' in body, f"{label}: simultaneous transmission check must be ignored for unit-disk model"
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
    expected_destination = nodes - 1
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
assert "*.host[1].numApps = 1" in high_ini, "high-bandwidth UDP source application is not instantiated"
assert "*.host[49].numApps = 1" in high_ini, "high-bandwidth UDP sink application is not instantiated"
assert '*.host[1].app[0].messageLength = 512B' in high_ini
assert '*.host[1].app[0].sendInterval = 0.125s' in high_ini
assert '*.host[1].app[0].startTime = 5s' in high_ini
assert '*.host[1].app[0].stopTime = 295s' in high_ini
assert '*.host[49].app[0].localPort = 5000' in high_ini

# Validate the actual one-factor-at-a-time values, not only the config names.
main_general = main_ini.split("[Config ", 1)[0]
unsigned_general = unsigned_ini.split("[Config ", 1)[0]
for general_label, general_body in (
    ("authenticated", main_general),
    ("unsigned", unsigned_general),
):
    assert "*.numHosts = 50" in general_body, f"{general_label}: fixed node reference must be 50"
    assert "**.mobility.speed = 10 mps" in general_body, f"{general_label}: fixed speed reference must be 10 m/s"
    assert "*.host[0].app[0].sendInterval = 0.25s" in general_body, f"{general_label}: fixed traffic reference must be 4 pps"
    assert "MassMobility" in general_body, f"{general_label}: expected MassMobility"
    assert "**.host[*].mobility.changeInterval = normal(5s, 0.1s)" in general_body
    assert "**.host[*].mobility.angleDelta = normal(0deg, 30deg)" in general_body
    for area_axis in ("X", "Y"):
        assert f"**.mobility.constraintAreaMax{area_axis} = 1000m" in general_body
        assert f"**.mobility.constraintAreaMin{area_axis} = 0m" in general_body
    assert "**.aodv.activeRouteTimeout = 3s" in general_body

def require_line(block, line, label):
    assert line in block, f"{label}: expected setting not found: {line}"

def check_algorithm_children(scenario, level):
    base_name = f"{scenario}_{level}_ECDSA"
    base = config_block(main_ini, base_name)
    require_line(base, '**.cryptoAlgorithm = "ECDSA"', base_name)
    require_line(base, "**.pqcEnabled = true", base_name)
    for algorithm in ("Dilithium2", "Dilithium3"):
        name = f"{scenario}_{level}_{algorithm}"
        block = config_block(main_ini, name)
        require_line(block, f"extends = {base_name}", name)
        require_line(block, f'**.cryptoAlgorithm = "{algorithm}"', name)

for nodes in (25, 50, 75, 100):
    level = str(nodes)
    main_block = config_block(main_ini, f"ScenarioA_{level}_ECDSA")
    unsigned_block = config_block(unsigned_ini, f"Unsigned_ScenarioA_{level}")
    destination = nodes - 1
    for label, block in (
        (f"ScenarioA_{nodes}_ECDSA", main_block),
        (f"Unsigned_ScenarioA_{nodes}", unsigned_block),
    ):
        require_line(block, f"*.numHosts = {nodes}", label)
        require_line(block, f'*.host[0].app[0].destAddr = "host[{destination}](ipv4)"', label)
    require_line(unsigned_block, "**.mobility.speed = 10 mps", f"Unsigned_ScenarioA_{nodes}")
    require_line(unsigned_block, "*.host[0].app[0].sendInterval = 0.25s", f"Unsigned_ScenarioA_{nodes}")
    check_algorithm_children("ScenarioA", level)

for speed in (0, 5, 10, 15, 20):
    level = f"{speed:02d}"
    main_block = config_block(main_ini, f"ScenarioB_{level}_ECDSA")
    require_line(main_block, "*.numHosts = 50", f"ScenarioB_{level}")
    require_line(main_block, f"**.mobility.speed = {speed} mps", f"ScenarioB_{level}")
    require_line(main_block, '*.host[0].app[0].destAddr = "host[49](ipv4)"', f"ScenarioB_{level}")
    unsigned_name = "Unsigned_ScenarioA_50" if speed == 10 else f"Unsigned_ScenarioB_{level}"
    unsigned_block = config_block(unsigned_ini, unsigned_name)
    require_line(unsigned_block, "*.numHosts = 50", unsigned_name)
    require_line(unsigned_block, f"**.mobility.speed = {speed} mps", unsigned_name)
    require_line(unsigned_block, "*.host[0].app[0].sendInterval = 0.25s", unsigned_name)
    require_line(unsigned_block, '*.host[0].app[0].destAddr = "host[49](ipv4)"', unsigned_name)
    check_algorithm_children("ScenarioB", level)

for rate in (1, 2, 4, 8):
    level = f"{rate:02d}"
    expected_interval = 1.0 / rate
    main_block = config_block(main_ini, f"ScenarioC_{level}_ECDSA")
    require_line(main_block, "*.numHosts = 50", f"ScenarioC_{level}")
    require_line(main_block, "**.mobility.speed = 10 mps", f"ScenarioC_{level}")
    if rate == 4:
        unsigned_name = "Unsigned_ScenarioA_50"
    else:
        unsigned_name = f"Unsigned_ScenarioC_{level}"
    unsigned_block = config_block(unsigned_ini, unsigned_name)
    require_line(unsigned_block, "*.numHosts = 50", unsigned_name)
    require_line(unsigned_block, "**.mobility.speed = 10 mps", unsigned_name)
    for label, block in ((f"ScenarioC_{level}", main_block), (unsigned_name, unsigned_block)):
        match = re.search(
            r'\*\.host\[0\]\.app\[0\]\.sendInterval\s*=\s*([0-9.]+)s',
            block,
        )
        assert match, f"{label}: sendInterval missing"
        assert abs(float(match.group(1)) - expected_interval) < 1e-12, (
            f"{label}: expected {expected_interval} s ({rate} pps), found {match.group(1)} s"
        )
    require_line(main_block, '*.host[0].app[0].destAddr = "host[49](ipv4)"', f"ScenarioC_{level}")
    require_line(unsigned_block, '*.host[0].app[0].destAddr = "host[49](ipv4)"', unsigned_name)
    check_algorithm_children("ScenarioC", level)


# Timing instrumentation follows the dissertation's specified high_resolution_clock.
# Keep the standalone wrapper sources byte-identical to the INET overlay copies.
for standalone_path, inet_path in (
    ("src/DilithiumScheme.cpp", "patches/inet_overlay/inet/src/inet/routing/aodv/DilithiumScheme.cc"),
    ("src/ECDSAScheme.cpp", "patches/inet_overlay/inet/src/inet/routing/aodv/ECDSAScheme.cc"),
):
    standalone_source = read(standalone_path)
    inet_source = read(inet_path)
    assert standalone_source == inet_source, (
        f"Standalone and INET wrapper sources diverge: {standalone_path} vs {inet_path}"
    )
    assert "std::chrono::high_resolution_clock::now()" in standalone_source, (
        f"{standalone_path}: dissertation timing clock is not used"
    )
    assert "std::chrono::steady_clock" not in standalone_source, (
        f"{standalone_path}: found non-manuscript timing clock"
    )

dilithium_source = read("src/DilithiumScheme.cpp")
assert 'algorithm == "Dilithium2" || algorithm == "ML-DSA-44"' in dilithium_source
assert 'algorithm == "Dilithium3" || algorithm == "ML-DSA-65"' in dilithium_source
assert "OQS_SIG_alg_ml_dsa_44" in dilithium_source
assert "OQS_SIG_alg_ml_dsa_65" in dilithium_source


# Protect the actual Table 3.3 AODV authentication scope from silent drift.
def cpp_function_body(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 0
    for offset in range(opening, len(source)):
        if source[offset] == "{":
            depth += 1
        elif source[offset] == "}":
            depth -= 1
            if depth == 0:
                return source[opening : offset + 1]
    raise AssertionError(f"Unclosed C++ function body: {signature}")

aodv_source = read("patches/inet_overlay/inet/src/inet/routing/aodv/Aodv.cc")
packet_source = read("patches/inet_overlay/inet/src/inet/routing/aodv/AodvControlPackets.msg")
energy_source = read("patches/inet_overlay/inet/src/inet/power/storage/SimpleEpEnergyStorage.cc")

serializer = cpp_function_body(
    aodv_source,
    "std::vector<uint8_t> Aodv::serializeAodvMessage(",
)
assert "pkt->getPacketType()" in serializer, "Table 3.3 packetType is not signed"
rreq_branch = serializer.split("if (auto rreq", 1)[1].split("else if (auto rrep", 1)[0]
rreq_fields = [
    "rreq->getRreqId()",
    "rreq->getOriginatorAddr()",
    "rreq->getOriginatorSeqNum()",
    "rreq->getDestAddr()",
    "rreq->getDestSeqNum()",
]
positions = [rreq_branch.find(field) for field in rreq_fields]
assert all(position >= 0 for position in positions) and positions == sorted(positions), (
    "RREQ signed fields differ from Table 3.3 or are missing"
)
rrep_branch = serializer.split("else if (auto rrep", 1)[1].split("else if (auto rerr", 1)[0]
rrep_fields = [
    "rrep->getDestAddr()",
    "rrep->getDestSeqNum()",
    "rrep->getOriginatorAddr()",
    "rrep->getLifeTime()",
]
positions = [rrep_branch.find(field) for field in rrep_fields]
assert all(position >= 0 for position in positions) and positions == sorted(positions), (
    "RREP signed fields differ from Table 3.3 or are missing"
)
rerr_branch = serializer.split("else if (auto rerr", 1)[1]
for field in ("getUnreachableNodesArraySize()", "getUnreachableNodes(i)", "node.addr", "node.seqNum"):
    assert field in rerr_branch, f"RERR Table 3.3 field is missing: {field}"
for mutable_field in ("getHopCount()", "getHopLimit()", "getPrefixSize()", "getNoDeleteFlag()"):
    assert mutable_field not in serializer, (
        f"Per-hop or excluded AODV field unexpectedly entered the signed payload: {mutable_field}"
    )

signing = cpp_function_body(aodv_source, "void Aodv::signOutgoingPacket(")
for token in ("case RREQ:", "case RREP:", "case RERR:", "case RREPACK:", "pkt->getSignatureArraySize() > 0"):
    assert token in signing, f"Outgoing AODV signing scope is missing {token}"
rrepack_case = signing.split("case RREPACK:", 1)[1].split("default:", 1)[0]
assert "supportedForSigning = true" not in rrepack_case, "RREP-ACK must remain unsigned"

# AODV may update the authenticated RREQ destination sequence number during
# forwarding. The old signature/key extension must be removed before the
# forwarding node signs the modified copy, and the old received packet remains
# untouched.
clear_signature = cpp_function_body(aodv_source, "void Aodv::clearPacketSignature(")
for token in (
    "pkt->setSignatureArraySize(0)",
    "pkt->setPublicKeyArraySize(0)",
    "pkt->getChunkLength() - extensionLength",
):
    assert token in clear_signature, f"Signature replacement is missing {token}"
rreq_handler = cpp_function_body(aodv_source, "void Aodv::handleRREQ(")
forwarding = rreq_handler.split("if (timeToLive > 0", 1)[1].split("\n    }\n    else", 1)[0]
for token in (
    "auto outgoingRREQ = dynamicPtrCast<Rreq>(rreq->dupShared())",
    "forwardedDestSeqNum != receivedDestSeqNum",
    "outgoingRREQ->setDestSeqNum(forwardedDestSeqNum)",
    "clearPacketSignature(outgoingRREQ)",
    "forwardRREQ(outgoingRREQ, timeToLive)",
):
    assert token in forwarding, f"RREQ forwarding authentication fix is missing {token}"
assert forwarding.index("clearPacketSignature(outgoingRREQ)") < forwarding.index("forwardRREQ(outgoingRREQ"), (
    "Modified RREQ must be re-signed by sendAODVPacket before transmission"
)
rrep_handler = cpp_function_body(aodv_source, "void Aodv::handleRREP(")
rerr_handler = cpp_function_body(aodv_source, "void Aodv::handleRERR(")
assert "verifyIncomingPacket(rreq)" in rreq_handler, "Incoming RREQ verification is missing"
assert "verifyIncomingPacket(rrep)" in rrep_handler, "Incoming RREP verification is missing"
assert "verifyIncomingPacket" not in rerr_handler, (
    "Incoming RERR verification is outside the dissertation's implemented scope"
)
assert "uint8_t signature[] @opaque;" in packet_source
assert "uint8_t publicKey[] @opaque;" in packet_source
assert "double signTimeUs = 0;" in packet_source
assert "double verifyTimeUs = 0;" in packet_source

assert "constexpr double PQC_CPU_POWER_W = 0.1;" in aodv_source, "CPU power must remain 100 mW"
energy_accounting = cpp_function_body(aodv_source, "void Aodv::accountCryptoEnergy(")
assert "PQC_CPU_POWER_W * durationUs / 1000000.0" in energy_accounting
assert "storage->drainBy(energyJ);" in energy_accounting
assert "void SimpleEpEnergyStorage::drainBy(double amountJoules)" in energy_source

# The 6.3.0 execution environment is the headless Cmdenv runtime needed by
# AODV, not the unused Qt/Scave/sample-development stack.
provision_script = read("scripts/provision_ubuntu_24_04.sh")
assert "BASE=common nedxml sim envir cmdenv utils" in provision_script
assert "make MODE=release base -j${JOBS:-4}" in provision_script
assert "opp_run" in read("scripts/check_environment.sh")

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
