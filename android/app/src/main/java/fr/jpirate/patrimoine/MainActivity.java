package fr.jpirate.patrimoine;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.view.WindowInsets;
import android.widget.FrameLayout;
import android.widget.Toast;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.time.LocalDate;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Une page locale, un registre SQLite et le sélecteur de fichiers du système. */
public final class MainActivity extends Activity {
    private static final String BASE = "file:///android_asset/";
    private static final int DOCUMENT = 71;
    private static final String FILE_ERROR = "Échec du transfert. Vérifiez le fichier et l’espace disponible.";
    private static final String ODS = "application/vnd.oasis.opendocument.spreadsheet";
    private static final Set<String> ASSETS = new java.util.HashSet<>(java.util.Arrays.asList(
            BASE + "index.html", BASE + "style.css", BASE + "app.js", BASE + "history.js",
            BASE + "journal.js", BASE + "rents.js", BASE + "lac.png"));
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private WebView web;
    private PyObject service;
    private String pending;
    private int requestId;

    @Override @SuppressLint("SetJavaScriptEnabled")
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (Build.VERSION.SDK_INT >= 33) {
            setRecentsScreenshotEnabled(false);
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                    android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::onBackPressed);
        }
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.rgb(244, 247, 248));
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener((view, insets) -> {
                Insets pad = insets.getInsets(WindowInsets.Type.systemBars()
                        | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                view.setPadding(pad.left, pad.top, pad.right, pad.bottom);
                return WindowInsets.CONSUMED;
            });
        }
        web = new WebView(this);
        root.addView(web);
        setContentView(root);
        WebSettings settings = web.getSettings();
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setBlockNetworkLoads(true);
        settings.setJavaScriptEnabled(true);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView w, WebResourceRequest request) {
                return true;
            }

            @Override
            public WebResourceResponse shouldInterceptRequest(WebView w, WebResourceRequest request) {
                if (ASSETS.contains(request.getUrl().toString())) return null;
                return new WebResourceResponse("text/plain", "utf-8", null);
            }
        });
        web.addJavascriptInterface(new Bridge(), "Android");
        web.loadUrl(BASE + "index.html");
    }

    private PyObject service() {
        if (service == null) {
            if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
            service = Python.getInstance().getModule("mobile")
                    .callAttr("Mobile", getFilesDir().getAbsolutePath());
        }
        return service;
    }

    private void respond(int id, String json) {
        runOnUiThread(() -> {
            if (!isDestroyed()) web.evaluateJavascript("window.respond(" + id + "," + json + ")", null);
        });
    }

    private void error(int id, String message) {
        respond(id, "{\"ok\":false,\"error\":" + JSONObject.quote(message) + "}");
    }

    private class Bridge {
        @JavascriptInterface
        public void send(int id, String action, String payload) {
            worker.execute(() -> {
                try {
                    respond(id, service().callAttr("request", action, payload).toString());
                } catch (RuntimeException e) {
                    error(id, "Le registre est indisponible. Fermez puis rouvrez Patrimoine.");
                }
            });
        }

        @JavascriptInterface
        public void document(int id, String kind) {
            runOnUiThread(() -> choose(id, kind));
        }
    }

    private void choose(int id, String kind) {
        if (pending != null || !("import".equals(kind) || "sqlite3".equals(kind)
                || "ods".equals(kind) || "rents".equals(kind))) {
            error(id, "Choix de fichier indisponible.");
            return;
        }
        boolean importing = kind.equals("import");
        Intent intent = new Intent(importing ? Intent.ACTION_OPEN_DOCUMENT : Intent.ACTION_CREATE_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_LOCAL_ONLY, true);
        boolean database = kind.equals("sqlite3");
        intent.setType(importing ? "*/*" : database ? "application/octet-stream" : ODS);
        if (!importing) {
            String prefix = kind.equals("rents") ? "Loyers-" : "Patrimoine-";
            intent.putExtra(Intent.EXTRA_TITLE, prefix + LocalDate.now() + (database ? ".sqlite3" : ".ods"));
        }
        try {
            pending = kind;
            requestId = id;
            startActivityForResult(intent, DOCUMENT);
        } catch (RuntimeException e) {
            pending = null;
            error(id, "Le sélecteur de documents n’est pas disponible.");
        }
    }

    @Override
    protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        if (code != DOCUMENT) return;
        int id = requestId;
        String action = pending;
        pending = null;
        if (action == null) {
            Toast.makeText(this, "Transfert interrompu. Veuillez recommencer.", Toast.LENGTH_LONG).show();
        } else if (result != RESULT_OK || data == null || data.getData() == null) {
            respond(id, "{\"ok\":true,\"data\":{\"cancelled\":true}}");
        } else if (!"content".equals(data.getData().getScheme())) {
            error(id, FILE_ERROR);
        } else {
            worker.execute(() -> transfer(id, action, data.getData()));
        }
    }

    private void transfer(int id, String action, Uri uri) {
        File folder = null, file = null;
        try {
            folder = Files.createTempDirectory(getCacheDir().toPath(), "document-").toFile();
            file = new File(folder, "patrimoine");
            boolean importing = action.equals("import");
            if (importing) {
                try (InputStream from = getContentResolver().openInputStream(uri);
                     OutputStream to = new FileOutputStream(file)) {
                    copy(from, to);
                }
            }
            String json = service().callAttr("request", action, "{}", file.getAbsolutePath()).toString();
            if (!importing && new JSONObject(json).getBoolean("ok")) {
                try (InputStream from = new FileInputStream(file);
                     OutputStream to = getContentResolver().openOutputStream(uri, "wt")) {
                    copy(from, to);
                }
            }
            respond(id, json);
        } catch (Exception e) {
            error(id, FILE_ERROR);
        } finally {
            if (file != null) file.delete();
            if (folder != null) folder.delete();
        }
    }

    private static void copy(InputStream from, OutputStream to) throws IOException {
        if (from == null || to == null) throw new IOException();
        byte[] buffer = new byte[65536];
        int n;
        while ((n = from.read(buffer)) != -1) to.write(buffer, 0, n);
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("window.goBack && window.goBack()", result -> {
            if (!"true".equals(result) && !isDestroyed()) super.onBackPressed();
        });
    }

    @Override
    protected void onDestroy() {
        web.removeJavascriptInterface("Android");
        web.destroy();
        worker.execute(() -> {
            if (service != null) service.callAttr("close");
        });
        worker.shutdown();
        super.onDestroy();
    }
}
