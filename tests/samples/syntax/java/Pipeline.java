package syntax;

import static syntax.Texts.quote;

import java.util.*;
import java.util.function.*;

/** 型の制限や無名クラスなど、読み間違えやすい書き方。 */
public final class Pipeline<I, O extends Comparable<? super O>> implements AutoCloseable {
    private static final Map<String, Integer> COUNTS = new HashMap<>() {{ put("{", 1); }};
    private final Function<? super I, ? extends O> step;
    private final Runnable onClose;

    @SafeVarargs
    Pipeline(Function<? super I, ? extends O> step, Runnable onClose, String... names) {
        this.step = Objects.requireNonNull(step);
        this.onClose = onClose;
    }

    static <T extends Comparable<? super T>> Pipeline<T, T> identity() {
        return new Pipeline<T, T>(value -> value, Pipeline::logClose);
    }

    <R extends Comparable<? super R>> Pipeline<I, R> then(Function<? super O, ? extends R> next) {
        return new Pipeline<>(input -> next.apply(step.apply(input)), () -> { close(); });
    }

    public List<O> run(Collection<? extends I> inputs) throws IllegalStateException {
        List<O> results = new ArrayList<>();
        outer:
        for (I input : inputs) {
            if (isSkipped(input)) continue outer;
            results.add(step.apply(input));
        }
        results.sort(Comparator.naturalOrder());
        return results;
    }

    private boolean isSkipped(I input) {
        return switch (input) {
            case null -> true;
            case String text when text.isBlank() -> {
                count(quote(text));
                yield true;
            }
            case Mode mode -> mode.isIdle();
            default -> false;
        };
    }

    private static void count(String key) { COUNTS.merge(key, 1, Integer::sum); }

    private static void logClose() { System.out.println("""
        { 終了 "引用" }
        """); }

    @Override
    public void close() { onClose.run(); }

    enum Mode {
        IDLE("待機") { @Override boolean isIdle() { return true; } },
        BUSY("実行");

        private final String label;

        Mode(String label) { this.label = label; }

        boolean isIdle() { return false; }
    }

    static class Builder {
        private String name = Texts.EMPTY;

        Builder name(String name) { this.name = name; return this; }

        Pipeline<String, String> build() { return Pipeline.<String>identity().then(text -> quote(text)); }
    }

    public static void main(String[] arguments) {
        try (var pipeline = new Builder().name("a").build()) {
            pipeline.run(List.of("b", " "));
        }
    }
}

interface Texts {
    String EMPTY = "";

    static String quote(String text) { return '"' + text + '"'; }

    default String describe() { return quote(name()); }

    String name();
}
