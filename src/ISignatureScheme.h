#ifndef ISIGNATURESCHEME_H
#define ISIGNATURESCHEME_H
#include <vector>
#include <string>
#include <cstdint>
/**
 * Abstract interface for digital signature schemes.
 * Both ECDSA (classical baseline) and Dilithium (post-quantum) implement this.
 */
class ISignatureScheme {
public:
    virtual ~ISignatureScheme() {}
    // Human-readable name (e.g., "ECDSA-secp256k1", "ML-DSA-44")
    virtual std::string name() const = 0;
    // Generate a fresh key pair. Returns the public key bytes.
    virtual std::vector<uint8_t> generateKeyPair() = 0;

    // Get the current public key bytes.
    virtual std::vector<uint8_t> publicKey() const = 0;
    // Sign a message with the current private key.
    virtual std::vector<uint8_t> sign(const std::vector<uint8_t>& message) = 0;
    // Verify a signature against a message using a given public key.
    virtual bool verify(const std::vector<uint8_t>& message,
                        const std::vector<uint8_t>& signature,
                        const std::vector<uint8_t>& publicKey) = 0;
    // Size in bytes of a public key for this scheme.
    virtual size_t publicKeySize() const = 0;
    // Size in bytes of a signature for this scheme (max/typical).
    virtual size_t signatureSize() const = 0;
    // Duration of the last sign() call in microseconds.
    virtual double lastSignTimeUs() const = 0;
    // Duration of the last verify() call in microseconds.
    virtual double lastVerifyTimeUs() const = 0;
};
#endif // ISIGNATURESCHEME_H
