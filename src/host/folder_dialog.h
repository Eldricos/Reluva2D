// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <optional>
#include <string>

namespace reluva {

enum class FolderPurpose { AddGame, SetCdFolder, InstallSource };
enum class FolderOutcome { Selected, Cancelled, Failed };

struct FolderResult {
    FolderPurpose purpose;
    std::string target;
    FolderOutcome outcome = FolderOutcome::Failed;
    std::string text; // selected path or error detail; empty on cancel
};

// Main-thread operation owner. The opaque callback token is not an address
// of this object (or any dereferenceable object). Completion may run on any
// thread. Only take()/abandon() release the owner's busy state.
class FolderDialog {
public:
    FolderDialog() = default;
    ~FolderDialog();
    FolderDialog(const FolderDialog&) = delete;
    FolderDialog& operator=(const FolderDialog&) = delete;

    // nullptr on busy, invalid purpose/target, or exhausted token space.
    // The caller must submit the token to the native picker exactly once.
    void* begin(FolderPurpose purpose, std::string target = {});
    bool busy() const { return token_ != nullptr; }
    std::optional<FolderResult> take();
    void abandon();

    // Copies callback-owned data before returning. Unknown, duplicate or
    // abandoned tokens are ignored, including after the owner is destroyed.
    static void complete(void* token, const char* const* files,
                         const char* error = nullptr) noexcept;

private:
    void* token_ = nullptr;
};
} // namespace reluva
