"""図のページ（1つのHTMLファイル）を組み立てる。"""
import collections
import html
import json
import os
import re
import urllib.parse

from overview import assign_paths, draft_boxes, draw_overview, parse_overview

ENGINE_FOLDER = os.path.dirname(os.path.abspath(__file__))


def load_asset(name):
    with open(os.path.join(ENGINE_FOLDER, name), encoding="utf-8") as source:
        return source.read()


# --- 版どうしの差分 ---

def merge_graphs(graphs):
    """すべての版の関数とつながりを、ひとつの番号でまとめる。中身は新しい版を優先する。"""
    functions, links = {}, {}
    for graph in graphs:
        functions.update(graph["functions"])
        links.update({(source, destination): [kind, line] for source, destination, kind, line in graph["links"]})
    return functions, links


def compare_graphs(previous, current, function_ids, link_ids):
    before, after = previous["functions"], current["functions"]
    links_before = {(link[0], link[1]) for link in previous["links"]}
    links_after = {(link[0], link[1]) for link in current["links"]}
    changed = [key for key in after if key in before and before[key]["fingerprint"] != after[key]["fingerprint"]]
    return {
        "added": sorted(function_ids[key] for key in after.keys() - before.keys()),
        "changed": sorted(function_ids[key] for key in changed),
        "removed": sorted(function_ids[key] for key in before.keys() - after.keys()),
        "addedLinks": sorted(link_ids[pair] for pair in links_after - links_before),
        "removedLinks": sorted(link_ids[pair] for pair in links_before - links_after),
    }


# --- ファイルの呼び名 ---

def build_labels(paths):
    """同じ名前のファイルがあるときは、区別できるまでフォルダを足す。"""
    labels = {}
    depths = dict.fromkeys(paths, 1)
    while True:
        labels = {path: "/".join(path.split("/")[-depth:]) for path, depth in depths.items()}
        counts = collections.Counter(labels.values())
        repeated = [path for path in paths if counts[labels[path]] > 1 and depths[path] < path.count("/") + 1]
        if not repeated:
            return labels
        for path in repeated:
            depths[path] += 1


def build_routes(labels):
    """URLに使う名前。拡張子を除いて同じになるものだけ、拡張子を残す。"""
    stems = {path: label.rsplit(".", 1)[0] for path, label in labels.items()}
    counts = collections.Counter(stems.values())
    return {path: stem if counts[stem] == 1 else labels[path] for path, stem in stems.items()}


def find_central_path(graph, paths=None):
    """ほかのファイルとのつながりが、いちばん多いファイル。"""
    functions = graph["functions"]
    counts = collections.Counter()
    for source, destination, *_ in graph["links"]:
        files = functions[source]["file"], functions[destination]["file"]
        if files[0] != files[1]:
            counts.update(files)
    paths = sorted(graph["paths"] if paths is None else paths)
    with_functions = {function["file"] for function in functions.values()}
    return max(paths, key=lambda path: (path in with_functions, counts[path]), default="")


# --- 中身 ---

def build_contents(project, versions, graphs, summaries, flows, boxes):
    functions, links = merge_graphs(graphs)
    function_ids = {key: number for number, key in enumerate(functions)}
    link_ids = {pair: number for number, pair in enumerate(links)}
    current = graphs[-1]
    page_versions = []
    for number, (version, graph) in enumerate(zip(versions, graphs)):
        changes = compare_graphs(graphs[number - 1], graph, function_ids, link_ids) if number else None
        page_versions.append({**version, "changes": changes})
    paths = sorted({function["file"] for function in functions.values()} | set(current["paths"]))
    labels = build_labels(paths)
    routes = build_routes(labels)
    default_path = project.settings["defaultFile"]
    return {
        "functions": [
            {field: function[field] for field in ("file", "owner", "name", "kind", "line", "summary")} for function in functions.values()
        ],
        "links": [
            [function_ids[source], function_ids[destination], kind, line] for (source, destination), (kind, line) in links.items()
        ],
        "currentFunctions": sorted(function_ids[key] for key in current["functions"]),
        "currentLinks": sorted(link_ids[(link[0], link[1])] for link in current["links"]),
        "versions": page_versions,
        "flows": [
            {**flow, "steps": [{**{field: step[field] for field in ("depth", "kind", "caption")}, "id": function_ids[step["key"]]} for step in flow["steps"]]}
            for flow in flows
        ],
        "files": {path: {"label": labels[path], "route": routes[path], "summary": summaries.get(path, "")} for path in paths},
        "boxes": [box.paths for box in boxes],
        "defaultFile": default_path if default_path in current["paths"] else find_central_path(current),
    }


def build_page(project, versions, graphs, summaries, flows, overview_text):
    current = graphs[-1]
    boxes = parse_overview(overview_text)
    boxes, problems = assign_paths(boxes or draft_boxes(current["paths"]), current["paths"])
    contents = build_contents(project, versions, graphs, summaries, flows, boxes)
    files = contents["files"]
    drawing, edge_problems = draw_overview(
        boxes, current,
        lambda pattern: files[pattern]["label"].rsplit(".", 1)[0] if pattern in files else pattern,
        lambda box: urllib.parse.quote(files[find_central_path(current, box.paths)]["route"], safe=""),
    )
    connections = json.dumps(contents, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    pieces = {
        "__NAME__": html.escape(str(project.settings["name"])), "__OVERVIEW__": drawing,
        "__SCRIPT__": load_asset("page.js").rstrip(), "__CONNECTIONS__": connections,
    }
    page = re.sub("|".join(pieces), lambda mark: pieces[mark.group()], load_asset("page.html"))
    return page, problems + edge_problems
