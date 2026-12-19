#include "ECDSAScheme.h"
#include "DilithiumScheme.h"
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

static void exercise(ISignatureScheme& scheme)
{
    scheme.generateKeyPair();
    const std::string message = "PQC-MANET signature wrapper self-test";
    std::vector<uint8_t> bytes(message.begin(), message.end());
    auto signature = scheme.sign(bytes);
    const auto publicKey = scheme.publicKey();
    if (!scheme.verify(bytes, signature, publicKey))
        throw std::runtime_error(scheme.name() + ": rejected a valid signature");
    bytes[0] ^= 0x01;
    if (scheme.verify(bytes, signature, publicKey))
        throw std::runtime_error(scheme.name() + ": accepted a tampered message");
    std::cout << scheme.name() << ": valid signature accepted; tampered message rejected; "
              << "public key " << publicKey.size() << " B; signature " << signature.size() << " B\n";
}

int main()
{
    try {
        ECDSAScheme ecdsa;
        DilithiumScheme mldsa44("Dilithium2");
        DilithiumScheme mldsa65("Dilithium3");
        exercise(ecdsa);
        exercise(mldsa44);
        exercise(mldsa65);
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "SELF-TEST FAILED: " << e.what() << "\n";
        return 1;
    }
}
