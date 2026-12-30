// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "engines/stafu/resource_manager.h"
#include <span>

namespace reluva::stafu {

// Recognition is a caller choice, separate from opening and reading sources.
enum class RecognitionPolicy { Required, ResourceAccessOnly };
enum class CdSelection { None, Explicit, ManagedChild };
struct SourceRoots {
    std::filesystem::path installed;
    std::filesystem::path cd;
    CdSelection cdSelection = CdSelection::None;
};

struct RequiredResource {
    std::string name;
    bool retainBytes = true; // validation-only reads need not retain data
    uint64_t maxBytes = 64ull * 1024 * 1024;
};
struct VerifiedResource {
    ResourceLocation location;
    uint64_t size = 0;
    std::vector<uint8_t> bytes; // empty for validation-only requirements
};
struct SourceSession {
    bool ready = false;
    SourceRoots roots;
    ResourceManager resources;
    // Same order as the caller's requirements. Only populated on success.
    std::vector<VerifiedResource> verified;
};

// Read-only preflight: choose roots, optionally recognize, initialize resource
// access and verify every caller-specified resource is readable and nonempty.
// Explicit CD overrides the optional managed <install>/cd; only an absent
// managed child is ignored. Failure clears any previous session and reports
// the failing stage/source; success publishes all results and clears error.
bool preflightSourceSession(const std::filesystem::path& installed,
                            const std::filesystem::path& explicitCd,
                            RecognitionPolicy recognition,
                            std::span<const RequiredResource> required,
                            SourceSession& session, std::string& error);

} // namespace reluva::stafu
