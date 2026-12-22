#!/usr/bin/env python3
"""関数の関連図（docs/function-map.html）を、functions.txt などの文章から作る。

どの関数があり、何をして、何を呼ぶかは、Claudeがコードを読んで functions.txt に書く。
このプログラムは、書かれたものがコードにあるかを確かめて図にし、前に反映してから変わったところをGitで調べる。

使い方（プロジェクトのフォルダで）:
  python3 docs/function-map/update.py                    図を作り直し、直すところを出す
  python3 docs/function-map/update.py --changes [場所 …]  前に反映してから変わったファイルと、その差分を出す
  python3 docs/function-map/update.py --done 場所 …       functions.txt に反映し終えたファイルを記録する
  python3 docs/function-map/update.py --find 名前         関数の、呼び出し元と呼び出し先を出す
"""
import argparse
import collections
import copy
import json
import os
import shutil
import sys

from changes import (
    REMOVED, UNREAD, SyncRecord, build_diff, compute_blob_ids, load_shown_ids, save_shown_ids, select_changes,
)
from page import build_page
from project import FUNCTIONS_PATH, MAP_FOLDER, PAGE_PATH, SETTINGS_NAME, Project, ProjectError, is_matching
from read_map import MapReader
from texts import MAX_DESCRIPTION_CHARACTERS, find_discouraged_terms, is_named, parse_flows, parse_terms
from written_map import TOP_LEVEL_NAME, WrittenMap

ENGINE_FOLDER = os.path.dirname(os.path.abspath(__file__))
SCAFFOLD_FOLDER = os.path.join(ENGINE_FOLDER, "scaffold")
SHOWN_COUNT = 15
SHOWN_PATTERN_COUNT = 40
MAX_DIFF_CHARACTERS = 24_000  # 一度に読み切れる長さ。

Problem = collections.namedtuple("Problem", ["path", "text"])  # path は、直すファイルの見出し。どれでもなければ空。


def get_text_path(name):
    return f"{MAP_FOLDER}/{name}"


# --- 図 ---

class FunctionMap:
    """文章とコードを読み、突き合わせたもの。"""

    def __init__(self, project):
        self.project = project
        self.texts = project.load_working_texts()
        if not self.texts:
            raise ProjectError(f"図にするソースが見つかりません。{MAP_FOLDER}/{SETTINGS_NAME} の include と exclude を確かめてください")
        self.written = WrittenMap(project.load_text(FUNCTIONS_PATH))
        self.reader = MapReader(self.written.rows, self.texts)
        self.graph = self.reader.graph
        self.sync = SyncRecord(project)
        self.blob_ids = compute_blob_ids(project, self.texts)
        self.changes = self.sync.find_changes(self.texts, self.blob_ids)

    def save_page(self):
        self.problems = self.find_problems()
        if not self.graph["functions"]:
            return False
        load_text = self.project.load_text
        overview_text = load_text(get_text_path("overview.txt"))
        flows, flow_problems = parse_flows(load_text(get_text_path("flows.txt")), self.graph)
        versions = self.project.find_versions(self.texts)
        page, overview_problems = build_page(self.project, versions, self.build_graphs(versions), self.written.summaries, flows, overview_text)
        self.problems += [Problem("", text) for text in flow_problems + overview_problems + self.find_term_problems(flows, overview_text)]
        return self.project.save_text(PAGE_PATH, page)

    # --- 前の版 ---

    def build_graphs(self, versions):
        """版ごとの図。前の functions.txt にだけある関数も、その版のコードに残っていれば入れる。"""
        rows = merge_rows(self.written.rows, self.project.load_written_history())
        merged = MapReader(rows, self.texts)
        # 今のコードにあるのに functions.txt から外したものは、コードから消えたのではない。
        dropped_functions = merged.functions.keys() - self.reader.functions.keys()
        dropped_links = merged.links.keys() - self.reader.links.keys()
        graphs = []
        for version in versions[:-1]:
            graph = MapReader(rows, self.project.load_commit_texts(version["commit"])).graph
            graph["functions"] = {key: function for key, function in graph["functions"].items() if key not in dropped_functions}
            graph["links"] = [
                link for link in graph["links"]
                if (link[0], link[1]) not in dropped_links and link[0] in graph["functions"] and link[1] in graph["functions"]
            ]
            graphs.append(graph)
        return graphs + [self.graph]

    # --- 直すところ ---

    def find_problems(self):
        problems = [Problem("", text) for text in self.written.problems]
        removed_paths = {path for path in self.written.summaries if path not in self.texts}
        problems += [Problem(path, f"[{path}]: このファイルはない（消えたか、移ったか、図に入れない設定になっている）") for path in sorted(removed_paths)]
        problems += [
            Problem(row.path, f"{row.key}: コードに見つからない（名前を確かめる。コードに名前が出てこないなら、始まりの行の文字列を目印に書く）")
            for row in self.reader.lost_rows if row.path not in removed_paths
        ]
        problems += [Problem(row.path, f"{row.key} > {link.reference}: {reason}") for row, link, reason in self.reader.lost_links]
        for row in self.written.rows.values():
            if len(row.summary) > MAX_DESCRIPTION_CHARACTERS:
                problems.append(Problem(row.path, f"{row.key}: 説明が長い（{len(row.summary)}文字。{MAX_DESCRIPTION_CHARACTERS}文字まで）"))
        problems += [Problem(row.path, f"{row.key}: 説明がない") for row in self.written.rows.values() if not row.summary]
        problems += [Problem(path, f"[{path}]: ファイルの要約がない") for path, summary in self.written.summaries.items() if not summary]
        return problems

    def find_term_problems(self, flows, overview_text):
        texts = [*self.written.summaries.values(), *(row.summary for row in self.written.rows.values())]
        texts += [text for flow in flows for text in (flow["title"], flow["summary"], *(step["caption"] for step in flow["steps"]))]
        texts += [row for row in overview_text.splitlines() if row.startswith(("#", ">"))]
        return find_discouraged_terms(texts, parse_terms(self.project.load_text(get_text_path("terms.txt"))))


def merge_rows(current_rows, history):
    """今の行に、前の functions.txt にだけある関数とつながりを足す。"""
    rows = {key: copy.copy(row) for key, row in current_rows.items()}
    for row in rows.values():
        row.links = list(row.links)
    for text in history:
        for key, row in WrittenMap(text).rows.items():
            known = rows.setdefault(key, row)
            references = {link.reference for link in known.links}
            known.links += [link for link in row.links if link.reference not in references]
    return rows


# --- 報告 ---

def print_group(title, entries, limit=SHOWN_COUNT):
    if not entries:
        return
    print(f"{title}: {len(entries)}件")
    for entry in entries[:limit]:
        print("  " + entry)
    if limit is not None and len(entries) > limit:
        print(f"  ほか{len(entries) - limit}件（--all を付けるとすべて出る）")


def print_report(function_map, limit):
    graph = function_map.graph
    print(f'{len(graph["paths"])}ファイル・{len(graph["functions"])}関数・{len(graph["links"])}本のつながり')
    print_group("要修正", [problem.text for problem in function_map.problems], limit)
    print_unwritten_calls(function_map, None, limit)
    if limit is None:
        print_uncalled_functions(function_map, function_map.texts)
    print_group("図に反映していないファイル（--changes で差分が出る）", [describe_change(change) for change in function_map.changes], limit)


def print_unwritten_calls(function_map, paths, limit):
    calls = [f"{row.path}:{line} {row.qualified_name} > {callee}" for row, line, callee in function_map.reader.find_unwritten_calls(paths)]
    print_group("書き漏らしかもしれない呼び出し（コードで確かめて足す。違えば種類を none にして書く）", calls, limit)


def print_uncalled_functions(function_map, paths):
    """イベントやジョブのように、名前で呼ばれないつながりの書き漏らしは、呼び出し元がないことで気づける。"""
    graph = function_map.graph
    called = {destination for source, destination, *_ in graph["links"] if source != destination}
    names = [
        f'{function["file"]}:{function["line"]} {key.partition("#")[2]}' for key, function in graph["functions"].items()
        if key not in called and function["file"] in paths and function["kind"] != "route" and function["name"] != TOP_LEVEL_NAME
    ]
    print_group("呼び出し元がない関数（動くきっかけがこのプロジェクトの中にあれば、そこからつなぐ）", names, None)


def describe_change(change):
    origin = f"（{change.old_path} から）" if change.old_path and change.old_path != change.path else ""
    return f"{change.status} {change.path}{origin}"


def print_connections(graph, name):
    """「この関数を直すと、どこに影響するか」を、画面を開かずに調べる。"""
    functions = graph["functions"]
    keys = [key for key in functions if is_named(key, name)] or [key for key in functions if name.lower() in key.lower()]
    if not keys:
        print(f"見つかりません: {name}")
        return
    if len(keys) > SHOWN_COUNT:
        print_group("候補が多いので、絞ってください", keys)
        return
    for key in keys:
        print(f'{key}（{functions[key]["line"]}行目）{functions[key]["summary"]}')
        for title, own, other in (("呼び出し元", 1, 0), ("呼び出し先", 0, 1)):
            links = sorted((link for link in graph["links"] if link[own] == key), key=lambda link: (functions[link[0]]["file"], link[3]))
            print(f"  {title}: {len(links)}件")
            for link in links:
                print(f'    {link[other]}  [{link[2]}] {functions[link[0]]["file"]}:{link[3]}')


# --- 変わったところ ---

def print_changes(function_map, patterns):
    """差分を、長くなりすぎない範囲で出す。出したファイルは、中身の番号を残しておく。"""
    changes = select_changes(function_map.changes, patterns)
    if not changes:
        has_match = not patterns or bool(find_unchanged_paths(function_map, patterns))
        print("前に反映してから、変わったファイルはありません。" if has_match else f"図に入れるファイルに合いません: {'、'.join(patterns)}")
        return
    unread = [change.path for change in changes if change.status == UNREAD]
    print_group("まだ読んでいないファイル（全体を読んで書く）", [f"{path}（{len(function_map.texts[path].splitlines())}行）" for path in unread], None)
    print_group("なくなったファイル（見出しごと消し、ほかの行の「> 」からも外す）", [change.path for change in changes if change.status == REMOVED], None)
    remaining, waiting = MAX_DIFF_CHARACTERS, []
    for change in changes:
        if change.status in (UNREAD, REMOVED):
            continue
        rows, lines = build_diff(function_map.project, change, function_map.texts)
        text = "\n".join(rows) if rows is not None else ""
        if rows is not None and len(text) > remaining and remaining < MAX_DIFF_CHARACTERS:
            waiting.append(change.path)
            continue
        print(f"\n== {describe_change(change)}")
        print_touched_functions(function_map, change, lines)
        if rows is None:
            print("前の中身が残っていないので、ファイルの全体を読み直す。")
        elif len(text) > MAX_DIFF_CHARACTERS:
            print("差分が大きいので、ファイルの全体を読み直す。")
        else:
            print(text or "中身は同じ。")
            remaining -= len(text)
    if waiting:
        print()
        print_group("ここまでを反映して --done で記録してから、もう一度 --changes を実行する", waiting, None)
    shown_ids = {change.path: function_map.blob_ids.get(change.path, "") for change in changes if change.path not in waiting}
    save_shown_ids(function_map.project, shown_ids)


def print_touched_functions(function_map, change, lines):
    reader, touched = function_map.reader, set(lines)
    rows = [row for row in function_map.written.rows.values() if row.path in (change.path, change.old_path)]
    names = [row.qualified_name for row in rows if row.key in reader.places and any(number + 1 in touched for number in reader.places[row.key].rows)]
    lost = [row.qualified_name for row in reader.lost_rows if row in rows]
    if names:
        print("中身が変わった関数: " + "、".join(names))
    if lost:
        print("コードに見つからなくなった行: " + "、".join(lost))


def find_unchanged_paths(function_map, patterns):
    """図に入れるファイルのうち、前に反映してから変わっていないもの。"""
    changed_paths = {change.path for change in function_map.changes}
    return [path for path in function_map.texts if path not in changed_paths and any(is_matching(path, pattern) for pattern in patterns)]


def record_done(function_map, patterns):
    """functions.txt に書き終えたファイルだけを記録する。直すところが残っていれば、記録しない。記録したあとで文章を直したファイルは、確かめるだけ。"""
    changes = select_changes(function_map.changes, patterns)
    unchanged_paths = find_unchanged_paths(function_map, patterns)
    unmatched = [
        pattern for pattern in patterns if not select_changes(changes, [pattern]) and not find_unchanged_paths(function_map, [pattern])
    ]
    if unmatched:
        print(f"図に入れるファイルに合いません: {'、'.join(unmatched)}")
    shown_ids, accepted, refused = load_shown_ids(function_map.project), [], []
    problems = collections.defaultdict(list)
    for problem in function_map.find_problems():
        problems[problem.path].append(problem.text)
    for change in changes:
        reasons = problems[""] + problems[change.path] + (problems[change.old_path] if change.old_path != change.path else [])
        if change.status != REMOVED and change.path not in function_map.written.summaries:
            reasons = reasons + [f"[{change.path}]: 見出しがない（図に出す関数がないファイルも、見出しと要約を書く）"]
        if shown_ids and shown_ids.get(change.path) != function_map.blob_ids.get(change.path, ""):
            reasons = reasons + [f"{change.path}: --changes で見たあとに変わっている（もう一度 --changes で見る）"]
        refused += reasons
        if not reasons:
            accepted.append(change)
    print_group("記録しなかったファイルの、直すところ", list(dict.fromkeys(refused)), None)
    rest = list(dict.fromkeys(text for path in unchanged_paths for text in problems[path] if text not in refused))
    print_group("記録してあるファイルの、直すところ", rest, None)
    paths = {path for change in accepted for path in (change.path, change.old_path) if path}
    if paths:
        function_map.sync.save(sorted(paths), function_map.blob_ids)
        function_map.changes = [change for change in function_map.changes if change not in accepted]
    if changes:
        print(f"反映したことを記録しました: {len(accepted)}ファイル（残り {len(function_map.changes)}ファイル）")
    elif unchanged_paths and not rest:
        print(f"すでに記録してあります: {len(unchanged_paths)}ファイル（残り {len(function_map.changes)}ファイル）")
    print_unwritten_calls(function_map, paths.union(unchanged_paths), None)
    if not function_map.changes:
        print_uncalled_functions(function_map, paths.union(unchanged_paths))
    return not refused and not rest and not unmatched


# --- 作り始める ---

def copy_engine(project):
    """プラグインがない人も図を作れるように、仕組みをプロジェクトへ写す。"""
    destination = project.build_path(get_text_path("engine"))
    if os.path.realpath(ENGINE_FOLDER) == destination:
        return
    if os.path.isdir(destination):
        shutil.rmtree(destination)
    shutil.copytree(ENGINE_FOLDER, destination, ignore=shutil.ignore_patterns("__pycache__", ".*"))


def start_map(project):
    """足りないファイルだけを作る。すでにある設定や文章は変えない。"""
    texts = {}
    for name in sorted(os.listdir(SCAFFOLD_FOLDER)):
        with open(os.path.join(SCAFFOLD_FOLDER, name), encoding="utf-8") as source:
            texts[name] = source.read().replace("__NAME__", str(project.settings["name"]))
    texts[SETTINGS_NAME] = json.dumps(project.settings, ensure_ascii=False, indent=2) + "\n"
    for name, text in texts.items():
        if not project.has_file(get_text_path(name)):
            project.save_text(get_text_path(name), text)
    copy_engine(project)


def print_sources(project):
    """図に入れるファイルを決められるように、フォルダと拡張子ごとの数を出す。"""
    included, left_out = collections.Counter(), collections.Counter()
    for path in project.find_listed_paths():
        if path.startswith(MAP_FOLDER + "/"):
            continue
        folder, name = os.path.split(path)
        place = "/".join(folder.split("/")[:2]) + "/" if folder else ""
        counts = included if project.is_included(path) else left_out
        counts[f"{place}*{os.path.splitext(name)[1]}"] += 1
    for title, counts in (("図に入れるファイル", included), ("入れないファイル", left_out)):
        if not counts:
            continue
        print(f"{title}: {sum(counts.values())}件")
        patterns = counts.most_common()
        for pattern, count in patterns[:SHOWN_PATTERN_COUNT]:
            print(f"  {pattern} {count}件")
        if len(patterns) > SHOWN_PATTERN_COUNT:
            print(f"  そのほか {sum(count for _, count in patterns[SHOWN_PATTERN_COUNT:])}件")


# --- 入口 ---

def main(arguments=None, root=None):
    parser = argparse.ArgumentParser(description="関数の関連図を作る", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    if root is None:
        parser.add_argument("project", help="プロジェクトのフォルダ")
        parser.add_argument("--start", action="store_true", help="docs/function-map を作り、仕組みを写す（すでにある文章は変えない）")
    parser.add_argument("--changes", nargs="*", metavar="場所", help="前に反映してから変わったファイルと、その差分を出す")
    parser.add_argument("--done", nargs="+", metavar="場所", help="functions.txt に反映し終えたファイルを記録する")
    parser.add_argument("--find", metavar="名前", help="関数の、呼び出し元と呼び出し先を出す")
    parser.add_argument("--all", action="store_true", help="直すところを省かずに出す")
    options = parser.parse_args(arguments)
    root = root or options.project
    if not os.path.isdir(root):
        raise ProjectError(f"フォルダがありません: {root}")
    project = Project(root)
    if getattr(options, "start", False):
        start_map(project)
        print_sources(project)
        return 0
    if not project.is_mapped():
        raise ProjectError(f"{MAP_FOLDER}/{SETTINGS_NAME} がありません。先に --start で作ってください")
    function_map = FunctionMap(project)
    if options.find:
        print_connections(function_map.graph, options.find)
        return 0
    if options.changes is not None:
        print_changes(function_map, options.changes)
        return 0
    is_recorded = record_done(function_map, options.done) if options.done else True
    has_new_page = function_map.save_page()
    if not options.done:
        print_report(function_map, None if options.all else SHOWN_COUNT)
    if not function_map.graph["functions"]:
        print("functions.txt に関数がまだないので、図は作っていません。")
    else:
        print(f"保存しました: {PAGE_PATH}" if has_new_page else f"変更はありません: {PAGE_PATH}")
    return 0 if is_recorded else 1


def run_command(arguments=None, root=None):
    try:
        sys.exit(main(arguments, root))
    except ProjectError as error:
        sys.exit(f"図を作れません: {error}")


if __name__ == "__main__":
    run_command()
