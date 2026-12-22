"""流れと用語など、人が読む文章を読み、図の関数と結びつける。"""
import collections
import re

MAX_DESCRIPTION_CHARACTERS = 45


# --- 関数の指定 ---

def is_named(key, name):
    """「型.関数」「関数」「パス#型.関数」のどれか。引数の部分は省ける。"""
    path, _, qualified = key.partition("#")
    if "#" in name:
        written_path, _, name = name.partition("#")
        if path != written_path and not path.endswith("/" + written_path):
            return False
    return name in (qualified, re.sub(r"\(.*", "", qualified))


def find_key(name, functions, candidates=None):
    """指定に合う関数と、見つからない理由。"""
    keys = [key for key in (functions if candidates is None else candidates) if is_named(key, name)]
    exact = [key for key in keys if key.split("#", 1)[1] == name.split("#")[-1]]
    keys = exact if len(exact) == 1 else keys
    if len(keys) == 1:
        return keys[0], ""
    if keys:
        return None, "ひとつに決まらない（「パス#関数」と書くと決まる）"
    return None, "functions.txt にない" if candidates is None else "functions.txt にないか、上の関数からのつながりがない"


class KeyIndex:
    """たくさんの指定を続けて探すときの索引。答えは find_key と同じ。"""

    def __init__(self, functions):
        self.keys_by_name = collections.defaultdict(list)
        for key in functions:
            qualified_name = key.partition("#")[2]
            for name in {qualified_name, re.sub(r"\(.*", "", qualified_name)}:
                self.keys_by_name[name].append(key)

    def find_key(self, name, path=None):
        keys = self.keys_by_name.get(name.rpartition("#")[2], ())
        return find_key(name, None, [key for key in keys if path is None or key.startswith(path + "#")])[0]


# --- 流れ ---

def parse_flows(text, graph):
    """「# id | 題 | 要約」と、字下げで呼び出しの深さを表した手順。説明を省くと、関数の説明を使う。"""
    functions = graph["functions"]
    links = {(source, destination): kind for source, destination, kind, _ in graph["links"]}
    callees = collections.defaultdict(list)
    for source, destination in links:
        callees[source].append(destination)
    flows, problems, ancestors, skipped_depth = [], [], [], None
    for row in text.splitlines():
        if not row.strip() or row.startswith("##"):
            continue
        if row.startswith("# "):
            parts = [part.strip() for part in row[2:].split("|")] + ["", ""]
            flows.append({"id": parts[0], "title": parts[1] or parts[0], "summary": parts[2], "steps": []})
            ancestors, skipped_depth = [], None
            continue
        if not flows:
            problems.append(f"流れの見出し（# id | 題 | 要約）の前に手順があります: {row.strip()}")
            continue
        depth = (len(row) - len(row.lstrip())) // 2
        # 表示できない手順の先は、親が決まらないので調べられない。
        if skipped_depth is not None and depth > skipped_depth:
            continue
        skipped_depth = None
        reference, _, caption = [part.strip() for part in row.partition(" |")]
        title = flows[-1]["title"]
        if depth > len(ancestors):
            problems.append(f"流れ「{title}」の {reference}: 字下げが深すぎる")
            skipped_depth = depth
            continue
        parent = ancestors[depth - 1] if depth else None
        key, reason = find_key(reference, functions, callees[parent] if parent else None)
        if not key:
            problems.append(f"流れ「{title}」の {reference}: {reason}")
            skipped_depth = depth
            continue
        ancestors = ancestors[:depth] + [key]
        flows[-1]["steps"].append({"key": key, "depth": depth, "kind": links.get((parent, key), "start"), "caption": caption or functions[key]["summary"]})
    return [flow for flow in flows if flow["steps"]], problems


# --- 言葉 ---

def parse_terms(text):
    rows = [row.split("|") for row in text.splitlines() if "|" in row and not row.startswith("#")]
    return [(row[0].strip(), row[1].strip()) for row in rows]


def find_discouraged_terms(texts, terms):
    return sorted({
        f"「{term}」は「{replacement}」に: {text}"
        for text in texts for term, replacement in terms if term in text
    })
