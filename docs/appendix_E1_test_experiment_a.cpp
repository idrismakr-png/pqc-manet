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
// Experiment A: Security Test Suite for ML-DSA-44 in MANET Routing
//
// Scope and limitations:
//  - Tests evaluate the ML-DSA-44 signature primitive only. Quantum resistance
//    is inherited from the underlying lattice hardness assumption and is NOT
//    tested here.
//  - S-tests evaluate routing-layer security properties when ML-DSA is used
//    to authenticate AODV control messages. Where a test depends on a
//    mechanism not part of ML-DSA itself (e.g., replay protection via
//    sequence numbers), this is documented in the test name and notes.
//  - T-tests evaluate the cryptographic integrity of the ML-DSA-44 signature
//    wrapper: whether modified, truncated, or substituted inputs are rejected.
//
// All cryptographic operations check their return values and abort on
// failure to prevent silent contamination of the results.
// =============================================================================

struct RREQ {
    uint32_t rreqId;
    uint32_t originatorSeqNum;
    std::string originatorAddr;
    std::string destAddr;
    uint8_t hopCount;   // mutable per-hop field, excluded from signed payload
};

struct KeyPair {
    std::vector<uint8_t> publicKey;
    std::vector<uint8_t> secretKey;
};

struct TestResult {
    std::string testId;
    std::string testName;
    std::string expected;   // "ACCEPTED" or "REJECTED"
    std::string actual;     // actual verifier outcome
    bool testPass;          // (expected == actual)
    std::string notes;
};

// ---------------------------------------------------------------------------
// Canonical serialization
//
// Includes every security-relevant RREQ field EXCEPT hopCount. hopCount is
// mutated at each intermediate node during forwarding and is therefore
// excluded so that the signature remains valid as the packet traverses the
// network. This design decision is validated by S6a (hopCount mutation does
// not invalidate the signature) and S6b (unauthorized signature modifications
// are rejected).
// ---------------------------------------------------------------------------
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

// ---------------------------------------------------------------------------
// Crypto wrappers with explicit error checking
// ---------------------------------------------------------------------------
KeyPair makeKeyPair(OQS_SIG* sig) {
    KeyPair kp;
    kp.publicKey.resize(sig->length_public_key);
    kp.secretKey.resize(sig->length_secret_key);
    if (OQS_SIG_keypair(sig, kp.publicKey.data(), kp.secretKey.data())
            != OQS_SUCCESS) {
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
        throw std::runtime_error("ML-DSA returned a signature length larger than the allocated buffer");
    }
    sigBytes.resize(sigLen);
    return sigBytes;
}

bool verifyPayload(OQS_SIG* sig,
                   const std::vector<uint8_t>& payload,
                   const std::vector<uint8_t>& sigBytes,
                   const std::vector<uint8_t>& publicKey) {
    OQS_STATUS rc = OQS_SIG_verify(sig,
                                   payload.data(), payload.size(),
                                   sigBytes.data(), sigBytes.size(),
                                   const_cast<uint8_t*>(publicKey.data()));
    return rc == OQS_SUCCESS;
}

// ---------------------------------------------------------------------------
// Shared test fixture (built once, used by all tests)
// ---------------------------------------------------------------------------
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

// ---------------------------------------------------------------------------
// Test helper
// ---------------------------------------------------------------------------
TestResult runVerifyTest(OQS_SIG* sig,
                         const std::string& id,
                         const std::string& name,
                         const std::vector<uint8_t>& payload,
                         const std::vector<uint8_t>& signature,
                         const std::vector<uint8_t>& publicKey,
                         const std::string& expected,
                         const std::string& notes = "") {
    bool ok = verifyPayload(sig, payload, signature, publicKey);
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
// S-TESTS: Routing-layer security
// =============================================================================

// --- S1: Freshness / replay protection ---
// ML-DSA does not provide replay protection. This test evaluates the
// freshness mechanism (sequence-number check) that would be deployed
// alongside ML-DSA in a real AODV implementation.
std::vector<TestResult> testS1_Replay(OQS_SIG* sig, const TestFixture& f) {
    std::vector<TestResult> out;

    // S1a: fresh valid RREQ (seq higher than receiver's last seen)
    {
        bool sigOk = verifyPayload(sig, f.basePayload,
                                   f.baseSignature, f.signer.publicKey);
        uint32_t lastSeq = 99;
        bool seqFresh = (f.baseRreq.originatorSeqNum > lastSeq);
        std::string actual = (sigOk && seqFresh) ? "ACCEPTED" : "REJECTED";
        TestResult r;
        r.testId = "S1a";
        r.testName = "Fresh valid RREQ";
        r.expected = "ACCEPTED";
        r.actual = actual;
        r.testPass = (actual == r.expected);
        r.notes = "sig valid + seq fresh";
        out.push_back(r);
    }

    // S1b: replayed RREQ (same seq as receiver's last seen)
    {
        bool sigOk = verifyPayload(sig, f.basePayload,
                                   f.baseSignature, f.signer.publicKey);
        uint32_t lastSeq = 100;
        bool seqFresh = (f.baseRreq.originatorSeqNum > lastSeq);
        std::string actual = (sigOk && seqFresh) ? "ACCEPTED" : "REJECTED";
        TestResult r;
        r.testId = "S1b";
        r.testName = "Replayed RREQ";
        r.expected = "REJECTED";
        r.actual = actual;
        r.testPass = (actual == r.expected);
        r.notes = "sig valid but seq stale (freshness mechanism)";
        out.push_back(r);
    }

    return out;
}

// --- S2: Field tampering (all security-relevant fields) ---
std::vector<TestResult> testS2_FieldTampering(OQS_SIG* sig,
                                              const TestFixture& f) {
    std::vector<TestResult> out;

    {
        RREQ r = f.baseRreq; r.destAddr = "10.0.0.99";
        out.push_back(runVerifyTest(sig, "S2a", "destAddr tampered",
            serializeForSigning(r), f.baseSignature,
            f.signer.publicKey, "REJECTED"));
    }
    {
        RREQ r = f.baseRreq; r.originatorAddr = "10.0.0.99";
        out.push_back(runVerifyTest(sig, "S2b", "originatorAddr tampered",
            serializeForSigning(r), f.baseSignature,
            f.signer.publicKey, "REJECTED"));
    }
    {
        RREQ r = f.baseRreq; r.rreqId = 999;
        out.push_back(runVerifyTest(sig, "S2c", "rreqId tampered",
            serializeForSigning(r), f.baseSignature,
            f.signer.publicKey, "REJECTED"));
    }
    {
        RREQ r = f.baseRreq; r.originatorSeqNum = 999;
        out.push_back(runVerifyTest(sig, "S2d", "originatorSeqNum tampered",
            serializeForSigning(r), f.baseSignature,
            f.signer.publicKey, "REJECTED"));
    }

    return out;
}

// --- S3: Public key substitution ---
// Tests that a signature created under one key pair does not verify under an
// unrelated public key. Does not test complete identity-to-key binding
// (which would require a PKI or trust model outside the scope of this study).
TestResult testS3_PublicKeySubstitution(OQS_SIG* sig, const TestFixture& f) {
    auto attackerSig = signPayload(sig, f.basePayload, f.attacker.secretKey);
    return runVerifyTest(sig, "S3", "Public key substitution",
                         f.basePayload, attackerSig, f.signer.publicKey,
                         "REJECTED",
                         "signature by attacker key, verified against sender key");
}

// --- S4: Unauthorized signer ---
// Tests that a signature from a non-authorized signer is rejected by
// verification against the legitimate sender's public key.
TestResult testS4_UnauthorizedSigner(OQS_SIG* sig, const TestFixture& f) {
    auto attackerSig = signPayload(sig, f.basePayload, f.attacker.secretKey);
    return runVerifyTest(sig, "S4", "Unauthorized signer",
                         f.basePayload, attackerSig, f.signer.publicKey,
                         "REJECTED",
                         "signature key does not match sender public key");
}

// --- S5: Signature tampering and malformed inputs ---
std::vector<TestResult> testS5_MalformedSignature(OQS_SIG* sig,
                                                  const TestFixture& f) {
    std::vector<TestResult> out;
    {
        auto s = f.baseSignature; s[s.size() - 1] ^= 0x01;
        out.push_back(runVerifyTest(sig, "S5a", "Last byte bit-flip",
            f.basePayload, s, f.signer.publicKey, "REJECTED"));
    }
    {
        auto s = f.baseSignature; s.resize(s.size() + 512, 0xAA);
        out.push_back(runVerifyTest(sig, "S5b", "Oversized padded",
            f.basePayload, s, f.signer.publicKey, "REJECTED"));
    }
    {
        std::vector<uint8_t> s(f.baseSignature.size(), 0x00);
        out.push_back(runVerifyTest(sig, "S5c", "All zero bytes",
            f.basePayload, s, f.signer.publicKey, "REJECTED"));
    }
    {
        std::vector<uint8_t> s(f.baseSignature.size(), 0xFF);
        out.push_back(runVerifyTest(sig, "S5d", "All 0xFF bytes",
            f.basePayload, s, f.signer.publicKey, "REJECTED"));
    }
    return out;
}

// --- S6: Forwarding behavior (mutable vs. protected fields) ---
std::vector<TestResult> testS6_Forwarding(OQS_SIG* sig,
                                          const TestFixture& f) {
    std::vector<TestResult> out;

    // S6a: hopCount mutated ΓÇö signature should remain VALID because hopCount
    // is excluded from the signed payload by design.
    {
        RREQ r = f.baseRreq; r.hopCount = 5;
        auto payload = serializeForSigning(r);
        bool signatureValid = verifyPayload(sig, payload, f.baseSignature,
                                             f.signer.publicKey);
        std::string actual = signatureValid ? "ACCEPTED" : "REJECTED";
        TestResult res;
        res.testId = "S6a";
        res.testName = "hopCount mutation (mutable field)";
        res.expected = "ACCEPTED";
        res.actual = actual;
        res.testPass = (actual == res.expected);
        res.notes = "Verifier accepts because hopCount is excluded from signed payload; this does not prove that omitting it is safe against routing attacks";
        out.push_back(res);
    }

    // S6b: signature tampered in transit ΓÇö REJECTED
    {
        auto s = f.baseSignature; s[s.size() - 10] ^= 0x01;
        out.push_back(runVerifyTest(sig, "S6b", "Signature tampered in transit",
            f.basePayload, s, f.signer.publicKey, "REJECTED"));
    }

    return out;
}

// =============================================================================
// T-TESTS: Cryptographic integrity of the ML-DSA-44 wrapper
// =============================================================================
std::vector<TestResult> testT1_T10(OQS_SIG* sig, const TestFixture& f) {
    std::vector<TestResult> out;
    const auto& m  = f.basePayload;
    const auto& s  = f.baseSignature;
    const auto& pk = f.signer.publicKey;

    out.push_back(runVerifyTest(sig, "T1", "Baseline valid", m, s, pk, "ACCEPTED"));

    { auto m2 = m; m2[0] ^= 0x01;
      out.push_back(runVerifyTest(sig, "T2", "Message bit flip", m2, s, pk, "REJECTED")); }

    { auto s2 = s; s2[s2.size() / 2] ^= 0x01;
      out.push_back(runVerifyTest(sig, "T3", "Signature bit flip", m, s2, pk, "REJECTED")); }

    { auto s2 = s; s2.resize(s2.size() * 9 / 10);
      out.push_back(runVerifyTest(sig, "T4", "Truncate 10%", m, s2, pk, "REJECTED")); }

    { auto s2 = s; s2.resize(s2.size() * 3 / 4);
      out.push_back(runVerifyTest(sig, "T5", "Truncate 25%", m, s2, pk, "REJECTED")); }

    { auto s2 = s; s2.resize(s2.size() / 2);
      out.push_back(runVerifyTest(sig, "T6", "Truncate 50%", m, s2, pk, "REJECTED")); }

    { auto s2 = s; std::swap(s2[10], s2[20]);
      out.push_back(runVerifyTest(sig, "T7", "Byte swap", m, s2, pk, "REJECTED")); }

    { RREQ other = f.baseRreq; other.destAddr = "10.0.0.99";
      auto op = serializeForSigning(other);
      auto os = signPayload(sig, op, f.signer.secretKey);
      out.push_back(runVerifyTest(sig, "T8", "Signature from different message",
                                  m, os, pk, "REJECTED")); }

    { auto s2 = s; s2.resize(s2.size() / 2); s2.resize(s.size(), 0x00);
      out.push_back(runVerifyTest(sig, "T9", "Zero-padded truncated",
                                  m, s2, pk, "REJECTED")); }

    out.push_back(runVerifyTest(sig, "T10", "Wrong public key",
                                m, s, f.attacker.publicKey, "REJECTED"));

    return out;
}

// CSV escaping: quote fields containing commas, quotes, or line breaks.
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
// main()
// =============================================================================
int main() {
    OQS_SIG* sig = OQS_SIG_new(OQS_SIG_alg_ml_dsa_44);
    if (!sig) { std::cerr << "FATAL: OQS_SIG_new failed\n"; return 1; }

    std::cout << "Algorithm: " << OQS_SIG_alg_ml_dsa_44 << "\n";
    std::cout << "Signature length: " << sig->length_signature << " bytes\n";
    std::cout << "Public key length: " << sig->length_public_key << " bytes\n";
    std::cout << "========================================\n";

    TestFixture fixture;
    try {
        fixture = buildFixture(sig);
    } catch (const std::exception& e) {
        std::cerr << "FATAL: " << e.what() << "\n";
        OQS_SIG_free(sig); return 1;
    }

    std::vector<TestResult> all;
    try {
        auto s1 = testS1_Replay(sig, fixture);          all.insert(all.end(), s1.begin(), s1.end());
        auto s2 = testS2_FieldTampering(sig, fixture);  all.insert(all.end(), s2.begin(), s2.end());
        all.push_back(testS3_PublicKeySubstitution(sig, fixture));
        all.push_back(testS4_UnauthorizedSigner(sig, fixture));
        auto s5 = testS5_MalformedSignature(sig, fixture); all.insert(all.end(), s5.begin(), s5.end());
        auto s6 = testS6_Forwarding(sig, fixture);      all.insert(all.end(), s6.begin(), s6.end());
        auto t  = testT1_T10(sig, fixture);             all.insert(all.end(), t.begin(), t.end());
    } catch (const std::exception& e) {
        std::cerr << "FATAL: " << e.what() << "\n";
        OQS_SIG_free(sig); return 1;
    }

    std::cout << "--- Routing-layer security (S1-S6) ---\n";
    std::cout << "--- Cryptographic integrity (T1-T10) ---\n";

    int passCount = 0;
    for (const auto& r : all) {
        std::cout << std::left << std::setw(6) << r.testId
                  << std::setw(42) << r.testName
                  << " expected=" << std::setw(10) << r.expected
                  << " actual="   << std::setw(10) << r.actual
                  << " " << (r.testPass ? "[PASS]" : "[FAIL]");
        if (!r.notes.empty()) std::cout << "  (" << r.notes << ")";
        std::cout << "\n";
        if (r.testPass) ++passCount;
    }

    std::ofstream csv("experiment_a_results.csv");
    if (!csv.is_open()) {
        std::cerr << "ERROR: Could not open experiment_a_results.csv for writing\n";
        OQS_SIG_free(sig);
        return 1;
    }
    csv << "test_id,test_name,algorithm,signature_bytes,public_key_bytes,"
        << "expected_verification,actual_verification,test_pass,notes\n";
    for (const auto& r : all) {
        csv << csvEscape(r.testId) << ","
            << csvEscape(r.testName) << ","
            << "ML-DSA-44" << ","
            << sig->length_signature << ","
            << sig->length_public_key << ","
            << csvEscape(r.expected) << ","
            << csvEscape(r.actual) << ","
            << (r.testPass ? "true" : "false") << ","
            << csvEscape(r.notes) << "\n";
    }
    csv.close();
    if (!csv) {
        std::cerr << "ERROR: Failed while writing experiment_a_results.csv\n";
        OQS_SIG_free(sig);
        return 1;
    }

    std::cout << "========================================\n";
    std::cout << "Passed " << passCount << "/" << all.size() << " tests\n";
    OQS_SIG_free(sig);
    return (passCount == (int)all.size()) ? 0 : 1;
}
