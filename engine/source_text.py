"""1つのファイルの文字から、書かれた関数や呼び出しの場所を探す。

言語ごとの文法は扱わない。どの関数があるかは functions.txt に書かれているので、ここでは、
その名前がどこにあるかだけを調べる。決めきれないときは None を返し、書いた人に目印を求める。
"""
import functools
import hashlib
import re

# 多くの言語で、宣言の名前の前に置かれる言葉。
DECLARING_WORDS = """
    abstract actor async class component const constructor def defmacro defmacrop defmodule defn defp define defun enum event extension
    fn final fun func function functor get impl init inline interface internal lateinit lazy let local macro method mixin module modifier
    mutating object open operator override partial private procedure proc protected protocol pub public record sealed set static struct sub
    subroutine suspend task test trait type typealias union unsafe val var virtual void
""".split()
# 名前の前にあれば、宣言ではなく使っている側だと分かる言葉。
USING_WORDS = "return await yield throw new raise else case in and or not if while when unless until do then print echo include require import from use using goto".split()

DECLARED_BY_WORD = re.compile(rf"(?:^|[\s(@]){'(?:' + '|'.join(DECLARING_WORDS) + ')'}\b[-*]?(?:<[^<>]*>)?(?:\s*\([^()]*\))?[^=;(){{}}\"']*$", re.I)
TYPE_ONLY = re.compile(r"[\w\s:<>\[\],.*&?~@^]*[\w>\]*&?~:]?\s*[*&]*")
ASSIGNED = re.compile(r"\s*(?:<[^<>()]*>)?\s*(?::(?!:)|:=|<-|=(?![=~]))|\s*::\s")
COMMENT_ROW = re.compile(r"\s*(?://|/\*|\*(?:\s|/|$)|#(?:\s|$)|--(?:\s|$)|;;|%%|<!--)")
CLOSING_ROW = re.compile(r"\s*(?:[)\]}>{]|end\b|fi\b|done\b|esac\b|begin\b|then\b|where\b|else\b|elsif\b|elif\b|except\b|catch\b|finally\b|rescue\b|ensure\b)")


def build_word_pattern(word):
    """「?」「!」「-」が付く名前も、1つの言葉として探す。"""
    before = r"(?<![\w$])" if re.match(r"[\w$]", word) else ""
    after = r"(?![\w$?!]|-\w)" if re.search(r"[\w$]$", word) else ""
    return re.compile(before + re.escape(word) + after)


@functools.lru_cache(maxsize=65536)
def get_word_pattern(word):
    return build_word_pattern(word)


def measure_indent(row):
    return len(row.expandtabs(4)) - len(row.expandtabs(4).lstrip())


@functools.lru_cache(maxsize=16384)
def read_source(text):
    return SourceText(text)


class SourceText:
    def __init__(self, text):
        self.text = text
        self.rows = text.splitlines()
        self.indents = [measure_indent(row) if row.strip() else None for row in self.rows]

    # --- 関数の場所 ---

    def find_declarations(self, name, owner="", hint=""):
        """関数が始まる行の番号（0から）。引数だけが違う同じ名前の関数があれば、すべて返す。"""
        if hint:
            return [number for number, row in enumerate(self.rows) if hint in row][:1]
        ranks = {}
        pattern = get_word_pattern(name)
        for number, row in enumerate(self.rows):
            if name in row and not COMMENT_ROW.match(row):
                rank = max((self.rank_declaration(number, found) for found in pattern.finditer(row)), default=0)
                if rank:
                    ranks[number] = rank
        if not ranks:
            return []
        if owner:
            closeness = {number: self.measure_ownership(number, owner) for number in ranks}
            ranks = {number: rank for number, rank in ranks.items() if closeness[number] == max(closeness.values())}
        else:
            shallowest = min(self.indents[number] for number in ranks)
            ranks = {number: rank for number, rank in ranks.items() if self.indents[number] == shallowest}
        best = max(ranks.values())
        return [number for number, rank in ranks.items() if rank == best]

    def is_declaring(self, number, name):
        """前方宣言のように、呼び出しと似た形で名前を宣言している行か。"""
        found = get_word_pattern(name).search(self.rows[number])
        return bool(found and self.rank_declaration(number, found) and "=" not in self.rows[number][:found.start()])

    def rank_declaration(self, number, found):
        """宣言らしさ。3 は宣言の言葉がある、2 は型と引数の形、1 は名前へ代入する形、0 は宣言ではない。"""
        row = self.rows[number]
        before, after = row[:found.start()], row[found.end():]
        ending = self.find_header_ending(number, found.end()) if re.match(r"\s*(?:<[^()]*>)?\s*\(", after) else None
        if DECLARED_BY_WORD.search(before):
            return 1 if ending == "" and row.rstrip().endswith(";") else 3
        words = before.split()
        if any(word in USING_WORDS for word in words) or not TYPE_ONLY.fullmatch(before) or before.endswith("."):
            return 1 if ASSIGNED.match(after) and re.fullmatch(r"\s*(?:[\w$]+\.)+", before) else 0
        if ending:
            return 2
        if ending == "" and not before.endswith((".", "->", "::")) and (words or any(re.search(r"\b(?:interface|protocol|trait)\b", self.rows[outer]) for outer in self.find_outer_rows(number))):
            return 1
        return 1 if ASSIGNED.match(after) or not before and re.match(r"(?:\s+[\w\[(][^=]*)?\s*[=|]", after) else 0

    def find_header_ending(self, number, position):
        """引数の括弧を閉じたあとに中身が続けば、その始まりの文字。宣言だけなら空文字、どちらでもなければ None。"""
        depth = 0
        for offset, row in enumerate(self.rows[number:number + 30]):
            for place, letter in enumerate(row[position if offset == 0 else 0:], position if offset == 0 else 0):
                if letter in "([":
                    depth += 1
                elif letter in ")]":
                    depth -= 1
                    if depth == 0 and letter == ")":
                        rest = row[place + 1:].strip()
                        following = next((text.strip() for text in self.rows[number + offset + 1:number + offset + 4] if text.strip()), "")
                        if re.match(r"(?:\{|:|=(?!=)|->|throws\b.*\{|const\b|noexcept\b|override\b|where\b|[\w<>\[\]?:\s,.]+\{)", rest):
                            return rest
                        if not rest and following.startswith(("{", ":", "throws")):
                            return following
                        return "" if not rest or rest == ";" or re.fullmatch(r"[\w\s<>\[\](),.*?:]+;?", rest) else None
        return None

    def measure_ownership(self, number, owner):
        """2 は、その型の中にある。1 は、型の名前が継承元などとして出てくる。0 は、出てこない。"""
        pattern = get_word_pattern(owner.rpartition(".")[2])
        closeness = 1 if pattern.search(self.rows[number]) else 0
        for outer in self.find_outer_rows(number):
            found = pattern.search(self.rows[outer])
            if found:
                before = self.rows[outer][:found.start()]
                return max(closeness, 1 if re.search(r"[:(]|\b(?:extends|implements|with)\b", before) or re.match(r"\s+for\s", self.rows[outer][found.end():]) else 2)
        return closeness

    def find_outer_rows(self, number):
        indent = self.indents[number]
        for outer in range(number - 1, -1, -1):
            if indent == 0:
                return
            if self.indents[outer] is not None and self.indents[outer] < indent and not CLOSING_ROW.match(self.rows[outer]):
                indent = self.indents[outer]
                yield outer

    def find_end(self, start, name):
        """関数が終わる次の行の番号。字下げが戻ったところまで。同じ名前で始まる式が続く書き方（Haskellなど）は、続きとみなす。"""
        base = self.indents[start]
        for number in range(start + 1, len(self.rows)):
            row = self.rows[number]
            if self.indents[number] is None or self.indents[number] > base:
                continue
            if self.indents[number] < base:
                return number
            if not CLOSING_ROW.match(row) and row.split("(")[0].split()[:1] != [name]:
                return number
        return len(self.rows)

    # --- 呼び出しの場所 ---

    def find_word(self, words, rows):
        """言葉のどれかが、行の中に言葉として出てくる、最初の行。"""
        patterns = [(word, get_word_pattern(word)) for word in words if word]
        for number in rows:
            if any(word in self.rows[number] and pattern.search(self.rows[number]) for word, pattern in patterns):
                return number
        return None

    def build_fingerprint(self, rows):
        """空白とコメントだけの行を除いた、中身の指紋。"""
        pieces = ["".join(self.rows[number].split()) for number in rows if self.indents[number] is not None and not COMMENT_ROW.match(self.rows[number])]
        return hashlib.sha1("\n".join(pieces).encode("utf-8", "replace")).hexdigest()[:12]
