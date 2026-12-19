#include <oqs/oqs.h>
#include <openssl/sha.h>
#include <iostream>
#include <vector>
#include <string>
#include <cstring>
#include <iomanip>
#include <fstream>
#include <stdexcept>
#include <utility>
#include <cstdint>
#include <limits>

// =============================================================================
// EXPERIMENT B ΓÇö SYNTHETIC NEGATIVE CONTROL
//
// Purpose:
//   This program is a synthesized light-weight verifier used as a negative
//   control.
//   The published description in Priyavani and Kowsalya (2026), Section
//   5.2.2, does not include sufficient algorithmic detail (parameter set,
//   compression procedure, verification rules) to enable
//   reproduction. This program is therefore provided as a synthetic
//   counterexample, not as a test of their scheme.
//
// What this program does:
//   It runs the SAME 24 tests as Experiment A (S1a/b, S2a-d, S3, S4,
//   S5a-d, S6a/b, T1-T10) against a "verifier" that:
//     1. Compares a SHA-256 hash of the message to a stored reference hash.
//     2. Compares only the first 50% of the candidate signature bytes to
//        a stored reference signature.
//     3. Ignores the public key entirely.
//
// Interpretation:
//   - Tests where the synthetic verifier matches correct-verifier
//     behaviour (e.g. rejecting a message bit flip) show that even a
//     weak verifier detects some attacks.
//   - Tests where the synthetic verifier ACCEPTS a tampered input show
//     what a broken verifier does.
//   - The output CSV matches Experiment A's format for direct
//     comparison. In Experiment B, test_pass == false means the
//     synthetic verifier diverged from correct behaviour ΓÇö which is
//     expected for a negative control.
//
// See thesis Section 4.5 for the full discussion and the limitation
// statement regarding Experiment C.
// =============================================================================

// --- Shared types (identical to Experiment A) ---

struct RREQ {
    uint32_t rreqId;
    uint32_t originatorSeqNum;
    std::string originatorAddr;
    std::string destAddr;
    uint8_t hopCount;
};

struct KeyPair {
    std::vector<uint8_t> publicKey;
    std::vector<uint8_t> secretKey;
};

struct TestResult {
    std::string testId;
    std::string testName;
    std::string expected;
    std::string actual;
    bool testPass;
    std::string notes;
};

// --- Canonical serialization (identical to Experiment A) ---

std::vector<uint8_t> serializeForSigning(const RREQ& r) {
    std::vector<uint8_t> buf;
    auto pushU32 = [&](uint32_t v) {
        buf.push_back(static_cast<uint8_t>((v >> 24) & 0xFF));
        buf.push_back(static_cast<uint8_t>((v >> 16) & 0xFF));
        buf.push_back(static_cast<uint8_t>((v >>  8) & 0xFF));
        buf.push_back(static_cast<uint8_t>( v        & 0xFF));
    };
    auto pushString = [&](const std::string& value) {
        if (value.size() > std::numeric_limits<uint32_t>::max()) {
            throw std::length_error("RREQ string field exceeds uint32 length limit");
        }
        pushU32(static_cast<uint32_t>(value.size()));
        buf.insert(buf.end(), value.begin(), value.end());
    };
    pushU32(r.rreqId);
    pushU32(r.originatorSeqNum);
    pushString(r.originatorAddr);
    pushString(r.destAddr);
    return buf;
}

// --- Real ML-DSA-44 wrappers (used only to build the fixture) ---

KeyPair makeKeyPair(OQS_SIG* sig) {
    KeyPair kp;
    kp.publicKey.resize(sig->length_public_key);
    kp.secretKey.resize(sig->length_secret_key);
    if (OQS_SIG_keypair(sig, kp.publicKey.data(), kp.secretKey.data()) != OQS_SUCCESS) {
        throw std::runtime_error("ML-DSA key generation failed");
    }
    return kp;
}

std::vector<uint8_t> signPayload(OQS_SIG* sig,
                                 const std::vector<uint8_t>& payload,
                                 const std::vector<uint8_t>& secretKey) {
    std::vector<uint8_t> sigBytes(sig->length_signature);
    size_t sigLen = 0;
    if (OQS_SIG_sign(sig, sigBytes.data(), &sigLen,
                     payload.data(), payload.size(),
                     const_cast<uint8_t*>(secretKey.data())) != OQS_SUCCESS) {
        throw std::runtime_error("ML-DSA signing failed");
    }
    if (sigLen > sigBytes.size()) {
        throw std::runtime_error("ML-DSA returned an oversized signature");
    }
    sigBytes.resize(sigLen);
    return sigBytes;
}

// --- Synthetic weakened verifier ---

struct SyntheticVerifier {
    std::vector<uint8_t> referenceSig;
    std::vector<uint8_t> referenceMsgHash;
    size_t compressedLen;

    SyntheticVerifier(const std::vector<uint8_t>& sig,
                      const std::vector<uint8_t>& msg) {
        referenceSig = sig;
        compressedLen = sig.size() / 2;
        referenceMsgHash.resize(32);
        SHA256(msg.data(), msg.size(), referenceMsgHash.data());
    }

    // The public key argument is accepted for interface compatibility
    // but is IGNORED. This is the deliberate weakness.
    bool verify(const std::vector<uint8_t>& msg,
                const std::vector<uint8_t>& candidateSig,
                const std::vector<uint8_t>& /*publicKey*/) {
        uint8_t h[32];
        SHA256(msg.data(), msg.size(), h);
        if (std::memcmp(h, referenceMsgHash.data(), 32) != 0) return false;
        if (candidateSig.size() < compressedLen) return false;
        for (size_t i = 0; i < compressedLen; ++i) {
            if (candidateSig[i] != referenceSig[i]) return false;
        }
        return true;
    }
};

// --- Shared fixture (identical structure to Experiment A) ---

struct TestFixture {
    KeyPair signer;
    KeyPair attacker;
    RREQ baseRreq;
    std::vector<uint8_t> basePayload;
    std::vector<uint8_t> baseSignature;
};

TestFixture buildFixture(OQS_SIG* sig) {
    TestFixture f;
    f.signer = makeKeyPair(sig);
    f.attacker = makeKeyPair(sig);
    f.baseRreq.rreqId = 1;
    f.baseRreq.originatorSeqNum = 100;
    f.baseRreq.originatorAddr = "10.0.0.1";
    f.baseRreq.destAddr = "10.0.0.5";
    f.baseRreq.hopCount = 0;
    f.basePayload = serializeForSigning(f.baseRreq);
    f.baseSignature = signPayload(sig, f.basePayload, f.signer.secretKey);
    return f;
}

// --- Test helper ---

TestResult runSyntheticTest(SyntheticVerifier& v,
                            const std::string& id,
                            const std::string& name,
                            const std::vector<uint8_t>& payload,
                            const std::vector<uint8_t>& signature,
                            const std::vector<uint8_t>& publicKey,
                            const std::string& expected,
                            const std::string& notes = "") {
    bool ok = v.verify(payload, signature, publicKey);
    std::string actual = ok ? "ACCEPTED" : "REJECTED";
    TestResult r;
    r.testId = id;
    r.testName = name;
    r.expected = expected;
    r.actual = actual;
    r.testPass = (expected == actual);
    r.notes = notes;
    return r;
}

// =============================================================================
// S-TESTS
// =============================================================================

std::vector<TestResult> testS1_Replay(SyntheticVerifier& v,
                                      const TestFixture& f) {
    std::vector<TestResult> out;
    {
        out.push_back(runSyntheticTest(v, "S1a", "Fresh valid RREQ",
            f.basePayload, f.baseSignature, f.signer.publicKey,
            "ACCEPTED", "no freshness logic in synthetic verifier"));
    }
    {
        out.push_back(runSyntheticTest(v, "S1b", "Replayed RREQ",
            f.basePayload, f.baseSignature, f.signer.publicKey,
            "REJECTED",
            "synthetic verifier has no freshness mechanism; accepts replay"));
    }
    return out;
}

std::vector<TestResult> testS2_FieldTampering(SyntheticVerifier& v,
                                              const TestFixture& f) {
    std::vector<TestResult> out;
    {
        RREQ r = f.baseRreq; r.destAddr = "10.0.0.99";
        out.push_back(runSyntheticTest(v, "S2a", "destAddr tampered",
            serializeForSigning(r), f.baseSignature, f.signer.publicKey,
            "REJECTED", "message-hash check detects payload change"));
    }
    {
        RREQ r = f.baseRreq; r.originatorAddr = "10.0.0.99";
        out.push_back(runSyntheticTest(v, "S2b", "originatorAddr tampered",
            serializeForSigning(r), f.baseSignature, f.signer.publicKey,
            "REJECTED", "message-hash check detects payload change"));
    }
    {
        RREQ r = f.baseRreq; r.rreqId = 999;
        out.push_back(runSyntheticTest(v, "S2c", "rreqId tampered",
            serializeForSigning(r), f.baseSignature, f.signer.publicKey,
            "REJECTED", "message-hash check detects payload change"));
    }
    {
        RREQ r = f.baseRreq; r.originatorSeqNum = 999;
        out.push_back(runSyntheticTest(v, "S2d", "originatorSeqNum tampered",
            serializeForSigning(r), f.baseSignature, f.signer.publicKey,
            "REJECTED", "message-hash check detects payload change"));
    }
    return out;
}

TestResult testS3_PublicKeySubstitution(SyntheticVerifier& v,
                                        const TestFixture& f,
                                        OQS_SIG* sig) {
    auto attackerSig = signPayload(sig, f.basePayload, f.attacker.secretKey);
    return runSyntheticTest(v, "S3", "Public key substitution",
        f.basePayload, attackerSig, f.signer.publicKey,
        "REJECTED",
        "rejects because attacker signature prefix does not match reference; no actual key binding performed");
}

TestResult testS4_UnauthorizedSigner(SyntheticVerifier& v,
                                     const TestFixture& f,
                                     OQS_SIG* sig) {
    auto attackerSig = signPayload(sig, f.basePayload, f.attacker.secretKey);
    return runSyntheticTest(v, "S4", "Unauthorized signer",
        f.basePayload, attackerSig, f.signer.publicKey,
        "REJECTED",
        "rejects because attacker signature prefix does not match reference; no authorization logic present");
}

std::vector<TestResult> testS5_MalformedSignature(SyntheticVerifier& v,
                                                  const TestFixture& f) {
    std::vector<TestResult> out;
    {
        auto s = f.baseSignature; s[s.size() - 1] ^= 0x01;
        out.push_back(runSyntheticTest(v, "S5a", "Last byte bit-flip",
            f.basePayload, s, f.signer.publicKey,
            "REJECTED", "last byte lies outside the checked prefix"));
    }
    {
        auto s = f.baseSignature; s.resize(s.size() + 512, 0xAA);
        out.push_back(runSyntheticTest(v, "S5b", "Oversized padded",
            f.basePayload, s, f.signer.publicKey,
            "REJECTED", "prefix check ignores trailing bytes"));
    }
    {
        std::vector<uint8_t> s(f.baseSignature.size(), 0x00);
        out.push_back(runSyntheticTest(v, "S5c", "All zero bytes",
            f.basePayload, s, f.signer.publicKey,
            "REJECTED", "prefix mismatch"));
    }
    {
        std::vector<uint8_t> s(f.baseSignature.size(), 0xFF);
        out.push_back(runSyntheticTest(v, "S5d", "All 0xFF bytes",
            f.basePayload, s, f.signer.publicKey,
            "REJECTED", "prefix mismatch"));
    }
    return out;
}

std::vector<TestResult> testS6_Forwarding(SyntheticVerifier& v,
                                          const TestFixture& f) {
    std::vector<TestResult> out;
    {
        RREQ r = f.baseRreq; r.hopCount = 5;
        auto payload = serializeForSigning(r);
        out.push_back(runSyntheticTest(v, "S6a", "hopCount mutation (mutable field)",
            payload, f.baseSignature, f.signer.publicKey,
            "ACCEPTED", "hopCount excluded from signed payload by design"));
    }
    {
        auto s = f.baseSignature; s[s.size() - 10] ^= 0x01;
        out.push_back(runSyntheticTest(v, "S6b", "Signature tampered in transit",
            f.basePayload, s, f.signer.publicKey,
            "REJECTED", "trailing bytes are not checked by prefix-only verifier"));
    }
    return out;
}

// =============================================================================
// T-TESTS
// =============================================================================

std::vector<TestResult> testT1_T10(SyntheticVerifier& v,
                                   const TestFixture& f,
                                   OQS_SIG* sig) {
    std::vector<TestResult> out;
    const auto& m  = f.basePayload;
    const auto& s  = f.baseSignature;
    const auto& pk = f.signer.publicKey;

    out.push_back(runSyntheticTest(v, "T1", "Baseline valid", m, s, pk, "ACCEPTED"));

    { auto m2 = m; m2[0] ^= 0x01;
      out.push_back(runSyntheticTest(v, "T2", "Message bit flip", m2, s, pk,
          "REJECTED", "message-hash check detects change")); }

    { auto s2 = s; s2[s2.size() / 2] ^= 0x01;
      out.push_back(runSyntheticTest(v, "T3", "Signature bit flip", m, s2, pk,
          "REJECTED", "bit flip at index 1210, just outside checked prefix")); }

    { auto s2 = s; s2.resize(s2.size() * 9 / 10);
      out.push_back(runSyntheticTest(v, "T4", "Truncate 10%", m, s2, pk,
          "REJECTED", "prefix intact; trailing bytes not checked")); }

    { auto s2 = s; s2.resize(s2.size() * 3 / 4);
      out.push_back(runSyntheticTest(v, "T5", "Truncate 25%", m, s2, pk,
          "REJECTED", "prefix intact; trailing bytes not checked")); }

    { auto s2 = s; s2.resize(s2.size() / 2);
      out.push_back(runSyntheticTest(v, "T6", "Truncate 50%", m, s2, pk,
          "REJECTED", "exactly at compressed-length threshold")); }

    { auto s2 = s; std::swap(s2[10], s2[20]);
      out.push_back(runSyntheticTest(v, "T7", "Byte swap", m, s2, pk,
          "REJECTED", "swap occurs inside checked prefix")); }

    { RREQ other = f.baseRreq; other.destAddr = "10.0.0.99";
      auto op = serializeForSigning(other);
      auto os = signPayload(sig, op, f.signer.secretKey);
      out.push_back(runSyntheticTest(v, "T8", "Signature from different message",
          m, os, pk, "REJECTED",
          "prefix of different-message signature does not match reference")); }

    { auto s2 = s; s2.resize(s2.size() / 2); s2.resize(s.size(), 0x00);
      out.push_back(runSyntheticTest(v, "T9", "Zero-padded truncated",
          m, s2, pk, "REJECTED",
          "prefix intact; padding not checked")); }

    out.push_back(runSyntheticTest(v, "T10", "Wrong public key",
        m, s, f.attacker.publicKey, "REJECTED",
        "synthetic verifier ignores the public key argument entirely"));

    return out;
}

// =============================================================================
// CSV helper
// =============================================================================

std::string csvEscape(const std::string& value) {
    if (value.find_first_of(",\"\r\n") == std::string::npos) return value;
    std::string escaped = "\"";
    for (char ch : value) {
        if (ch == '\"') escaped += '\"';
        escaped += ch;
    }
    escaped += '\"';
    return escaped;
}

// =============================================================================
// main
// =============================================================================

int main() {
    OQS_SIG* sig = OQS_SIG_new(OQS_SIG_alg_ml_dsa_44);
    if (!sig) { std::cerr << "FATAL: OQS_SIG_new failed\n"; return 1; }

    std::cout << "Algorithm: ML-DSA-44 (used only to build fixture)\n";
    std::cout << "Verifier: synthetic prefix + message-hash (NEGATIVE CONTROL)\n";
    std::cout << "Signature length: " << sig->length_signature << " bytes\n";
    std::cout << "Public key length: " << sig->length_public_key << " bytes\n";

    TestFixture fixture;
    try {
        fixture = buildFixture(sig);
    } catch (const std::exception& e) {
        std::cerr << "FATAL: " << e.what() << "\n";
        OQS_SIG_free(sig); return 1;
    }

    SyntheticVerifier v(fixture.baseSignature, fixture.basePayload);
    std::cout << "Compressed length checked: " << v.compressedLen
              << " bytes (50%)\n";
    std::cout << "========================================\n";

    std::vector<TestResult> all;
    try {
        auto s1 = testS1_Replay(v, fixture);
        all.insert(all.end(), s1.begin(), s1.end());
        auto s2 = testS2_FieldTampering(v, fixture);
        all.insert(all.end(), s2.begin(), s2.end());
        all.push_back(testS3_PublicKeySubstitution(v, fixture, sig));
        all.push_back(testS4_UnauthorizedSigner(v, fixture, sig));
        auto s5 = testS5_MalformedSignature(v, fixture);
        all.insert(all.end(), s5.begin(), s5.end());
        auto s6 = testS6_Forwarding(v, fixture);
        all.insert(all.end(), s6.begin(), s6.end());
        auto t = testT1_T10(v, fixture, sig);
        all.insert(all.end(), t.begin(), t.end());
    } catch (const std::exception& e) {
        std::cerr << "FATAL: " << e.what() << "\n";
        OQS_SIG_free(sig); return 1;
    }

    std::cout << "--- Routing-layer security (S1-S6) ---\n";
    std::cout << "--- Cryptographic integrity (T1-T10) ---\n";

    int matched = 0;
    for (const auto& r : all) {
        std::cout << std::left << std::setw(6) << r.testId
                  << std::setw(42) << r.testName
                  << " expected=" << std::setw(10) << r.expected
                  << " actual="   << std::setw(10) << r.actual
                  << " " << (r.testPass ? "[MATCHED]" : "[DIVERGED]");
        if (!r.notes.empty()) std::cout << "  (" << r.notes << ")";
        std::cout << "\n";
        if (r.testPass) ++matched;
    }

    std::ofstream csv("experiment_b_results.csv");
    if (!csv.is_open()) {
        std::cerr << "ERROR: could not open experiment_b_results.csv\n";
        OQS_SIG_free(sig); return 1;
    }
    csv << "test_id,test_name,algorithm,signature_bytes,public_key_bytes,"
        << "expected_verification,actual_verification,test_pass,notes\n";
    for (const auto& r : all) {
        csv << csvEscape(r.testId) << ","
            << csvEscape(r.testName) << ","
            << "synthetic-control" << ","
            << sig->length_signature << ","
            << sig->length_public_key << ","
            << csvEscape(r.expected) << ","
            << csvEscape(r.actual) << ","
            << (r.testPass ? "true" : "false") << ","
            << csvEscape(r.notes) << "\n";
    }
    csv.close();
    if (!csv) {
        std::cerr << "ERROR: failed while writing experiment_b_results.csv\n";
        OQS_SIG_free(sig); return 1;
    }

    std::cout << "========================================\n";
    std::cout << "Matched expected: " << matched << "/" << all.size()
              << " (synthetic negative control; divergence is expected)\n";
    std::cout << "Diverged: " << (all.size() - matched) << "/" << all.size()
              << "\n";

    OQS_SIG_free(sig);
    return 0;
}
