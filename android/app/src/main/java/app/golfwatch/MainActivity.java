package app.golfwatch;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.app.UiModeManager;
import android.content.res.Configuration;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import java.io.InputStream;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

/** Golf Watch for Android: a clean window onto the Golf Watch server on your PC. */
public class MainActivity extends Activity {
    static final String DEFAULT_SERVER = BuildConfig.SERVER;
    /** The app and a copy of the library are inside the APK, served from this made-up address. */
    static final String APP_HOST = "app.golfwatch.local";
    static final String APP_URL = "https://" + APP_HOST + "/index.html";
    private WebView web;
    private FrameLayout root;
    private View fullscreen;
    private WebChromeClient.CustomViewCallback fullscreenDone;
    private SharedPreferences prefs;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        prefs = getSharedPreferences("golfwatch", MODE_PRIVATE);
        root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#0A0F0C"));
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0A0F0C"));
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setUserAgentString(s.getUserAgentString() + " GolfWatchApp/1.0");
        web.addJavascriptInterface(new Bridge(), "GolfWatchApp");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                String server = APP_HOST;
                if (u.getScheme() != null && u.getScheme().startsWith("http") && u.getHost() != null
                        && !u.getHost().equals(server) && r.isForMainFrame()) {
                    startActivity(new Intent(Intent.ACTION_VIEW, u)); // YouTube links, maps etc. open outside
                    return true;
                }
                return false;
            }

            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (!APP_HOST.equals(u.getHost())) return null;
                String path = u.getPath() == null || u.getPath().equals("/") ? "/index.html" : u.getPath();
                try {
                    InputStream in = getAssets().open("site" + path);
                    WebResourceResponse res = new WebResourceResponse(mime(path), "utf-8", in);
                    java.util.Map<String, String> h = new java.util.HashMap<>();
                    h.put("Access-Control-Allow-Origin", "*");
                    res.setResponseHeaders(h);
                    return res;
                } catch (Exception ex) {
                    return new WebResourceResponse("text/plain", "utf-8", 404, "Not found", null, null);
                }
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) v.loadUrl("file:///android_asset/offline.html#" + Uri.encode(server()));
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onShowCustomView(View view, CustomViewCallback cb) { // the YouTube player's full screen button
                fullscreen = view;
                fullscreenDone = cb;
                root.addView(view, new FrameLayout.LayoutParams(-1, -1));
                web.setVisibility(View.GONE);
                WindowInsetsController c = getWindow().getInsetsController();
                if (c != null) {
                    c.hide(WindowInsets.Type.systemBars());
                    c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                }
            }

            @Override
            public void onHideCustomView() { leaveFullscreen(); }
        });
        CookieManager.getInstance().setAcceptCookie(true);
        if (saved != null) web.restoreState(saved);
        else web.loadUrl(start());
    }

    private void leaveFullscreen() {
        if (fullscreen == null) return;
        root.removeView(fullscreen);
        fullscreen = null;
        web.setVisibility(View.VISIBLE);
        WindowInsetsController c = getWindow().getInsetsController();
        if (c != null) c.show(WindowInsets.Type.systemBars());
        if (fullscreenDone != null) fullscreenDone.onCustomViewHidden();
    }

    String server() {
        String s = prefs.getString("server", DEFAULT_SERVER);
        if (s.contains("tail11b0a5") && !DEFAULT_SERVER.contains("tail11b0a5")) s = DEFAULT_SERVER; // moved to the cloud
        return s;
    }

    boolean isTv() {
        UiModeManager m = (UiModeManager) getSystemService(UI_MODE_SERVICE);
        return m != null && m.getCurrentModeType() == Configuration.UI_MODE_TYPE_TELEVISION;
    }

    String start() { return APP_URL + (isTv() ? "?tv=1" : ""); }

    static String mime(String p) {
        if (p.endsWith(".html")) return "text/html";
        if (p.endsWith(".js")) return "application/javascript";
        if (p.endsWith(".css")) return "text/css";
        if (p.endsWith(".json") || p.endsWith(".webmanifest")) return "application/json";
        if (p.endsWith(".svg")) return "image/svg+xml";
        if (p.endsWith(".png")) return "image/png";
        return "application/octet-stream";
    }

    /** Lets the offline page change the server address and try again. */
    class Bridge {
        @JavascriptInterface
        public void setServer(String url) {
            if (url == null || url.trim().isEmpty()) return;
            String u = url.trim();
            if (!u.startsWith("http")) u = "http://" + u;
            if (!u.endsWith("/")) u = u + "/";
            prefs.edit().putString("server", u).apply();
            final String go = u;
            runOnUiThread(() -> web.loadUrl(go + (isTv() ? "?tv=1" : "")));
        }

        @JavascriptInterface
        public String server() { return MainActivity.this.server(); }
    }

    @Override
    public void onBackPressed() {
        if (fullscreen != null) leaveFullscreen();
        else if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onSaveInstanceState(Bundle out) { super.onSaveInstanceState(out); web.saveState(out); }

    @Override
    protected void onPause() { super.onPause(); web.onPause(); CookieManager.getInstance().flush(); }

    @Override
    protected void onResume() { super.onResume(); web.onResume(); }
}
