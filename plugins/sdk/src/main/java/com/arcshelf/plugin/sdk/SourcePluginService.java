package com.arcshelf.plugin.sdk;

import android.app.Service;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.os.Build;
import android.os.IBinder;
import android.os.ParcelFileDescriptor;
import org.json.JSONObject;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Map;
import java.util.concurrent.*;

/** Implement only executeRequest(). The SDK owns IPC, bounded work and caller verification. */
public abstract class SourcePluginService extends Service {
    private final ThreadPoolExecutor workers = new ThreadPoolExecutor(4, 4, 20, TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(16), new ThreadPoolExecutor.AbortPolicy());
    private final Map<String, FutureTask<Void>> jobs = new ConcurrentHashMap<>();
    private final ThreadLocal<String> prefix = new ThreadLocal<>();
    { workers.allowCoreThreadTimeOut(true); }

    /** Provider transport reuses the same source implementation in its own APK process. */
    public final void attachPluginContext(android.content.Context context) { attachBaseContext(context); }
    public final ParcelFileDescriptor openProviderRequest(String request, android.os.CancellationSignal signal) throws Exception {
        int uid = android.os.Binder.getCallingUid();
        verifyHost(uid);
        if (request == null || request.length() > 16384) throw new IllegalArgumentException("Request too large");
        prefix.set(uid + ":");
        String id = new JSONObject(request).getString("request_id");
        ParcelFileDescriptor fd = binder.execute(request);
        if (signal != null) signal.setOnCancelListener(() -> {
            Future<?> task = jobs.remove(uid + ":" + id); if (task != null) task.cancel(true);
        });
        return fd;
    }

    protected abstract Object executeRequest(String source, String method, JSONObject args) throws Exception;

    /** Override for a separately signed development host; never accept arbitrary callers in release. */
    protected boolean isTrustedHost(String name, String certificateSha256) {
        return (name.equals("com.arcshelf.preview") && certificateSha256.equals(
                "803dee8a05f3eda91d948b87dca80b626ecc4d16f7358b84f6656a56fc6f2008")) ||
                (name.equals("com.arcshelf.arcshelfapp") && certificateSha256.equals(
                "b2a4b5437fc6df4bfaa76ed90e2a52378c5ca96532ca199872a4352b4c8f59a8"));
    }

    private void verifyHost(int uid) {
        String[] names = getPackageManager().getPackagesForUid(uid);
        if (names != null) for (String name : names) try {
            PackageInfo info = getPackageManager().getPackageInfo(name, Build.VERSION.SDK_INT >= 28 ?
                    PackageManager.GET_SIGNING_CERTIFICATES : PackageManager.GET_SIGNATURES);
            Signature[] certs = Build.VERSION.SDK_INT >= 28 ? info.signingInfo.getApkContentsSigners() : info.signatures;
            if (certs.length != 1) continue;
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(certs[0].toByteArray());
            StringBuilder hex = new StringBuilder(); for (byte b : digest) hex.append(String.format("%02x", b & 255));
            if (isTrustedHost(name, hex.toString())) return;
        } catch (Exception ignored) {}
        throw new SecurityException("Untrusted ArcShelf host");
    }

    private final PluginWire.Server binder = new PluginWire.Server() {
        @Override protected void authorize(int uid) { verifyHost(uid); prefix.set(uid + ":"); }
        @Override protected ParcelFileDescriptor execute(String raw) throws Exception {
            JSONObject request = new JSONObject(raw);
            if (request.optInt("api") != 1) throw new IllegalArgumentException("Unsupported API");
            String requestId = request.getString("request_id");
            if (!requestId.matches("[a-zA-Z0-9-]{1,64}")) throw new IllegalArgumentException("Invalid request id");
            String key = prefix.get() + requestId;
            ParcelFileDescriptor[] pipe = ParcelFileDescriptor.createReliablePipe();
            FutureTask<Void> task = new FutureTask<Void>(() -> {
                try (ParcelFileDescriptor.AutoCloseOutputStream out = new ParcelFileDescriptor.AutoCloseOutputStream(pipe[1])) {
                    JSONObject envelope = new JSONObject();
                    try {
                        Object result = executeRequest(request.getString("source"), request.getString("method"), request.optJSONObject("args"));
                        envelope.put("ok", true).put("data", result);
                    } catch (Exception e) {
                        envelope.put("ok", false).put("error", e.getMessage() == null ? "插件请求失败" : e.getMessage());
                    }
                    byte[] bytes = envelope.toString().getBytes(StandardCharsets.UTF_8);
                    if (bytes.length > PluginWire.MAX_RESPONSE_BYTES) throw new IllegalStateException("Plugin response too large");
                    out.write(bytes);
                } catch (Exception ignored) { try { pipe[1].closeWithError("Plugin response failed"); } catch (Exception closed) {} }
                return null;
            }) { @Override protected void done() {
                jobs.remove(key, this);
                if (isCancelled()) try { pipe[1].close(); } catch (Exception ignored) {}
            } };
            if (jobs.putIfAbsent(key, task) != null) { pipe[0].close(); pipe[1].close(); throw new IllegalStateException("Duplicate request"); }
            try { workers.execute(task); } catch (RejectedExecutionException e) {
                jobs.remove(key, task); pipe[0].close(); pipe[1].close(); throw new IllegalStateException("插件繁忙，请稍后再试");
            }
            return pipe[0];
        }
        @Override protected void cancel(String requestId) {
            Future<?> task = jobs.remove(prefix.get() + requestId); if (task != null) task.cancel(true);
        }
    };
    @Override public IBinder onBind(Intent intent) { return PluginWire.ACTION.equals(intent.getAction()) ? binder : null; }
    @Override public void onDestroy() { for (Future<?> task : jobs.values()) task.cancel(true); jobs.clear(); workers.shutdownNow(); super.onDestroy(); }
}
