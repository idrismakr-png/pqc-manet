#ifndef ECDSASCHEME_H
#define ECDSASCHEME_H
#include "ISignatureScheme.h"
#include <openssl/ec.h>
#include <openssl/ecdsa.h>
#include <openssl/obj_mac.h>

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
    size_t signatureSize() const override;
    double lastSignTimeUs() const override { return lastSignUs_; }
    double lastVerifyTimeUs() const override { return lastVerifyUs_; }
private:
    EC_KEY *key_;
    int curveNid_;
    std::string curveName_;
    std::vector<uint8_t> publicKeyBytes_;
    double lastSignUs_;
    double lastVerifyUs_;
};
#endif // ECDSASCHEME_H
