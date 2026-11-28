package pt.novaai.oppo.prototype;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** Android Keystore AES-GCM: API tokens are never stored as plaintext. */
public final class CredentialVault {
    private static final String KEY_ALIAS = "nova_android_v1_private_aes";
    private static final String PREFS = "nova_encrypted_provider_credentials";
    private static final String ANDROID_KEYSTORE = "AndroidKeyStore";

    private CredentialVault() {}

    private static SecretKey masterKey() throws Exception {
        KeyStore keyStore = KeyStore.getInstance(ANDROID_KEYSTORE);
        keyStore.load(null);
        java.security.Key stored = keyStore.getKey(KEY_ALIAS, null);
        if (stored instanceof SecretKey) return (SecretKey) stored;
        KeyGenerator generator = KeyGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEYSTORE
        );
        generator.init(
            new KeyGenParameterSpec.Builder(
                KEY_ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT
            ).setBlockModes(KeyProperties.BLOCK_MODE_GCM)
             .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
             .setRandomizedEncryptionRequired(true)
             .setKeySize(256)
             .build()
        );
        return generator.generateKey();
    }

    private static String encode(String text) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, masterKey());
        byte[] iv = cipher.getIV();
        byte[] data = cipher.doFinal(text.getBytes(StandardCharsets.UTF_8));
        byte[] bytes = new byte[iv.length + data.length];
        System.arraycopy(iv, 0, bytes, 0, iv.length);
        System.arraycopy(data, 0, bytes, iv.length, data.length);
        return Base64.encodeToString(bytes, Base64.NO_WRAP);
    }

    private static String decode(String saved) throws Exception {
        byte[] bytes = Base64.decode(saved, Base64.NO_WRAP);
        if (bytes.length < 29) throw new SecurityException("Encrypted value is truncated");
        byte[] iv = java.util.Arrays.copyOfRange(bytes, 0, 12);
        byte[] ciphertext = java.util.Arrays.copyOfRange(bytes, 12, bytes.length);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, masterKey(), new GCMParameterSpec(128, iv));
        return new String(cipher.doFinal(ciphertext), StandardCharsets.UTF_8);
    }

    private static SharedPreferences prefs(Context ctx) {
        return ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    public static boolean configured(Context ctx, String provider) {
        return prefs(ctx).contains(provider);
    }

    public static String load(Context ctx, String provider) throws Exception {
        String encrypted = prefs(ctx).getString(provider, null);
        return encrypted == null ? "" : decode(encrypted);
    }

    public static void save(Context ctx, String provider, String token) throws Exception {
        if (!provider.equals("openrouter") && !provider.equals("tavily")) {
            throw new IllegalArgumentException("Unsupported provider");
        }
        if (token == null || token.length() > 300) {
            throw new IllegalArgumentException("Invalid API credential length");
        }
        if (token.trim().isEmpty()) {
            if (!prefs(ctx).edit().remove(provider).commit()) {
                throw new IllegalStateException("Credential removal not committed");
            }
            return;
        }
        if (!prefs(ctx).edit().putString(provider, encode(token.trim())).commit()) {
            throw new IllegalStateException("Encrypted credential was not saved");
        }
    }
}
