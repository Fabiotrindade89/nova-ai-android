#include "engine.h"
#include "diagnostics.h"
#include <jni.h>
#include <stdexcept>
static void failure(JNIEnv* env,const std::exception& error){if(!env->ExceptionCheck())env->ThrowNew(env->FindClass("java/lang/IllegalStateException"),error.what());}
static std::string bytes(JNIEnv* env,jbyteArray data){if(!data)throw std::invalid_argument("null_bytes");int n=env->GetArrayLength(data);if(n>131072)throw std::invalid_argument("input_too_large");std::string s(n,'\0');env->GetByteArrayRegion(data,0,n,reinterpret_cast<jbyte*>(s.data()));return s;}
extern "C" JNIEXPORT void JNICALL Java_pt_novaai_local_NativeEngine_configureDiagnostics(JNIEnv* env,jclass,jbyteArray path){try{if(!nova::configure_diagnostics(bytes(env,path)))throw std::runtime_error("diagnostics_configuration_failed");}catch(const std::exception& e){failure(env,e);}}
extern "C" JNIEXPORT void JNICALL Java_pt_novaai_local_NativeEngine_checkpoint(JNIEnv* env,jclass,jint stage){if(stage<1||stage>32){env->ThrowNew(env->FindClass("java/lang/IllegalArgumentException"),"invalid_diagnostic_stage");return;}nova::java_checkpoint(stage);}
extern "C" JNIEXPORT jstring JNICALL Java_pt_novaai_local_NativeEngine_loadNative(JNIEnv* env,jclass,jbyteArray path,jint context,jint threads,jlong budget){nova::checkpoint(nova::DiagnosticStage::JNI_LOAD_BEGIN);try{if(budget<=0)throw std::invalid_argument("invalid_budget");auto p=bytes(env,path);if(p.find('\0')!=std::string::npos)throw std::invalid_argument("invalid_path");auto m=nova::instance().load(p,context,threads,budget);nova::checkpoint(nova::DiagnosticStage::JNI_LOAD_READY);return env->NewStringUTF(m.json().c_str());}catch(const std::exception& e){nova::checkpoint(nova::DiagnosticStage::JNI_LOAD_FAILED);failure(env,e);return nullptr;}}
extern "C" JNIEXPORT jstring JNICALL Java_pt_novaai_local_NativeEngine_generateChatNative(
    JNIEnv* env, jclass, jbyteArray system, jbyteArray text, jint limit, jlong request, jobject listener) {
    nova::checkpoint(nova::DiagnosticStage::JNI_GENERATE_BEGIN);
    try {
        if (!listener) throw std::invalid_argument("listener_required");
        if (request <= 0) throw std::invalid_argument("invalid_request_id");
        // ART CheckJNI can read the wrong shorty from a generated Proxy method. Use the interface ID.
        auto listener_class = env->FindClass("pt/novaai/local/NativeEngine$Listener");
        if (!listener_class) throw std::runtime_error("listener_interface_unavailable");
        auto method = env->GetMethodID(listener_class, "onBytes", "([B)V");
        env->DeleteLocalRef(listener_class);
        if (!method || env->ExceptionCheck()) throw std::runtime_error("listener_method_unavailable");

        auto user_text = bytes(env, text);
        if (env->ExceptionCheck()) throw std::runtime_error("user_bytes_failed");
        auto system_text = bytes(env, system);
        if (env->ExceptionCheck()) throw std::runtime_error("system_bytes_failed");
        auto metrics = nova::instance().generate(user_text, limit, [&](const std::string& piece) {
            auto data = env->NewByteArray(piece.size());
            if (!data) throw std::runtime_error("callback_allocation_failed");
            env->SetByteArrayRegion(data, 0, piece.size(), reinterpret_cast<const jbyte*>(piece.data()));
            if (!env->ExceptionCheck()) env->CallVoidMethod(listener, method, data);
            env->DeleteLocalRef(data);
            if (env->ExceptionCheck()) throw std::runtime_error("callback_failed");
        }, request, system_text);
        nova::checkpoint(nova::DiagnosticStage::JNI_GENERATE_READY);
        return env->NewStringUTF(metrics.json().c_str());
    } catch (const std::exception& e) {
        nova::checkpoint(nova::DiagnosticStage::JNI_GENERATE_FAILED);
        failure(env, e);
        return nullptr;
    }
}
extern "C" JNIEXPORT void JNICALL Java_pt_novaai_local_NativeEngine_cancel(JNIEnv*,jclass,jlong request){if(request>0)nova::instance().cancel(request);}
extern "C" JNIEXPORT void JNICALL Java_pt_novaai_local_NativeEngine_unload(JNIEnv* env,jclass){try{nova::instance().unload();}catch(const std::exception& e){nova::checkpoint(nova::DiagnosticStage::JNI_UNLOAD_FAILED);failure(env,e);}}
extern "C" JNIEXPORT jstring JNICALL Java_pt_novaai_local_NativeEngine_state(JNIEnv* env,jclass){return env->NewStringUTF(nova::instance().state_name());}
