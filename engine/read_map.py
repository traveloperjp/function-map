"""functions.txt に書かれた関数とつながりを、ある版のコードと突き合わせて、図のもとになる形にする。

コードに見つからないものは図に入れない。書き漏らしていそうな呼び出しは、知らせるだけにする。
"""
import collections
import functools
import re

from source_text import COMMENT_ROW, read_source
from texts import KeyIndex
from written_map import IGNORED_LINK_KIND, TOP_LEVEL_NAME, FunctionRow

CALLED_NAME = re.compile(r"(?P<before>(?:this|self|Self)(?:\.|->|\?\.)|\$this->|[.>:]?)(?<![\w$])(?P<name>[^\W\d][\w$]*[?!]?)(?:<[^<>()]*>)?\(|<(?P<component>[A-Z]\w*)(?=[\s/>])")
# 型の名前で呼ばれる関数。
CONSTRUCTOR_NAMES = {"initialize", "new", "init", "constructor", "__init__", "__construct", "createState", "build", "body", "invoke", "__invoke", "render", "call"}


class Place:
    """1つの関数がコードの中で占める行。rows は、中に書かれた別の関数の行を除いたもの。"""

    def __init__(self, line, rows, declaring_rows):
        self.line, self.rows, self.declaring_rows = line, rows, declaring_rows


@functools.lru_cache(maxsize=16384)
def find_places(text, signature):
    """関数の行ごとの Place。見つからなければ None。signature は (型, 名前, 目印, 種類, ファイル全体か) の並び。"""
    source = read_source(text)
    alike = collections.defaultdict(list)
    for number, (owner, name, hint, _, is_whole_file) in enumerate(signature):
        if not is_whole_file:
            alike[(owner, name, hint)].append(number)
    ranges = {}
    for (owner, name, hint), numbers in alike.items():
        starts = source.find_declarations(name, owner, hint)
        if len(numbers) == 1:
            groups = [starts]
        else:
            # 引数だけが違う関数を分けて書いたときは、書いた順にコードの順を当てる。
            groups = [[start] for start in starts] if len(starts) == len(numbers) and not hint else [[] for _ in numbers]
        for number, group in zip(numbers, groups):
            ranges[number] = [(start, source.find_end(start, name)) for start in group]
    if len(signature) == 1:
        owner, name, hint, kind, _ = signature[0]
        if kind == "view" and hint and ranges[0] and not source.find_declarations(name, owner):
            # テンプレートのように、1つの画面だけのファイル。目印は始まりの行だけに使い、範囲はファイル全体にする。
            ranges[0] = [(ranges[0][0][0], len(source.rows))]
    covering = [span for spans in ranges.values() for span in spans]
    places = []
    for number, (_, _, _, kind, is_whole_file) in enumerate(signature):
        spans = ranges.get(number)
        if not spans and (is_whole_file or kind == "view"):
            spans = [(0, len(source.rows))]
        if not spans:
            places.append(None)
            continue
        rows = []
        for start, end in spans:
            inner = {row for other in covering if other not in spans and start <= other[0] and other[1] <= end for row in range(*other)}
            rows += [row for row in range(start, end) if row not in inner]
        places.append(Place(spans[0][0] + 1, rows, {start for start, _ in spans}))
    return places


class MapReader:
    """1つの版の図を作る。"""

    def __init__(self, rows, texts):
        self.written_rows, self.texts = rows, texts
        self.functions, self.places, self.links = {}, {}, {}
        self.lost_rows, self.lost_links = [], []
        self.place_functions()
        self.index = KeyIndex(self.functions)
        self.connect_functions()

    @property
    def graph(self):
        paths = {row.path for row in self.written_rows.values() if row.path in self.texts}
        return {
            "paths": sorted(paths), "functions": self.functions,
            "links": [
                [source, destination, kind, line] for (source, destination), (kind, line) in self.links.items()
                if kind != IGNORED_LINK_KIND and source != destination  # 自分を呼ぶ関数の線は、図では意味が伝わらない。
            ],
        }

    def place_functions(self):
        rows_by_path = collections.defaultdict(list)
        for row in self.written_rows.values():
            rows_by_path[row.path].append(row)
        for path, rows in rows_by_path.items():
            signature = tuple((row.owner, row.searched_name, row.hint, row.kind, row.is_whole_file) for row in rows)
            places = find_places(self.texts[path], signature) if path in self.texts else [None] * len(rows)
            for row, place in zip(rows, places):
                if not place:
                    self.lost_rows.append(row)
                    continue
                self.places[row.key] = place
                self.functions[row.key] = {
                    "file": path, "owner": row.owner, "name": row.name, "kind": row.kind, "line": place.line, "summary": row.summary,
                    "fingerprint": read_source(self.texts[path]).build_fingerprint(place.rows),
                }

    def connect_functions(self):
        for row in self.written_rows.values():
            if row.key not in self.functions:
                continue
            for link in row.links:
                callee = self.find_callee(row, link.reference)
                line = self.find_call_line(row, link, callee) if callee else None
                if line or callee and link.kind == IGNORED_LINK_KIND:
                    self.links[(row.key, callee)] = (link.kind, line)
                else:
                    self.lost_links.append((row, link, "相手の関数がないか、1つに決まらない" if not callee else "この関数の中に、その名前か目印がない"))

    def find_callee(self, row, reference):
        if reference.startswith("."):
            # 同じ型の関数か、この関数の中で定義した関数。
            names = [f"{row.owner}{reference}" if row.owner else reference[1:], f"{row.qualified_name}{reference}"]
            return next((f"{row.path}#{name}" for name in names if f"{row.path}#{name}" in self.functions), None)
        return self.index.find_key(reference) or self.index.find_key(reference, row.path)

    def find_call_line(self, row, link, callee):
        """書かれたつながりの証拠になる行。目印は、関数の中になければファイル全体から探す。"""
        source, place = read_source(self.texts[row.path]), self.places[row.key]
        if link.hint:
            candidates = [*place.rows, *range(len(source.rows))]
            return next((number + 1 for number in candidates if link.hint in source.rows[number]), None)
        if link.kind == "impl":
            return place.line
        callee_row = self.written_rows[callee]
        words = [callee_row.searched_name.rpartition("/")[2]]
        if callee_row.kind == "view" or words[0] in CONSTRUCTOR_NAMES or words[0] == callee_row.owner:
            words.append(callee_row.owner.rpartition(".")[2])
        rows = place.rows if words[0] != row.searched_name else [number for number in place.rows if number not in place.declaring_rows]
        found = source.find_word(words, rows)
        if found is None and len(rows) != len(place.rows):
            # 自分と同じ名前の関数を、宣言と同じ行で呼んでいることがある。
            found = next((number for number in sorted(place.declaring_rows) if len(re.findall(rf"(?<![\w$]){re.escape(words[0])}(?![\w$])", source.rows[number])) > 1), None)
        return None if found is None else found + 1

    def find_unwritten_calls(self, paths=None):
        """functions.txt にある関数の名前が、呼び出しの形で出てくるのに、つながりに書かれていないところ。"""
        keys_by_name = collections.defaultdict(list)
        for key, row in self.written_rows.items():
            if key in self.functions and row.kind != "route":
                keys_by_name[row.searched_name].append(key)
        calls = []
        for row, place in [*((self.written_rows[key], place) for key, place in self.places.items()), *self.find_loose_places()]:
            key = row.key
            if paths is not None and row.path not in paths:
                continue
            source, seen = read_source(self.texts[row.path]), set()
            for number in place.rows:
                text = source.rows[number]
                if COMMENT_ROW.match(text):
                    continue
                for found in CALLED_NAME.finditer(text):
                    name = found["name"] or found["component"]
                    if name in seen or number in place.declaring_rows and name == row.searched_name:
                        continue
                    callee = self.choose_callee(row, name, found["before"] or "", keys_by_name.get(name, ()))
                    if callee and callee != key and (key, callee) not in self.links and not source.is_declaring(number, name):
                        seen.add(name)
                        calls.append((row, number + 1, callee))
        return calls

    def find_loose_places(self):
        """「トップレベル」の行がないファイルの、どの関数にも入っていないところ。"""
        covered = collections.defaultdict(set)
        for key, place in self.places.items():
            covered[self.written_rows[key].path].update(place.rows)
        for path, rows in covered.items():
            row = FunctionRow(path, "", TOP_LEVEL_NAME)
            if row.key not in self.written_rows:
                yield row, Place(1, [number for number in range(len(read_source(self.texts[path]).rows)) if number not in rows], set())

    def choose_callee(self, row, name, before, keys):
        """1つに決まるときだけ返す。決まらない名前は、間違った知らせになりやすい。"""
        owned = [key for key in keys if key.startswith(f"{row.path}#") and self.written_rows[key].owner == row.owner]
        if len(before) > 1 or not before:
            local = owned or [key for key in keys if key.startswith(f"{row.path}#") and not self.written_rows[key].owner]
            if len(local) == 1:
                return local[0]
        if len(keys) != 1:
            return None
        # 「.add(」のようなありふれた名前は、相手の型が呼ぶ側のファイルに出てこなければ、別のものとみなす。
        owner = self.written_rows[keys[0]].owner.rpartition(".")[2]
        is_related = not before.endswith((".", ">")) or not owner or owner.lower() in self.texts[row.path].lower()
        return keys[0] if is_related else None
