"""対象のプロジェクトから、設定・ソース・Gitの版を読む。プロジェクトのコードは実行しない。"""
import datetime
import fnmatch
import json
import os
import posixpath
import re
import subprocess

MAP_FOLDER = "docs/function-map"
PAGE_PATH = "docs/function-map.html"
SETTINGS_NAME = "map.json"
FUNCTIONS_PATH = f"{MAP_FOLDER}/functions.txt"

DEFAULT_COMMIT_COUNT = 10
MAX_FILE_BYTES = 1_000_000
SCANNED_COMMIT_RATIO = 10  # 図に関わらないコミットもあるので、多めに読んでから選ぶ。
MAX_WRITTEN_COUNT = 30
GIT_TIMEOUT_SECONDS = 60
FIELD_SEPARATOR = "\x1f"

# 依存パッケージや、生成されたファイル。
SKIPPED_FOLDERS = {
    ".git", "node_modules", "vendor", "bower_components", "dist", "build", "out", "target", "coverage", "Pods", "Carthage",
    "DerivedData", "venv", "env", "site-packages", "__pycache__", "storybook-static", "public", "generated", "bin", "obj",
    "_build", "deps", "migrate", "Migrations",
}
TEST_FOLDERS = {"test", "tests", "__tests__", "__mocks__", "spec", "specs", "e2e", "cypress", "androidTest", "testFixtures", "fixtures"}
SKIPPED_NAMES = [
    "*.d.ts", "*.min.js", "*.bundle.js", "*.test.*", "*.spec.*", "*.stories.*", "*.config.*", "*_test.go", "test_*.py", "*_test.py",
    "conftest.py", "*Test.php", "*Test.kt", "*Test.java", "*Tests.swift", "*.pb.go", "*_pb2.py", "*.generated.*", "Package.swift", ".*",
    "*_spec.rb", "*_test.rb", "*Test.cs", "*Tests.cs", "*.Designer.cs", "*.g.cs", "*_test.dart", "*.g.dart", "*.freezed.dart", "*_test.exs", "mix.exs",
    "*_test.cc", "*_test.cpp", "*Spec.scala", "*Test.scala", "*Spec.hs", "schema.rb",
]

# ソースコードではないものと、アプリの動きに関わらないことが多いもの。入れたいときは include に「*.sql」のように書く。
DOCUMENT_SUFFIXES = set("""
    md mdx txt rst adoc pdf doc docx xls xlsx ppt pptx csv tsv log
    json json5 jsonc jsonl yml yaml toml xml plist ini cfg conf env properties lock editorconfig sum mod
    html htm xhtml css scss sass less styl svg png jpg jpeg gif webp avif ico icns bmp psd ai fig sketch
    mp3 mp4 m4a wav mov avi webm ogg ttf otf woff woff2 eot zip gz tar tgz bz2 xz 7z jar aar war so dylib dll exe bin dat db sqlite wasm map
    pbxproj xcworkspacedata xcscheme xcstrings strings stringsdict entitlements storyboard xib xcconfig xcprivacy intentdefinition
    gradle sbt cabal csproj sln slnx fsproj vbproj props targets gemspec podspec rake ru nix cmake bazel bzl mk am ac in
    sh bash zsh fish bat cmd ps1 sql
    pem key crt cer p12 snap patch diff sample example template tmpl po pot mo arb resx proto graphql gql prisma tf tfvars hcl ipynb
""".split())


class ProjectError(Exception):
    """利用者に伝える、図を作れない理由。"""


class Project:
    def __init__(self, root):
        self.root = os.path.realpath(root)
        self.settings = self.load_settings()

    # --- ファイル ---

    def build_path(self, path):
        """プロジェクトの外を指すパス（リンクを含む）は、読み書きしない。"""
        full_path = os.path.realpath(os.path.join(self.root, path))
        if os.path.commonpath([self.root, full_path]) != self.root:
            raise ProjectError(f"プロジェクトの外を指しているため、扱えません: {path}")
        return full_path

    def has_file(self, path):
        return os.path.isfile(os.path.join(self.root, path))

    def load_text(self, path, default=""):
        if not self.has_file(path):
            return default
        with open(self.build_path(path), encoding="utf-8", errors="replace") as source:
            return source.read()

    def save_text(self, path, text):
        """中身が同じなら書かない。書いている途中のファイルを読まれないように、入れ替えて保存する。"""
        if self.has_file(path) and self.load_text(path) == text:
            return False
        full_path = self.build_path(path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path + ".partial", "w", encoding="utf-8", newline="\n") as destination:
            destination.write(text)
        os.replace(full_path + ".partial", full_path)
        return True

    # --- 設定 ---

    def load_settings(self):
        settings = {
            "name": os.path.basename(self.root), "include": [], "exclude": [], "commitCount": DEFAULT_COMMIT_COUNT, "defaultFile": "",
        }
        path = f"{MAP_FOLDER}/{SETTINGS_NAME}"
        if self.has_file(path):
            try:
                loaded = json.loads(self.load_text(path))
            except ValueError as error:
                raise ProjectError(f"{path} を読めません: {error}") from error
            if not isinstance(loaded, dict):
                raise ProjectError(f"{path} の中身は {{ … }} の形にしてください")
            settings.update(loaded)
        return settings

    def is_mapped(self):
        return self.has_file(f"{MAP_FOLDER}/{SETTINGS_NAME}")

    def is_included(self, path):
        """図に入れるソースかどうか。フォルダで指定したときは、テストや生成されたファイルなどを除く。"""
        includes, excludes = self.settings["include"], self.settings["exclude"]
        if path.startswith(MAP_FOLDER + "/") or path == PAGE_PATH or any(is_matching(path, pattern) for pattern in excludes):
            return False
        if any(not pattern.endswith("/") and is_matching(path, pattern) for pattern in includes):
            return True
        folders = [pattern for pattern in includes if pattern.endswith("/")]
        if not includes:
            return is_likely_source(path)
        return any(is_matching(path, folder) and is_likely_source(path[0 if folder in ("/", "./") else len(folder):]) for folder in folders)

    # --- ソース ---

    def run_git(self, *arguments, is_binary=False, feed=None):
        command = ["git", "-c", "core.quotepath=off", "-c", "core.fsmonitor=false", *arguments]
        try:
            done = subprocess.run(command, cwd=self.root, input=feed, capture_output=True, timeout=GIT_TIMEOUT_SECONDS)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if done.returncode:
            return None
        return done.stdout if is_binary else done.stdout.decode("utf-8", "replace")

    def find_working_paths(self):
        return [path for path in self.find_listed_paths() if self.is_included(path)]

    def find_listed_paths(self):
        """Gitで無視しているものを除いた、すべてのファイル。"""
        listed = self.run_git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
        if listed is not None:
            paths = set(listed.split("\0")) - {""}
        else:
            paths = set()
            for place, folders, names in os.walk(self.root):
                folders[:] = [folder for folder in folders if folder not in SKIPPED_FOLDERS and not folder.startswith(".")]
                paths |= {os.path.relpath(os.path.join(place, name), self.root).replace(os.sep, "/") for name in names}
        return sorted(paths)

    def load_working_texts(self):
        texts = {}
        for path in self.find_working_paths():
            full_path = os.path.join(self.root, path)
            if not os.path.isfile(full_path) or os.path.islink(full_path) or os.path.getsize(full_path) > MAX_FILE_BYTES:
                continue
            texts[path] = self.load_text(path)
        return texts

    def load_commit_texts(self, commit):
        """作業中のファイルを変えずに、コミットの時点の中身を読む。"""
        listed = self.run_git("ls-tree", "-r", "-z", "-l", commit)
        entries = []
        for row in (listed or "").split("\0"):
            details, tab, path = row.partition("\t")
            if tab and (path == FUNCTIONS_PATH or self.is_included(path)):
                mode, _, blob, size = details.split()
                if mode.startswith("100") and int(size) <= MAX_FILE_BYTES:
                    entries.append((path, blob))
        output = self.run_git("cat-file", "--batch", is_binary=True, feed="\n".join(blob for _, blob in entries).encode() + b"\n") if entries else b""
        texts, position = {}, 0
        for path, _ in entries:
            header_end = output.index(b"\n", position)
            size = int(output[position:header_end].split()[-1])
            texts[path] = output[header_end + 1:header_end + 1 + size].decode("utf-8", "replace").replace("\r\n", "\n")
            position = header_end + size + 2
        return texts

    # --- 版（コミットと、まだコミットしていない変更） ---

    def find_versions(self, texts):
        """古い順。まだコミットしていない変更があれば、最後に加える。"""
        form = FIELD_SEPARATOR.join(["%h", "%cI", "%s"])
        count = max(1, int(self.settings["commitCount"]))
        log = self.run_git("log", f"-{count * SCANNED_COMMIT_RATIO}", f"--format=%x1e{form}", "--name-only", "--relative")
        versions = []
        for entry in (log or "").split("\x1e")[1:]:
            header, *paths = [row for row in entry.splitlines() if row]
            if any(self.is_included(path) for path in paths):
                versions.append(dict(zip(["commit", "committedAt", "subject"], header.split(FIELD_SEPARATOR))))
        versions = versions[:count][::-1]
        if not versions or {path: text for path, text in self.load_commit_texts("HEAD").items() if path != FUNCTIONS_PATH} != texts:
            versions.append(self.build_working_version(texts))
        return versions

    def load_written_history(self):
        """コミットしてある functions.txt の中身を、新しい順に。消えた関数を、前の版の図に出すために使う。"""
        log = self.run_git("log", f"-{MAX_WRITTEN_COUNT}", "--format=%H", "--", FUNCTIONS_PATH)
        prefix = (self.run_git("rev-parse", "--show-prefix") or "").strip()
        texts = [self.run_git("show", f"{commit}:{prefix}{FUNCTIONS_PATH}") for commit in (log or "").split()]
        return [text for text in texts if text]

    def build_working_version(self, texts):
        changed_at = max((os.path.getmtime(os.path.join(self.root, path)) for path in texts), default=0)
        changed_at = datetime.datetime.fromtimestamp(changed_at).astimezone().isoformat(timespec="seconds")
        return {"commit": "", "committedAt": changed_at, "subject": ""}


def is_likely_source(path):
    *folders, name = path.split("/")
    extension = name.rpartition(".")[2].lower() if "." in name[1:] else ""
    if not extension or extension in DOCUMENT_SUFFIXES or is_skipped_place(folders):
        return False
    return not any(fnmatch.fnmatchcase(name, pattern) for pattern in SKIPPED_NAMES)


def is_skipped_place(folders):
    return any(folder in SKIPPED_FOLDERS or folder in TEST_FOLDERS or folder.startswith(".") or folder.endswith("Tests") for folder in folders)


def is_matching(path, pattern):
    """「app/」はフォルダの中すべて、「*」を含むものはパスかファイル名、それ以外はファイル。"""
    pattern = pattern.removeprefix("./") if hasattr(pattern, "removeprefix") else re.sub(r"^\./", "", pattern)
    if pattern.endswith("/"):
        return path.startswith(pattern) or pattern == "/"
    if "*" in pattern:
        return fnmatch.fnmatchcase(path, pattern) or "/" not in pattern and fnmatch.fnmatchcase(posixpath.basename(path), pattern)
    return path == pattern
