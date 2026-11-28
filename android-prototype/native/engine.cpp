#include "engine.h"
#include "chat_output.h"
#include "diagnostics.h"
#include "llama.h"
#include <chrono>
#include <memory>
#include <stdexcept>
#include <sstream>
#include <vector>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#include <cstring>
namespace nova {
using Clock=std::chrono::steady_clock;
static double ms(Clock::time_point a,Clock::time_point z){return std::chrono::duration<double,std::milli>(z-a).count();}
static void quiet(enum ggml_log_level,const char*,void*) {} // Never log prompts, paths or model metadata.
std::string Metrics::json() const { std::ostringstream o; o<<"{\"prompt_tokens\":"<<prompt_tokens<<",\"output_tokens\":"<<output_tokens<<",\"load_ms\":"<<load_ms<<",\"ttft_ms\":"<<ttft_ms<<",\"visible_ttft_ms\":"<<visible_ttft_ms<<",\"elapsed_ms\":"<<elapsed_ms<<",\"decode_tps\":"<<decode_tps<<",\"cancelled\":"<<(cancelled?"true":"false")<<"}";return o.str(); }
Engine::Engine(){checkpoint(DiagnosticStage::SINGLETON_BEGIN);static std::once_flag once;std::call_once(once,[]{checkpoint(DiagnosticStage::BACKEND_BEGIN);llama_log_set(quiet,nullptr);llama_backend_init();checkpoint(DiagnosticStage::BACKEND_READY);});checkpoint(DiagnosticStage::SINGLETON_READY);}
Engine::~Engine(){cancel();std::lock_guard<std::mutex> lock(operation);release();}
Engine& instance(){static Engine e;return e;}
const char* Engine::state_name() const {switch(state()){case State::EMPTY:return "EMPTY";case State::LOADING:return "LOADING";case State::READY:return "READY";case State::GENERATING:return "GENERATING";case State::STOPPING:return "STOPPING";case State::UNLOADING:return "UNLOADING";default:return "ERROR";}}
void Engine::release() noexcept {if(ctx){llama_free(ctx);ctx=nullptr;}if(model){llama_model_free(model);model=nullptr;}context_size=0;qwen3=false;}
Metrics Engine::load(const std::string& path,int context,int threads,uint64_t budget){
 checkpoint(DiagnosticStage::LOAD_BEGIN);
 std::unique_lock<std::mutex> lock(operation,std::try_to_lock);
 if(!lock.owns_lock()||(state()!=State::EMPTY&&state()!=State::ERROR))throw std::runtime_error("engine_busy_or_loaded");
 if(context<512||context>2048||threads<1||threads>4)throw std::invalid_argument("invalid_resource_limits");
 // Keep the descriptor open across the loader; reject symlinks and malformed files before expensive allocation.
 checkpoint(DiagnosticStage::MODEL_OPEN_BEGIN);
 int fd=open(path.c_str(),O_RDONLY|O_NOFOLLOW|O_CLOEXEC); if(fd<0)throw std::runtime_error("model_open_failed");
 checkpoint(DiagnosticStage::MODEL_OPEN_READY);
 struct Close{int fd;~Close(){close(fd);}} closer{fd};
 struct stat st{};unsigned char header[8]{};
 if(fstat(fd,&st)||!S_ISREG(st.st_mode)||st.st_size<1024||pread(fd,header,8,0)!=8||memcmp(header,"GGUF",4)||header[4]!=3||header[5]||header[6]||header[7])throw std::runtime_error("invalid_gguf_v3");
 checkpoint(DiagnosticStage::MODEL_HEADER_READY);
 constexpr uint64_t reserve=384ULL*1024*1024;
 if(uint64_t(st.st_size)>budget||budget-uint64_t(st.st_size)<reserve)throw std::runtime_error("insufficient_memory_budget");
 status=State::LOADING;stop=false;auto start=Clock::now();
 try{
  auto mp=llama_model_default_params();mp.n_gpu_layers=0;mp.load_mode=LLAMA_LOAD_MODE_MMAP;
  std::string descriptor="/proc/self/fd/"+std::to_string(fd);
  checkpoint(DiagnosticStage::MODEL_LOAD_BEGIN);
  model=llama_model_load_from_file(descriptor.c_str(),mp);if(!model)throw std::runtime_error("model_load_failed");
  checkpoint(DiagnosticStage::MODEL_LOAD_READY);
  if(llama_model_has_encoder(model))throw std::runtime_error("decoder_only_required");
  char architecture[32]{};
  qwen3=llama_model_meta_val_str(model,"general.architecture",architecture,sizeof(architecture))>0
      && std::string_view(architecture)=="qwen3";
  auto cp=llama_context_default_params();cp.n_ctx=context;cp.n_batch=128;cp.n_ubatch=128;cp.n_threads=threads;cp.n_threads_batch=threads;
  cp.abort_callback=[](void* data){return static_cast<Engine*>(data)->stop.load();};cp.abort_callback_data=this;cp.no_perf=false;
  checkpoint(DiagnosticStage::CONTEXT_BEGIN);
  ctx=llama_init_from_model(model,cp);if(!ctx)throw std::runtime_error("context_creation_failed");
  checkpoint(DiagnosticStage::CONTEXT_READY);
  context_size=llama_n_ctx(ctx);status=State::READY;Metrics m;m.load_ms=ms(start,Clock::now());checkpoint(DiagnosticStage::LOAD_READY);return m;
 }catch(...){checkpoint(DiagnosticStage::LOAD_FAILED);release();status=State::ERROR;throw;}
}
void Engine::cancel(uint64_t id) noexcept {
 std::lock_guard<std::mutex> lock(control);
 if((!id||id==active_id)&&state()==State::GENERATING){stop=true;status=State::STOPPING;}
 // One pending ID: callers must retain the existing single worker / no queue contract.
 else if(id>last_id&&state()==State::READY)pending_cancel_id=id;
}
void Engine::unload(){
 checkpoint(DiagnosticStage::UNLOAD_BEGIN);
 // Caller must cancel and join the generation worker first. Never free an active decoder.
 std::unique_lock<std::mutex> lock(operation,std::try_to_lock);if(!lock.owns_lock())throw std::runtime_error("engine_busy");
 status=State::UNLOADING;release();stop=false;{std::lock_guard<std::mutex> c(control);pending_cancel_id=0;status=State::EMPTY;}
 checkpoint(DiagnosticStage::UNLOAD_READY);
}
Metrics Engine::generate(const std::string& user,int max_tokens,const std::function<void(const std::string&)>& emit,uint64_t request_id,const std::string& system,bool thinking){
 checkpoint(DiagnosticStage::GENERATE_BEGIN);
 std::unique_lock<std::mutex> lock(operation,std::try_to_lock);if(!lock.owns_lock()||state()!=State::READY)throw std::runtime_error("engine_not_ready_or_busy");
 if(user.empty()||user.size()>32768||user.find('\0')!=std::string::npos||max_tokens<1||max_tokens>512)throw std::invalid_argument("invalid_request");
 if(system.size()>2048||system.find('\0')!=std::string::npos||(!qwen3&&thinking))
  throw std::invalid_argument("invalid_chat_options");
 if(!request_id||request_id<=last_id)throw std::invalid_argument("stale_request_id");
 {std::lock_guard<std::mutex> c(control);
  if(pending_cancel_id==request_id){pending_cancel_id=0;last_id=request_id;Metrics m;m.cancelled=true;return m;}
  stop=false;active_id=request_id;last_id=request_id;status=State::GENERATING;
 }auto begin=Clock::now();
 try{
  checkpoint(DiagnosticStage::TEMPLATE_BEGIN);
  const char* tmpl=llama_model_chat_template(model,nullptr);if(!tmpl)throw std::runtime_error("chat_template_required");
  std::string text=user;
  // Keep user literals from becoming ChatML control tokens when parse_special is enabled.
  for(size_t pos=0;(pos=text.find("<|",pos))!=std::string::npos;pos+=2)text.replace(pos,1,"‹");
  llama_chat_message messages[]={{"system",system.c_str()},{"user",text.c_str()}};
  auto* first_message=messages+(system.empty()?1:0);
  int message_count=system.empty()?1:2;
  int n=llama_chat_apply_template(tmpl,first_message,message_count,true,nullptr,0);
  if(n<=0||n>131072)throw std::runtime_error("unsupported_template");
  std::string prompt(n,'\0');
  if(llama_chat_apply_template(tmpl,first_message,message_count,true,prompt.data(),n)!=n)
   throw std::runtime_error("template_failed");
  if(qwen3){
   // The lightweight ChatML formatter omits this branch of the Qwen3 template.
   constexpr std::string_view assistant="<|im_start|>assistant\n";
   if(prompt.size()<assistant.size()||prompt.compare(prompt.size()-assistant.size(),assistant.size(),assistant)!=0)
    throw std::runtime_error("unsupported_qwen3_template");
   if(!thinking)prompt+="<think>\n\n</think>\n\n";
  }
  checkpoint(DiagnosticStage::TEMPLATE_READY);
  const auto* vocab=llama_model_get_vocab(model);
  checkpoint(DiagnosticStage::TOKENIZE_BEGIN);
  n=-llama_tokenize(vocab,prompt.data(),prompt.size(),nullptr,0,true,true);
  if(n<=0||n+max_tokens>context_size)throw std::runtime_error("context_budget_exceeded");
  std::vector<llama_token> tokens(n);if(llama_tokenize(vocab,prompt.data(),prompt.size(),tokens.data(),n,true,true)!=n)throw std::runtime_error("tokenization_failed");
  checkpoint(DiagnosticStage::TOKENIZE_READY);
  checkpoint(DiagnosticStage::MEMORY_CLEAR_BEGIN);
  llama_memory_clear(llama_get_memory(ctx),true);
  checkpoint(DiagnosticStage::MEMORY_CLEAR_READY);
  std::unique_ptr<llama_sampler,decltype(&llama_sampler_free)> sampler(
      qwen3?llama_sampler_chain_init(llama_sampler_chain_default_params()):llama_sampler_init_greedy(),
      llama_sampler_free);
  if(qwen3&&sampler){
   llama_sampler_chain_add(sampler.get(),llama_sampler_init_penalties(llama_vocab_n_tokens(vocab),64,1.0f,0.0f,1.5f));
   llama_sampler_chain_add(sampler.get(),llama_sampler_init_top_k(20));
   llama_sampler_chain_add(sampler.get(),llama_sampler_init_top_p(thinking?0.95f:0.80f,1));
   llama_sampler_chain_add(sampler.get(),llama_sampler_init_temp(thinking?0.60f:0.70f));
   llama_sampler_chain_add(sampler.get(),llama_sampler_init_dist(42));
  }
  std::unique_ptr<llama_batch_ext,decltype(&llama_batch_ext_free)> batch(llama_batch_ext_init(ctx),llama_batch_ext_free);
  if(!sampler||!batch)throw std::runtime_error("allocation_failed");
  auto process=[&](const llama_token* ts,int count,int pos){
   llama_batch_ext_clear(batch.get());for(int i=0;i<count;++i){int idx=llama_batch_ext_add_token(batch.get(),0,ts[i]);llama_pos p=pos+i;llama_batch_ext_set_pos(batch.get(),idx,&p);}
   llama_batch_ext_set_output_logits(batch.get(),count-1,true);
   int code=llama_process(ctx,LLAMA_PROCESS_TYPE_DECODE,batch.get());if(code!=0&&!stop)throw std::runtime_error("decode_failed");
  };
  Metrics metrics;metrics.prompt_tokens=n;
  checkpoint(DiagnosticStage::PREFILL_BEGIN);
  for(int p=0;p<n&&!stop;p+=128)process(tokens.data()+p,std::min(128,n-p),p);
  checkpoint(DiagnosticStage::PREFILL_READY);
  auto first=begin;int pos=n;
  ChatOutput output(thinking);
  bool published=false;
  for(int i=0;i<max_tokens&&!stop;++i){
   if(i==0)checkpoint(DiagnosticStage::SAMPLE_BEGIN);
   llama_token token=llama_sampler_sample(sampler.get(),ctx,-1);
   if(i==0)checkpoint(DiagnosticStage::SAMPLE_READY);
   if(llama_vocab_is_eog(vocab,token))break;
   bool control=llama_vocab_is_control(vocab,token);
   const char* token_text=control?llama_vocab_get_text(vocab,token):"";
   bool delimiter=token_text&&(token_text==think_open||token_text==think_close);
   int len=llama_token_to_piece(vocab,token,nullptr,0,0,delimiter);if(len<0)len=-len;
   std::string piece(len,'\0');
   if(len>0&&llama_token_to_piece(vocab,token,piece.data(),len,0,delimiter)!=len)
    throw std::runtime_error("token_piece_failed");
   if(!metrics.output_tokens){first=Clock::now();metrics.ttft_ms=ms(begin,first);}++metrics.output_tokens;
   auto visible=output.append(piece);
   if(!visible.empty()){
    if(!published){
     metrics.visible_ttft_ms=ms(begin,Clock::now());
     checkpoint(DiagnosticStage::CALLBACK_BEGIN);
    }
    emit(visible);
    if(!published)checkpoint(DiagnosticStage::CALLBACK_READY);
    published=true;
   }
   if(stop)break;
   if(i+1<max_tokens)process(&token,1,pos++);
  }
  auto end=Clock::now();metrics.elapsed_ms=ms(begin,end);metrics.cancelled=stop;
  if(metrics.output_tokens>1&&ms(first,end)>0)metrics.decode_tps=(metrics.output_tokens-1)*1000.0/ms(first,end);
  llama_memory_clear(llama_get_memory(ctx),true);{std::lock_guard<std::mutex> c(control);active_id=0;status=State::READY;}checkpoint(DiagnosticStage::GENERATE_READY);return metrics;
 }catch(...){checkpoint(DiagnosticStage::GENERATE_FAILED);llama_memory_clear(llama_get_memory(ctx),true);{std::lock_guard<std::mutex> c(control);active_id=0;status=State::READY;}throw;}
}
}
