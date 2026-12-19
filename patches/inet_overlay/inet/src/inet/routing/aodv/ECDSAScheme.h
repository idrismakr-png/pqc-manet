#ifndef ECDSASCHEME_H
#define ECDSASCHEME_H
#include "ISignatureScheme.h"
#include <openssl/evp.h>
#include <openssl/obj_mac.h>
#include <string>

class ECDSAScheme : public ISignatureScheme {
public:
    explicit ECDSAScheme(int curveNid = NID_secp256k1);
    ~ECDSAScheme() override;
    std::string name() const override;
    std::vector<uint8_t> generateKeyPair() override;
    std::vector<uint8_t> publicKey() const override;
    std::vector<uint8_t> sign(const std::vector<uint8_t>& message) override;
    bool verify(const std::vector<uint8_t>& message,
                const std::vector<uint8_t>& signature,
                const std::vector<uint8_t>& publicKey) override;
    size_t publicKeySize() const override;
    size_t signatureSize() const override { return 72; }
    double lastSignTimeUs() const override { return lastSignUs_; }
    double lastVerifyTimeUs() const override { return lastVerifyUs_; }
private:
    EVP_PKEY *key_ = nullptr;
    int curveNid_;
    std::string curveName_;
    std::vector<uint8_t> publicKeyBytes_;
    double lastSignUs_ = 0.0;
    double lastVerifyUs_ = 0.0;
};
#endif
