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
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

/** Golf Watch for Android: a clean window onto the Golf Watch server on your PC. */
public class MainActivity extends Activity {
    static final String DEFAULT_SERVER = "http://dreammachine.tail11b0a5.ts.net:8765/";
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
                String server = Uri.parse(server()).getHost();
                if (u.getScheme() != null && u.getScheme().startsWith("http") && u.getHost() != null
                        && !u.getHost().equals(server) && r.isForMainFrame()) {
                    startActivity(new Intent(Intent.ACTION_VIEW, u)); // YouTube links, maps etc. open outside
                    return true;
                }
                return false;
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
        if (saved != null) web.restoreState(saved);
        else web.loadUrl(server());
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

    String server() { return prefs.getString("server", DEFAULT_SERVER); }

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
            runOnUiThread(() -> web.loadUrl(go));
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
    protected void onPause() { super.onPause(); web.onPause(); }

    @Override
    protected void onResume() { super.onResume(); web.onResume(); }
}
