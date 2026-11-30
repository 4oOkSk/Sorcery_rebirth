/* Copyright 2026 4oOkSk. SPDX-License-Identifier: GPL-2.0-only */
package io.github.user4ooksk.sorceryrebirth;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.content.res.Resources;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.Editable;
import android.text.InputType;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.util.Log;
import android.util.LruCache;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.widget.BaseAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.GridView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

import static android.view.ViewGroup.LayoutParams.MATCH_PARENT;
import static android.view.ViewGroup.LayoutParams.WRAP_CONTENT;

/** Offline icon catalog and launcher icon picker, using Android platform APIs. */
public final class MainActivity extends Activity {
    private static final String TAG = "SorceryRebirth";
    private static final String ADW_PICK = "org.adw.launcher.icons.ACTION_PICK_ICON";
    private static final String NOVA_THEME = "com.novalauncher.THEME";
    private static final String NOVA_PICKER = "com.novalauncher.category.CUSTOM_ICON_PICKER";
    private static final String STATE_COLLECTION = "collection";
    private static final String STATE_QUERY = "query";
    private static final String[] COLLECTIONS = {"Rebirth", "CN", "JP", "Original"};
    private static final int PAGE_COLOR = Color.rgb(244, 240, 232);
    private static final int TEXT_COLOR = Color.rgb(38, 53, 47);
    private static final int PICK_ICON_SIZE = 192;

    private final ArrayList<Entry> all = new ArrayList<>();
    private final ArrayList<Entry> shown = new ArrayList<>();
    private final IconAdapter adapter = new IconAdapter();
    private final Button[] filters = new Button[COLLECTIONS.length];
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService catalogExecutor = Executors.newSingleThreadExecutor();
    private final ThreadPoolExecutor iconExecutor = new ThreadPoolExecutor(
            2, 2, 0, TimeUnit.MILLISECONDS, new ArrayBlockingQueue<>(64));
    private final LruCache<Integer, Bitmap> thumbnails = new LruCache<Integer, Bitmap>(12 * 1024 * 1024) {
        @Override protected int sizeOf(Integer resource, Bitmap bitmap) {
            return bitmap.getAllocationByteCount();
        }
    };
    private String collection = "Rebirth";
    private String query = "";
    private String catalogStatus = "Loading icons…";
    private TextView count;
    private boolean picking;

    private static final class Entry {
        final String id, label, region, searchable;
        final int resource;
        Entry(String[] fields, int resource) {
            id = fields[0]; label = fields[1]; region = fields[2];
            searchable = String.join(" ", fields).toLowerCase(Locale.ROOT);
            this.resource = resource;
        }
    }

    private int dp(float value) { return (int) (value * getResources().getDisplayMetrics().density + .5f); }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        Intent intent = getIntent();
        String action = intent.getAction();
        picking = ADW_PICK.equals(action) || NOVA_THEME.equals(action) || intent.hasCategory(NOVA_PICKER);
        if (state != null) {
            collection = state.getString(STATE_COLLECTION, collection);
            query = state.getString(STATE_QUERY, query);
        }

        CatalogPage page = new CatalogPage();
        setContentView(page);
        configureWindow(page);
        page.requestApplyInsets();
        page.requestFocus();
        updateCollectionButtons();
        filter();
        catalogExecutor.execute(this::loadCatalog);
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString(STATE_COLLECTION, collection);
        state.putString(STATE_QUERY, query);
    }

    @Override protected void onDestroy() {
        catalogExecutor.shutdownNow();
        iconExecutor.shutdownNow();
        main.removeCallbacksAndMessages(null);
        thumbnails.evictAll();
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
        if (controller != null) controller.setSystemBarsAppearance(lightBars, lightBars);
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
        window.setStatusBarColor(PAGE_COLOR);
        window.setNavigationBarColor(PAGE_COLOR);
        window.getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
    }

    private void loadCatalog() {
        ArrayList<Entry> entries = new ArrayList<>();
        Resources resources = getResources();
        String packageName = getPackageName();
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                getAssets().open("catalog.tsv"), StandardCharsets.UTF_8))) {
            String line;
            while (!Thread.currentThread().isInterrupted() && (line = reader.readLine()) != null) {
                String[] fields = line.split("\t", -1);
                if (fields.length != 4 || fields[0].isEmpty() || fields[1].isEmpty() || fields[2].isEmpty()) continue;
                int resource = resources.getIdentifier(fields[0], "drawable", packageName);
                if (resource != 0) entries.add(new Entry(fields, resource));
            }
        } catch (IOException | RuntimeException error) {
            Log.e(TAG, "Cannot load icon catalog", error);
            entries.clear();
        }
        if (Thread.currentThread().isInterrupted()) return;
        main.post(() -> {
            if (isFinishing() || isDestroyed()) return;
            catalogStatus = entries.isEmpty() ? "Unable to load icons." : null;
            all.addAll(entries);
            filter();
        });
    }

    private LinearLayout createHeading() {
        LinearLayout heading = new LinearLayout(this);
        heading.setOrientation(LinearLayout.VERTICAL);
        TextView title = new TextView(this);
        title.setText("Sorcery_rebirth"); title.setTextSize(29); title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        title.setTextColor(TEXT_COLOR);
        heading.addView(title);
        TextView subtitle = new TextView(this);
        subtitle.setText(picking ? "Choose an icon" : "Vivid colors. Paper layers. Familiar marks.");
        subtitle.setTextSize(13); subtitle.setPadding(0, dp(8), 0, dp(12)); heading.addView(subtitle);
        return heading;
    }

    private LinearLayout createFilters() {
        LinearLayout row = new LinearLayout(this);
        ColorStateList tint = new ColorStateList(
                new int[][]{{android.R.attr.state_selected}, {}},
                new int[]{Color.rgb(181, 207, 189), Color.rgb(229, 224, 213)});
        for (int i = 0; i < COLLECTIONS.length; i++) {
            String label = COLLECTIONS[i];
            Button button = createButton(label);
            button.setTextSize(12);
            button.setTextColor(TEXT_COLOR);
            button.setBackgroundTintList(tint);
            button.setOnClickListener(view -> {
                collection = label;
                updateCollectionButtons();
                filter();
            });
            filters[i] = button;
            row.addView(button, new LinearLayout.LayoutParams(0, WRAP_CONTENT, 1));
        }
        return row;
    }

    private void updateCollectionButtons() {
        for (int i = 0; i < filters.length; i++) {
            filters[i].setSelected(COLLECTIONS[i].equals(collection));
        }
    }

    private EditText createSearch() {
        EditText search = new EditText(this);
        search.setInputType(InputType.TYPE_CLASS_TEXT);
        search.setSingleLine(true);
        search.setHint("Search · 搜索 · 検索");
        search.setTextSize(15);
        search.setMinHeight(dp(48));
        search.setImeOptions(EditorInfo.IME_ACTION_DONE | EditorInfo.IME_FLAG_NO_FULLSCREEN
                | EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        search.setText(query);
        search.setSelection(search.length());
        search.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int start, int c, int after) {}
            public void onTextChanged(CharSequence s, int start, int before, int c) {
                query = s.toString();
                filter();
            }
            public void afterTextChanged(Editable text) {}
        });
        return search;
    }

    private GridView createGrid() {
        GridView grid = new GridView(this);
        grid.setNumColumns(GridView.AUTO_FIT); grid.setColumnWidth(dp(100)); grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);
        grid.setVerticalSpacing(dp(4));
        grid.setRecyclerListener(view -> ((IconTile) view).recycle());
        grid.setAdapter(adapter);
        grid.setOnItemClickListener((parent, view, position, id) -> select(adapter.getItem(position)));
        return grid;
    }

    private Button createButton(String text) {
        Button button = new Button(this);
        button.setText(text);
        button.setAllCaps(false);
        button.setMinHeight(dp(48));
        button.setMaxLines(2);
        button.setEllipsize(TextUtils.TruncateAt.END);
        button.setPadding(dp(4), dp(8), dp(4), dp(8));
        return button;
    }

    private LinearLayout createFooter() {
        LinearLayout footer = new LinearLayout(this);
        Button apply = createButton("Apply / 应用");
        apply.setOnClickListener(view -> new AlertDialog.Builder(this).setTitle("Apply icon pack").setMessage("Choose Sorcery_rebirth in your launcher's icon pack settings, or select it in Global Icon Pack.\n\n在桌面或 Global Icon Pack 的图标包设置中选择 Sorcery_rebirth。\n\nランチャーのアイコンパック設定で Sorcery_rebirth を選んでください。").setPositiveButton("OK", null).show());
        footer.addView(apply, new LinearLayout.LayoutParams(0, WRAP_CONTENT, 1));
        Button about = createButton("About / 源码");
        about.setOnClickListener(view -> new AlertDialog.Builder(this).setTitle(aboutTitle()).setMessage("Copyright 2026 4oOkSk\nOriginal Sorcery artwork © sorcererxw and contributors.\nCode and original Sorcery artwork: GPL-2.0, without warranty. Individual artwork sources and licenses are recorded in the catalog.\n\nRebirth artwork combines GPT illustrations, adaptations of public application marks and optical adjustments to original Sorcery icons. Style: original Sorcery. Symbol references: Simple Icons (CC0 subset), public app stores and upstream projects. Brand marks belong to their respective owners. The F-Droid artwork retains CC-BY-SA-3.0.\n\nSource artwork and license notices accompany every release.").setPositiveButton("Source & licenses", (dialog, which) -> openSource()).setNegativeButton("Close", null).show());
        footer.addView(about, new LinearLayout.LayoutParams(0, WRAP_CONTENT, 1));
        return footer;
    }

    private final class CatalogPage extends LinearLayout {
        private final LinearLayout heading = createHeading();
        private final LinearLayout controls = new LinearLayout(MainActivity.this);
        private final LinearLayout tabs = createFilters();
        private final EditText search = createSearch();
        private final LinearLayout footer = picking ? null : createFooter();
        private boolean imeVisible;

        CatalogPage() {
            super(MainActivity.this);
            setOrientation(VERTICAL);
            setFocusableInTouchMode(true);
            setBackgroundColor(PAGE_COLOR);
            applyInsets(0, 0, 0, 0, false);

            addView(heading, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
            controls.setOrientation(VERTICAL);
            controls.addView(tabs, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
            controls.addView(search, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
            addView(controls, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
            count = new TextView(MainActivity.this);
            count.setTextSize(12);
            count.setPadding(dp(4), dp(4), 0, dp(4));
            addView(count, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
            addView(createGrid(), new LayoutParams(MATCH_PARENT, 0, 1));
            if (footer != null) addView(footer, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        }

        void applyInsets(int left, int top, int right, int bottom, boolean ime) {
            if (imeVisible != ime) {
                imeVisible = ime;
                requestLayout();
            }
            setPadding(dp(16) + left, dp(8) + top, dp(16) + right, bottom);
        }

        @Override protected void onMeasure(int widthSpec, int heightSpec) {
            int width = MeasureSpec.getSize(widthSpec) - getPaddingLeft() - getPaddingRight();
            int height = MeasureSpec.getSize(heightSpec) - getPaddingTop() - getPaddingBottom();
            boolean compact = imeVisible || height < dp(360);
            boolean inlineSearch = compact && width >= dp(560);
            int orientation = inlineSearch ? HORIZONTAL : VERTICAL;
            if (controls.getOrientation() != orientation) {
                controls.setOrientation(orientation);
                tabs.setLayoutParams(inlineSearch ? new LayoutParams(0, WRAP_CONTENT, 3)
                        : new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
                search.setLayoutParams(inlineSearch ? new LayoutParams(0, WRAP_CONTENT, 2)
                        : new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
            }

            // Reserve room to show an icon row before adding controls above and below the grid.
            int contentWidth = MeasureSpec.makeMeasureSpec(Math.max(0, width), MeasureSpec.EXACTLY);
            int remaining = height - dp(116);
            boolean needsStatus = catalogStatus != null || shown.isEmpty();
            int statusHeight = wrapHeight(count, contentWidth);
            if (needsStatus) remaining -= statusHeight;
            if (inlineSearch) {
                setVisibilityIfChanged(tabs, VISIBLE);
                remaining -= wrapHeight(controls, contentWidth);
            } else {
                remaining -= wrapHeight(search, contentWidth);
                int tabsHeight = wrapHeight(tabs, contentWidth);
                boolean showTabs = tabsHeight <= remaining;
                setVisibilityIfChanged(tabs, showTabs ? VISIBLE : GONE);
                if (showTabs) remaining -= tabsHeight;
            }
            boolean showCount = !compact && statusHeight <= remaining;
            setVisibilityIfChanged(count, needsStatus || showCount ? VISIBLE : GONE);
            if (showCount && !needsStatus) remaining -= statusHeight;
            if (footer != null) {
                boolean showFooter = !imeVisible && height >= dp(265)
                        && wrapHeight(footer, contentWidth) <= remaining;
                setVisibilityIfChanged(footer, showFooter ? VISIBLE : GONE);
                if (showFooter) remaining -= footer.getMeasuredHeight();
            }
            boolean showHeading = !compact && wrapHeight(heading, contentWidth) <= remaining;
            setVisibilityIfChanged(heading, showHeading ? VISIBLE : GONE);
            super.onMeasure(widthSpec, heightSpec);
        }

        private void setVisibilityIfChanged(View view, int visibility) {
            if (view.getVisibility() != visibility) view.setVisibility(visibility);
        }

        private int wrapHeight(View view, int widthSpec) {
            view.measure(widthSpec, MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED));
            return view.getMeasuredHeight();
        }
    }

    private String aboutTitle() {
        try {
            String version = getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
            if (version != null && !version.isEmpty()) return "Sorcery_rebirth " + version;
        } catch (PackageManager.NameNotFoundException ignored) {
            // The app name still identifies the pack if version metadata is unavailable.
        }
        return "Sorcery_rebirth";
    }

    private void openSource() {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://github.com/4oOkSk/Sorcery_rebirth")));
        } catch (ActivityNotFoundException error) {
            Toast.makeText(this, "A browser is required to open the source link.", Toast.LENGTH_SHORT).show();
        }
    }

    private void filter() {
        if (catalogStatus != null) {
            count.setText(catalogStatus);
            return;
        }
        String search = query.trim().toLowerCase(Locale.ROOT);
        shown.clear();
        for (Entry entry : all) {
            boolean region = collection.equals("Rebirth") ? !entry.region.equals("Original") : entry.region.equals(collection);
            if (region && (search.isEmpty() || entry.searchable.contains(search))) shown.add(entry);
        }
        count.setText(shown.size() + " icons · " + collection);
        if (shown.isEmpty() && count.getVisibility() != View.VISIBLE) count.setVisibility(View.VISIBLE);
        adapter.notifyDataSetChanged();
    }

    private void select(Entry entry) {
        try {
            Drawable drawable = getDrawable(entry.resource);
            if (drawable == null) {
                showIconError(entry);
                return;
            }
            if (picking) {
                returnPickedIcon(entry.resource, drawable);
                return;
            }
            ImageView image = new ImageView(this);
            image.setImageDrawable(drawable);
            image.setPadding(dp(48), dp(24), dp(48), dp(24));
            image.setAdjustViewBounds(true);
            new AlertDialog.Builder(this).setTitle(entry.label).setView(image).setPositiveButton("OK", null).show();
        } catch (RuntimeException error) {
            Log.w(TAG, "Cannot load icon " + entry.id, error);
            showIconError(entry);
        }
    }

    private void showIconError(Entry entry) {
        Toast.makeText(this, "Unable to load icon: " + entry.label, Toast.LENGTH_SHORT).show();
    }

    // Nova, Lawnchair and ADW use Android's legacy shortcut extras for picker results.
    @SuppressWarnings("deprecation")
    private void returnPickedIcon(int resource, Drawable drawable) {
        Bitmap bitmap = Bitmap.createBitmap(PICK_ICON_SIZE, PICK_ICON_SIZE, Bitmap.Config.ARGB_8888);
        drawable.setBounds(0, 0, PICK_ICON_SIZE, PICK_ICON_SIZE);
        drawable.draw(new Canvas(bitmap));
        Intent result = new Intent();
        result.putExtra(Intent.EXTRA_SHORTCUT_ICON_RESOURCE, Intent.ShortcutIconResource.fromContext(this, resource));
        result.putExtra(Intent.EXTRA_SHORTCUT_ICON, bitmap);
        setResult(RESULT_OK, result);
        finish();
    }

    private Bitmap decodeThumbnail(int resource) {
        try {
            return BitmapFactory.decodeResource(getResources(), resource);
        } catch (RuntimeException error) {
            Log.w(TAG, "Cannot decode icon thumbnail " + resource, error);
            return null;
        }
    }

    private final class IconTile extends LinearLayout {
        private final ImageView image = new ImageView(MainActivity.this);
        private final TextView label = new TextView(MainActivity.this);
        private final Runnable retry = this::requestThumbnail;
        private Runnable decode;

        IconTile() {
            super(MainActivity.this);
            setOrientation(VERTICAL);
            setGravity(Gravity.CENTER_HORIZONTAL);
            setPadding(dp(3), dp(4), dp(3), dp(8));
            image.setScaleType(ImageView.ScaleType.FIT_CENTER);
            addView(image, new LayoutParams(dp(84), dp(84)));
            label.setTextSize(11);
            label.setGravity(Gravity.CENTER);
            label.setLines(2);
            label.setEllipsize(TextUtils.TruncateAt.END);
            label.setTextColor(TEXT_COLOR);
            addView(label, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        }

        void bind(Entry entry) {
            label.setText(entry.label);
            setContentDescription(entry.label + " · " + entry.id);
            Integer resource = entry.resource;
            if (resource.equals(image.getTag())) return;
            recycle();
            image.setTag(resource);
            requestThumbnail();
        }

        void recycle() {
            if (decode != null) {
                iconExecutor.remove(decode);
                decode = null;
            }
            main.removeCallbacks(retry);
            image.setTag(null);
            image.setImageDrawable(null);
        }

        private void requestThumbnail() {
            Integer resource = (Integer) image.getTag();
            if (resource == null || iconExecutor.isShutdown() || isFinishing()) return;
            Bitmap cached = thumbnails.get(resource);
            if (cached != null) {
                showThumbnail(cached);
                return;
            }

            Runnable task = () -> {
                Bitmap bitmap = decodeThumbnail(resource);
                if (bitmap == null || Thread.currentThread().isInterrupted()) return;
                main.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    thumbnails.put(resource, bitmap);
                    if (resource.equals(image.getTag())) showThumbnail(bitmap);
                });
            };
            try {
                iconExecutor.execute(task);
                decode = task;
            } catch (RejectedExecutionException error) {
                // An oversized viewport can fill the queue. Retry if this tile is still in use.
                main.postDelayed(retry, 32);
            }
        }

        private void showThumbnail(Bitmap bitmap) {
            image.setImageDrawable(new BitmapDrawable(getResources(), bitmap));
        }
    }

    private final class IconAdapter extends BaseAdapter {
        public int getCount() { return shown.size(); }
        public Entry getItem(int position) { return shown.get(position); }
        public long getItemId(int position) { return position; }
        public View getView(int position, View recycled, ViewGroup parent) {
            IconTile tile = recycled == null ? new IconTile() : (IconTile) recycled;
            tile.bind(getItem(position));
            return tile;
        }
    }
}
