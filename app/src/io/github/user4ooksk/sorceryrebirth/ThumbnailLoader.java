/* Copyright 2026 4oOkSk. SPDX-License-Identifier: GPL-2.0-only */
package io.github.user4ooksk.sorceryrebirth;

import android.content.res.Resources;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.util.LruCache;
import android.widget.ImageView;
import java.util.HashMap;
import java.util.HashSet;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

/** Only decoding runs off the main thread. Pending listeners belong to the current binding. */
final class ThumbnailLoader {
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ThreadPoolExecutor pool = new ThreadPoolExecutor(2, 2, 0, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(64));
    private final HashMap<Integer, Request> pending = new HashMap<>();
    private final Resources resources;
    private final LruCache<Integer, Bitmap> cache;
    boolean flinging;

    ThumbnailLoader(Resources resources) {
        this.resources = resources;
        int limit = (int) Math.min(24L << 20, Runtime.getRuntime().maxMemory() / 12);
        cache = new LruCache<Integer, Bitmap>(limit) {
            @Override protected int sizeOf(Integer key, Bitmap bitmap) { return bitmap.getAllocationByteCount(); }
        };
    }

    void trim(int level) {
        if (level >= 20) cache.evictAll();
        else cache.trimToSize(cache.maxSize() / 2);
    }

    void close() {
        pool.shutdownNow();
        main.removeCallbacksAndMessages(null);
        pending.clear();
        cache.evictAll();
    }

    void clear(ImageView view) {
        Request request = pending.get(view.getTag());
        if (request != null && request.views.remove(view) && request.views.isEmpty() && pool.remove(request)) {
            pending.remove(request.id);
        }
        view.setTag(null);
        view.setImageDrawable(null);
    }

    void bind(ImageView view, int id) {
        if (Integer.valueOf(id).equals(view.getTag())) return;
        clear(view);
        if (id != 0) load(view, id, true);
    }

    private void load(ImageView view, int id, boolean retry) {
        if (pool.isShutdown()) return;
        Bitmap hit = cache.get(id);
        if (hit == null && flinging) return;
        view.setTag(id);
        if (hit != null) {
            view.setImageBitmap(hit);
            return;
        }
        Request request = pending.get(id);
        if (request == null) {
            request = new Request(id);
            try {
                pool.execute(request);
            } catch (RejectedExecutionException full) {
                main.postDelayed(() -> {
                    if (Integer.valueOf(id).equals(view.getTag())) {
                        view.setTag(null);
                        load(view, id, retry);
                    }
                }, 48);
                return;
            }
            pending.put(id, request);
        }
        request.views.add(view);
        request.retry |= retry;
    }

    private final class Request implements Runnable {
        final int id;
        final HashSet<ImageView> views = new HashSet<>();
        boolean retry;
        Request(int id) { this.id = id; }
        @Override public void run() {
            Bitmap result = null;
            try {
                result = BitmapFactory.decodeResource(resources, id);
            } catch (RuntimeException error) {
                Log.w("SorceryRebirth", "Cannot decode drawable " + id, error);
            }
            Bitmap decoded = result;
            main.post(() -> finish(decoded));
        }
        private void finish(Bitmap decoded) {
            if (pending.remove(id) != this) return;
            if (decoded != null) cache.put(id, decoded);
            for (ImageView view : views) {
                if (!Integer.valueOf(id).equals(view.getTag())) continue;
                if (decoded != null) view.setImageBitmap(decoded);
                else {
                    view.setTag(null);
                    if (retry) load(view, id, false);
                }
            }
        }
    }
}
