#include "DilithiumScheme.h"
#include <stdexcept>
#include <chrono>

DilithiumScheme::DilithiumScheme(const std::string& algorithm)
    : sig_(nullptr), algorithmName_(algorithm), lastSignUs_(0.0), lastVerifyUs_(0.0)
{
    const char *oqsName = nullptr;
    if (algorithm == "Dilithium2" || algorithm == "ML-DSA-44")
        oqsName = OQS_SIG_alg_ml_dsa_44;
    else if (algorithm == "Dilithium3" || algorithm == "ML-DSA-65")
        oqsName = OQS_SIG_alg_ml_dsa_65;
    else
        throw std::runtime_error("DilithiumScheme: unsupported algorithm: " + algorithm);

    sig_ = OQS_SIG_new(oqsName);
    if (!sig_)
        throw std::runtime_error("DilithiumScheme: OQS_SIG_new failed for " + algorithm);
    publicKey_.resize(sig_->length_public_key);
    secretKey_.resize(sig_->length_secret_key);
}

DilithiumScheme::~DilithiumScheme() {
    if (sig_) OQS_SIG_free(sig_);
}

std::string DilithiumScheme::name() const { return algorithmName_; }

std::vector<uint8_t> DilithiumScheme::generateKeyPair() {
    OQS_STATUS rc = OQS_SIG_keypair(sig_, publicKey_.data(), secretKey_.data());
    if (rc != OQS_SUCCESS)
        throw std::runtime_error("DilithiumScheme: keypair generation failed");
    return publicKey_;
}

std::vector<uint8_t> DilithiumScheme::publicKey() const { return publicKey_; }

std::vector<uint8_t> DilithiumScheme::sign(const std::vector<uint8_t>& message) {
    std::vector<uint8_t> signature(sig_->length_signature);
    size_t sigLen = 0;
    auto t0 = std::chrono::high_resolution_clock::now();
    OQS_STATUS rc = OQS_SIG_sign(sig_, signature.data(), &sigLen,
                                 message.data(), message.size(), secretKey_.data());
    auto t1 = std::chrono::high_resolution_clock::now();
    lastSignUs_ = std::chrono::duration<double, std::micro>(t1 - t0).count();
    if (rc != OQS_SUCCESS)
        throw std::runtime_error("DilithiumScheme: signing failed");
    signature.resize(sigLen);
    return signature;
}

bool DilithiumScheme::verify(const std::vector<uint8_t>& message,
                             const std::vector<uint8_t>& signature,
                             const std::vector<uint8_t>& publicKey) {
    if (!sig_ || publicKey.size() != sig_->length_public_key || signature.empty())
        return false;
    auto t0 = std::chrono::high_resolution_clock::now();
    OQS_STATUS rc = OQS_SIG_verify(sig_, message.data(), message.size(),
                                    signature.data(), signature.size(),
                                    const_cast<uint8_t *>(publicKey.data()));
    auto t1 = std::chrono::high_resolution_clock::now();
    lastVerifyUs_ = std::chrono::duration<double, std::micro>(t1 - t0).count();
    return rc == OQS_SUCCESS;
}

size_t DilithiumScheme::publicKeySize() const { return sig_ ? sig_->length_public_key : 0; }
size_t DilithiumScheme::signatureSize() const { return sig_ ? sig_->length_signature : 0; }
