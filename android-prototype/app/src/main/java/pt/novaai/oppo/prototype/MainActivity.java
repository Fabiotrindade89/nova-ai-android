package pt.novaai.oppo.prototype;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Build;
import android.window.OnBackInvokedDispatcher;
import android.text.InputFilter;
import android.text.InputType;
import android.view.View;
import android.view.Gravity;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.GeolocationPermissions;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.FileInputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import org.json.JSONObject;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * NOVA Android standalone release. Native host of the existing NOVA UI+Python
 * runtime. No JavaScript bridge, no Termux access, paid inference only by explicit consent.
 */
public final class MainActivity extends Activity {
    private static final int LOCAL_MODEL_PICKER = 7007;
    private static final int UPLOAD_PICKER = 7001;
    private static final int HISTORY_EXPORT = 7002;
    private static final int CREDENTIAL_IMPORT = 7003;
    private static final int DATA_BACKUP_EXPORT = 7004;
    private static final int DATA_BACKUP_IMPORT = 7005;
    private static final long MAX_BACKUP_BYTES = 70_000_000;
    private static final int BACKGROUND = Color.rgb(20, 21, 24);
    // The Python runtime and its data are process-wide. A new Activity waits
    // for an already confirmed restore to finish before loading the WebView.
    private static final ExecutorService worker = Executors.newSingleThreadExecutor();
    private WebView web;
    private TextView startupView;
    private boolean mainFrameFailed;
    private String localOrigin = "";
    private String exportPending;
    private volatile File backupPending;
    private AlertDialog restoreProgress;
    private android.webkit.ValueCallback<Uri[]> uploadCallback;
    private boolean bootDialogVisible = false;

    // Native splash: never navigate WebView to a data: URL. The old
    // data: loading page was intercepted as HTTP 403 on some WebViews,
    // briefly exposing Android's "Web page not available" screen.
    private void showBootSplash() {
        mainFrameFailed = false;
        if (web != null) web.setVisibility(View.INVISIBLE);
        if (startupView != null) startupView.setVisibility(View.VISIBLE);
    }

    private void showBootFailure(String detail) {
        runOnUiThread(() -> {
            if (isFinishing() || isDestroyed() || bootDialogVisible) return;
            bootDialogVisible = true;
            new AlertDialog.Builder(this)
                .setTitle("Não foi possível carregar a NOVA")
                .setMessage(detail + " Os teus dados não foram apagados.")
                .setPositiveButton("Tentar novamente", (dialog, which) -> {
                    showBootSplash();
                    worker.execute(this::startEngineRuntime);
                })
                .setNegativeButton("Fechar", (dialog, which) -> {})
                .setOnDismissListener(dialog -> bootDialogVisible = false)
                .show();
        });
    }

    private int dp(float n) {
        return (int) (getResources().getDisplayMetrics().density * n + .5f);
    }

    private void showStatus(String message) {
        // Keep the chat screen full-height. Surface actions/errors as native
        // transient messages instead of a permanently visible status strip.
        if (message.startsWith("A iniciar NOVA")) {
            return;
        }
        runOnUiThread(() -> {
            if (!isFinishing() && !isDestroyed()) {
                Toast.makeText(this, message, Toast.LENGTH_LONG).show();
            }
        });
    }

    private void showNativeSettings() {
        if (isFinishing() || isDestroyed()) return;
        final String[] items = {
            "Configurar OpenRouter",
            "Configurar Tavily",
            "Importar chaves",
            "Exportar conversa",
            "Guardar cópia dos dados (sem chaves)",
            "Restaurar cópia dos dados",
            "Repor dados anteriores ao restauro",
            "Verificar a NOVA"
        };
        new AlertDialog.Builder(this)
            .setTitle("Definições da aplicação")
            .setItems(items, (dialog, which) -> {
                switch (which) {
                    case 0: configureProvider("openrouter"); break;
                    case 1: configureProvider("tavily"); break;
                    case 2: chooseCredentialImport(); break;
                    case 3: exportHistory(); break;
                    case 4: exportDataBackup(); break;
                    case 5: chooseDataBackup(); break;
                    case 6: confirmDataRestore(null); break;
                    case 7: runLocalDiagnostics(); break;
                    default: break;
                }
            })
            .setNegativeButton("Fechar", (dialog, which) -> {})
            .show();
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(BACKGROUND);
        getWindow().setNavigationBarColor(BACKGROUND);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(BACKGROUND);

        // The WebView remains hidden until the local NOVA page loads.
        // A native splash avoids data: URLs, network loads and error flashes.
        web = new WebView(this);
        configureWebView();
        root.addView(web, new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT
        ));
        startupView = new TextView(this);
        startupView.setGravity(Gravity.CENTER);
        startupView.setTextColor(Color.rgb(238, 238, 238));
        startupView.setTextSize(16);
        startupView.setText("NOVA\n\nA iniciar a aplicação e a recuperar os dados locais…");
        startupView.setBackgroundColor(Color.rgb(10, 10, 10));
        root.addView(startupView, new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT
        ));
        setContentView(root);
        pt.novaai.local.LocalModels.initialize(getApplicationContext());

        showBootSplash();
        worker.execute(this::startEngineRuntime);
        // Android 13+ gesture Back dispatch is distinct from the legacy
        // callback: use the same modal-aware handler for both paths.
        if (Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::handleNovaBack);
        }
    }

    private void startEngineRuntime() {
        try {
                if (!Python.isStarted()) {
                    Python.start(new AndroidPlatform(getApplicationContext()));
                }
                Python py = Python.getInstance();
                // The HTML is bundled in the APK; never read it from Termux.
                copyBundledUi();
                String orKey = CredentialVault.load(getApplicationContext(), "openrouter");
                String tvKey = CredentialVault.load(getApplicationContext(), "tavily");
                py.getModule("integrated_bootstrap")
                    .callAttr("set_credentials", orKey, tvKey);
                String url = py.getModule("integrated_bootstrap")
                    .callAttr("start", getFilesDir().getAbsolutePath()).toString();
                Uri parsed = Uri.parse(url);
                localOrigin = "http://127.0.0.1:" + parsed.getPort();
                runOnUiThread(() -> {
                    if (!isFinishing() && !isDestroyed()) web.loadUrl(url);
                });
        } catch (Exception e) {
            showBootFailure("Falha no arranque local: " +
                e.getClass().getSimpleName() +
                ". Podes tentar novamente sem desinstalar a aplicação.");
        }
    }

    private void copyBundledUi() throws Exception {
        File target = new File(getFilesDir(), "index.html");
        File temp = new File(getFilesDir(), "index.html.tmp");
        try (InputStream input = getAssets().open("index.html");
             OutputStream output = new FileOutputStream(temp)) {
            byte[] buffer = new byte[8192];
            int n;
            while ((n = input.read(buffer)) != -1) output.write(buffer, 0, n);
        }
        if (!temp.renameTo(target)) {
            throw new java.io.IOException("HTML could not be prepared");
        }
    }

    private boolean isLocal(Uri uri) {
        return uri != null && "http".equalsIgnoreCase(uri.getScheme()) &&
            "127.0.0.1".equals(uri.getHost()) &&
            localOrigin.equals("http://127.0.0.1:" + uri.getPort());
    }

    private void configureWebView() {
        web.setWebContentsDebuggingEnabled(false);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(true); // only for explicit Android file picker
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setSaveFormData(false);
        settings.setGeolocationEnabled(false);
        settings.setMediaPlaybackRequiresUserGesture(true);
        CookieManager cookies = CookieManager.getInstance();
        cookies.setAcceptCookie(true);
        cookies.setAcceptThirdPartyCookies(web, false);

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri target = request.getUrl();
                if (request.isForMainFrame() && isLocal(target) &&
                    "/_nova/android/settings".equals(target.getPath()) &&
                    target.getQuery() == null) {
                    // Only a first-party local navigation can request this menu.
                    // This URI is consumed natively; the server never sees it.
                    showNativeSettings();
                    return true;
                }
                if (request.isForMainFrame() && isLocal(target) &&
                    "/_nova/android/local-model".equals(target.getPath()) && target.getQuery()==null) {
                    Intent pick=new Intent(Intent.ACTION_OPEN_DOCUMENT);
                    pick.setType("*/*");pick.addCategory(Intent.CATEGORY_OPENABLE);
                    try{startActivityForResult(pick,LOCAL_MODEL_PICKER);}
                    catch(ActivityNotFoundException error){showStatus("Não existe seletor de ficheiros Android disponível.");}
                    return true;
                }
                if (isLocal(target)) return false;
                if (request.isForMainFrame() && target != null &&
                    ("https".equals(target.getScheme()) || "http".equals(target.getScheme()))) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, target));
                    } catch (ActivityNotFoundException ignored) {
                        showStatus("Nenhum navegador externo disponível.");
                    }
                }
                return true;
            }

            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (isLocal(uri)) return null;
                // No remote subresources can load in the privileged local WebView.
                return new WebResourceResponse(
                    "text/plain", "UTF-8", 403,
                    "Forbidden", java.util.Collections.emptyMap(),
                    new ByteArrayInputStream(new byte[0])
                );
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                // Reveal the interface only after a successful local navigation.
                // An error page must never replace the native splash.
                if (!mainFrameFailed && isLocal(Uri.parse(url)) &&
                    "/".equals(Uri.parse(url).getPath())) {
                    view.clearHistory();
                    view.setVisibility(View.VISIBLE);
                    if (startupView != null) startupView.setVisibility(View.GONE);
                }
            }

            @Override
            public void onReceivedHttpError(WebView view, WebResourceRequest request,
                                            WebResourceResponse response) {
                if (request.isForMainFrame() && response.getStatusCode() >= 400) {
                    showBootSplash();
                    mainFrameFailed = true;
                    showBootFailure("A interface devolveu HTTP " +
                        response.getStatusCode() + ".");
                }
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request,
                                        android.webkit.WebResourceError error) {
                if (request.isForMainFrame()) {
                    showBootSplash();
                    mainFrameFailed = true;
                    showBootFailure("A interface local não abriu. " +
                        "Verifica a ligação ao servidor interno da NOVA.");
                }
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onGeolocationPermissionsShowPrompt(String origin,
                                                           GeolocationPermissions.Callback callback) {
                callback.invoke(origin, false, false);
            }

            @Override
            public boolean onShowFileChooser(WebView view,
                   android.webkit.ValueCallback<Uri[]> callback,
                   WebChromeClient.FileChooserParams params) {
                if (uploadCallback != null) uploadCallback.onReceiveValue(null);
                uploadCallback = callback;
                try {
                    Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                    intent.setType("*/*");
                    intent.addCategory(Intent.CATEGORY_OPENABLE);
                    startActivityForResult(Intent.createChooser(intent, "Selecionar ficheiro para NOVA"),
                                           UPLOAD_PICKER);
                    return true;
                } catch (ActivityNotFoundException e) {
                    uploadCallback = null;
                    callback.onReceiveValue(null);
                    return false;
                }
            }
        });
    }

    private void configureProvider(String name) {
        final EditText field = new EditText(this);
        field.setSingleLine(true);
        field.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        field.setHint("Chave API " + (name.equals("openrouter") ? "OpenRouter" : "Tavily"));
        field.setSaveEnabled(false);
        field.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        field.setFilters(new InputFilter[]{new InputFilter.LengthFilter(300)});
        String notice = CredentialVault.configured(this, name)
            ? "Já existe uma chave cifrada. Uma nova chave substitui a anterior. "
            : "Nenhuma chave configurada. ";
        new AlertDialog.Builder(this)
            .setTitle("Configurar " + name)
            .setMessage(notice + "A chave é cifrada no Android Keystore. " +
                "Não cole a chave no chat. Confirma custos e quotas no fornecedor.")
            .setView(field)
            .setNegativeButton("Cancelar", (dialog, which) -> field.setText(""))
            .setNeutralButton("Apagar chave", (dialog, which) -> {
                field.setText("");
                persistProvider(name, "");
            })
            .setPositiveButton("Guardar chave", (dialog, which) -> {
                String newKey = field.getText().toString().trim();
                field.setText("");
                if (newKey.isEmpty()) {
                    showStatus("Chave vazia; nada foi alterado.");
                } else {
                    persistProvider(name, newKey);
                }
            }).show();
    }

    private void persistProvider(String provider, String token) {
        worker.execute(() -> {
            try {
                CredentialVault.save(getApplicationContext(), provider, token);
                String orKey = CredentialVault.load(getApplicationContext(), "openrouter");
                String tvKey = CredentialVault.load(getApplicationContext(), "tavily");
                Python.getInstance().getModule("integrated_bootstrap")
                    .callAttr("set_credentials", orKey, tvKey);
                showStatus("Credencial de " + provider +
                    " atualizada no Android Keystore. Modelos pagos continuam bloqueados.");
                runOnUiThread(() -> {
                    if (!isFinishing() && !isDestroyed() && !localOrigin.isEmpty()) {
                        web.reload();
                    }
                });
            } catch (Exception e) {
                showStatus("Falha a guardar chave. Nenhum segredo foi mostrado: " +
                    e.getClass().getSimpleName());
            }
        });
    }

    private void runLocalDiagnostics() {
        worker.execute(() -> {
            try {
                // Native read-only checks: no network, no API calls, no secrets,
                // and no access to Termux or external Android file storage.
                String raw = Python.getInstance().getModule("integrated_bootstrap")
                    .callAttr("diagnostics_json").toString();
                JSONObject reportObject = new JSONObject(raw);
                // Report *only booleans*, never encrypted values or plaintext.
                // Distinguish a missing stored key from a Python sync failure.
                boolean orSaved = CredentialVault.configured(getApplicationContext(), "openrouter");
                boolean tvSaved = CredentialVault.configured(getApplicationContext(), "tavily");
                boolean orReadable = false;
                boolean tvReadable = false;
                try {
                    orReadable = !CredentialVault.load(
                        getApplicationContext(), "openrouter").trim().isEmpty();
                } catch (Exception ignored) {}
                try {
                    tvReadable = !CredentialVault.load(
                        getApplicationContext(), "tavily").trim().isEmpty();
                } catch (Exception ignored) {}
                reportObject.put("openrouter_saved_android", orSaved);
                reportObject.put("openrouter_readable_keystore", orReadable);
                reportObject.put("tavily_saved_android", tvSaved);
                reportObject.put("tavily_readable_keystore", tvReadable);
                boolean orLoaded = reportObject.optBoolean("openrouter_configured");
                if (!orSaved) {
                    reportObject.put("next_action",
                        "OpenRouter ausente. Menu → Definições da aplicação → Configurar OpenRouter "
                        + "ou Importar chaves.");
                } else if (!orReadable) {
                    reportObject.put("next_action",
                        "OpenRouter guardada, mas Android Keystore não consegue decifrar. "
                        + "Reimportar a chave sem apagar dados da aplicação.");
                } else if (!orLoaded) {
                    reportObject.put("next_action",
                        "Chave existe e é legível, mas não foi carregada pelo motor. "
                        + "Fecha e volta a abrir a NOVA; se persistir, comunica este diagnóstico.");
                } else {
                    reportObject.put("next_action",
                        "OpenRouter carregada. A disponibilidade do fornecedor ainda não foi testada.");
                }
                String report = reportObject.toString(2);
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    new AlertDialog.Builder(this)
                        .setTitle("NOVA " + BuildConfig.VERSION_NAME + " · diagnóstico local")
                        .setMessage(report)
                        .setPositiveButton("Fechar", (dialog, which) -> {})
                        .show();
                });
                showStatus("Diagnóstico local concluído. Verifica o estado da base de dados.");
            } catch (Exception e) {
                showStatus("Diagnóstico indisponível: " + e.getClass().getSimpleName());
            }
        });
    }

    private void exportHistory() {
        worker.execute(() -> {
            try {
                String json = Python.getInstance().getModule("integrated_bootstrap")
                    .callAttr("export_chat_json").toString();
                exportPending = json;
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    new AlertDialog.Builder(this)
                        .setTitle("Exportar histórico privado?")
                        .setMessage("O ficheiro pode conter mensagens pessoais. " +
                            "Será escrito apenas no destino que escolheres.")
                        .setNegativeButton("Cancelar", (dialog, which) -> exportPending = null)
                        .setPositiveButton("Escolher destino", (dialog, which) -> {
                            Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                            intent.setType("application/json");
                            intent.addCategory(Intent.CATEGORY_OPENABLE);
                            intent.putExtra(Intent.EXTRA_TITLE, "NOVA_historico_android.json");
                            startActivityForResult(intent, HISTORY_EXPORT);
                        }).show();
                });
            } catch (Exception e) {
                showStatus("Exportação não disponível: " + e.getClass().getSimpleName());
            }
        });
    }

    private void exportDataBackup() {
        // No raw copy of SQLite+WAL: Python creates a consistent snapshot.
        // The private staging file is removed after completion or cancellation.
        worker.execute(() -> {
            File staging = null;
            try {
                String path = Python.getInstance().getModule("integrated_bootstrap")
                    .callAttr("backup_database_file").toString();
                staging = new File(path).getCanonicalFile();
                File expectedParent = new File(getFilesDir(), "nova_data").getCanonicalFile();
                if (!expectedParent.equals(staging.getParentFile()) ||
                    !staging.getName().startsWith("nova_backup_") ||
                    !staging.getName().endsWith(".sqlite3") ||
                    !staging.isFile()) {
                    throw new SecurityException("Invalid backup staging file");
                }
                File previous = backupPending;
                if (previous != null) previous.delete();
                backupPending = staging;
                File selectedBackup = staging;
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) {
                        backupPending = null;
                        selectedBackup.delete();
                        return;
                    }
                    new AlertDialog.Builder(this)
                        .setTitle("Guardar dados privados da NOVA?")
                        .setMessage(
                            "A cópia contém conversas, memórias, pesquisas, "
                            + "ficheiros analisados e dados de utilização em SQLite. "
                            + "Não é cifrada. As chaves OpenRouter/Tavily guardadas "
                            + "no Android Keystore não são incluídas. "
                            + "Guarda a cópia num local privado e não a partilhes. "
                            + "Para a recuperar, usa Restaurar cópia dos dados."
                        )
                        .setOnCancelListener(dialog -> {
                            if (backupPending == selectedBackup) backupPending = null;
                            selectedBackup.delete();
                        })
                        .setNegativeButton("Cancelar", (dialog, which) -> {
                            if (backupPending == selectedBackup) backupPending = null;
                            selectedBackup.delete();
                        })
                        .setPositiveButton("Escolher destino", (dialog, which) -> {
                            try {
                                Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                                intent.setType("application/octet-stream");
                                intent.addCategory(Intent.CATEGORY_OPENABLE);
                                intent.putExtra(Intent.EXTRA_TITLE,
                                    "NOVA_backup_Android.sqlite3");
                                startActivityForResult(intent, DATA_BACKUP_EXPORT);
                            } catch (ActivityNotFoundException e) {
                                if (backupPending == selectedBackup) backupPending = null;
                                selectedBackup.delete();
                                showStatus("Seletor Android indisponível para guardar o backup.");
                            }
                        }).show();
                });
            } catch (Exception e) {
                if (staging != null) staging.delete();
                showStatus("Não foi possível preparar a cópia local dos dados.");
            }
        });
    }

    private void chooseDataBackup() {
        try {
            Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            intent.setType("*/*");
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            startActivityForResult(intent, DATA_BACKUP_IMPORT);
        } catch (ActivityNotFoundException e) {
            showStatus("Seletor Android indisponível para abrir o backup.");
        }
    }

    private void confirmDataRestore(Uri selected) {
        boolean undo = selected == null;
        new AlertDialog.Builder(this)
            .setTitle(undo ? "Repor dados anteriores?" : "Restaurar a cópia escolhida?")
            .setMessage("O histórico, as memórias e os documentos analisados serão substituídos. "
                + "O rascunho atual, as chaves e os registos de utilização já guardados são preservados. "
                + "A NOVA guarda uma cópia privada dos dados atuais antes de os substituir.")
            .setNegativeButton("Cancelar", null)
            .setPositiveButton(undo ? "Repor" : "Restaurar", (dialog, which) -> {
                restoreProgress = new AlertDialog.Builder(this)
                    .setMessage("A validar e restaurar a cópia local…")
                    .setCancelable(false)
                    .show();
                worker.execute(() -> applyDataRestore(selected));
            }).show();
    }

    private void applyDataRestore(Uri selected) {
        File staging = null;
        try {
            if (selected == null) {
                Python.getInstance().getModule("integrated_bootstrap")
                    .callAttr("restore_previous_database");
            } else {
                if (!"content".equals(selected.getScheme())) {
                    throw new SecurityException("Expected Android document");
                }
                staging = File.createTempFile("nova_restore_", ".sqlite3",
                    new File(getFilesDir(), "nova_data"));
                try (InputStream input = getContentResolver().openInputStream(selected);
                     FileOutputStream output = new FileOutputStream(staging)) {
                    if (input == null) throw new java.io.IOException("No input stream");
                    byte[] buffer = new byte[32768];
                    long size = 0;
                    int count;
                    while ((count = input.read(buffer)) != -1) {
                        size += count;
                        if (size > MAX_BACKUP_BYTES) throw new java.io.IOException("Backup too large");
                        output.write(buffer, 0, count);
                    }
                }
                Python.getInstance().getModule("integrated_bootstrap")
                    .callAttr("restore_database_file", staging.getCanonicalPath());
            }
            runOnUiThread(() -> {
                if (!isFinishing() && !isDestroyed() && !localOrigin.isEmpty()) {
                    showBootSplash();
                    web.reload();
                }
            });
            showStatus("Dados restaurados. A cópia privada anterior está disponível nas definições.");
        } catch (Exception e) {
            // Document URI, contents and Python exception text can be private.
            showStatus("Restauro recusado. Confirma se a cópia é válida e se há um pedido em curso.");
        } finally {
            if (staging != null) staging.delete();
            runOnUiThread(this::dismissRestoreProgress);
        }
    }

    private void dismissRestoreProgress() {
        if (restoreProgress != null) {
            restoreProgress.dismiss();
            restoreProgress = null;
        }
    }

    private void chooseCredentialImport() {
        new AlertDialog.Builder(this)
            .setTitle("Importar chaves NOVA do Termux")
            .setMessage("Importação local autorizada pelo utilizador. " +
                "O ficheiro JSON tem chaves de API em texto legível: " +
                "não o partilhes nem o envies para a Internet. " +
                "Depois da importação, apaga-o de Downloads. " +
                "As chaves ficam cifradas no Android Keystore.")
            .setNegativeButton("Cancelar", (dialog, which) -> {})
            .setPositiveButton("Escolher ficheiro", (dialog, which) -> {
                try {
                    Intent pick = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                    // Android DocumentsProvider may report .json as text/plain,
                    // application/octet-stream, or another MIME. Do not filter
                    // by MIME here: the imported bytes are strictly validated
                    // below (max 4 KiB, JSON format marker, allowed keys).
                    pick.setType("*/*");
                    pick.addCategory(Intent.CATEGORY_OPENABLE);
                    startActivityForResult(pick, CREDENTIAL_IMPORT);
                } catch (ActivityNotFoundException e) {
                    showStatus("Não existe um seletor de documentos Android.");
                }
            }).show();
    }

    private void readCredentialImport(Uri selected) {
        worker.execute(() -> {
            try {
                ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                try (InputStream in = getContentResolver().openInputStream(selected)) {
                    if (in == null) throw new java.io.IOException("No input stream");
                    byte[] chunk = new byte[1024];
                    int n;
                    while ((n = in.read(chunk)) != -1) {
                        if (bytes.size() + n > 4096) {
                            throw new SecurityException("Credential file exceeds 4 KB");
                        }
                        bytes.write(chunk, 0, n);
                    }
                }
                JSONObject payload = new JSONObject(
                    new String(bytes.toByteArray(), StandardCharsets.UTF_8));
                if (!"nova-provider-import-v1".equals(payload.optString("format"))) {
                    throw new SecurityException("Invalid NOVA credential file");
                }
                String orKey = payload.optString("openrouter", "").trim();
                String tvKey = payload.optString("tavily", "").trim();
                if ((orKey.isEmpty() && tvKey.isEmpty()) ||
                    orKey.length() > 300 || tvKey.length() > 300) {
                    throw new SecurityException("Missing or invalid API credentials");
                }
                if (!orKey.isEmpty()) CredentialVault.save(getApplicationContext(), "openrouter", orKey);
                if (!tvKey.isEmpty()) CredentialVault.save(getApplicationContext(), "tavily", tvKey);
                String savedOr = CredentialVault.load(getApplicationContext(), "openrouter");
                String savedTv = CredentialVault.load(getApplicationContext(), "tavily");
                Python.getInstance().getModule("integrated_bootstrap")
                    .callAttr("set_credentials", savedOr, savedTv);
                showStatus("Importação concluída. OpenRouter: " +
                    (!orKey.isEmpty() ? "presente" : "ausente") +
                    "; Tavily: " + (!tvKey.isEmpty() ? "presente" : "ausente") +
                    ". Apaga o JSON de Downloads.");
                runOnUiThread(() -> {
                    if (!isFinishing() && !isDestroyed() && !localOrigin.isEmpty()) web.reload();
                });
            } catch (Exception e) {
                // Never include the source, URI, JSON or API tokens in diagnostics/logs.
                showStatus("Importação recusada: ficheiro NOVA inválido ou ilegível.");
            }
        });
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent intent) {
        super.onActivityResult(requestCode, resultCode, intent);
        if (requestCode == LOCAL_MODEL_PICKER) {
            if(resultCode==RESULT_OK&&intent!=null&&intent.getData()!=null){
                Uri source=intent.getData();
                web.evaluateJavascript("window.novaLocalImportStarted&&window.novaLocalImportStarted()",null);
                worker.execute(()->{
                    boolean imported = false;
                    try {
                        pt.novaai.local.LocalModels.importFrom(getApplicationContext(), source);
                        imported = true;
                        showStatus("GGUF verificado e guardado.");
                    } catch (Exception error) {
                        showStatus("Importação não concluída. Usa um GGUF do catálogo e confirma o espaço livre.");
                    } finally {
                        String script = "window.novaLocalModelChanged&&window.novaLocalModelChanged(" + imported + ")";
                        runOnUiThread(() -> {
                            if (!isFinishing() && !isDestroyed()) web.evaluateJavascript(script, null);
                        });
                    }
                });
            }
        } else if (requestCode == UPLOAD_PICKER) {
            if (uploadCallback != null) {
                Uri[] selected = resultCode == RESULT_OK && intent != null &&
                    intent.getData() != null ? new Uri[]{intent.getData()} : null;
                uploadCallback.onReceiveValue(selected);
                uploadCallback = null;
            }
        } else if (requestCode == CREDENTIAL_IMPORT) {
            if (resultCode == RESULT_OK && intent != null && intent.getData() != null) {
                readCredentialImport(intent.getData());
            }
        } else if (requestCode == DATA_BACKUP_IMPORT) {
            if (resultCode == RESULT_OK && intent != null && intent.getData() != null) {
                confirmDataRestore(intent.getData());
            }
        } else if (requestCode == DATA_BACKUP_EXPORT) {
            File data = backupPending;
            backupPending = null;
            if (data == null) return;
            if (resultCode == RESULT_OK && intent != null && intent.getData() != null) {
                Uri target = intent.getData();
                worker.execute(() -> {
                    try (InputStream input = new FileInputStream(data);
                         OutputStream output = getContentResolver().openOutputStream(target)) {
                        if (output == null) throw new java.io.IOException("No output stream");
                        byte[] bytes = new byte[32768];
                        int count;
                        while ((count = input.read(bytes)) != -1) {
                            output.write(bytes, 0, count);
                        }
                        output.flush();
                        showStatus("Cópia dos dados guardada no destino escolhido. Mantém-na privada.");
                    } catch (Exception e) {
                        showStatus("Não foi possível guardar o backup: confirma o destino Android.");
                    } finally {
                        data.delete();
                    }
                });
            } else {
                data.delete();
            }
        } else if (requestCode == HISTORY_EXPORT) {
            String data = exportPending;
            exportPending = null;
            if (data != null && resultCode == RESULT_OK && intent != null &&
                intent.getData() != null) {
                Uri target = intent.getData();
                worker.execute(() -> {
                    try (OutputStream out = getContentResolver().openOutputStream(target)) {
                        if (out == null) throw new java.io.IOException("No output stream");
                        out.write(data.getBytes(StandardCharsets.UTF_8));
                        showStatus("Histórico exportado para o destino escolhido.");
                    } catch (Exception e) {
                        showStatus("Não foi possível guardar o histórico.");
                    }
                });
            }
        }
    }

    private void handleNovaBack() {
        // The Android IME normally consumes Back before the Activity sees it.
        // The web UI handles an open dialog/drawer/menu/tools first. The
        // callback is asynchronous, so do not assume a synchronous JS bridge.
        if (web == null || web.getVisibility() != View.VISIBLE ||
            isFinishing() || isDestroyed()) {
            finish();
            return;
        }
        web.evaluateJavascript(
            "(function(){try{return !!(window.novaHandleAndroidBack&&" +
            "window.novaHandleAndroidBack())}catch(e){return false}})()",
            value -> {
                if (isFinishing() || isDestroyed()) return;
                if ("true".equals(value)) return;
                if (web != null && web.canGoBack()) web.goBack();
                else finish();
            }
        );
    }

    @Override
    public void onBackPressed() {
        handleNovaBack();
    }

    @Override
    protected void onStart(){super.onStart();pt.novaai.local.LocalModels.setHostActive(true);}

    @Override
    public void onTrimMemory(int level){if(level>=TRIM_MEMORY_RUNNING_CRITICAL)pt.novaai.local.LocalModels.cancelChat();super.onTrimMemory(level);}
    @Override
    public void onLowMemory(){pt.novaai.local.LocalModels.cancelChat();super.onLowMemory();}

    @Override
    protected void onStop(){
        pt.novaai.local.LocalModels.setHostActive(false);
        super.onStop();
    }

    @Override
    protected void onDestroy() {
        dismissRestoreProgress();
        if (uploadCallback != null) {
            uploadCallback.onReceiveValue(null);
            uploadCallback = null;
        }
        File pending = backupPending;
        backupPending = null;
        if (pending != null) pending.delete();
        if (web != null) {
            ((ViewGroup)web.getParent()).removeView(web);
            web.destroy();
        }
        super.onDestroy();
    }
}
