#pragma once

#include <algorithm>
#include <string>
#include <string_view>

namespace nova {
inline constexpr std::string_view think_open = "<think>";
inline constexpr std::string_view think_close = "</think>";

// Never publish a partial delimiter or reasoning from an unfinished block.
class ChatOutput {
    std::string pending;
    bool hidden;

public:
    explicit ChatOutput(bool thinking) : hidden(thinking) {}

    std::string append(std::string_view piece) {
        std::string visible;
        pending.append(piece);
        while (!pending.empty()) {
            auto open = hidden ? std::string::npos : pending.find(think_open);
            auto close = pending.find(think_close);
            auto tag = std::min(open, close);
            if (tag != std::string::npos) {
                if (!hidden) visible.append(pending, 0, tag);
                hidden = tag == open;
                pending.erase(0, tag + (hidden ? think_open.size() : think_close.size()));
                continue;
            }
            size_t keep = std::min(pending.size(), think_close.size() - 1);
            for (; keep; --keep) {
                auto suffix = std::string_view(pending).substr(pending.size() - keep);
                if (think_close.substr(0, keep) == suffix ||
                    (!hidden && think_open.substr(0, keep) == suffix)) break;
            }
            if (!hidden) visible.append(pending, 0, pending.size() - keep);
            pending.erase(0, pending.size() - keep);
            break;
        }
        return visible;
    }
};
}
