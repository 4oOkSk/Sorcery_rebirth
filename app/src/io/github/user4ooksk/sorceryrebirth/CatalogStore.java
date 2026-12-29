/* Copyright 2026 4oOkSk. SPDX-License-Identifier: GPL-2.0-only */
package io.github.user4ooksk.sorceryrebirth;

import android.content.Context;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Locale;

/** Keep one TSV buffer; decode fields and resolve drawables only when needed. */
final class CatalogStore {
    static final class Entry {
        private final byte[] data;
        private final int start, label, region, packages, collection;
        private String id, title, searchable;
        private int drawable = -1;

        Entry(byte[] data, int start, int label, int region, int packages, int collection) {
            this.data = data;
            this.start = start;
            this.label = label;
            this.region = region;
            this.packages = packages;
            this.collection = collection;
        }

        long stableId() { return start; }
        private String field(int first, int next) {
            return new String(data, first, next - first - 1, StandardCharsets.UTF_8);
        }
        String label() {
            if (title == null) title = field(label, region);
            return title;
        }
        String packages() { return field(packages, collection); }
        String id() {
            if (id == null) id = field(start, label);
            return id;
        }
        int resource(Context context) {
            if (drawable < 0) drawable = context.getResources().getIdentifier(id(), "drawable", context.getPackageName());
            return drawable;
        }
        boolean matches(int tab, String query) {
            // ASCII prefixes uniquely identify the validated collection and region enums.
            if (tab == 1 && data[collection] != 'r') return false;
            if (tab == 2 && data[region] != 'C') return false;
            if (tab == 3 && data[region] != 'J') return false;
            if (tab == 4 && data[collection] != 'o') return false;
            if (query.isEmpty()) return true;
            if (searchable == null) searchable = (label() + " " + id() + " " + packages()).toLowerCase(Locale.ROOT);
            return searchable.contains(query);
        }
    }

    static ArrayList<Entry> loadCatalog(InputStream stream) throws IOException {
        byte[] bytes = new byte[stream.available()]; // AssetInputStream reports the remaining asset size.
        int offset = 0;
        while (offset < bytes.length) {
            int length = stream.read(bytes, offset, bytes.length - offset);
            if (length <= 0) throw new IOException("Truncated catalog");
            offset += length;
        }
        ArrayList<Entry> entries = new ArrayList<>(2400);
        int[] columns = new int[5];
        int col = 0;
        for (int i = 0; i < bytes.length; i++) {
            if (bytes[i] == '\t') {
                if (++col == columns.length) throw new IOException("Extra column");
                columns[col] = i + 1;
            } else if (bytes[i] == '\n') {
                if (col != 4 || columns[col] >= i) throw new IOException("Invalid row");
                entries.add(new Entry(bytes, columns[0], columns[1], columns[2], columns[3], columns[4]));
                col = 0;
                columns[0] = i + 1;
            }
        }
        if (columns[0] != bytes.length) throw new IOException("Missing row terminator");
        return entries;
    }
}
