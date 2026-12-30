// M503 standalone synthetic test executable. No game-resource input path.
#include "bit_reader.hpp"
#include <iostream>
#include <limits>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>

namespace {
using m503::BitReader;
using m503::FormatError;
using m503::Order;
using Bytes = std::vector<std::uint8_t>;
using Records = std::vector<std::pair<std::uint32_t, std::uint32_t>>;

// Invented SYN1 parser is deliberately confined to this test executable.
Records parse_synthetic(const Bytes& blob) {
    if (blob.size() < 8) throw FormatError("short_header");
    if (blob[0] != 'S' || blob[1] != 'Y' || blob[2] != 'N' || blob[3] != '1')
        throw FormatError("magic");
    const unsigned flag = blob[4], count = blob[5];
    if (flag > 1) throw FormatError("flags");
    if (count > 32) throw FormatError("record_limit");
    const unsigned bits = (static_cast<unsigned>(blob[6]) << 8U) | blob[7];
    if (bits > 576) throw FormatError("payload_limit");
    const auto capacity = (bits + 7U) / 8U;
    const auto available = blob.size() - 8;
    if (available != capacity)
        throw FormatError(available < capacity ? "short_payload" : "trailing_bytes");
    if (bits < 4U * count || bits > 18U * count) throw FormatError("count_bit_bounds");
    if (bits % 8 != 0) {
        const unsigned used = bits % 8;
        const unsigned mask = flag == 0 ? (1U << (8U - used)) - 1U : (0xffU << used) & 0xffU;
        if (blob.back() & mask) throw FormatError("padding");
    }
    BitReader reader(Bytes(blob.begin() + 8, blob.end()), bits, flag == 0 ? Order::msb : Order::lsb);
    Records records;
    records.reserve(count);
    for (unsigned i = 0; i < count; ++i) {
        const auto label = reader.read(3);
        const auto value = reader.read_code();
        records.emplace_back(label, value);
    }
    if (reader.remaining() != 0) throw FormatError("unconsumed_bits");
    return records;
}

unsigned nibble(char c) {
    if (c >= '0' && c <= '9') return static_cast<unsigned>(c - '0');
    if (c >= 'a' && c <= 'f') return static_cast<unsigned>(c - 'a') + 10U;
    throw std::runtime_error("invalid protocol hex");
}

Bytes from_hex(const std::string& text) {
    if (text == "-") return {};
    if (text.empty() || text.size() % 2 != 0 || text.size() > 2 * BitReader::max_storage_bytes)
        throw std::runtime_error("invalid protocol length");
    Bytes data;
    data.reserve(text.size() / 2);
    for (std::size_t i = 0; i < text.size(); i += 2)
        data.push_back(static_cast<std::uint8_t>((nibble(text[i]) << 4U) | nibble(text[i + 1])));
    return data;
}

Order parse_order(const std::string& order) {
    if (order == "msb") return Order::msb;
    if (order == "lsb") return Order::lsb;
    throw FormatError("order");
}

void require(bool success, const char* message) {
    if (!success) throw std::runtime_error(message);
}

template<class Fn>
void reject(Fn fn, std::string_view code) {
    try { fn(); }
    catch (const FormatError& error) {
        require(error.what() == code, "unexpected rejection category");
        return;
    }
    throw std::runtime_error("expected rejection");
}

void selftest() {
    unsigned checks = 0;
    const auto check = [&checks](bool ok, const char* message) { require(ok, message); ++checks; };
    const Records expected{{5, 0}, {2, 4}};
    check(parse_synthetic(from_hex("53594e310002000cb450")) == expected, "MSB known answer");
    check(parse_synthetic(from_hex("53594e310102000c2d0a")) == expected, "LSB known answer");
    check(parse_synthetic(from_hex("53594e3100000000")).empty(), "empty container");
    reject([] { BitReader r({0}, std::numeric_limits<std::size_t>::max(), Order::msb); }, "bit_limit"); ++checks;
    reject([] { BitReader r({}, 0, static_cast<Order>(99)); }, "order"); ++checks;
    // Native-only allocation-policy regressions: Python references are
    // unchanged; their corpus stays strictly inside this cap.
    reject([] { BitReader r(Bytes(BitReader::max_storage_bytes + 1, 0), 0, Order::msb); }, "storage_limit"); ++checks;
    reject([] { BitReader r(Bytes(BitReader::max_storage_bytes + 1, 0), 1, Order::lsb); }, "storage_limit"); ++checks;
    reject([] { BitReader r(Bytes(BitReader::max_storage_bytes + 1, 0), 0, static_cast<Order>(99)); }, "order"); ++checks;
    for (const auto order : {Order::msb, Order::lsb}) {
        Bytes source(BitReader::max_storage_bytes, 0xff);
        BitReader capped(source, source.size() * 8, order);
        source.front() = 0;
        check(capped.read(8) == 0xff, "reader owns bounded bytes");
        for (std::size_t index = 1; index < source.size(); ++index)
            require(capped.read(8) == 0xff, "maximum-capacity content");
        check(capped.remaining() == 0, "maximum capacity consumed");
        reject([&] { capped.read(1); }, "truncated_field");
        check(capped.position() == BitReader::max_storage_bytes * 8, "maximum capacity atomic");
        reject([&] { BitReader r(source, source.size() * 8 + 1, order); }, "bit_limit"); ++checks;
        BitReader empty({}, 0, order);
        check(empty.read(0) == 0 && empty.position() == 0, "empty zero-width read");
        reject([&] { empty.read(1); }, "truncated_field");
        check(empty.position() == 0 && empty.remaining() == 0, "empty read atomic");
        BitReader full({0xff, 0xff, 0xff, 0xff, 0xff}, 40, order);
        check(full.read(3) == 7 && full.read(32) == 0xffffffffU, "unaligned full-width read");
        check(full.position() == 35 && full.remaining() == 5, "full-width boundary");
        reject([&] { full.read(33); }, "width");
        reject([&] { full.read(-1); }, "width");
        reject([&] { full.read(6); }, "truncated_field");
        check(full.position() == 35, "invalid widths/truncation atomic");
        BitReader zeros({0, 0}, 8, order);
        reject([&] { zeros.read_code(); }, "prefix_limit");
        check(zeros.position() == 0, "overlong code atomic");
        BitReader truncated({0, 0}, 7, order);
        reject([&] { truncated.read_code(); }, "truncated_field");
        check(truncated.position() == 0, "missing delimiter atomic");
        BitReader partial({static_cast<std::uint8_t>(order == Order::msb ? 0x20 : 0x04)}, 4, order);
        reject([&] { partial.read_code(); }, "truncated_field");
        check(partial.position() == 0, "missing suffix atomic");
    }
    std::cout << "M503_NATIVE_SELFTEST checks=" << checks << " status=PASS\n";
}

// A private line-oriented test protocol: B initializes a reader, R reads
// a width, C reads one code, and P parses a SYN1 container. Exactly one
// response for every request; a reader persists across R/C commands.
void batch() {
    std::optional<BitReader> reader;
    std::string line;
    std::size_t number = 0;
    while (std::getline(std::cin, line)) {
        ++number;
        std::istringstream input(line);
        std::string op, trailing;
        if (!(input >> op)) throw std::runtime_error("empty protocol line");
        try {
            if (op == "B") {
                std::string order, hex;
                long long limit = 0;
                if (!(input >> order >> limit >> hex) || (input >> trailing))
                    throw std::runtime_error("invalid B request");
                reader.reset();
                const auto packing = parse_order(order);
                if (limit < 0 || static_cast<unsigned long long>(limit) > std::numeric_limits<std::size_t>::max())
                    throw FormatError("bit_limit");
                reader.emplace(from_hex(hex), static_cast<std::size_t>(limit), packing);
                std::cout << "B OK " << reader->position() << ' ' << reader->remaining() << '\n';
            } else if (op == "R" || op == "C") {
                int width = 0;
                if ((op == "R" && !(input >> width)) || (input >> trailing) || !reader)
                    throw std::runtime_error("invalid reader request");
                const auto value = op == "R" ? reader->read(width) : reader->read_code();
                std::cout << op << " OK " << value << ' ' << reader->position() << ' ' << reader->remaining() << '\n';
            } else if (op == "P") {
                std::string hex;
                if (!(input >> hex) || (input >> trailing)) throw std::runtime_error("invalid P request");
                const auto records = parse_synthetic(from_hex(hex));
                std::cout << "P OK";
                for (const auto& record : records) std::cout << ' ' << record.first << ':' << record.second;
                std::cout << '\n';
            } else {
                throw std::runtime_error("unknown protocol request");
            }
        } catch (const FormatError& error) {
            std::cout << op << " ERR " << error.what();
            if (op == "R" || op == "C") std::cout << ' ' << reader->position() << ' ' << reader->remaining();
            std::cout << '\n';
        } catch (const std::exception& error) {
            throw std::runtime_error("protocol line " + std::to_string(number) + ": " + error.what());
        }
    }
    require(!std::cin.bad() && std::cout.good(), "protocol I/O failure");
}
} // namespace

int main(int argc, char** argv) {
    try {
        if (argc == 2 && std::string_view(argv[1]) == "--batch") batch();
        else if (argc == 1 || (argc == 2 && std::string_view(argv[1]) == "--selftest")) selftest();
        else throw std::runtime_error("usage: native_test [--selftest|--batch]");
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "M503_NATIVE_ERROR " << error.what() << '\n';
        return 1;
    }
}
