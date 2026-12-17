package com.project.scrapping999.api;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/**
 * Hedonic time-dummy price index: OLS of log(price) on log(area), categorical quality and location
 * dummies and week dummies. 100·exp(week coefficient) is the price of a constant-quality listing
 * relative to the first week. Bands use classical OLS standard errors (±1.645 SE, about 90%).
 */
final class HedonicIndexCalculator {
    static final int MIN_LEVEL_ROWS = 30;
    static final int MIN_WEEK_ROWS = 10;

    record Observation(LocalDate week, double logPrice, double logArea, List<String> categories) { }

    record WeekIndex(LocalDate week, long listings, double index, double low90, double high90) { }

    record Result(int rows, double r2, List<WeekIndex> weeks) { }

    private HedonicIndexCalculator() { }

    static Result fit(List<Observation> input) {
        Map<LocalDate, Long> weekCounts = new TreeMap<>();
        for (Observation o : input) weekCounts.merge(o.week(), 1L, Long::sum);
        List<LocalDate> weeks = weekCounts.entrySet().stream()
                .filter(e -> e.getValue() >= MIN_WEEK_ROWS).map(Map.Entry::getKey).sorted().toList();
        List<Observation> rows = input.stream().filter(o -> weeks.contains(o.week())).toList();
        if (weeks.size() < 2 || rows.isEmpty()) return new Result(rows.size(), Double.NaN, List.of());

        // Column layout: intercept, logArea, categorical dummies (most frequent level is the base), week dummies.
        int categoryCount = rows.getFirst().categories().size();
        List<Map<String, Integer>> levelColumns = new ArrayList<>();
        List<Map<String, Long>> rawCounts = new ArrayList<>();
        int columns = 2;
        for (int c = 0; c < categoryCount; c++) {
            Map<String, Long> counts = new HashMap<>();
            for (Observation o : rows) counts.merge(pooled(o, c, null), 1L, Long::sum);
            rawCounts.add(counts);
            Map<String, Long> pooledCounts = new HashMap<>();
            for (Observation o : rows) pooledCounts.merge(pooled(o, c, counts), 1L, Long::sum);
            List<String> levels = pooledCounts.entrySet().stream()
                    .sorted(Map.Entry.<String, Long>comparingByValue().reversed().thenComparing(Map.Entry.comparingByKey()))
                    .map(Map.Entry::getKey).toList();
            Map<String, Integer> index = new LinkedHashMap<>();
            for (String level : levels.subList(1, levels.size())) index.put(level, columns++);
            levelColumns.add(index);
        }
        Map<LocalDate, Integer> weekColumns = new LinkedHashMap<>();
        for (LocalDate week : weeks.subList(1, weeks.size())) weekColumns.put(week, columns++);

        double[][] xtx = new double[columns][columns];
        double[] xty = new double[columns];
        int[] active = new int[2 + categoryCount + 1];
        double[] values = new double[active.length];
        for (Observation o : rows) {
            int n = encode(o, levelColumns, rawCounts, weekColumns, active, values);
            for (int a = 0; a < n; a++) {
                xty[active[a]] += values[a] * o.logPrice();
                for (int b = 0; b < n; b++) xtx[active[a]][active[b]] += values[a] * values[b];
            }
        }
        // Small relative ridge: identical dummy columns (e.g. the same rows missing two attributes) stay solvable.
        for (int i = 0; i < columns; i++) xtx[i][i] += 1e-8 * Math.max(1, xtx[i][i]);
        double[][] chol = cholesky(xtx);
        double[] beta = solve(chol, xty);

        double mean = rows.stream().mapToDouble(Observation::logPrice).average().orElse(0);
        double rss = 0, tss = 0;
        for (Observation o : rows) {
            int n = encode(o, levelColumns, rawCounts, weekColumns, active, values);
            double fitted = 0;
            for (int a = 0; a < n; a++) fitted += beta[active[a]] * values[a];
            rss += Math.pow(o.logPrice() - fitted, 2);
            tss += Math.pow(o.logPrice() - mean, 2);
        }
        double sigma2 = rss / Math.max(1, rows.size() - columns);

        List<WeekIndex> result = new ArrayList<>();
        result.add(new WeekIndex(weeks.getFirst(), weekCounts.get(weeks.getFirst()), 100, 100, 100));
        for (Map.Entry<LocalDate, Integer> entry : weekColumns.entrySet()) {
            int j = entry.getValue();
            double[] unit = new double[columns];
            unit[j] = 1;
            double se = Math.sqrt(sigma2 * solve(chol, unit)[j]);
            result.add(new WeekIndex(entry.getKey(), weekCounts.get(entry.getKey()), 100 * Math.exp(beta[j]),
                    100 * Math.exp(beta[j] - 1.645 * se), 100 * Math.exp(beta[j] + 1.645 * se)));
        }
        result.sort(Comparator.comparing(WeekIndex::week));
        return new Result(rows.size(), tss == 0 ? Double.NaN : 1 - rss / tss, result);
    }

    private static String pooled(Observation o, int category, Map<String, Long> counts) {
        String value = o.categories().get(category);
        if (value == null || value.isBlank()) value = "__missing__";
        if (counts != null && counts.getOrDefault(value, 0L) < MIN_LEVEL_ROWS) return "__other__";
        return value;
    }

    private static int encode(Observation o, List<Map<String, Integer>> levelColumns, List<Map<String, Long>> rawCounts,
                              Map<LocalDate, Integer> weekColumns, int[] active, double[] values) {
        int n = 0;
        active[n] = 0; values[n++] = 1;
        active[n] = 1; values[n++] = o.logArea();
        for (int c = 0; c < levelColumns.size(); c++) {
            // Rare levels share "__other__"; the base (most frequent) level has no column.
            Integer column = levelColumns.get(c).get(pooled(o, c, rawCounts.get(c)));
            if (column != null) { active[n] = column; values[n++] = 1; }
        }
        Integer week = weekColumns.get(o.week());
        if (week != null) { active[n] = week; values[n++] = 1; }
        return n;
    }

    private static double[][] cholesky(double[][] a) {
        int n = a.length;
        double[][] l = new double[n][n];
        for (int i = 0; i < n; i++) {
            for (int j = 0; j <= i; j++) {
                double sum = a[i][j];
                for (int k = 0; k < j; k++) sum -= l[i][k] * l[j][k];
                if (i == j) {
                    if (sum <= 0) throw new IllegalStateException("Hedonic design is singular");
                    l[i][i] = Math.sqrt(sum);
                } else {
                    l[i][j] = sum / l[j][j];
                }
            }
        }
        return l;
    }

    private static double[] solve(double[][] l, double[] b) {
        int n = b.length;
        double[] y = new double[n];
        for (int i = 0; i < n; i++) {
            double sum = b[i];
            for (int k = 0; k < i; k++) sum -= l[i][k] * y[k];
            y[i] = sum / l[i][i];
        }
        double[] x = new double[n];
        for (int i = n - 1; i >= 0; i--) {
            double sum = y[i];
            for (int k = i + 1; k < n; k++) sum -= l[k][i] * x[k];
            x[i] = sum / l[i][i];
        }
        return x;
    }
}
