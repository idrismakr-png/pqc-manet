#include <openssl/objects.h>
#include "ECDSAScheme.h"
#include <openssl/sha.h>
#include <stdexcept>
#include <chrono>

ECDSAScheme::ECDSAScheme(int curveNid)
    : key_(nullptr), curveNid_(curveNid), lastSignUs_(0.0), lastVerifyUs_(0.0)
{
    key_ = EC_KEY_new_by_curve_name(curveNid_);
    if (!key_) throw std::runtime_error("ECDSAScheme: failed to create EC_KEY");
    const char *shortName = OBJ_nid2sn(curveNid_);
    curveName_ = shortName ? shortName : "unknown";
}

ECDSAScheme::~ECDSAScheme() {
    if (key_) EC_KEY_free(key_);
}

std::string ECDSAScheme::name() const { return "ECDSA-" + curveName_; }

std::vector<uint8_t> ECDSAScheme::generateKeyPair() {
    if (!EC_KEY_generate_key(key_))
        throw std::runtime_error("ECDSAScheme: key generation failed");
    const EC_GROUP *group = EC_KEY_get0_group(key_);
    const EC_POINT *pub = EC_KEY_get0_public_key(key_);
    size_t pubLen = EC_POINT_point2oct(group, pub, POINT_CONVERSION_UNCOMPRESSED,
                                       nullptr, 0, nullptr);
    if (!pubLen) throw std::runtime_error("ECDSAScheme: public-key size failed");
    publicKeyBytes_.resize(pubLen);
    if (!EC_POINT_point2oct(group, pub, POINT_CONVERSION_UNCOMPRESSED,
                            publicKeyBytes_.data(), pubLen, nullptr))
        throw std::runtime_error("ECDSAScheme: public-key serialization failed");
    return publicKeyBytes_;
}

std::vector<uint8_t> ECDSAScheme::publicKey() const { return publicKeyBytes_; }

std::vector<uint8_t> ECDSAScheme::sign(const std::vector<uint8_t>& message) {
    unsigned char hash[SHA256_DIGEST_LENGTH];
    SHA256(message.data(), message.size(), hash);
    auto t0 = std::chrono::high_resolution_clock::now();
    ECDSA_SIG *sig = ECDSA_do_sign(hash, SHA256_DIGEST_LENGTH, key_);
    auto t1 = std::chrono::high_resolution_clock::now();
    lastSignUs_ = std::chrono::duration<double, std::micro>(t1 - t0).count();
    if (!sig) throw std::runtime_error("ECDSAScheme: signing failed");
    unsigned char *der = nullptr;
    int derLen = i2d_ECDSA_SIG(sig, &der);
    if (derLen <= 0) {
        ECDSA_SIG_free(sig);
        throw std::runtime_error("ECDSAScheme: DER encoding failed");
    }
    std::vector<uint8_t> signature(der, der + derLen);
    OPENSSL_free(der);
    ECDSA_SIG_free(sig);
    return signature;
}

bool ECDSAScheme::verify(const std::vector<uint8_t>& message,
                         const std::vector<uint8_t>& signature,
                         const std::vector<uint8_t>& publicKey) {
    if (signature.empty() || publicKey.empty()) return false;
    unsigned char hash[SHA256_DIGEST_LENGTH];
    SHA256(message.data(), message.size(), hash);
    const unsigned char *derPtr = signature.data();
    ECDSA_SIG *sig = d2i_ECDSA_SIG(nullptr, &derPtr, static_cast<long>(signature.size()));
    if (!sig || derPtr != signature.data() + signature.size()) {
        if (sig) ECDSA_SIG_free(sig);
        return false;
    }
    EC_KEY *pubKey = EC_KEY_new_by_curve_name(curveNid_);
    if (!pubKey) { ECDSA_SIG_free(sig); return false; }
    const EC_GROUP *group = EC_KEY_get0_group(pubKey);
    EC_POINT *point = EC_POINT_new(group);
    bool pointOk = point && EC_POINT_oct2point(group, point, publicKey.data(), publicKey.size(), nullptr) == 1;
    if (!pointOk || EC_KEY_set_public_key(pubKey, point) != 1) {
        if (point) EC_POINT_free(point);
        EC_KEY_free(pubKey);
        ECDSA_SIG_free(sig);
        return false;
    }
    EC_POINT_free(point);
    auto t0 = std::chrono::high_resolution_clock::now();
    int rc = ECDSA_do_verify(hash, SHA256_DIGEST_LENGTH, sig, pubKey);
    auto t1 = std::chrono::high_resolution_clock::now();
    lastVerifyUs_ = std::chrono::duration<double, std::micro>(t1 - t0).count();
    EC_KEY_free(pubKey);
    ECDSA_SIG_free(sig);
    return rc == 1;
}

size_t ECDSAScheme::publicKeySize() const { return publicKeyBytes_.size(); }
size_t ECDSAScheme::signatureSize() const { return 72; }
