#pragma once
#include <atomic>
#include <functional>
#include <mutex>
#include <string>
#include <cstdint>
struct llama_model; struct llama_context;
namespace nova {
enum class State { EMPTY, LOADING, READY, GENERATING, STOPPING, UNLOADING, ERROR };
struct Metrics { int prompt_tokens=0, output_tokens=0; double load_ms=0, ttft_ms=0, visible_ttft_ms=0, elapsed_ms=0, decode_tps=0; bool cancelled=false; std::string json() const; };
class Engine {
 std::mutex operation, control;
 uint64_t active_id=0,last_id=0,pending_cancel_id=0;
 std::atomic<State> status{State::EMPTY};
 std::atomic<bool> stop{false};
 llama_model* model=nullptr;
 llama_context* ctx=nullptr;
 int context_size=0;
 bool qwen3=false;
 void release() noexcept;
public:
 Engine(); ~Engine();
 Engine(const Engine&)=delete; Engine& operator=(const Engine&)=delete;
 State state() const { return status.load(); }
 const char* state_name() const;
 Metrics load(const std::string& path, int context, int threads, uint64_t available_bytes);
 Metrics generate(const std::string& user, int max_tokens, const std::function<void(const std::string&)>& emit, uint64_t request_id=1, const std::string& system={}, bool thinking=false);
 void cancel(uint64_t request_id=0) noexcept;
 void unload();
};
Engine& instance();
}
