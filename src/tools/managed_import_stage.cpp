// SPDX-License-Identifier: GPL-3.0-or-later
#include "managed_import_stage.h"

#include <array>
#include <algorithm>
#include <cerrno>
#include <fstream>
#include <new>
#include <utility>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#elif defined(__linux__)
#include <fcntl.h>
#include <linux/fs.h>
#include <sys/syscall.h>
#include <unistd.h>
#endif

namespace reluva::managed_import {
namespace fs = std::filesystem;
namespace {

bool component_equal(const fs::path& a, const fs::path& b) {
#ifdef _WIN32
    return CompareStringOrdinal(a.c_str(), -1, b.c_str(), -1, TRUE) == CSTR_EQUAL;
#else
    return a == b;
#endif
}

bool within(const fs::path& child, const fs::path& parent) {
    auto a = child.begin(), b = parent.begin();
    for (; b != parent.end(); ++b, ++a)
        if (a == child.end() || !component_equal(*a, *b)) return false;
    return true;
}

bool overlap(const fs::path& a, const fs::path& b) { return within(a, b) || within(b, a); }

bool safe_path(const fs::path& p) {
    if (p.empty() || p.native().find(static_cast<fs::path::value_type>(0)) != fs::path::string_type::npos) return false;
    for (const auto& part : p)
        if (part == "..") return false;
#ifdef _WIN32
    // Reject drive-relative paths (C:folder), which have implicit per-drive CWD.
    if (p.has_root_name() != p.has_root_directory()) return false;
    // Reject Win32 device namespace aliases, which bypass normal path rules.
    const auto native = p.native();
    if (native.rfind(L"\\\\?\\", 0) == 0 || native.rfind(L"\\\\.\\", 0) == 0) return false;
    // Reject alternate data streams and ambiguous Win32 trailing dot/space
    // spellings before canonicalisation, also excluding reserved device names.
    for (const auto& part : p.relative_path()) {
        const auto name = part.native();
        if (name.empty() || name == L".") continue;
        if (name.find_first_of(L":*?<>|\"") != std::wstring::npos || name.back() == L'.' || name.back() == L' ')
            return false;
        const fs::path base(name.substr(0, name.find(L'.')));
        for (const auto* device : {L"CON", L"PRN", L"AUX", L"NUL", L"COM1", L"COM2", L"COM3", L"COM4", L"COM5",
                                   L"COM6", L"COM7", L"COM8", L"COM9", L"LPT1", L"LPT2", L"LPT3", L"LPT4", L"LPT5",
                                   L"LPT6", L"LPT7", L"LPT8", L"LPT9"})
            if (component_equal(base, fs::path(device))) return false;
    }
#endif
    return true;
}

bool leaf(const fs::path& p) {
    return safe_path(p) && !p.has_root_path() && p == p.filename() && p != ".";
}

// symlink_status probes dangling links as entries. Missing entries are
// distinct from filesystem errors; errors fail closed.
fs::file_status probe(const fs::path& p, std::error_code& ec) {
    auto status = fs::symlink_status(p, ec);
    if (ec == std::errc::no_such_file_or_directory) {
        ec.clear();
        return fs::file_status(fs::file_type::not_found);
    }
    return status;
}

bool linked(const fs::path& p, fs::file_status status, std::error_code& ec) {
    if (fs::is_symlink(status)) return true;
#ifdef _WIN32
    if (fs::exists(status)) {
        const DWORD attrs = GetFileAttributesW(p.c_str());
        if (attrs == INVALID_FILE_ATTRIBUTES) {
            ec = std::error_code(static_cast<int>(GetLastError()), std::system_category());
            return true;
        }
        return (attrs & FILE_ATTRIBUTE_REPARSE_POINT) != 0;
    }
#else
    (void)p;
    (void)ec;
#endif
    return false;
}

bool no_link_components(const fs::path& absolute, std::error_code& ec) {
    auto current = absolute.root_path();
    for (const auto& part : absolute.relative_path()) {
        current /= part;
        const auto status = probe(current, ec);
        if (ec || linked(current, status, ec)) return false;
        if (!fs::exists(status)) return false;
        if (!fs::is_directory(status)) return false;
    }
    return true;
}

Status preflight_tree(const fs::path& source, std::string& message) {
    std::error_code ec;
    for (fs::recursive_directory_iterator it(source, fs::directory_options::none, ec), end;
         it != end && !ec; it.increment(ec)) {
        const auto& path = it->path();
        const auto status = probe(path, ec);
        if (ec) break;
        if (linked(path, status, ec) || ec || (!fs::is_directory(status) && !fs::is_regular_file(status))) {
            message = "source contains link or unsupported entry: " + path.string();
            return Status::link_or_unsupported;
        }
    }
    if (ec) {
        message = "source traversal failed: " + ec.message();
        return Status::copy_failure;
    }
    return Status::success;
}

bool exact_compare(const fs::path& a, const fs::path& b) {
    std::ifstream left(a, std::ios::binary), right(b, std::ios::binary);
    if (!left || !right) return false;
    std::array<char, 65536> l{}, r{};
    while (true) {
        left.read(l.data(), static_cast<std::streamsize>(l.size()));
        right.read(r.data(), static_cast<std::streamsize>(r.size()));
        const auto count = left.gcount();
        if (count != right.gcount() || left.bad() || right.bad()) return false;
        if (!std::equal(l.begin(), l.begin() + count, r.begin())) return false;
        if (count < static_cast<std::streamsize>(l.size())) return left.eof() && right.eof();
        if (!left || !right) return false;
    }
}

Status copy_tree(const fs::path& source, const fs::path& target,
                 std::size_t& count, const Callbacks& cb, std::string& message) {
    std::error_code ec;
    for (fs::recursive_directory_iterator it(source, fs::directory_options::none, ec), end;
         it != end && !ec; it.increment(ec)) {
        const auto& path = it->path();
        const auto status = probe(path, ec);
        if (ec) break;
        if (linked(path, status, ec) || ec || (!fs::is_directory(status) && !fs::is_regular_file(status))) {
            message = "source contains link or unsupported entry: " + path.string();
            return Status::link_or_unsupported;
        }
        const auto relative = path.lexically_relative(source);
        if (!safe_path(relative) || relative.has_root_path() || relative == ".") {
            message = "invalid relative source entry";
            return Status::invalid_path;
        }
        const auto output = target / relative;
        // Parent directories are visited before their children. No output
        // path is overwritten or implicitly followed as a directory.
        if (fs::is_directory(status)) {
            if (!fs::create_directory(output, ec) || ec) {
                message = "cannot create directory: " + output.string() + " (" + ec.message() + ")";
                return Status::copy_failure;
            }
            continue;
        }
        if (cb.before_copy) {
            try {
                if (!cb.before_copy(path, message)) {
                    if (message.empty()) message = "copy cancelled";
                    return Status::copy_failure;
                }
            } catch (const std::bad_alloc&) { throw; }
            catch (const std::exception& error) {
                message = std::string("copy callback failed: ") + error.what();
                return Status::copy_failure;
            }
        }
        if (!fs::copy_file(path, output, fs::copy_options::none, ec) || ec) {
            message = "cannot copy file: " + path.string() + " (" + ec.message() + ")";
            return Status::copy_failure;
        }
        if (!exact_compare(path, output)) {
            message = "copied file failed byte verification: " + path.string();
            return Status::verification_failure;
        }
        ++count;
    }
    if (ec) {
        message = "source traversal failed: " + ec.message();
        return Status::copy_failure;
    }
    return Status::success;
}

} // namespace

fs::path staging_path(const fs::path& destination) {
    auto value = destination;
    value += ".stafu-staging";
    return value;
}

std::error_code publish_no_replace(const fs::path& staging, const fs::path& destination) {
#ifdef _WIN32
    if (MoveFileExW(staging.c_str(), destination.c_str(), 0)) return {};
    return {static_cast<int>(GetLastError()), std::system_category()};
#elif defined(__linux__) && defined(SYS_renameat2) && defined(RENAME_NOREPLACE)
    if (::syscall(SYS_renameat2, AT_FDCWD, staging.c_str(), AT_FDCWD, destination.c_str(), RENAME_NOREPLACE) == 0)
        return {};
    return {errno, std::generic_category()};
#else
    (void)staging;
    (void)destination;
    return std::make_error_code(std::errc::operation_not_supported);
#endif
}

Result stage(const Request& request, const Callbacks& callbacks) {
    Result result{};
    const auto fail = [&result](Status status, std::string message) {
        result.status = status;
        result.message = std::move(message);
        return result;
    };
    if (!safe_path(request.primary) || !safe_path(request.secondary) || !safe_path(request.destination) ||
        !leaf(request.destination.filename()) || !leaf(request.secondary_child))
        return fail(Status::invalid_path, "invalid source, destination or secondary child path");
    std::error_code ec;
    auto primary = fs::absolute(request.primary, ec);
    if (ec) return fail(Status::invalid_path, ec.message());
    auto secondary = fs::absolute(request.secondary, ec);
    if (ec) return fail(Status::invalid_path, ec.message());
    auto destination = fs::absolute(request.destination, ec);
    if (ec) return fail(Status::invalid_path, ec.message());
    primary = primary.lexically_normal();
    secondary = secondary.lexically_normal();
    destination = destination.lexically_normal();
    auto validate_dir = [&](const fs::path& dir) {
        const auto status = probe(dir, ec);
        if (ec) return Status::invalid_path;
        if (linked(dir, status, ec) || ec) return Status::link_or_unsupported;
        if (!fs::is_directory(status)) return Status::source_missing;
        return no_link_components(dir, ec) ? Status::success : Status::link_or_unsupported;
    };
    for (const auto& dir : {primary, secondary, destination.parent_path()}) {
        const auto status = validate_dir(dir);
        if (status != Status::success) return fail(status, "invalid source/destination parent: " + dir.string());
    }
    // Existing roots are canonicalised only after rejecting linked ancestors.
    primary = fs::canonical(primary, ec);
    if (ec) return fail(Status::invalid_path, ec.message());
    secondary = fs::canonical(secondary, ec);
    if (ec) return fail(Status::invalid_path, ec.message());
    auto parent = fs::canonical(destination.parent_path(), ec);
    if (ec) return fail(Status::invalid_path, ec.message());
    destination = parent / destination.filename();
    result.staging = staging_path(destination);
    if (overlap(primary, secondary) || overlap(primary, destination) || overlap(secondary, destination) ||
        overlap(primary, result.staging) || overlap(secondary, result.staging))
        return fail(Status::overlap, "source, destination and staging directories must be disjoint");
    const auto destination_status = probe(destination, ec);
    if (ec || fs::exists(destination_status)) return fail(Status::destination_exists, "destination exists or is inaccessible");
    const auto staging_status = probe(result.staging, ec);
    if (ec || fs::exists(staging_status)) return fail(Status::staging_exists, "staging exists or is inaccessible; inspect it before retrying");
    const auto reserved = probe(primary / request.secondary_child, ec);
    if (ec || fs::exists(reserved)) return fail(Status::reserved_child, "primary contains reserved secondary child");
    if (!callbacks.validate_sources || !callbacks.validate_staged)
        return fail(Status::source_validation, "source and staged validators are required");
    std::string message;
    // Reject linked/unsupported descendants before invoking validation or
    // creating a stage. Copy traversal checks again, but callers must keep
    // the trees stable throughout the operation.
    for (const auto& source : {primary, secondary}) {
        const auto status = preflight_tree(source, message);
        if (status != Status::success) return fail(status, message);
    }
    try {
        if (!callbacks.validate_sources(primary, secondary, message))
            return fail(Status::source_validation, message.empty() ? "source validation failed" : message);
    } catch (const std::bad_alloc&) { throw; }
    catch (const std::exception& error) {
        return fail(Status::source_validation, std::string("source validator failed: ") + error.what());
    }
    if (!fs::create_directory(result.staging, ec) || ec)
        return fail(Status::staging_creation, "cannot create staging directory: " + ec.message());
    result.staging_created = true;
    auto status = copy_tree(primary, result.staging, result.primary_count, callbacks, message);
    if (status != Status::success) return fail(status, message);
    const auto secondary_target = result.staging / request.secondary_child;
    if (!fs::create_directory(secondary_target, ec) || ec)
        return fail(Status::copy_failure, "cannot create secondary directory: " + ec.message());
    status = copy_tree(secondary, secondary_target, result.secondary_count, callbacks, message);
    if (status != Status::success) return fail(status, message);
    message.clear();
    try {
        if (!callbacks.validate_staged(result.staging, message))
            return fail(Status::staged_validation, message.empty() ? "staged validation failed" : message);
    } catch (const std::bad_alloc&) { throw; }
    catch (const std::exception& error) {
        return fail(Status::staged_validation, std::string("staged validator failed: ") + error.what());
    }
    // Atomic no-replace operation, including a destination created after
    // preflight or during validation. Never fall back to clobbering rename.
    ec = publish_no_replace(result.staging, destination);
    if (ec) return fail(Status::publication_failure, "cannot publish staging: " + ec.message());
    result.status = Status::success;
    result.message.clear();
    return result;
}

} // namespace reluva::managed_import
