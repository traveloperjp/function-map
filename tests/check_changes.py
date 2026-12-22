"""コードを変えてから図へ反映するまでの流れを、Railsのサンプルで確かめる。

使い方: python3 tests/check_changes.py
"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

TESTS_FOLDER = os.path.dirname(os.path.abspath(__file__))
SAMPLE_FOLDER = os.path.join(TESTS_FOLDER, "samples", "rails")
sys.path.insert(0, os.path.join(TESTS_FOLDER, "..", "engine"))

from function_map import main as run_map  # noqa: E402
from project import ProjectError  # noqa: E402

WRITTEN, SYNCED, PAGE = "docs/function-map/functions.txt", "docs/function-map/synced.json", "docs/function-map.html"
ORDER, CONTROLLER, SERVICE = "app/models/order.rb", "app/controllers/orders_controller.rb", "app/services/place_order.rb"
MOVED_SERVICE = "app/operations/place_order.rb"
failures = []


def check(title, is_passed):
    print(("合格 " if is_passed else "失敗 ") + title)
    if not is_passed:
        failures.append(title)


class Trial:
    def __init__(self, folder):
        self.folder = folder

    def run_git(self, *arguments):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *arguments], cwd=self.folder, check=True, capture_output=True)

    def commit(self, subject):
        self.run_git("add", "-A")
        self.run_git("commit", "-qm", subject)

    def run_map(self, *arguments):
        """終了コードと、画面に出た文字。"""
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = run_map(list(arguments), None if "--start" in arguments else self.folder)
        return code, output.getvalue()

    def load(self, path):
        with open(os.path.join(self.folder, path), encoding="utf-8") as source:
            return source.read()

    def save(self, path, text):
        os.makedirs(os.path.dirname(os.path.join(self.folder, path)), exist_ok=True)
        with open(os.path.join(self.folder, path), "w", encoding="utf-8") as destination:
            destination.write(text)

    def replace(self, path, *pairs):
        text = self.load(path)
        for before, after in pairs:
            if before not in text:
                raise AssertionError(f"{path} に「{before}」がありません")
            text = text.replace(before, after)
        self.save(path, text)

    def load_page(self):
        """図に埋め込まれた中身。"""
        return json.loads(re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', self.load(PAGE), re.S)[1])

    def find_marks(self, version_number):
        page = self.load_page()
        names = [".".join(filter(None, (function["owner"], function["name"]))) for function in page["functions"]]
        changes = page["versions"][version_number]["changes"]
        return {kind: {names[number] for number in changes[kind]} for kind in ("added", "changed", "removed")}


def start_trial(folder):
    shutil.copytree(SAMPLE_FOLDER, folder, ignore=shutil.ignore_patterns("expected.txt", "functions.txt"))
    trial = Trial(folder)
    trial.run_git("init", "-q")
    trial.save(".gitignore", "/docs/function-map.html\n")
    trial.commit("最初")
    _, output = trial.run_map(folder, "--start")
    check("作り始めると、図に入れるファイルの数が出る", "図に入れるファイル: 10件" in output and "app/models/*.rb 2件" in output and trial.load(WRITTEN).startswith("# "))
    _, output = trial.run_map("--changes")
    check("初めは、すべてのファイルが未読になる", "まだ読んでいないファイル（全体を読んで書く）: 10件" in output)
    code, output = trial.run_map("--done", "app/")
    check("書いていないファイルは、記録できない", code == 1 and "見出しがない" in output and not os.path.exists(os.path.join(folder, SYNCED)))
    with open(os.path.join(SAMPLE_FOLDER, "functions.txt"), encoding="utf-8") as source:
        trial.save(WRITTEN, source.read())
    code, output = trial.run_map("--done", "app/", "config/")
    check("書き終えたファイルを記録できる", code == 0 and "10ファイル（残り 0ファイル）" in output)
    _, output = trial.run_map("--changes")
    check("反映したあとは、変わったファイルがない", "変わったファイルはありません" in output)
    written = trial.load(WRITTEN)
    trial.run_map()
    check("プログラムは functions.txt を書き換えない", written == trial.load(WRITTEN))
    trial.commit("関連図")
    return trial


def check_edits(trial):
    trial.replace(ORDER, ("def cancel!", "def void!"), ("  def shipped?", "  def discount\n    total() / 10\n  end\n\n  def shipped?"))
    trial.replace(CONTROLLER, ("@order.cancel!", "@order.void!"))
    trial.commit("取り消しの名前を変える")
    trial.replace(ORDER, ("total() / 10", "total() / 20"))
    _, output = trial.run_map("--changes")
    check("コミットした変更と、していない変更の両方が出る", "+  def void!" in output and "+    total() / 20" in output and f"変更 {ORDER}" in output)
    check("変わっていないファイルは出ない", SERVICE not in output)
    check("変わっていない関数は、変わった関数に入らない", "中身が変わった関数: OrdersController.destroy\n" in output)
    check("影響する関数と、見つからない行が出る", "中身が変わった関数: OrdersController.destroy" in output and "見つからなくなった行: Order.cancel!" in output)
    code, output = trial.run_map("--done", ORDER)
    check("古い行が残っていると、記録しない", code == 1 and "Order.cancel!: コードに見つからない" in output)
    trial.replace(WRITTEN, (".cancel! | 説明", ".discount | 説明\n.void! | 説明"), ("> Order.cancel!", "> Order.void!"))
    code, output = trial.run_map("--done", ORDER, CONTROLLER)
    check("直すと記録できる", code == 0 and "2ファイル（残り 0ファイル）" in output)
    check("書き漏らしの呼び出しを知らせる", f"{ORDER}#Order.total" in output.partition("書き漏らし")[2])
    marks = trial.find_marks(-1)
    check("前の版との差分が、図に出る", marks["changed"] == {"Order.discount"})
    marks = trial.find_marks(-2)
    check("名前を変える前の関数も、消えた関数として出る", marks["removed"] == {"Order.cancel!"} and {"Order.void!", "Order.discount"} <= marks["added"])
    trial.commit("割引")
    _, output = trial.run_map("--changes")
    check("反映したあとにコミットしても、変わったことにならない", "変わったファイルはありません" in output)


def check_rerecording(trial):
    code, output = trial.run_map("--done", ORDER)
    check("記録したファイルをもう一度記録しても、失敗しない", code == 0 and "すでに記録してあります: 1ファイル" in output)
    rows = trial.load(WRITTEN)
    link = next(row for row in rows.split("\n") if "OrderMailer.placed" in row and row.startswith("  > "))
    trial.replace(WRITTEN, (link + "\n", ""))
    _, output = trial.run_map("--all")
    uncalled = output.partition("呼び出し元がない関数")[2]
    check("イベントのつながりが漏れると、呼び出し元がない関数として出る", "OrderMailer.placed" in uncalled and "GET /orders" not in uncalled)
    trial.save(WRITTEN, rows)
    trial.replace(WRITTEN, ("orders/index | 説明 | view\n", "orders/index | 説明 | view | <h1>\n"))
    code, output = trial.run_map("--done", "app/views/orders/index.html.erb")
    check("テンプレートの画面は、目印を書いても範囲がファイル全体になる", code == 0 and "すでに記録してあります" in output)
    trial.replace(WRITTEN, ("  > Order.void!", "  > Order.missing!"))
    code, output = trial.run_map("--done", CONTROLLER)
    check("記録したあとの文章の間違いも、知らせる", code == 1 and "記録してあるファイルの、直すところ" in output)
    trial.replace(WRITTEN, ("  > Order.missing!", "  > Order.void!"))
    code, output = trial.run_map("--done", ORDER, "app/models/oder.rb")
    check("書き間違えた場所を知らせる", code == 1 and "図に入れるファイルに合いません: app/models/oder.rb" in output)


def check_moves(trial):
    os.makedirs(os.path.join(trial.folder, "app/operations"))
    os.rename(os.path.join(trial.folder, SERVICE), os.path.join(trial.folder, MOVED_SERVICE))
    _, output = trial.run_map("--changes")
    check("移したファイルは、移動と分かる", f"移動 {MOVED_SERVICE}（{SERVICE} から）" in output)
    code, _ = trial.run_map("--done", MOVED_SERVICE)
    check("見出しを直すまで、記録しない", code == 1)
    trial.replace(WRITTEN, (f"[{SERVICE}]", f"[{MOVED_SERVICE}]"))
    code, _ = trial.run_map("--done", MOVED_SERVICE)
    check("見出しを直すと、移動が片付く", code == 0 and SERVICE not in trial.load(SYNCED))
    os.remove(os.path.join(trial.folder, "app/models/line_item.rb"))
    _, output = trial.run_map("--changes")
    check("消えたファイルが出る", "なくなったファイル" in output and "app/models/line_item.rb" in output)
    trial.replace(WRITTEN, ("[app/models/line_item.rb] 要約\nLineItem.subtotal | 説明\n", ""), ("  > LineItem.subtotal | call | line_items.sum(&:subtotal)\n" if "line_items.sum(&:subtotal)\n" in trial.load(WRITTEN) else "  > LineItem.subtotal\n", ""))
    code, _ = trial.run_map("--done", "app/models/line_item.rb")
    check("消えたファイルも記録できる", code == 0 and "line_item" not in trial.load(SYNCED))


def check_interruptions(trial):
    trial.replace(ORDER, ("total() / 20", "total() / 30"))
    trial.run_map("--changes")
    trial.replace(ORDER, ("total() / 30", "total() / 40"))
    code, output = trial.run_map("--done", ORDER)
    check("差分を見たあとに手で変えられたファイルは、記録しない", code == 1 and "見たあとに変わっている" in output)
    _, output = trial.run_map("--changes")
    check("前に反映したときからの差分が、もう一度出る", "-    total() / 20" in output and "+    total() / 40" in output)
    check("見直すと記録できる", trial.run_map("--done", ORDER)[0] == 0)
    trial.save(SYNCED, trial.load(SYNCED).replace(trial_id(trial, ORDER), "0" * 40))
    _, output = trial.run_map("--changes")
    check("前の中身が残っていなければ、読み直すように伝える", "ファイルの全体を読み直す" in output)
    trial.run_map("--done", ORDER)
    trial.save(SYNCED, "<<<<<<< HEAD\n")
    _, output = trial.run_map("--changes")
    check("記録が壊れていても、止まらない", "まだ読んでいないファイル" in output)


def trial_id(trial, path):
    return json.loads(trial.load(SYNCED))[path]


def check_mistakes(trial):
    written = trial.load(WRITTEN)
    trial.replace(WRITTEN, ("\n.shipping | 説明\n", "\n.shipping | 説明\n  > OrderMailer.placed\n  > Order.missing\n.imaginary | 説明\n"))
    _, output = trial.run_map()
    check("コードにない関数や呼び出しは、図に出さずに知らせる", all(text in output for text in ("Order.imaginary: コードに見つからない", "Order.shipping > OrderMailer.placed", "> Order.missing")) and "imaginary" not in trial.load(PAGE))
    trial.save(WRITTEN, written.replace("\n.shipping | 説明\n", "\n.shipping | 説明 | よびだし\n"))
    _, output = trial.run_map()
    check("書き方の間違いを、行番号と一緒に知らせる", re.search(r"functions.txt の\d+行目: 関数の種類が違う", output))
    trial.save(WRITTEN, written)
    trial.replace(ORDER, ("class Order", "OrderMailer.placed(nil)\nclass Order"))
    _, output = trial.run_map()
    check("関数の外からの呼び出しも、書き漏らしとして知らせる", f"{ORDER}:1 トップレベル > app/mailers/order_mailer.rb#OrderMailer.placed" in output)
    _, output = trial.run_map("--find", "Order.recalculate")
    check("呼び出し元を調べられる", f"{MOVED_SERVICE}#PlaceOrder.call" in output)


def check_safety(trial):
    outside = os.path.join(os.path.dirname(trial.folder), "outside.txt")
    with open(outside, "w", encoding="utf-8") as destination:
        destination.write("大切なファイル")
    os.remove(os.path.join(trial.folder, PAGE))
    os.symlink(outside, os.path.join(trial.folder, PAGE))
    try:
        trial.run_map()
        is_refused = False
    except ProjectError:
        is_refused = True
    with open(outside, encoding="utf-8") as source:
        check("プロジェクトの外を指すリンクには、書き込まない", is_refused and source.read() == "大切なファイル")


def check_without_git(folder):
    shutil.copytree(SAMPLE_FOLDER, folder, ignore=shutil.ignore_patterns("expected.txt", "functions.txt"))
    trial = Trial(folder)
    trial.run_map(folder, "--start")
    shutil.copy(os.path.join(SAMPLE_FOLDER, "functions.txt"), os.path.join(folder, WRITTEN))
    check("Gitがなくても、記録できる", trial.run_map("--done", "app/", "config/")[0] == 0)
    trial.replace(ORDER, ("def shipping", "def delivery"))
    _, output = trial.run_map("--changes")
    check("Gitがなくても、変わったファイルが分かる", f"変更 {ORDER}" in output and "ファイルの全体を読み直す" in output)


def main():
    with tempfile.TemporaryDirectory() as folder:
        trial = start_trial(os.path.join(folder, "shop"))
        check_edits(trial)
        check_rerecording(trial)
        check_moves(trial)
        check_interruptions(trial)
        check_mistakes(trial)
        check_safety(trial)
        check_without_git(os.path.join(folder, "plain"))
    print(f"失敗 {len(failures)}件" if failures else "すべて合格")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
