// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <cstddef>
#include <filesystem>
#include <functional>
#include <string>
#include <system_error>

namespace reluva::managed_import {

// Generic two-directory import. The caller supplies its own source/staged
// validation policies. No game-specific recipe is part of this service.
struct Request {
    std::filesystem::path primary;
    std::filesystem::path secondary;
    std::filesystem::path destination;
    std::filesystem::path secondary_child;
};

enum class Status {
    success, invalid_path, source_missing, link_or_unsupported, overlap,
    destination_exists, staging_exists, reserved_child, source_validation,
    staging_creation, copy_failure, verification_failure, staged_validation,
    publication_failure
};

struct Result {
    Status status = Status::invalid_path;
    std::string message;
    std::filesystem::path staging;
    bool staging_created = false; // true only if this invocation created it
    std::size_t primary_count = 0;
    std::size_t secondary_count = 0;
    bool ok() const noexcept { return status == Status::success; }
};

using SourceValidator = std::function<bool(const std::filesystem::path&, const std::filesystem::path&, std::string&)>;
using StagedValidator = std::function<bool(const std::filesystem::path&, std::string&)>;

struct Callbacks {
    // Validators must be read-only; false or ordinary standard exceptions
    // report failure. Allocation failures propagate; retained staging is not
    // silently removed.
    SourceValidator validate_sources;
    StagedValidator validate_staged;
    // Optional deterministic cancellation/fault-injection seam. Called
    // immediately before each file copy; must not mutate either tree.
    std::function<bool(const std::filesystem::path&, std::string&)> before_copy;
};

// Preserves the existing staging suffix. Failed runs retain their staging
// directory, never delete any pre-existing entry, and never auto-resume it.
std::filesystem::path staging_path(const std::filesystem::path& destination);

// Atomically publishes a same-filesystem directory without replacement on
// Windows and Linux. Unsupported platforms/filesystems fail closed.
std::error_code publish_no_replace(const std::filesystem::path& staging,
                                   const std::filesystem::path& destination);

// Requires caller-controlled, non-concurrently-mutated source/staging trees.
// Path checks reject existing symlinks/reparse points but are not a defense
// against hostile concurrent replacement of intermediate path components.
Result stage(const Request& request, const Callbacks& callbacks);

} // namespace reluva::managed_import
