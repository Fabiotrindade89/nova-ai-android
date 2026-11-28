#include "diagnostics.h"
#include <cerrno>
#include <cstdio>
#include <cstdint>
#include <fcntl.h>
#include <mutex>
#include <pthread.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

namespace nova {
namespace {
constexpr size_t limit=64*1024;
constexpr char header[]="wall_ms\tmono_ms\tpid\ttid\tstage\tstack_bytes\n";
std::mutex journal_mutex;
int directory=-1;
std::string filename;
const char* name(DiagnosticStage stage) noexcept {
#define STAGE(value, text) case DiagnosticStage::value: return text
 switch(stage){
  STAGE(CONFIGURED,"configured"); STAGE(SINGLETON_BEGIN,"singleton_begin"); STAGE(SINGLETON_READY,"singleton_ready");
  STAGE(BACKEND_BEGIN,"backend_begin"); STAGE(BACKEND_READY,"backend_ready");
  STAGE(LOAD_BEGIN,"load_begin"); STAGE(MODEL_OPEN_BEGIN,"model_open_begin"); STAGE(MODEL_OPEN_READY,"model_open_ready");
  STAGE(MODEL_HEADER_READY,"model_header_ready"); STAGE(MODEL_LOAD_BEGIN,"model_load_begin"); STAGE(MODEL_LOAD_READY,"model_load_ready");
  STAGE(CONTEXT_BEGIN,"context_begin"); STAGE(CONTEXT_READY,"context_ready"); STAGE(LOAD_READY,"load_ready"); STAGE(LOAD_FAILED,"load_failed");
  STAGE(GENERATE_BEGIN,"generate_begin"); STAGE(TEMPLATE_BEGIN,"template_begin"); STAGE(TEMPLATE_READY,"template_ready");
  STAGE(TOKENIZE_BEGIN,"tokenize_begin"); STAGE(TOKENIZE_READY,"tokenize_ready");
  STAGE(MEMORY_CLEAR_BEGIN,"memory_clear_begin"); STAGE(MEMORY_CLEAR_READY,"memory_clear_ready");
  STAGE(PREFILL_BEGIN,"prefill_begin"); STAGE(PREFILL_READY,"prefill_ready"); STAGE(SAMPLE_BEGIN,"sample_begin"); STAGE(SAMPLE_READY,"sample_ready");
  STAGE(CALLBACK_BEGIN,"callback_begin"); STAGE(CALLBACK_READY,"callback_ready");
  STAGE(GENERATE_READY,"generate_ready"); STAGE(GENERATE_FAILED,"generate_failed");
  STAGE(UNLOAD_BEGIN,"unload_begin"); STAGE(UNLOAD_READY,"unload_ready");
  STAGE(JNI_LOAD_BEGIN,"jni_load_begin"); STAGE(JNI_LOAD_READY,"jni_load_ready"); STAGE(JNI_LOAD_FAILED,"jni_load_failed");
  STAGE(JNI_GENERATE_BEGIN,"jni_generate_begin"); STAGE(JNI_GENERATE_READY,"jni_generate_ready"); STAGE(JNI_GENERATE_FAILED,"jni_generate_failed");
  STAGE(JNI_UNLOAD_FAILED,"jni_unload_failed");
 }
#undef STAGE
 return nullptr;
}
bool write_all(int fd,const char* data,size_t size) noexcept {
 while(size){ssize_t count=write(fd,data,size);if(count<0&&errno==EINTR)continue;if(count<=0)return false;data+=count;size-=count;}
 return true;
}
int open_journal() noexcept {
 int fd=openat(directory,filename.c_str(),O_WRONLY|O_APPEND|O_CREAT|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK,0600);
 if(fd<0)return -1;
 struct stat st{};
 if(fstat(fd,&st)||!S_ISREG(st.st_mode)||st.st_uid!=geteuid()||st.st_nlink!=1||(st.st_mode&0777)!=0600||st.st_size<0||static_cast<uint64_t>(st.st_size)>limit){close(fd);return -1;}
 return fd;
}
long long millis(clockid_t clock) noexcept {struct timespec ts{};if(clock_gettime(clock,&ts))return 0;return static_cast<long long>(ts.tv_sec)*1000+ts.tv_nsec/1000000;}
bool append(const char* stage) noexcept {
 try{
 if(directory<0)return false;
 size_t stack_bytes=0;pthread_attr_t attr;
 if(!pthread_getattr_np(pthread_self(),&attr)){
  void* address=nullptr;pthread_attr_getstack(&attr,&address,&stack_bytes);pthread_attr_destroy(&attr);
 }
 char row[256];int length=snprintf(row,sizeof(row),"%lld\t%lld\t%ld\t%ld\t%s\t%zu\n",millis(CLOCK_REALTIME),millis(CLOCK_MONOTONIC),static_cast<long>(getpid()),static_cast<long>(gettid()),stage,stack_bytes);
 if(length<=0||static_cast<size_t>(length)>=sizeof(row))return false;
 int fd=open_journal();if(fd<0)return false;
 struct stat st{};if(fstat(fd,&st)){close(fd);return false;}
 if(static_cast<uint64_t>(st.st_size)+length>limit){
  close(fd);
  const std::string previous=filename+".1";
  if(renameat(directory,filename.c_str(),directory,previous.c_str()))return false;
  if(fsync(directory))return false;
  fd=open_journal();if(fd<0)return false;
  st.st_size=0;
 }
 bool ok=(st.st_size!=0||write_all(fd,header,sizeof(header)-1))&&write_all(fd,row,length)&&fsync(fd)==0;
 close(fd);return ok;
 }catch(...){return false;}
}
}
bool configure_diagnostics(const std::string& path) noexcept {
 try{
  if(path.empty()||path[0]!='/'||path.find('\0')!=std::string::npos)return false;
  const auto slash=path.rfind('/');const std::string leaf=path.substr(slash+1);
  if(leaf.empty()||leaf=="."||leaf==".."||leaf.size()>200)return false;
  struct Descriptor {int fd;~Descriptor(){if(fd>=0)close(fd);}} next{open(path.substr(0,slash).c_str(),O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW)};if(next.fd<0)return false;
  std::lock_guard<std::mutex> guard(journal_mutex);
  int old=directory;std::string next_filename=leaf;filename.swap(next_filename);directory=next.fd;
  if(!append("configured")){directory=old;filename.swap(next_filename);return false;}
  next.fd=-1;if(old>=0)close(old);return true;
 }catch(...){return false;}
}
void checkpoint(DiagnosticStage stage) noexcept {
 try{const char* label=name(stage);if(!label)return;std::lock_guard<std::mutex> guard(journal_mutex);append(label);}catch(...){}
}
void java_checkpoint(int stage) noexcept {
 if(stage<1||stage>32)return;
 try{char label[16];snprintf(label,sizeof(label),"java_%d",stage);std::lock_guard<std::mutex> guard(journal_mutex);append(label);}catch(...){}
}
}
