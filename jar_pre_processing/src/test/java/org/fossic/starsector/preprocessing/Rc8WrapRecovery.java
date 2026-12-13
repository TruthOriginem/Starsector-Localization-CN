package org.fossic.starsector.preprocessing;

/** Test-only retry: change search strings, never renderer text, masks or caller arguments. */
record Rc8WrapRecovery(String[] arguments, String expected) {
    /** Project native slots across soft breaks. A break can also consume ASCII spaces. */
    private static String project(String original, String before, String wrapped) {
        if (original.length() != before.length() || original.contains("\n") || original.contains("\r"))
            return null;
        StringBuilder result = new StringBuilder();
        int i = 0, j = 0;
        while (i < original.length() || j < wrapped.length()) {
            int left = i, right = j;
            while (i < original.length() && original.charAt(i) == ' ') i++;
            int breaks = 0;
            while (j < wrapped.length()) {
                char ch = wrapped.charAt(j);
                if (ch == '\n') breaks++;
                else if (ch != ' ') break;
                j++;
            }
            int spaces = j - right - breaks;
            if (breaks > 1 || spaces > i - left || (breaks == 0 && spaces != i - left)) return null;
            // Only gaps inside a single original highlight belong to that slot.
            char slot = left > 0 && i < before.length() && before.charAt(left - 1) == before.charAt(i)
                    ? before.charAt(i) : '.';
            result.append(String.valueOf(slot).repeat(j - right));
            if (i == original.length() || j == wrapped.length())
                return i == original.length() && j == wrapped.length() ? result.toString() : null;
            if (original.charAt(i) != wrapped.charAt(j)
                    || (breaks != 0 && Character.isLowSurrogate(original.charAt(i)))) return null;
            result.append(before.charAt(i++));
            j++;
        }
        return result.toString();
    }

    static Rc8WrapRecovery plan(String original, String before, String wrapped, String after, String[] values) {
        if (wrapped.length() != after.length() || !wrapped.contains("\n") || values.length > 5) return null;
        String expected = project(original, before, wrapped);
        if (expected == null || expected.equals(after)) return null;
        String[] retry = values.clone();
        StringBuilder retained = new StringBuilder(expected);
        char slot = '0';
        boolean changed = false;
        for (int n = 0; n < values.length; n++) {
            String value = values[n];
            if (value == null || value.isEmpty()) continue;
            int start = before.indexOf(slot), end = before.lastIndexOf(slot) + 1;
            if (start < 0 || !value.equals(value.strip()) || !original.substring(start, end).equals(value)
                    || !before.substring(start, end).equals(String.valueOf(slot).repeat(value.length()))) return null;
            int from = expected.indexOf(slot), to = expected.lastIndexOf(slot) + 1;
            if (from < 0) return null;
            if (!expected.regionMatches(from, after, from, to - from)) {
                // The entire slot must have disappeared. No partial or shifted matches.
                String fragment = wrapped.substring(from, to);
                if (!fragment.contains("\n") || fragment.length() <= value.length()) return null;
                retry[n] = fragment.replace('\n', ' ');
                retained.replace(from, to, ".".repeat(to - from));
                changed = true;
            }
            slot++;
        }
        for (int i = 0; i < before.length(); i++) {
            char c = before.charAt(i);
            if (c != '.' && (c < '0' || c >= slot)) return null;
        }
        return changed && retained.toString().equals(after) ? new Rc8WrapRecovery(retry, expected) : null;
    }
}
