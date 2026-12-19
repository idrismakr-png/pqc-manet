#ifndef ISIGNATURESCHEME_H
#define ISIGNATURESCHEME_H
#include <cstdint>
#include <string>
#include <vector>

class ISignatureScheme {
public:
    virtual ~ISignatureScheme() = default;
    virtual std::string name() const = 0;
    virtual std::vector<uint8_t> generateKeyPair() = 0;
    virtual std::vector<uint8_t> publicKey() const = 0;
    virtual std::vector<uint8_t> sign(const std::vector<uint8_t>& message) = 0;
    virtual bool verify(const std::vector<uint8_t>& message,
                        const std::vector<uint8_t>& signature,
                        const std::vector<uint8_t>& publicKey) = 0;
    virtual size_t publicKeySize() const = 0;
    virtual size_t signatureSize() const = 0;
    virtual double lastSignTimeUs() const = 0;
    virtual double lastVerifyTimeUs() const = 0;
};
#endif
