"""前に図へ反映したときから、どのファイルがどう変わったかを、Gitを使って調べる。

反映したときの中身の番号（Gitのblob ID）を synced.json に残し、今の中身と比べる。コミットしたかどうかは関係ない。
"""
import collections
import difflib
import hashlib
import json
import os

from project import MAP_FOLDER, is_matching

SYNCED_PATH = f"{MAP_FOLDER}/synced.json"
SHOWN_NAME = "function-map-shown.json"
MOVED_RATIO = 0.6
MAX_COMPARED_PAIRS = 100

UNREAD, CHANGED, MOVED, REMOVED = "未読", "変更", "移動", "削除"

FileChange = collections.namedtuple("FileChange", ["path", "status", "old_path", "old_id"])


class SyncRecord:
    """ファイルごとの、最後に反映した中身の番号。"""

    def __init__(self, project):
        self.project = project
        self.synced_ids = parse_ids(project.load_text(SYNCED_PATH))

    def save(self, paths, current_ids):
        for path in paths:
            if path in current_ids:
                self.synced_ids[path] = current_ids[path]
            else:
                self.synced_ids.pop(path, None)
        keep_blobs(self.project, [path for path in paths if path in current_ids])
        rows = [f"{json.dumps(path, ensure_ascii=False)}: {json.dumps(blob)}" for path, blob in sorted(self.synced_ids.items())]
        self.project.save_text(SYNCED_PATH, "{\n" + ",\n".join(rows) + "\n}\n")

    def find_changes(self, texts, current_ids):
        added = [path for path in texts if path not in self.synced_ids]
        removed = [path for path in self.synced_ids if path not in texts]
        moves = self.find_moves(added, removed, texts, current_ids)
        changes = [
            FileChange(path, MOVED, moves[path], self.synced_ids[moves[path]]) if path in moves else FileChange(path, UNREAD, "", "") for path in added
        ]
        changes += [FileChange(path, REMOVED, path, self.synced_ids[path]) for path in removed if path not in moves.values()]
        changes += [
            FileChange(path, CHANGED, path, blob) for path, blob in self.synced_ids.items() if path in texts and current_ids[path] != blob
        ]
        return sorted(changes)

    def find_moves(self, added, removed, texts, current_ids):
        """中身が同じか、よく似ているファイルを、移動とみなす。"""
        moves = {}
        for path in added:
            same = [old for old in removed if self.synced_ids[old] == current_ids[path] and old not in moves.values()]
            if len(same) == 1:
                moves[path] = same[0]
        rest_added, rest_removed = [path for path in added if path not in moves], [path for path in removed if path not in moves.values()]
        if not rest_added or not rest_removed or len(rest_added) * len(rest_removed) > MAX_COMPARED_PAIRS:
            return moves
        old_rows = {old: (load_blob(self.project, self.synced_ids[old]) or "").splitlines() for old in rest_removed}
        ratios = sorted((
            (difflib.SequenceMatcher(None, rows, texts[path].splitlines(), autojunk=False).ratio(), path, old)
            for path in rest_added for old, rows in old_rows.items()
        ), reverse=True)
        for ratio, path, old in ratios:
            if ratio >= MOVED_RATIO and path not in moves and old not in moves.values():
                moves[path] = old
        return moves


def parse_ids(text):
    try:
        loaded = json.loads(text or "{}")
    except ValueError:
        return {}  # 読めなければ、すべて読み直す。
    return loaded if isinstance(loaded, dict) else {}


# --- 中身の番号 ---

def compute_blob_ids(project, paths):
    paths = sorted(paths)
    output = project.run_git("hash-object", "--stdin-paths", feed=("\n".join(paths) + "\n").encode()) if paths else ""
    if output is not None and len(output.split()) == len(paths):
        return dict(zip(paths, output.split()))
    blob_ids = {}
    for path in paths:
        with open(project.build_path(path), "rb") as source:
            contents = source.read()
        blob_ids[path] = hashlib.sha1(b"blob %d\0" % len(contents) + contents).hexdigest()
    return blob_ids


def keep_blobs(project, paths):
    """コミットする前の中身とも比べられるように、プロジェクトの .git の中に残す。使われなくなれば、Gitが消す。"""
    if paths:
        project.run_git("hash-object", "-w", "--stdin-paths", feed=("\n".join(paths) + "\n").encode())


def load_blob(project, blob_id):
    text = project.run_git("cat-file", "blob", blob_id) if blob_id else None
    return None if text is None else text.replace("\r\n", "\n")


# --- 表示した中身の記録 ---

def find_shown_path(project):
    path = (project.run_git("rev-parse", "--git-path", SHOWN_NAME) or "").strip()
    return os.path.join(project.root, path) if path else ""


def save_shown_ids(project, blob_ids):
    """差分を見せたあとに手で変えられたファイルを、反映したことにしないために残す。"""
    path = find_shown_path(project)
    if path:
        shown_ids = {**load_shown_ids(project), **blob_ids}
        with open(path, "w", encoding="utf-8") as destination:
            json.dump(shown_ids, destination, ensure_ascii=False)


def load_shown_ids(project):
    path = find_shown_path(project)
    if not path or not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as source:
        return parse_ids(source.read())


# --- 差分 ---

def select_changes(changes, patterns):
    if not patterns:
        return changes
    return [change for change in changes if any(is_matching(path, pattern) for pattern in patterns for path in (change.path, change.old_path) if path)]


def build_diff(project, change, texts):
    """差分の行と、新しいコードで変わった行の番号（1から）。前の中身が残っていなければ None。"""
    before = load_blob(project, change.old_id)
    if before is None:
        return None, []
    after = texts.get(change.path, "")
    old_rows, new_rows = before.splitlines(), after.splitlines()
    rows = list(difflib.unified_diff(old_rows, new_rows, lineterm="", n=3))[2:]
    lines = []
    for tag, _, _, start, end in difflib.SequenceMatcher(None, old_rows, new_rows).get_opcodes():
        if tag != "equal":
            lines += range(start + 1, max(end, start + 1) + 1)
    return rows, lines
