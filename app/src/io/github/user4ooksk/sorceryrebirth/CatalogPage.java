/* Copyright 2026 4oOkSk. SPDX-License-Identifier: GPL-2.0-only */
package io.github.user4ooksk.sorceryrebirth;

import android.content.res.ColorStateList;
import android.graphics.Typeface;
import android.os.Bundle;
import android.text.Editable;
import android.text.InputFilter;
import android.text.InputType;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.EditorInfo;
import android.widget.AbsListView;
import android.widget.BaseAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.GridView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import io.github.user4ooksk.sorceryrebirth.CatalogStore.Entry;
import java.util.ArrayList;
import java.util.Locale;

import static android.view.ViewGroup.LayoutParams.MATCH_PARENT;
import static android.view.ViewGroup.LayoutParams.WRAP_CONTENT;

/** Dashboard and picker share the same query, grid and compact layout. */
final class CatalogPage extends LinearLayout {
    final ThumbnailLoader thumbnails;
    final int background;
    private final MainActivity host;
    private final boolean picking, dark;
    private final String[] collections;
    private final Button[] filters;
    private final LinearLayout heading, controls, tabs, footer;
    private final TextView count;
    private final EditText search;
    private final IconAdapter adapter = new IconAdapter();
    private final Runnable refresh = this::filter;
    private final ArrayList<Entry> shown = new ArrayList<>();
    private ArrayList<Entry> all;
    private boolean imeVisible;
    private int tab;
    private String query = "";

    CatalogPage(MainActivity activity, boolean picker, boolean night, Bundle state) {
        super(activity);
        host = activity;
        picking = picker;
        dark = night;
        background = night ? 0xff17231f : 0xfff4f0e8;
        thumbnails = new ThumbnailLoader(getResources());
        collections = getResources().getStringArray(R.array.filters);
        filters = new Button[collections.length];
        tab = picking ? 0 : 1;
        if (state != null) {
            tab = state.getInt("tab", tab);
            query = state.getString("query", "");
        }
        heading = createHeading();
        controls = new LinearLayout(host);
        tabs = createFilters();
        search = createSearch();
        footer = picker ? null : createFooter();
        setOrientation(VERTICAL);
        setFocusableInTouchMode(true);
        setBackgroundColor(background);
        addView(heading, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        controls.setOrientation(VERTICAL);
        controls.addView(tabs, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        controls.addView(search, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        addView(controls, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        count = new TextView(host);
        count.setTextSize(12);
        count.setPadding(dp(4), dp(4), 0, dp(4));
        addView(count, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        addView(createGrid(), new LayoutParams(MATCH_PARENT, 0, 1));
        if (footer != null) addView(footer, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        applyInsets(0, 0, 0, 0, false);
        filter();
    }

    void save(Bundle state) {
        state.putInt("tab", tab);
        state.putString("query", query);
    }

    void close() {
        removeCallbacks(refresh);
        thumbnails.close();
    }

    void show(ArrayList<Entry> entries) {
        all = entries;
        filter();
    }

    private void filter() {
        removeCallbacks(refresh);
        for (int i = 0; i < filters.length; i++) filters[i].setSelected(i == tab);
        if (all == null || all.isEmpty()) count.setText(all == null ? R.string.loading : R.string.load_error);
        else {
            shown.clear();
            String term = query.trim().toLowerCase(Locale.ROOT);
            for (Entry entry : all) if (entry.matches(tab, term)) shown.add(entry);
            count.setText(host.getString(R.string.count, shown.size(), collections[tab]));
            adapter.notifyDataSetChanged();
        }
        updateLayout();
    }

    private int dp(float value) { return (int) (value * getResources().getDisplayMetrics().density + .5f); }

    private LinearLayout createHeading() {
        LinearLayout heading = new LinearLayout(host);
        heading.setOrientation(LinearLayout.VERTICAL);
        TextView title = new TextView(host);
        title.setText(R.string.app_name); title.setTextSize(29); title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        heading.addView(title);
        TextView subtitle = new TextView(host);
        subtitle.setText(picking ? R.string.pick : R.string.subtitle);
        subtitle.setTextSize(13); subtitle.setPadding(0, dp(8), 0, dp(12)); heading.addView(subtitle);
        return heading;
    }

    private LinearLayout createFilters() {
        LinearLayout row = new LinearLayout(host);
        ColorStateList tint = new ColorStateList(
                new int[][]{{android.R.attr.state_selected}, {}},
                dark ? new int[]{0xff386951, 0xff293931} : new int[]{0xffb5cfbd, 0xffe5e0d5});
        for (int i = 0; i < collections.length; i++) {
            String label = collections[i];
            Button button = createButton(label);
            button.setTextSize(11);
            final int index = i;
            button.setBackgroundTintList(tint);
            button.setOnClickListener(view -> {
                tab = index;
                filter();
            });
            filters[i] = button;
            row.addView(button, new LinearLayout.LayoutParams(0, WRAP_CONTENT, 1));
        }
        return row;
    }

    private EditText createSearch() {
        EditText search = new EditText(host);
        search.setInputType(InputType.TYPE_CLASS_TEXT);
        search.setSingleLine(true);
        search.setHint(R.string.search);
        search.setFilters(new InputFilter[]{new InputFilter.LengthFilter(128)});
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
                removeCallbacks(refresh);
                postDelayed(refresh, 100);
            }
            public void afterTextChanged(Editable text) {}
        });
        return search;
    }

    private GridView createGrid() {
        GridView grid = new GridView(host);
        grid.setNumColumns(GridView.AUTO_FIT); grid.setColumnWidth(dp(100)); grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);
        grid.setVerticalSpacing(dp(4));
        grid.setRecyclerListener(view -> ((IconTile) view).recycle());
        grid.setAdapter(adapter);
        grid.setOnScrollListener(new AbsListView.OnScrollListener() {
            @Override public void onScrollStateChanged(AbsListView view, int state) {
                boolean resume = thumbnails.flinging && state != SCROLL_STATE_FLING;
                thumbnails.flinging = state == SCROLL_STATE_FLING;
                if (resume) {
                    for (int i = 0; i < grid.getChildCount(); i++) ((IconTile) grid.getChildAt(i)).load();
                }
            }
            @Override public void onScroll(AbsListView view, int first, int visible, int total) {}
        });
        grid.setOnItemClickListener((parent, view, position, id) -> host.select(adapter.getItem(position)));
        return grid;
    }

    private Button createButton(String text) {
        Button button = new Button(host);
        button.setText(text);
        button.setAllCaps(false);
        button.setMinHeight(dp(48));
        button.setMaxLines(2);
        button.setEllipsize(TextUtils.TruncateAt.END);
        button.setPadding(dp(4), dp(8), dp(4), dp(8));
        return button;
    }

    private LinearLayout createFooter() {
        LinearLayout footer = new LinearLayout(host);
        Button apply = createButton(host.getString(R.string.apply));
        apply.setOnClickListener(view -> host.apply());
        Button about = createButton(host.getString(R.string.about));
        about.setOnClickListener(view -> host.about());
        footer.addView(apply, new LayoutParams(0, WRAP_CONTENT, 1));
        footer.addView(about, new LayoutParams(0, WRAP_CONTENT, 1));
        return footer;
    }

    void applyInsets(int left, int top, int right, int bottom, boolean ime) {
        imeVisible = ime;
        setPadding(dp(16) + left, dp(8) + top, dp(16) + right, bottom);
        updateLayout();
    }

    @Override protected void onSizeChanged(int w, int h, int oldWidth, int oldHeight) {
        super.onSizeChanged(w, h, oldWidth, oldHeight);
        post(this::updateLayout);
    }

    private void updateLayout() {
        int width = getWidth() - getPaddingLeft() - getPaddingRight();
        int height = getHeight() - getPaddingTop() - getPaddingBottom();
        if (width <= 0 || height <= 0) return;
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
        boolean needsStatus = shown.isEmpty();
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
    }

    private void setVisibilityIfChanged(View view, int visibility) {
        if (view.getVisibility() != visibility) view.setVisibility(visibility);
    }
    private int wrapHeight(View view, int widthSpec) {
        view.measure(widthSpec, MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED));
        return view.getMeasuredHeight();
    }

    private final class IconTile extends LinearLayout {
        private final ImageView image = new ImageView(host);
        private final TextView label = new TextView(host);
        private Entry entry;
        IconTile() {
            super(CatalogPage.this.host);
            setOrientation(VERTICAL);
            setGravity(Gravity.CENTER_HORIZONTAL);
            setPadding(dp(3), dp(4), dp(3), dp(8));
            image.setScaleType(ImageView.ScaleType.FIT_CENTER);
            addView(image, new LayoutParams(dp(84), dp(84)));
            label.setTextSize(11);
            label.setGravity(Gravity.CENTER);
            label.setLines(2);
            label.setEllipsize(TextUtils.TruncateAt.END);
            addView(label, new LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        }

        void bind(Entry value) {
            entry = value;
            label.setText(value.label());
            setContentDescription(value.label() + " · " + value.id());
            load();
        }
        void load() {
            if (entry != null) thumbnails.bind(image, entry.resource(host));
        }
        void recycle() {
            entry = null;
            thumbnails.clear(image);
        }
    }

    private final class IconAdapter extends BaseAdapter {
        public int getCount() { return shown.size(); }
        public Entry getItem(int position) { return shown.get(position); }
        public long getItemId(int position) { return getItem(position).stableId(); }
        @Override public boolean hasStableIds() { return true; }
        public View getView(int position, View recycled, ViewGroup parent) {
            IconTile tile = recycled == null ? new IconTile() : (IconTile) recycled;
            tile.bind(getItem(position));
            return tile;
        }
    }
}
