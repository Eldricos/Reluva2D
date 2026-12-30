// SPDX-License-Identifier: GPL-3.0-or-later
#include "host/folder_dialog.h"

#include <cstdint>
#include <limits>
#include <map>
#include <mutex>
#include <utility>

namespace reluva {
namespace {

struct Entry {
    FolderResult result;
    bool ready = false;
};

struct Registry {
    std::mutex mutex;
    std::uintptr_t next = 1;
    std::map<std::uintptr_t, Entry> entries;
};

// Native callbacks have no documented shutdown/drain guarantee. Keep only
// the registry shell alive until process exit, even during static teardown.
// Entries are erased on consumption or abandonment; no tombstones accumulate.
Registry& registry() {
    static auto* instance = new Registry;
    return *instance;
}

std::uintptr_t key(void* token) {
    return reinterpret_cast<std::uintptr_t>(token);
}

} // namespace

FolderDialog::~FolderDialog() { abandon(); }

void* FolderDialog::begin(FolderPurpose purpose, std::string target) {
    if (busy()) return nullptr;
    if (purpose == FolderPurpose::SetCdFolder ? target.empty() : !target.empty())
        return nullptr;
    auto& r = registry();
    std::lock_guard lock(r.mutex);
    if (r.next == std::numeric_limits<std::uintptr_t>::max()) return nullptr;
    const auto id = r.next++;
    // Windows/Linux flat-address platforms support this opaque userdata
    // representation. Never dereference it; reject an unsupported mapping.
    auto* token = reinterpret_cast<void*>(id);
    if (!token || key(token) != id) return nullptr;
    r.entries.emplace(id, Entry{FolderResult{purpose, std::move(target),
                                             FolderOutcome::Failed, {}}, false});
    token_ = token;
    return token_;
}

void FolderDialog::complete(void* token, const char* const* files,
                            const char* error) noexcept {
    if (!token) return;
    try {
        auto& r = registry();
        std::lock_guard lock(r.mutex);
        const auto found = r.entries.find(key(token));
        if (found == r.entries.end() || found->second.ready) return;

        auto& entry = found->second;
        try {
            if (!files) {
                entry.result.text = error ? error : "";
                entry.result.outcome = FolderOutcome::Failed;
            } else if (!files[0]) {
                entry.result.outcome = FolderOutcome::Cancelled;
            } else if (!files[0][0]) {
                entry.result.text = "Empty selected path";
                entry.result.outcome = FolderOutcome::Failed;
            } else {
                entry.result.text = files[0];
                entry.result.outcome = FolderOutcome::Selected;
            }
        } catch (...) {
            entry.result.text.clear();
            entry.result.outcome = FolderOutcome::Failed;
        }
        entry.ready = true;
    } catch (...) {
        // A C callback cannot propagate a C++ exception.
    }
}

std::optional<FolderResult> FolderDialog::take() {
    if (!token_) return std::nullopt;
    auto& r = registry();
    std::lock_guard lock(r.mutex);
    const auto found = r.entries.find(key(token_));
    if (found == r.entries.end() || !found->second.ready) return std::nullopt;
    auto result = std::move(found->second.result);
    r.entries.erase(found);
    token_ = nullptr;
    return result;
}

void FolderDialog::abandon() {
    if (!token_) return;
    auto& r = registry();
    std::lock_guard lock(r.mutex);
    r.entries.erase(key(token_));
    token_ = nullptr;
}

} // namespace reluva
