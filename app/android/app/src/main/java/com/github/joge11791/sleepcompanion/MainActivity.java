package com.github.joge11791.sleepcompanion;

import android.os.Bundle;
import android.webkit.JavascriptInterface;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getBridge().getWebView().addJavascriptInterface(new SleepBridge(), "SleepBridge");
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
