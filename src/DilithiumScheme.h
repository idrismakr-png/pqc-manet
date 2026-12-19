#ifndef DILITHIUMSCHEME_H
#define DILITHIUMSCHEME_H
#include "ISignatureScheme.h"
#include <oqs/oqs.h>

class DilithiumScheme : public ISignatureScheme {
public:
    explicit DilithiumScheme(const std::string& algorithm = "Dilithium2");
    ~DilithiumScheme() override;
    std::string name() const override;
    std::vector<uint8_t> generateKeyPair() override;
    std::vector<uint8_t> publicKey() const override;
    std::vector<uint8_t> sign(const std::vector<uint8_t>& message) override;
    bool verify(const std::vector<uint8_t>& message,
                const std::vector<uint8_t>& signature,
                const std::vector<uint8_t>& publicKey) override;
    size_t publicKeySize() const override;
    size_t signatureSize() const override;
    double lastSignTimeUs() const override { return lastSignUs_; }
    double lastVerifyTimeUs() const override { return lastVerifyUs_; }
private:
    OQS_SIG *sig_;
    std::string algorithmName_;
    std::vector<uint8_t> publicKey_;
    std::vector<uint8_t> secretKey_;
    double lastSignUs_;
    double lastVerifyUs_;
};
#endif // DILITHIUMSCHEME_H
