// SPDX-License-Identifier: GPL-3.0-or-later
#include "engines/stafu/source_session.h"
#include "engines/stafu/source_detection.h"

#include <system_error>
#include <utility>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

namespace reluva::stafu {
namespace {

std::string pathText(const std::filesystem::path& path) {
    if (path.empty()) return "(none)";
    const auto utf8 = path.u8string();
    return std::string(utf8.begin(), utf8.end());
}

std::string sources(const SourceRoots& roots) {
    return "installed=" + pathText(roots.installed) + ", CD=" + pathText(roots.cd);
}

bool directory(const std::filesystem::path& input, std::filesystem::path& output,
               const char* label, std::string& error) {
    if (input.empty()) { output.clear(); return true; }
    if (input.native().find(std::filesystem::path::value_type{}) != std::filesystem::path::string_type::npos) {
        error = std::string("source selection (") + label + "): invalid path";
        return false;
    }
    std::error_code ec;
    output = std::filesystem::absolute(input, ec);
    if (ec || !std::filesystem::is_directory(output, ec)) {
        error = std::string("source selection (") + label + " " + pathText(input) +
                "): directory not accessible" + (ec ? ": " + ec.message() : "");
        return false;
    }
    return true;
}

bool selectRoots(const std::filesystem::path& installed,
                 const std::filesystem::path& explicitCd,
                 SourceRoots& roots, std::string& error) {
    if (!directory(installed, roots.installed, "installed", error)) return false;
    if (!explicitCd.empty()) {
        if (!directory(explicitCd, roots.cd, "explicit CD", error)) return false;
        roots.cdSelection = CdSelection::Explicit;
        return true;
    }
    if (roots.installed.empty()) {
        error = "source selection: at least one source directory is required";
        return false;
    }

    // Exact managed child only; do not infer other siblings or the cwd.
    const auto candidate = roots.installed / "cd";
    std::error_code ec;
    const auto status = std::filesystem::symlink_status(candidate, ec);
    if (ec == std::errc::no_such_file_or_directory ||
        (!ec && status.type() == std::filesystem::file_type::not_found))
        return true;

    const std::string prefix = "source selection (managed CD " + pathText(candidate) + "): ";
    if (ec) { error = prefix + ec.message(); return false; }
    if (!std::filesystem::is_directory(status)) {
        error = prefix + "not a regular directory (links unsupported)";
        return false;
    }
#ifdef _WIN32
    const DWORD attrs = GetFileAttributesW(candidate.c_str());
    if (attrs == INVALID_FILE_ATTRIBUTES || (attrs & FILE_ATTRIBUTE_REPARSE_POINT)) {
        error = prefix + "inaccessible or reparse point";
        return false;
    }
#endif
    roots.cd = candidate;
    roots.cdSelection = CdSelection::ManagedChild;
    return true;
}

bool recognize(const std::filesystem::path& path, DetectedSourceKind kind,
               std::string& error) {
    const auto candidate = detectSource(path, kind);
    if (candidate.status == DetectionStatus::Recognized) return true;
    error = "source recognition (" + pathText(path) + "): " + sourceDiagnostic(candidate);
    return false;
}

} // namespace

bool preflightSourceSession(const std::filesystem::path& installed,
                            const std::filesystem::path& explicitCd,
                            RecognitionPolicy recognition,
                            std::span<const RequiredResource> required,
                            SourceSession& session, std::string& error) {
    // Copy the caller's paths before clearing the output (the caller may
    // retry using roots from a previously successful session).
    const auto requestedInstalled = installed;
    const auto requestedCd = explicitCd;
    session = {};
    SourceSession candidate;
    if (!selectRoots(requestedInstalled, requestedCd, candidate.roots, error)) return false;

    if (recognition == RecognitionPolicy::Required) {
        if (candidate.roots.installed.empty()) {
            error = "source recognition (installed): installed source is required";
            return false;
        }
        if (!recognize(candidate.roots.installed, DetectedSourceKind::InstalledGame, error))
            return false;
        if (!candidate.roots.cd.empty() &&
            !recognize(candidate.roots.cd, DetectedSourceKind::CdContents, error))
            return false;
    }

    if (!candidate.resources.open(candidate.roots.installed, candidate.roots.cd, error)) {
        error = "resource initialization (" + sources(candidate.roots) + "): " + error;
        return false;
    }

    candidate.verified.reserve(required.size());
    for (const auto& requirement : required) {
        VerifiedResource verified;
        std::vector<uint8_t> bytes;
        const bool read = candidate.resources.read(requirement.name, bytes, error,
                                                   requirement.maxBytes, &verified.location);
        if (!read || bytes.empty()) {
            if (read) error = "empty resource from " + pathText(verified.location.path);
            if (error.empty()) error = "resource read failed";
            error = "required resource " + requirement.name + " (" + sources(candidate.roots) +
                    "): " + error;
            return false;
        }
        verified.size = bytes.size();
        if (requirement.retainBytes) verified.bytes = std::move(bytes);
        candidate.verified.push_back(std::move(verified));
    }

    candidate.ready = true;
    session = std::move(candidate);
    error.clear();
    return true;
}

} // namespace reluva::stafu
