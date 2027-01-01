package com.github.joge11791.sleepcompanion;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.os.IBinder;
import androidx.annotation.Nullable;
import androidx.core.app.NotificationCompat;

/** 前台播放保活：锁屏后继续播放，通知栏常驻一条可点回的提示。 */
public class ForegroundPlaybackService extends Service {
    private static final String CHANNEL_ID = "sleep_companion_playback";
    private static final int NOTIFY_ID = 1001;
    private static final int MAX_TITLE_LEN = 60;

    /** 通知标题可能来自远程目录，统一去空白并截断，避免超长文本进入通知栏。 */
    private static String safeTitle(String title) {
        String t = (title == null) ? "" : title.trim();
        if (t.isEmpty()) return "今晚的一集";
        return t.length() > MAX_TITLE_LEN ? t.substring(0, MAX_TITLE_LEN) : t;
    }

    public static void start(Context ctx, String title) {
        Intent i = new Intent(ctx, ForegroundPlaybackService.class);
        i.putExtra("title", safeTitle(title));
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            ctx.startForegroundService(i);
        } else {
            ctx.startService(i);
        }
    }

    public static void stop(Context ctx) {
        try {
            ctx.stopService(new Intent(ctx, ForegroundPlaybackService.class));
        } catch (Exception ignored) {}
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        // 进程被杀后系统用 null intent 重启时，音频其实已停：不显示「正在播放」的假通知。
        if (intent == null) {
            stopSelf();
            return START_NOT_STICKY;
        }
        String title = safeTitle(intent.getStringExtra("title"));
        NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && nm != null) {
            NotificationChannel ch = new NotificationChannel(
                    CHANNEL_ID, "睡前播放", NotificationManager.IMPORTANCE_LOW);
            ch.setDescription("锁屏后声音继续，播完自动停");
            nm.createNotificationChannel(ch);
        }
        Intent launch = new Intent(this, MainActivity.class);
        launch.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        int piFlags = PendingIntent.FLAG_UPDATE_CURRENT
                | (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M ? PendingIntent.FLAG_IMMUTABLE : 0);
        PendingIntent pi = PendingIntent.getActivity(this, 0, launch, piFlags);
        Notification n = new NotificationCompat.Builder(this, CHANNEL_ID)
                .setSmallIcon(android.R.drawable.ic_media_play)
                .setContentTitle("睡前陪伴")
                .setContentText(title + " · 正在播放")
                .setContentIntent(pi)
                .setOngoing(true)
                .setCategory(NotificationCompat.CATEGORY_SERVICE)
                .build();
        startForeground(NOTIFY_ID, n);
        return START_NOT_STICKY;
    }

    @Override
    public void onDestroy() {
        stopForeground(true);
        super.onDestroy();
    }

    @Nullable
    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
