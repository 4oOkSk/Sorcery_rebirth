/* Copyright 2026 4oOkSk. SPDX-License-Identifier: GPL-2.0-only */
package io.github.user4ooksk.sorceryrebirth;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.content.res.Resources;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.util.Log;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import io.github.user4ooksk.sorceryrebirth.CatalogStore.Entry;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import static android.view.ViewGroup.LayoutParams.MATCH_PARENT;
import static android.view.ViewGroup.LayoutParams.WRAP_CONTENT;

/** Offline icon catalog and launcher icon picker, using Android platform APIs. */
public final class MainActivity extends Activity {
    private static final String TAG = "SorceryRebirth";
    private static final String ADW_PICK = "org.adw.launcher.icons.ACTION_PICK_ICON";
    private static final String NOVA_THEME = "com.novalauncher.THEME";
    private static final String NOVA_PICKER = "com.novalauncher.category.CUSTOM_ICON_PICKER";
    private static final int PICK_ICON_SIZE = 192;
    private final ExecutorService catalogExecutor = Executors.newSingleThreadExecutor();
    private CatalogPage page;
    private boolean dark, picking;

    @Override public void onCreate(Bundle state) {
        dark = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        if (dark) setTheme(android.R.style.Theme_Material_NoActionBar);
        super.onCreate(state);
        Intent intent = getIntent();
        String action = intent.getAction();
        picking = ADW_PICK.equals(action) || NOVA_THEME.equals(action) || intent.hasCategory(NOVA_PICKER);
        page = new CatalogPage(this, picking, dark, state);
        setContentView(page);
        configureWindow(page);
        page.requestApplyInsets();
        page.requestFocus();
        catalogExecutor.execute(() -> {
            try (InputStream input = getAssets().open("catalog.tsv")) {
                ArrayList<Entry> entries = CatalogStore.loadCatalog(input);
                runOnUiThread(() -> {
                    if (!isFinishing() && !isDestroyed()) page.show(entries);
                });
            } catch (IOException | RuntimeException error) {
                Log.e(TAG, "Cannot read catalog", error);
                runOnUiThread(() -> {
                    if (!isFinishing() && !isDestroyed()) page.show(new ArrayList<>());
                });
            }
        });
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        page.save(state);
    }

    @Override public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        if (page != null) page.thumbnails.trim(level);
    }

    @Override protected void onDestroy() {
        catalogExecutor.shutdownNow();
        page.close();
        super.onDestroy();
    }

    private void configureWindow(CatalogPage page) {
        if (Build.VERSION.SDK_INT < 30) {
            configureLegacyBars();
            return;
        }
        Window window = getWindow();
        if (Build.VERSION.SDK_INT < 35) enableEdgeToEdge(window);
        int lightBars = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
        WindowInsetsController controller = window.getInsetsController();
        if (controller != null) controller.setSystemBarsAppearance(dark ? 0 : lightBars, lightBars);
        page.setOnApplyWindowInsetsListener((view, insets) -> {
            Insets safe = insets.getInsets(WindowInsets.Type.systemBars()
                    | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            page.applyInsets(safe.left, safe.top, safe.right, safe.bottom,
                    insets.isVisible(WindowInsets.Type.ime()));
            return WindowInsets.CONSUMED;
        });
    }

    // API 30–34 require an explicit opt-in and transparent bar backgrounds for edge-to-edge.
    // API 35 enforces edge-to-edge for this app's target SDK.
    @SuppressWarnings("deprecation")
    private void enableEdgeToEdge(Window window) {
        window.setDecorFitsSystemWindows(false);
        window.setStatusBarColor(Color.TRANSPARENT);
        window.setNavigationBarColor(Color.TRANSPARENT);
        WindowManager.LayoutParams attributes = window.getAttributes();
        attributes.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS;
        window.setAttributes(attributes);
    }

    // API 26–29 fit the window and resize for the keyboard using the platform's legacy path.
    @SuppressWarnings("deprecation")
    private void configureLegacyBars() {
        Window window = getWindow();
        window.setStatusBarColor(page.background);
        window.setNavigationBarColor(page.background);
        window.getDecorView().setSystemUiVisibility(
                dark ? 0 : View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
    }

    void apply() {
        new AlertDialog.Builder(this).setTitle(R.string.apply_title).setMessage(R.string.apply_guide)
                .setPositiveButton(android.R.string.ok, null).show();
    }

    void about() {
        new AlertDialog.Builder(this).setTitle(aboutTitle()).setMessage(R.string.notices)
                .setPositiveButton(R.string.source, (dialog, which) -> openSource())
                .setNegativeButton(android.R.string.cancel, null).show();
    }

    private String aboutTitle() {
        try {
            String version = getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
            if (version != null && !version.isEmpty()) return getString(R.string.app_name) + " " + version;
        } catch (PackageManager.NameNotFoundException ignored) {
            // The app name still identifies the pack if version metadata is unavailable.
        }
        return getString(R.string.app_name);
    }

    private void openSource() {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://github.com/4oOkSk/Sorcery_rebirth")));
        } catch (ActivityNotFoundException error) {
            Toast.makeText(this, R.string.browser_error, Toast.LENGTH_SHORT).show();
        }
    }

    void select(Entry entry) {
        try {
            int resource = entry.resource(this);
            Drawable drawable = getDrawable(resource);
            if (drawable == null) throw new Resources.NotFoundException(entry.id());
            if (picking) {
                returnPickedIcon(resource, drawable.mutate());
                return;
            }
            LinearLayout content = new LinearLayout(this);
            content.setOrientation(LinearLayout.VERTICAL);
            int pad = Math.round(24 * getResources().getDisplayMetrics().density);
            content.setPadding(pad, pad, pad, pad);
            ImageView image = new ImageView(this);
            image.setImageDrawable(drawable);
            content.addView(image, MATCH_PARENT, pad * 6);
            TextView details = new TextView(this);
            String packages = entry.packages();
            details.setText(getString(R.string.details, entry.id(), packages.isEmpty()
                    ? getString(R.string.unmapped) : packages.replace(" ", "\n")));
            details.setTextIsSelectable(true);
            content.addView(details, MATCH_PARENT, WRAP_CONTENT);
            ScrollView scroll = new ScrollView(this);
            scroll.addView(content);
            new AlertDialog.Builder(this).setTitle(entry.label()).setView(scroll)
                    .setPositiveButton(android.R.string.ok, null).show();
        } catch (RuntimeException error) {
            Log.w(TAG, "Cannot load icon " + entry.id(), error);
            Toast.makeText(this, getString(R.string.icon_error, entry.label()), Toast.LENGTH_SHORT).show();
        }
    }

    // Nova, Lawnchair and ADW use Android's legacy shortcut extras for picker results.
    @SuppressWarnings("deprecation")
    private void returnPickedIcon(int resource, Drawable drawable) {
        Bitmap bitmap = drawable instanceof BitmapDrawable ? ((BitmapDrawable) drawable).getBitmap() : null;
        if (bitmap == null || bitmap.getWidth() != PICK_ICON_SIZE || bitmap.getHeight() != PICK_ICON_SIZE) {
            bitmap = Bitmap.createBitmap(PICK_ICON_SIZE, PICK_ICON_SIZE, Bitmap.Config.ARGB_8888);
            drawable.setBounds(0, 0, PICK_ICON_SIZE, PICK_ICON_SIZE);
            drawable.draw(new Canvas(bitmap));
        }
        Intent result = new Intent();
        result.putExtra(Intent.EXTRA_SHORTCUT_ICON_RESOURCE, Intent.ShortcutIconResource.fromContext(this, resource));
        result.putExtra(Intent.EXTRA_SHORTCUT_ICON, bitmap);
        setResult(RESULT_OK, result);
        finish();
    }

}
