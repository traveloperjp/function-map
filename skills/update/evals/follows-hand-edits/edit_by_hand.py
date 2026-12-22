"""図を作ってコミットしてから、利用者が手でコードを変えた状態を作る。"""
import re
import subprocess
import sys

DESCRIPTIONS = {
    "findAll": "すべての注文を読み込む", "add": "注文を1件追加して保存する",
    "remove": "指定した注文を削除して保存する", "save": "注文の一覧を保存する",
}
TEXT_PATH, REPOSITORY = "docs/function-map/functions.txt", "src/lib/order-repository.ts"


def rewrite(path, change, source_path=None):
    with open(source_path or path, encoding="utf-8") as source:
        text = change(source.read())
    with open(path, "w", encoding="utf-8") as destination:
        destination.write(text)


def describe(text):
    for name, description in DESCRIPTIONS.items():
        text = re.sub(rf"^((?:OrderRepository)?\.{name}) \| 説明$", rf"\1 | {description}", text, flags=re.M)
    return text


def run(*command):
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)


rewrite(TEXT_PATH, describe, sys.argv[1])
run("python3", "docs/function-map/update.py", "--done", "src/")
run("git", "add", "-A")
run("git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "関連図を作る")
rewrite(REPOSITORY, lambda text: text.replace("async remove(", "async cancel(").replace(
    "orders.filter((order) => order.id !== id)", "orders.map((order) => (order.id === id ? { ...order, price: 0 } : order))",
))
for path in ("src/app/actions.ts", "src/app/api/orders/[id]/route.ts"):
    rewrite(path, lambda text: text.replace("repository.remove(", "repository.cancel("))
