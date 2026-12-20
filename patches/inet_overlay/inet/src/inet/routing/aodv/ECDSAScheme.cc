#include "ECDSAScheme.h"
#include <openssl/core_names.h>
#include <openssl/objects.h>
#include <openssl/params.h>
#include <chrono>
#include <stdexcept>
#include <memory>
#include <algorithm>

namespace {
struct PKeyCtxDeleter { void operator()(EVP_PKEY_CTX *p) const { EVP_PKEY_CTX_free(p); } };
struct MdCtxDeleter { void operator()(EVP_MD_CTX *p) const { EVP_MD_CTX_free(p); } };
using PKeyCtxPtr = std::unique_ptr<EVP_PKEY_CTX, PKeyCtxDeleter>;
using MdCtxPtr = std::unique_ptr<EVP_MD_CTX, MdCtxDeleter>;

EVP_PKEY *buildEcPublicKey(const std::string& group, const std::vector<uint8_t>& bytes)
{
    if (bytes.empty()) return nullptr;
    PKeyCtxPtr ctx(EVP_PKEY_CTX_new_from_name(nullptr, "EC", nullptr));
    if (!ctx || EVP_PKEY_fromdata_init(ctx.get()) <= 0)
        return nullptr;
    char groupName[32] = {};
    if (group.size() >= sizeof(groupName)) return nullptr;
    std::copy(group.begin(), group.end(), groupName);
    OSSL_PARAM params[] = {
        OSSL_PARAM_construct_utf8_string(OSSL_PKEY_PARAM_GROUP_NAME, groupName, 0),
        OSSL_PARAM_construct_octet_string(OSSL_PKEY_PARAM_PUB_KEY,
                                          const_cast<uint8_t *>(bytes.data()), bytes.size()),
        OSSL_PARAM_construct_end()
    };
    EVP_PKEY *key = nullptr;
    if (EVP_PKEY_fromdata(ctx.get(), &key, EVP_PKEY_PUBLIC_KEY, params) <= 0) {
        if (key) EVP_PKEY_free(key);
        return nullptr;
    }
    return key;
}
}

ECDSAScheme::ECDSAScheme(int curveNid) : curveNid_(curveNid)
{
    const char *shortName = OBJ_nid2sn(curveNid_);
    if (!shortName)
        throw std::runtime_error("ECDSAScheme: unknown EC curve NID");
    curveName_ = shortName;
}
ECDSAScheme::~ECDSAScheme() { if (key_) EVP_PKEY_free(key_); }
std::string ECDSAScheme::name() const { return "ECDSA-" + curveName_; }

std::vector<uint8_t> ECDSAScheme::generateKeyPair()
{
    PKeyCtxPtr ctx(EVP_PKEY_CTX_new_from_name(nullptr, "EC", nullptr));
    if (!ctx || EVP_PKEY_keygen_init(ctx.get()) <= 0)
        throw std::runtime_error("ECDSAScheme: EVP_PKEY keygen initialisation failed");
    char groupName[32] = {};
    if (curveName_.size() >= sizeof(groupName))
        throw std::runtime_error("ECDSAScheme: EC curve name too long");
    std::copy(curveName_.begin(), curveName_.end(), groupName);
    OSSL_PARAM params[] = {
        OSSL_PARAM_construct_utf8_string(OSSL_PKEY_PARAM_GROUP_NAME, groupName, 0),
        OSSL_PARAM_construct_end()
    };
    if (EVP_PKEY_CTX_set_params(ctx.get(), params) <= 0 ||
        EVP_PKEY_generate(ctx.get(), &key_) <= 0)
        throw std::runtime_error("ECDSAScheme: secp256k1 key generation failed");

    size_t length = 0;
    if (EVP_PKEY_get_octet_string_param(key_, OSSL_PKEY_PARAM_PUB_KEY,
                                        nullptr, 0, &length) <= 0 || length == 0)
        throw std::runtime_error("ECDSAScheme: cannot determine public-key size");
    publicKeyBytes_.resize(length);
    if (EVP_PKEY_get_octet_string_param(key_, OSSL_PKEY_PARAM_PUB_KEY,
                                        publicKeyBytes_.data(), publicKeyBytes_.size(), &length) <= 0)
        throw std::runtime_error("ECDSAScheme: cannot export public key");
    publicKeyBytes_.resize(length);
    return publicKeyBytes_;
}
std::vector<uint8_t> ECDSAScheme::publicKey() const { return publicKeyBytes_; }

std::vector<uint8_t> ECDSAScheme::sign(const std::vector<uint8_t>& message)
{
    if (!key_) throw std::runtime_error("ECDSAScheme: key pair has not been generated");
    MdCtxPtr ctx(EVP_MD_CTX_new());
    if (!ctx) throw std::runtime_error("ECDSAScheme: EVP_MD_CTX_new failed");
    size_t sigLength = 0;
    if (EVP_DigestSignInit(ctx.get(), nullptr, EVP_sha256(), nullptr, key_) <= 0 ||
        EVP_DigestSign(ctx.get(), nullptr, &sigLength, message.data(), message.size()) <= 0)
        throw std::runtime_error("ECDSAScheme: signature-size query failed");
    std::vector<uint8_t> signature(sigLength);
    // Exclude EVP context initialisation and the sizing query from operation
    // timing; the timer covers the actual digest-and-sign call.
    auto t0 = std::chrono::high_resolution_clock::now();
    if (EVP_DigestSign(ctx.get(), signature.data(), &sigLength,
                       message.data(), message.size()) <= 0)
        throw std::runtime_error("ECDSAScheme: signing failed");
    auto t1 = std::chrono::high_resolution_clock::now();
    lastSignUs_ = std::chrono::duration<double, std::micro>(t1-t0).count();
    signature.resize(sigLength);
    return signature;
}

bool ECDSAScheme::verify(const std::vector<uint8_t>& message,
                         const std::vector<uint8_t>& signature,
                         const std::vector<uint8_t>& publicKey)
{
    if (signature.empty() || publicKey.empty()) return false;
    std::unique_ptr<EVP_PKEY, decltype(&EVP_PKEY_free)> pub(
        buildEcPublicKey(curveName_, publicKey), EVP_PKEY_free);
    if (!pub) return false;
    MdCtxPtr ctx(EVP_MD_CTX_new());
    if (!ctx) return false;
    if (EVP_DigestVerifyInit(ctx.get(), nullptr, EVP_sha256(), nullptr, pub.get()) <= 0)
        return false;
    // Time the verification operation itself, not public-key/context setup.
    auto t0 = std::chrono::high_resolution_clock::now();
    int rc = EVP_DigestVerify(ctx.get(), signature.data(), signature.size(),
                              message.data(), message.size());
    auto t1 = std::chrono::high_resolution_clock::now();
    lastVerifyUs_ = std::chrono::duration<double, std::micro>(t1-t0).count();
    return rc == 1;
}
size_t ECDSAScheme::publicKeySize() const { return publicKeyBytes_.size(); }
