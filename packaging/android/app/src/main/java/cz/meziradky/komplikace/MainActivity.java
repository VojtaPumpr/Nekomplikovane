package cz.meziradky.komplikace;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.view.View;
import android.view.Window;
import android.webkit.ConsoleMessage;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/**
 * A deliberately thin Android shell around a self-contained mobile frontend
 * (assets/www). The frontend talks directly to the FastAPI backend; the backend
 * address is configurable in the app and can also be baked into the APK.
 */
public class MainActivity extends Activity {
    private static final String TAG = "KMR";
    private static final String START_URL = "file:///android_asset/www/index.html";

    private WebView webView;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        Window window = getWindow();
        window.setStatusBarColor(Color.parseColor("#13235b"));
        window.setNavigationBarColor(Color.parseColor("#f3f5fa"));
        window.getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#f3f5fa"));
        configure(webView.getSettings());
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if ("file".equals(uri.getScheme())) {
                    return false;
                }
                // Everything except the local frontend is an external link.
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, uri));
                } catch (Exception ignored) {
                    // No browser installed – keep the current screen.
                }
                return true;
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage message) {
                Log.d(TAG, message.message() + " @" + message.lineNumber());
                return true;
            }
        });

        setContentView(webView);
        loadFrontend(getIntent());
    }

    private void configure(WebSettings settings) {
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        // The UI is bundled in assets and calls the API cross-origin.
        settings.setAllowFileAccessFromFileURLs(true);
        settings.setAllowUniversalAccessFromFileURLs(true);
        settings.setUseWideViewPort(true);
        settings.setLoadWithOverviewMode(true);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setMediaPlaybackRequiresUserGesture(true);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        if (BuildConfig.DEBUG) {
            WebView.setWebContentsDebuggingEnabled(true);
        }
    }

    /** Passes the baked-in default and an optional launch override to the frontend. */
    private void loadFrontend(Intent intent) {
        Uri.Builder url = Uri.parse(START_URL).buildUpon();
        url.appendQueryParameter("defaultApiBase", BuildConfig.API_BASE_URL);

        String override = intent == null ? null : intent.getStringExtra("apiBase");
        Uri data = intent == null ? null : intent.getData();
        if (override == null && intent != null) {
            // Waydroid's unprivileged launch path (`waydroid app intent`) can only
            // pass data, not extras: kmr://open?apiBase=...
            override = apiBaseFromData(data);
        }
        if (override != null && !override.trim().isEmpty()) {
            url.appendQueryParameter("apiBase", override.trim());
            url.appendQueryParameter("apiOverride", "1");
        }
        // Optional deep links used by the Waydroid test scripts:
        // kmr://open?...&patientId=pat-01&screen=visit
        String patientId = data == null ? null : data.getQueryParameter("patientId");
        String screen = data == null ? null : data.getQueryParameter("screen");
        if (patientId != null) url.appendQueryParameter("patientId", patientId);
        if (screen != null) url.appendQueryParameter("screen", screen);
        webView.loadUrl(url.build().toString());
    }

    private static String apiBaseFromData(Uri data) {
        if (data == null || !"kmr".equals(data.getScheme())) {
            return null;
        }
        return data.getQueryParameter("apiBase");
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (intent != null && (intent.getStringExtra("apiBase") != null || apiBaseFromData(intent.getData()) != null)) {
            loadFrontend(intent);
        }
    }

    @Override
    public void onBackPressed() {
        if (webView == null) {
            super.onBackPressed();
            return;
        }
        webView.evaluateJavascript(
                "(window.appBack && window.appBack()) ? 'true' : 'false'",
                value -> {
                    if (!"\"true\"".equals(value)) {
                        MainActivity.super.onBackPressed();
                    }
                });
    }
}
