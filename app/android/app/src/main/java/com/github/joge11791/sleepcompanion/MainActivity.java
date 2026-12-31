package com.github.joge11791.sleepcompanion;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebView;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import com.getcapacitor.BridgeActivity;
import com.getcapacitor.BridgeWebChromeClient;

public class MainActivity extends BridgeActivity {
    private ValueCallback<Uri[]> fileChooserCallback;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getBridge().getWebView().addJavascriptInterface(new SleepBridge(), "SleepBridge");

        ActivityResultLauncher<Intent> audioPicker = registerForActivityResult(
            new ActivityResultContracts.StartActivityForResult(),
            result -> {
                if (fileChooserCallback == null) return;
                Uri[] chosen = null;
                Intent data = result.getData();
                if (result.getResultCode() == Activity.RESULT_OK && data != null) {
                    Uri uri = data.getData();
                    if (uri != null) chosen = new Uri[] { uri };
                }
                fileChooserCallback.onReceiveValue(chosen);
                fileChooserCallback = null;
            }
        );

        // 继承 Capacitor 的 WebChromeClient，保留权限弹窗/日志等能力，只替换文件选择器
        getBridge().getWebView().setWebChromeClient(new BridgeWebChromeClient(getBridge()) {
            @Override
            public boolean onShowFileChooser(WebView webView, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (fileChooserCallback != null) {
                    fileChooserCallback.onReceiveValue(null);
                }
                fileChooserCallback = callback;
                // 用标准 SAF 文档选择器（ACTION_OPEN_DOCUMENT），
                // 避免部分国产 ROM 在 ACTION_GET_CONTENT 下只预览文件、不回传选择结果。
                // 不申请持久读权限：导入仅本次内存播放，关页即释放。
                Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("audio/*");
                try {
                    audioPicker.launch(Intent.createChooser(intent, "选择本地音频"));
                } catch (Exception e) {
                    fileChooserCallback.onReceiveValue(null);
                    fileChooserCallback = null;
                    return false;
                }
                return true;
            }
        });
    }

    // 加载异常时不能把人困在原生白底错误页里：返回键先回首页，否则正常退出并停前台服务
    @Override
    public void onBackPressed() {
        WebView webView = getBridge() != null ? getBridge().getWebView() : null;
        if (webView != null) {
            String url = webView.getUrl();
            if (url != null && url.endsWith("/web/error.html")) {
                webView.loadUrl(getBridge().getServerUrl() + "/web/index.html");
                return;
            }
            if (webView.canGoBack()) {
                webView.goBack();
                return;
            }
        }
        ForegroundPlaybackService.stop(this);
        super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        ForegroundPlaybackService.stop(this);
        super.onDestroy();
    }

    private class SleepBridge {
        @JavascriptInterface
        public void start(String title) {
            ForegroundPlaybackService.start(MainActivity.this, title);
        }

        @JavascriptInterface
        public void stop() {
            ForegroundPlaybackService.stop(MainActivity.this);
        }
    }
}
