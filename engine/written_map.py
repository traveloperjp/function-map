"""functions.txt（Claudeが書く、関数・説明・つながりの一覧）を読む。書き換えはしない。"""
import re

FUNCTION_KINDS = {"function", "view", "route", "property"}
LINK_KINDS = {"call", "show", "press", "event", "request", "navigate", "notify", "register", "impl", "none"}
IGNORED_LINK_KIND = "none"
FILE_HEADING = re.compile(r"\[(?P<path>.+?)\](?:\s+(?P<summary>.*))?$")  # Next.jsの「[id]」のように、パスにも「]」がある。
TOP_LEVEL_NAME = "トップレベル"


class LinkRow:
    def __init__(self, reference, kind="", hint=""):
        self.reference, self.kind, self.hint = reference, kind or "call", hint


class FunctionRow:
    def __init__(self, path, owner, name, summary="", kind="", hint=""):
        self.path, self.owner, self.name = path, owner, name
        self.summary, self.kind, self.hint = summary, kind or "function", hint
        self.links = []

    @property
    def qualified_name(self):
        return f"{self.owner}.{self.name}" if self.owner else self.name

    @property
    def key(self):
        return f"{self.path}#{self.qualified_name}"

    @property
    def searched_name(self):
        """コードの中から探す名前。引数の部分は省く。"""
        return self.name if self.kind == "route" else re.sub(r"(?<=.)\(.*", "", self.name)

    @property
    def is_whole_file(self):
        """関数の外に書かれたコードを、1つにまとめた行。"""
        return self.name == TOP_LEVEL_NAME


def split_row(row, count):
    parts = [part.strip() for part in row.split("|", count - 1)]
    return parts + [""] * (count - len(parts))


def split_name(reference, owner):
    """「型.関数」を分ける。「.関数」は、前の行と同じ型。URLを名前にしたルートは分けない。"""
    head, bracket, arguments = reference.partition("(")
    if "/" in head or " " in head:
        return "", reference
    written_owner, dot, name = head.rpartition(".")
    return written_owner if written_owner or not dot else owner, name + bracket + arguments


class WrittenMap:
    """summaries はファイルの要約、rows は関数の行。書き方の間違いは problems に入れる。"""

    def __init__(self, text=""):
        self.summaries, self.rows, self.problems = {}, {}, []
        path, owner, current = "", "", None
        for number, row in enumerate(text.splitlines(), start=1):
            written = row.strip()
            if not written or written == "#" or written.startswith(("# ", "## ")):
                continue
            place = f"functions.txt の{number}行目"
            if written.startswith("["):
                heading = FILE_HEADING.match(written)
                path, summary = (heading["path"], heading["summary"] or "") if heading else (written[1:], "")
                owner, current = "", None
                if not heading or path in self.summaries:
                    self.problems.append(f"{place}: {'同じファイルが2回ある' if heading else '「]」がない'}: {written}")
                self.summaries[path] = summary.strip()
            elif not path:
                self.problems.append(f"{place}: [ファイル] より前に書かれている: {written}")
            elif written.startswith(">"):
                reference, kind, hint = split_row(written[1:], 3)
                if not current:
                    self.problems.append(f"{place}: 呼ぶ側の関数がない: {written}")
                elif kind and kind not in LINK_KINDS:
                    self.problems.append(f"{place}: つながりの種類が違う: {kind}")
                else:
                    current.links.append(LinkRow(reference, kind, hint))
            else:
                reference, summary, kind, hint = split_row(written, 4)
                owner, name = split_name(reference, owner)
                current = FunctionRow(path, owner, name, summary, kind, hint)
                if kind and kind not in FUNCTION_KINDS:
                    self.problems.append(f"{place}: 関数の種類が違う（説明の中に「|」は書けない）: {kind}")
                elif current.key in self.rows:
                    self.problems.append(f"{place}: 同じ関数が2回ある（引数が違うなら「{name.split('(')[0]}(引数)」のように分ける）: {current.qualified_name}")
                else:
                    self.rows[current.key] = current
