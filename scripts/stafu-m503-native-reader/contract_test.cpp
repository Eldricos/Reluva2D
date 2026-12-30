// M505 synthetic contract tests. All inputs are generated in this file.
#include "synthetic_parser.hpp"
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>

namespace {
using namespace m505;
std::size_t checks = 0, accepted = 0, rejected = 0;

void require(bool ok, const char* reason) {
    if (!ok) throw std::runtime_error(reason);
}

// Test-only string-based fixture construction, separate from the parser.
Bytes container(const std::string& word, unsigned count, unsigned flag) {
    Bytes bytes{'S', 'Y', 'N', '1', static_cast<std::uint8_t>(flag), static_cast<std::uint8_t>(count),
                static_cast<std::uint8_t>(word.size() >> 8U), static_cast<std::uint8_t>(word.size() & 255U)};
    bytes.resize(8 + (word.size() + 7) / 8, 0);
    for (std::size_t i = 0; i < word.size(); ++i) {
        if (word[i] == '1') {
            const auto offset = static_cast<unsigned>(i % 8);
            const auto shift = flag == 0 ? 7U - offset : offset;
            bytes[8 + i / 8] |= static_cast<std::uint8_t>(1U << shift);
        }
    }
    return bytes;
}

std::string code(unsigned value) {
    std::string binary;
    for (unsigned n = value + 1; n; n >>= 1U) binary.insert(binary.begin(), (n & 1U) ? '1' : '0');
    return std::string(binary.size() - 1, '0') + binary;
}

Result checked(const Bytes& bytes, const Limits& limits = {}) {
    const auto result = parse(bytes, limits);
    ++checks;
    if (result.ok()) {
        ++accepted;
        require(result.count <= max_records && result.count <= limits.records, "output count cap");
        require(result.failure.location == Location::none && result.failure.record == no_record, "success metadata");
        for (std::size_t i = 0; i < result.count; ++i)
            require(result.records[i].first <= 7 && result.records[i].second <= 254, "record field cap");
        for (std::size_t i = result.count; i < result.records.size(); ++i)
            require(result.records[i] == Record{}, "unused output slots not zero");
    } else {
        ++rejected;
        require(result.count == 0, "partial record count leaked");
        for (const auto& record : result.records) require(record == Record{}, "partial record content leaked");
        const auto& error = result.failure;
        require(error.location != Location::none, "failure missing location");
        if (error.location == Location::container_byte) {
            require(error.offset <= bytes.size() && error.record == no_record, "byte offset range");
        } else if (error.location == Location::policy) {
            require(error.offset == 0 && error.record == no_record, "policy location");
        } else {
            require(bytes.size() >= 8, "payload failure without header");
            const auto bits = (static_cast<unsigned>(bytes[6]) << 8U) | bytes[7];
            require(error.offset <= bits, "bit offset range");
            require(error.record == no_record || error.record < bytes[5], "record index range");
        }
    }
    return result;
}

void fail(const Bytes& bytes, Error code_value, Location location, std::size_t offset = 0,
          std::size_t record = no_record, const Limits& limits = {}) {
    const auto result = checked(bytes, limits);
    const auto& error = result.failure;
    if (error.code != code_value || error.location != location || error.offset != offset || error.record != record)
        throw std::runtime_error(std::string("expected ") + error_name(code_value) + " got " + error_name(error.code) +
                                 " offset " + std::to_string(error.offset) + " record " + std::to_string(error.record));
}

void format_cases(unsigned flag) {
    const auto good = container("101101000101", 2, flag);
    auto result = checked(good);
    require(result.ok() && result.count == 2 && result.records[0] == Record{5, 0} && result.records[1] == Record{2, 4}, "known answer");
    for (std::size_t length = 0; length < good.size(); ++length)
        fail(Bytes(good.begin(), good.begin() + static_cast<std::ptrdiff_t>(length)),
             length < 8 ? Error::short_header : Error::short_payload, Location::container_byte, length);
    auto changed = good;
    changed[2] ^= 1;
    fail(changed, Error::magic, Location::container_byte, 2);
    changed = good; changed[4] = 2;
    fail(changed, Error::flags, Location::container_byte, 4);
    changed = good; changed[5] = 33;
    fail(changed, Error::record_limit, Location::container_byte, 5);
    changed = good; changed[6] = 255;
    fail(changed, Error::payload_limit, Location::container_byte, 6);
    changed = good; changed.push_back(0);
    fail(changed, Error::trailing_bytes, Location::container_byte, good.size());
    fail(container("101", 1, flag), Error::count_bit_bounds, Location::container_byte, 6);
    changed = good; changed.back() |= static_cast<std::uint8_t>(flag == 0 ? 1 : 128);
    fail(changed, Error::padding, Location::container_byte, good.size() - 1);
    fail(container("10100000000", 1, flag), Error::prefix_limit, Location::payload_bit, 3, 0);
    fail(container("1011010000", 2, flag), Error::truncated_field, Location::payload_bit, 7, 1);
    fail(container("10100101", 2, flag), Error::truncated_field, Location::payload_bit, 8, 1);
    fail(container("10110", 1, flag), Error::unconsumed_bits, Location::payload_bit, 4);
    // At least one record has been fully parsed in these cases; fail() checks
    // that count and every output slot are reset rather than exposing a draft.
    fail(container("101101000000000", 2, flag), Error::prefix_limit, Location::payload_bit, 7, 1);
    fail(container("1011010001010", 2, flag), Error::unconsumed_bits, Location::payload_bit, 12);
}

void budget_cases(unsigned flag) {
    std::string max_word;
    for (std::size_t i = 0; i < max_records; ++i) max_word += "111" + code(254);
    const auto full = container(max_word, 32, flag);
    require(full.size() == 80 && max_word.size() == 576, "max fixture size");
    for (std::size_t limit = 0; limit <= full.size(); ++limit) {
        Limits limits{}; limits.input_bytes = limit;
        if (limit < full.size()) fail(full, Error::input_limit, Location::policy, 0, no_record, limits);
        else require(checked(full, limits).count == 32, "exact input limit");
    }
    for (std::size_t limit = 0; limit <= max_records; ++limit) {
        Limits limits{}; limits.records = limit;
        if (limit < 32) fail(full, Error::record_limit, Location::container_byte, 5, no_record, limits);
        else require(checked(full, limits).count == 32, "exact output limit");
    }
    for (std::size_t limit = 0; limit <= max_payload_bits; ++limit) {
        Limits limits{}; limits.payload_bits = limit;
        if (limit < 576) fail(full, Error::payload_limit, Location::container_byte, 6, no_record, limits);
        else require(checked(full, limits).count == 32, "exact payload limit");
    }
    // Every representable integer, every allowed prefix budget, both orders.
    for (unsigned value = 0; value < 255; ++value) {
        const auto encoded = code(value);
        const auto bytes = container("111" + encoded, 1, flag);
        for (unsigned limit = 0; limit <= max_prefix; ++limit) {
            Limits limits{}; limits.code_prefix = limit;
            if ((encoded.size() - 1) / 2 > limit)
                fail(bytes, Error::prefix_limit, Location::payload_bit, 3, 0, limits);
            else {
                auto result = checked(bytes, limits);
                require(result.count == 1 && result.records[0] == Record{7, value}, "prefix budget accepted value");
            }
        }
    }
    Limits limits{}; limits.records = 0; limits.payload_bits = 0; limits.code_prefix = 0; limits.input_bytes = 8;
    require(checked(container("", 0, flag), limits).ok(), "zero records and payload");
    limits = {}; limits.input_bytes = 1025;
    fail(full, Error::invalid_limits, Location::policy, 0, no_record, limits);
    limits = {}; limits.records = 33;
    fail(full, Error::invalid_limits, Location::policy, 0, no_record, limits);
    limits = {}; limits.payload_bits = 577;
    fail(full, Error::invalid_limits, Location::policy, 0, no_record, limits);
    limits = {}; limits.code_prefix = 8;
    fail(full, Error::invalid_limits, Location::policy, 0, no_record, limits);
    fail(Bytes(1025, 0), Error::input_limit, Location::policy);
    // Exact hard input cap is accepted by budget validation, then rejected by
    // ordinary header rules, even though no valid SYN1 needs this much data.
    fail(Bytes(1024, 0), Error::magic, Location::container_byte, 0);
}

void adversarial_cases(unsigned flag) {
    std::string max_word;
    for (std::size_t i = 0; i < max_records; ++i) max_word += "111" + code(254);
    const auto full = container(max_word, 32, flag);
    for (std::size_t index = 0; index < 8; ++index)
        for (unsigned value = 0; value < 256; ++value) {
            auto changed = full;
            changed[index] = static_cast<std::uint8_t>(value);
            checked(changed);
        }
    for (std::size_t index = 0; index < full.size(); ++index)
        for (unsigned bit = 0; bit < 8; ++bit) {
            auto changed = full;
            changed[index] ^= static_cast<std::uint8_t>(1U << bit);
            checked(changed);
        }
    for (std::size_t length = 0; length < full.size(); ++length)
        fail(Bytes(full.begin(), full.begin() + static_cast<std::ptrdiff_t>(length)),
             length < 8 ? Error::short_header : Error::short_payload, Location::container_byte, length);
    // mt19937 raw output, not a library-specific distribution, for portability.
    std::mt19937 rng(505U + flag);
    for (unsigned trial = 0; trial < 2000; ++trial) {
        Bytes data(static_cast<std::size_t>(rng() % 1100U));
        for (auto& byte : data) byte = static_cast<std::uint8_t>(rng() & 255U);
        if (trial % 2 == 0 && data.size() >= 4) {
            data[0] = 'S'; data[1] = 'Y'; data[2] = 'N'; data[3] = '1';
        }
        checked(data);
    }
}
} // namespace

int main() {
    try {
        for (const unsigned flag : {0U, 1U}) {
            format_cases(flag);
            budget_cases(flag);
            adversarial_cases(flag);
        }
        // Invalid direct prefix configuration is also atomic at the reader boundary.
        m503::BitReader reader({0xff}, 8, m503::Order::msb);
        try { reader.read_code(8); throw std::runtime_error("invalid direct prefix limit accepted"); }
        catch (const m503::FormatError& error) {
            require(std::string_view(error.what()) == "prefix_limit_config" && reader.position() == 0, "direct prefix limit atomic");
        }
        std::cout << "M505_SUMMARY parserCases=" << checks << " accepted=" << accepted << " rejected=" << rejected
                  << " directReaderChecks=1 checks=PASS syntheticOnly=1 decoderConfirmed=0\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "M505_ERROR case=" << checks << " reason=" << error.what() << '\n';
        return 1;
    }
}
