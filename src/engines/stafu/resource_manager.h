// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "common/fs.h"
#include "engines/stafu/zip_archive.h"
#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

namespace reluva::stafu {
enum class ResourceOrigin { InstalledFile, MainArchive, InstallerArchive };
struct ResourceLocation {
    ResourceOrigin origin = ResourceOrigin::InstalledFile;
    std::string name; // exact selected name, not request spelling
    std::filesystem::path path; // exact loose file or containing archive
};
struct ResourceLookup {
    fs::FlatStatus status = fs::FlatStatus::Missing;
    ResourceLocation location;
    std::string error;
};
// Source roots are explicit and may differ from managed installation paths.
// Priority: installed loose files, main ZIP, then installer ZIP; only a
// confirmed miss advances to a lower source. Flat names only.
// A failed open clears all sources. Failed reads clear bytes and provenance;
// successful opens and reads clear error.
class ResourceManager {
public:
    bool open(const std::filesystem::path& installedRoot,
              const std::filesystem::path& cdRoot, std::string& error);
    ResourceLookup lookup(const std::string& name) const;
    bool locate(const std::string& name, ResourceLocation& location) const;
    bool read(const std::string& name, std::vector<uint8_t>& bytes, std::string& error,
              uint64_t maxBytes = 64ull * 1024 * 1024,
              ResourceLocation* selected = nullptr) const;
private:
    std::filesystem::path installedRoot_;
    ZipArchive main_, installer_;
    bool mainReady_ = false, installerReady_ = false;
};
} // namespace reluva::stafu
