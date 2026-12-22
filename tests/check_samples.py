"""言語ごとの小さなプロジェクトで、functions.txt に書かれた関数とつながりが、コードの正しい行で見つかるかを確かめる。

使い方: python3 tests/check_samples.py [サンプル名 …]
"""
import os
import sys

TESTS_FOLDER = os.path.dirname(os.path.abspath(__file__))
SAMPLES_FOLDER = os.path.join(TESTS_FOLDER, "samples")
sys.path.insert(0, os.path.join(TESTS_FOLDER, "..", "engine"))

from read_map import MapReader  # noqa: E402
from written_map import WrittenMap  # noqa: E402

NOTE_NAMES = {"functions.txt", "expected.txt"}


def load_text(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as source:
        return source.read()


def load_sources(folder):
    texts = {}
    for place, _, names in os.walk(folder):
        for name in names:
            path = os.path.relpath(os.path.join(place, name), folder).replace(os.sep, "/")
            if path not in NOTE_NAMES:
                texts[path] = load_text(folder, path)
    return texts


def describe_graph(graph):
    rows = {f'{key} | {function["line"]}' for key, function in graph["functions"].items()}
    return rows | {f"{source} -> {destination} | {kind} | {line}" for source, destination, kind, line in graph["links"]}


def main():
    failure_count = 0
    for name in sys.argv[1:] or sorted(os.listdir(SAMPLES_FOLDER)):
        folder = os.path.join(SAMPLES_FOLDER, name)
        written = WrittenMap(load_text(folder, "functions.txt"))
        reader = MapReader(written.rows, load_sources(folder))
        expected = {row for row in load_text(folder, "expected.txt").splitlines() if not row.startswith("#")}
        found = describe_graph(reader.graph)
        lost = [row.key for row in reader.lost_rows] + [f"{row.key} > {link.reference}: {reason}" for row, link, reason in reader.lost_links]
        differences = [f"  漏れ {row}" for row in sorted(expected - found)] + [f"  違い {row}" for row in sorted(found - expected)]
        differences += [f"  見つからない {text}" for text in lost + written.problems]
        print(f'{name}: 関数{len(reader.functions)} つながり{len(reader.graph["links"])} ' + ("合格" if not differences else "失敗"))
        print("\n".join(differences), end="\n" if differences else "")
        failure_count += bool(differences)
    print(f"失敗 {failure_count}件" if failure_count else "すべて合格")
    return 1 if failure_count else 0


if __name__ == "__main__":
    sys.exit(main())
