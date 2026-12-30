// SPDX-License-Identifier: GPL-3.0-or-later
#include "engines/stafu/resource_manager.h"
#include <utility>

namespace reluva::stafu {
namespace {
bool rootPath(const std::filesystem::path& input, std::filesystem::path& output,
              const char* label, std::string& error) {
    if (input.empty()) { output.clear(); return true; }
    if (input.native().find(std::filesystem::path::value_type{}) != std::filesystem::path::string_type::npos) {
        error = std::string(label) + " source directory has an invalid path";
        return false;
    }
    std::error_code ec;
    output = std::filesystem::absolute(input, ec);
    if (ec || !std::filesystem::is_directory(output, ec)) {
        error = std::string(label) + " source directory not accessible";
        if (ec) error += ": " + ec.message();
        return false;
    }
    return true;
}
std::string filename(const std::filesystem::path& path) {
    const auto utf8 = path.filename().u8string();
    return std::string(utf8.begin(), utf8.end());
}
}
bool ResourceManager::open(const std::filesystem::path& installedRoot,
                           const std::filesystem::path& cdRoot, std::string& error) {
    installedRoot_.clear();
    main_ = ZipArchive{}; installer_ = ZipArchive{};
    mainReady_ = false; installerReady_ = false;
    if (installedRoot.empty() && cdRoot.empty()) {
        error = "at least one source directory is required"; return false;
    }
    std::filesystem::path installed, cd;
    if (!rootPath(installedRoot, installed, "installed", error) ||
        !rootPath(cdRoot, cd, "CD", error)) return false;

    // Only a true absence is allowed for a partial CD source. Ambiguous,
    // inaccessible or unsupported matching entries fail the entire open.
    ZipArchive main, installer;
    bool mainReady = false, installerReady = false;
    if (!cd.empty()) {
        for (const auto& spec : {std::pair{"STTNG.ZIP", &main}, {"STTNGINS.ZIP", &installer}}) {
            const auto file = fs::resolveFlatFile(cd, spec.first);
            if (file.status == fs::FlatStatus::Missing) continue;
            if (file.status != fs::FlatStatus::Found) {
                error = std::string(spec.first) + ": " + file.error;
                return false;
            }
            if (!spec.second->open(file.path, error)) {
                error = std::string(spec.first) + ": " + error;
                return false;
            }
            if (spec.second == &main) mainReady = true;
            else installerReady = true;
        }
    }
    installedRoot_ = std::move(installed);
    main_ = std::move(main); installer_ = std::move(installer);
    mainReady_ = mainReady; installerReady_ = installerReady;
    error.clear();
    return true;
}

ResourceLookup ResourceManager::lookup(const std::string& name) const {
    using Status = fs::FlatStatus;
    if (!fs::validFlatName(name))
        return {Status::Invalid, {}, "invalid flat resource name"};
    if (!installedRoot_.empty()) {
        const auto file = fs::resolveFlatFile(installedRoot_, name);
        if (file.status == Status::Found)
            return {Status::Found, {ResourceOrigin::InstalledFile, filename(file.path), file.path}, {}};
        if (file.status != Status::Missing)
            return {file.status, {}, "installed source: " + file.error};
    }
    // ZIP indexes already reject case-folded duplicates at open. Recheck the
    // selected archive leaf so removal or replacement by a link is not a miss.
    const auto archived = [](const ZipArchive& archive, const ZipEntry& entry, ResourceOrigin origin) {
        const auto checked = fs::inspectSelectedFile(archive.path());
        if (checked.status != Status::Found)
            return ResourceLookup{checked.status, {}, "selected archive: " + checked.error};
        return ResourceLookup{Status::Found, {origin, entry.name, archive.path()}, {}};
    };
    if (mainReady_) {
        if (const auto* entry = main_.find(name))
            return archived(main_, *entry, ResourceOrigin::MainArchive);
    }
    if (installerReady_) {
        if (const auto* entry = installer_.find(name))
            return archived(installer_, *entry, ResourceOrigin::InstallerArchive);
    }
    return {Status::Missing, {}, "resource not found"};
}

bool ResourceManager::locate(const std::string& name, ResourceLocation& location) const {
    location = {};
    auto result = lookup(name);
    if (result.status != fs::FlatStatus::Found) return false;
    location = std::move(result.location);
    return true;
}

bool ResourceManager::read(const std::string& name, std::vector<uint8_t>& bytes,
                           std::string& error, uint64_t maxBytes,
                           ResourceLocation* selected) const {
    bytes.clear();
    if (selected) *selected = {};
    auto result = lookup(name);
    if (result.status != fs::FlatStatus::Found) { error = result.error; return false; }

    const auto& location = result.location;
    bool ok = false;
    if (location.origin == ResourceOrigin::InstalledFile)
        ok = fs::readSelectedFile({fs::FlatStatus::Found, location.path, {}}, bytes, error, maxBytes);
    else {
        const auto checked = fs::inspectSelectedFile(location.path);
        if (checked.status != fs::FlatStatus::Found) { error = checked.error; return false; }
        const auto& archive = location.origin == ResourceOrigin::MainArchive ? main_ : installer_;
        ok = archive.read(location.name, bytes, error, maxBytes);
    }
    if (ok && selected) *selected = std::move(result.location);
    return ok;
}
} // namespace reluva::stafu
