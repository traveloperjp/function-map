"""全体のつながりの図を、コードのつながりから描く。"""
import collections
import html
import posixpath
import re
import unicodedata

from project import is_matching

WIDTH = 1070
MARGIN = 20
GAP = 20
CHANNEL_WIDTH = 30  # 箱の間を線が通り抜けるための幅
MAX_BOXES_IN_ROW = 5
MAX_PART_COUNT = 5
MIN_PORT_DISTANCE = 22
PORT_INSET = 22
ROW_GAP = 58
TRACK_HEIGHT = 14
WEAK_LINK_COUNT = 5
WEAK_LINK_RATIO = 0.03
DRAFT_BOX_COUNT = 11
REST_NAME = "その他"

# 実装・コールバックは、依存の向きと逆に出るので数えない。
FORWARD_KINDS = {"call", "show", "press", "event", "request", "navigate"}
KIND_LABELS = {"show": "表示", "press": "操作", "event": "イベント", "request": "HTTPリクエスト", "navigate": "画面遷移"}


class Box:
    def __init__(self, name, summary=""):
        self.name, self.summary = name, summary
        self.patterns, self.labels, self.paths = [], {}, []
        self.x = self.y = self.width = self.height = 0


class Channel:
    """段をまたぐ線が、途中の段を通る場所。"""

    def __init__(self):
        self.x, self.width = 0, CHANNEL_WIDTH


# --- 読み取り ---

def parse_overview(text):
    """「# 名前 | 説明」の下に、含めるフォルダやファイルを1行ずつ書く。「> 相手 | 言葉」は、矢印に付ける言葉。"""
    boxes = []
    for row in (line.strip() for line in text.splitlines()):
        if not row or row.startswith("##"):
            continue
        if row.startswith("# "):
            name, _, summary = row[2:].partition("|")
            boxes.append(Box(name.strip(), summary.strip()))
        elif boxes and row.startswith(">"):
            name, _, label = row[1:].partition("|")
            boxes[-1].labels[name.strip()] = label.strip()
        elif boxes:
            boxes[-1].patterns.append(row)
    return boxes


def assign_paths(boxes, paths):
    """ファイルを箱に分ける。いくつかの箱に合うときは、いちばん細かく指定した箱に入れる。"""
    rest = []
    for path in paths:
        matching = [(len(pattern), box) for box in boxes for pattern in box.patterns if is_matching(path, pattern)]
        if matching:
            max(matching, key=lambda entry: entry[0])[1].paths.append(path)
        else:
            rest.append(path)
    problems = [f"全体のつながりのどこにも入らないファイル: {path}" for path in rest]
    problems += [f"全体のつながりの「{box.name}」に合うファイルがありません" for box in boxes if not box.paths]
    boxes = [box for box in boxes if box.paths]
    if rest:
        box = Box(REST_NAME)
        box.paths, box.patterns = rest, sorted({posixpath.dirname(path) + "/" if "/" in path else path for path in rest})
        boxes.append(box)
    return boxes, problems


def draft_boxes(paths):
    """フォルダの分け方から、下書きの箱を作る。大きいフォルダから順に、中のフォルダへ分ける。"""
    groups = {"": sorted(paths)}
    settled = set()
    while len(groups) < DRAFT_BOX_COUNT:
        candidates = [folder for folder in groups if folder not in settled]
        if not candidates:
            break
        folder = max(candidates, key=lambda name: (len(groups[name]), name))
        settled.add(folder)
        parts = collections.defaultdict(list)
        for path in groups[folder]:
            head, slash, _ = path[len(folder):].partition("/")
            if slash:
                parts[folder + head + "/"].append(path)
        # 数が多すぎるときは、大きいフォルダだけを分けて、小さいものは元の箱に残す。
        chosen = sorted(parts, key=lambda name: (-len(parts[name]), name))[:DRAFT_BOX_COUNT - len(groups) + 1]
        rest = [path for path in groups.pop(folder) if not any(path.startswith(name) for name in chosen)]
        groups.update({name: parts[name] for name in chosen})
        if rest:
            groups[folder] = rest
    boxes = []
    for folder, group in sorted(groups.items()):
        box = Box(folder.rstrip("/").split("/")[-1] or REST_NAME)
        has_subfolder = any(other != folder and other.startswith(folder) for other in groups)
        box.patterns = [folder] if folder and not has_subfolder else group
        boxes.append(box)
    # 同じ名前のフォルダは、区別できるまで上のフォルダを付ける。
    for depth in range(2, 8):
        names = collections.Counter(box.name for box in boxes)
        for box in boxes:
            if names[box.name] > 1:
                folder = box.patterns[0] if box.patterns[0].endswith("/") else posixpath.dirname(box.patterns[0])
                box.name = "/".join(folder.rstrip("/").split("/")[-depth:])
    return boxes


# --- 箱どうしのつながり ---

def find_edges(boxes, graph):
    box_by_path = {path: number for number, box in enumerate(boxes) for path in box.paths}
    functions = graph["functions"]
    counts = collections.defaultdict(collections.Counter)
    for source, destination, kind, _ in graph["links"]:
        pair = box_by_path.get(functions[source]["file"]), box_by_path.get(functions[destination]["file"])
        if None not in pair and pair[0] != pair[1] and kind in FORWARD_KINDS:
            counts[pair][kind] += 1
    numbers = {box.name: number for number, box in enumerate(boxes)}
    labels, problems = {}, []
    for number, box in enumerate(boxes):
        for name, label in box.labels.items():
            pair = number, numbers.get(name)
            if pair in counts:
                labels[pair] = label
            else:
                problems.append(f"全体のつながりの「{box.name}」から「{name}」へのつながりが、コードにありません")
    edges = {}
    for pair, kinds in counts.items():
        weight, opposite = sum(kinds.values()), sum(counts.get(pair[::-1], {}).values())
        # 互いに使い合う箱は、主な向きだけを描く。
        if weight < opposite or weight == opposite and pair[::-1] in edges or pair[::-1] in labels and pair not in labels:
            continue
        kind, count = kinds.most_common(1)[0]
        edges[pair] = (weight, labels.get(pair, KIND_LABELS.get(kind, "") if count * 2 > weight else ""))
    return remove_detours(edges, labels), problems


def is_reachable(edges, source, destination, skipped):
    waiting, seen = [source], {source}
    while waiting:
        number = waiting.pop()
        for start, end in edges:
            if start == number and (start, end) != skipped and end not in seen:
                if end == destination:
                    return True
                seen.add(end)
                waiting.append(end)
    return False


def remove_detours(edges, labels):
    """ほかの箱を通ってもたどり着ける弱いつながりは、線を省く。その箱からの、いちばん強いつながりは残す。"""
    kept = dict(edges)
    weak_count = max(WEAK_LINK_COUNT, sum(weight for weight, _ in edges.values()) * WEAK_LINK_RATIO)
    for pair in sorted(edges, key=lambda pair: edges[pair][0]):
        is_strongest = edges[pair][0] == max(weight for (source, _), (weight, _) in edges.items() if source == pair[0])
        if edges[pair][0] < weak_count and not is_strongest and pair not in labels and is_reachable(kept, *pair, pair):
            del kept[pair]
    return kept


# --- 配置 ---

def assign_rows(box_count, edges):
    """呼ぶ側が上、呼ばれる側が下になる段を決める。輪になるときは、弱いつながりだけを上向きにする。"""
    forward, upward = {}, set()
    for pair in sorted(edges, key=lambda pair: (-edges[pair][0], pair)):
        if is_reachable(forward, pair[1], pair[0], None):
            upward.add(pair)
        else:
            forward[pair] = edges[pair]
    downward = list(forward) + [pair[::-1] for pair in upward]
    rows = [0] * box_count
    for _ in range(box_count):
        for source, destination in downward:
            rows[destination] = max(rows[destination], rows[source] + 1)
    # 使う相手がずっと下にある箱は、相手のすぐ上まで下ろして線を短くする。
    for _ in range(box_count):
        for number in range(box_count):
            below = [rows[destination] for source, destination in downward if source == number]
            has_caller = any(destination == number for _, destination in downward)
            if below and not has_caller:
                rows[number] = min(below) - 1
    linked = {number for pair in edges for number in pair}
    last_row = max((rows[number] for number in linked), default=0)
    for number in range(box_count):
        if number not in linked:
            rows[number] = last_row + (1 if linked else 0)
    layers = [[number for number in range(box_count) if rows[number] == row] for row in range(max(rows, default=0) + 1)]
    chunks = [layer[start:start + MAX_BOXES_IN_ROW] for layer in layers if layer for start in range(0, len(layer), MAX_BOXES_IN_ROW)]
    return chunks, upward


def arrange_rows(boxes, layers, edges, upward):
    """線の交差が少なくなるように、段の中の並びを決める。"""
    row_of = {number: row for row, layer in enumerate(layers) for number in layer}
    rows = [[boxes[number] for number in layer] for layer in layers]
    chains = {}
    for pair in edges:
        top, bottom = sorted(pair, key=row_of.get)
        chain = [boxes[top]]
        for row in range(row_of[top] + 1, row_of[bottom]):
            chain.append(Channel())
            rows[row].append(chain[-1])
        chains[pair] = chain + [boxes[bottom]]
    segments = [(find_row_number(rows, chain[number]), chain[number], chain[number + 1]) for chain in chains.values() for number in range(len(chain) - 1)]
    best, best_count = [list(row) for row in rows], count_crossings(rows, segments)
    for sweep in range(12):
        is_down = sweep % 2 == 0
        for row in range(1, len(rows)) if is_down else range(len(rows) - 2, -1, -1):
            other = rows[row - 1 if is_down else row + 1]
            places = {id(cell): (place + 0.5) / len(other) for place, cell in enumerate(other)}
            own = {id(cell): (place + 0.5) / len(rows[row]) for place, cell in enumerate(rows[row])}

            def find_center(cell):
                linked = [places[id(top if is_down else bottom)] for _, top, bottom in segments
                          if (bottom if is_down else top) is cell and id(top if is_down else bottom) in places]
                return sum(linked) / len(linked) if linked else own[id(cell)]

            rows[row].sort(key=find_center)
        count = count_crossings(rows, segments)
        if count < best_count:
            best, best_count = [list(row) for row in rows], count
    return best, chains


def find_row_number(rows, cell):
    return next(number for number, row in enumerate(rows) if any(other is cell for other in row))


def count_crossings(rows, segments):
    places = {id(cell): place for row in rows for place, cell in enumerate(row)}
    count = 0
    for number, (row, top, bottom) in enumerate(segments):
        for other_row, other_top, other_bottom in segments[number + 1:]:
            if row == other_row and (places[id(top)] - places[id(other_top)]) * (places[id(bottom)] - places[id(other_bottom)]) < 0:
                count += 1
    return count


# --- 文字の幅 ---

def measure_text(text, size, is_code):
    units = sum(1 if unicodedata.east_asian_width(letter) in "WFA" else 0.61 if is_code else 0.56 for letter in text)
    return units * size


def wrap_text(text, width, size, is_code=False):
    """区切りのよいところで折り返す。行の先頭に句読点を置かない。"""
    words = re.findall(r"[A-Za-z0-9_$.\-/@\[\]()]+・?|.[、。」）・ー]*", text)
    lines = [""]
    for word in words:
        if lines[-1] and measure_text(lines[-1] + word, size, is_code) > width:
            lines.append("")
        lines[-1] += word if lines[-1] else word.lstrip()
    return lines


# --- 描画 ---

class OverviewDrawer:
    def __init__(self, boxes, edges, problems, find_label, find_route):
        self.boxes, self.edges, self.problems = boxes, edges, problems
        self.find_label, self.find_route = find_label, find_route
        self.label_places = []

    def draw(self):
        layers, upward = assign_rows(len(self.boxes), self.edges)
        rows, chains = arrange_rows(self.boxes, layers, self.edges, upward)
        for row in rows:
            self.place_cells(row)
        self.straighten_channels(rows, chains)
        routes = self.route_edges(rows, chains)
        lines, labels = [], []
        for pair, points in routes.items():
            is_upward = pair in upward
            shape = "M" + "L".join(f"{x:.0f} {y:.0f}" for x, y in points)
            marker = "marker-start" if is_upward else "marker-end"
            lines.append(f'<path class="edge" data-source="{pair[0]}" data-destination="{pair[1]}" d="{shape}" {marker}="url(#arrow)"/>')
        for pair, points in sorted(routes.items(), key=lambda entry: -self.edges[entry[0]][0]):
            labels.append(self.draw_label(pair, points, routes))
        height = max(box.y + box.height for box in self.boxes) + MARGIN
        boxes = "".join(self.draw_box(number, box) for number, box in enumerate(self.boxes))
        return (
            f'<svg viewBox="0 0 {WIDTH} {height:.0f}" role="group" aria-label="主なまとまりと、その間のつながり">'
            '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
            f'<path d="M0 0L10 5L0 10z"/></marker></defs>{"".join(lines)}{"".join(labels)}{boxes}</svg>'
        )

    def place_cells(self, row):
        boxes = [cell for cell in row if isinstance(cell, Box)]
        channel_count = len(row) - len(boxes)
        width = (WIDTH - MARGIN * 2 - GAP * (len(row) - 1) - CHANNEL_WIDTH * channel_count) / max(1, len(boxes))
        x = MARGIN
        for cell in row:
            cell.x = x
            cell.width = width if isinstance(cell, Box) else CHANNEL_WIDTH
            x += cell.width + GAP
        for box in boxes:
            box.lines = self.build_lines(box)
            box.height = sum(height for _, _, height in box.lines) + 22
        height = max((box.height for box in boxes), default=0)
        for box in boxes:
            box.height = height

    def build_lines(self, box):
        """箱に書く行。(種類, 文字, 高さ) の一覧。"""
        width = box.width - 32
        is_code = box.name.isascii()
        title = wrap_text(re.sub(r"([a-z])([A-Z])", "\\1\u200b\\2", box.name) if is_code else box.name, width, 14, is_code)
        lines = [("name" if is_code else "title", row.replace("\u200b", ""), 22) for row in title]
        lines += [("faint", row, 20) for row in (wrap_text(box.summary, width, 13) if box.summary else [])]
        parts = [pattern.rstrip("/").split("/")[-1] + "/" if pattern.endswith("/") else self.find_label(pattern) for pattern in box.patterns]
        parts = [part for part in dict.fromkeys(parts) if part.strip("/") != box.name]
        if parts:
            rest = f" ほか{len(parts) - MAX_PART_COUNT}件" if len(parts) > MAX_PART_COUNT else ""
            lines.append(("divider", "", 14))
            lines += [("part", row, 20) for row in wrap_text("・".join(parts[:MAX_PART_COUNT]) + rest, width, 12.5, True)]
        return lines

    def straighten_channels(self, rows, chains):
        """通り道を、上下の相手からまっすぐ引ける場所へ、空いている範囲で寄せる。"""
        for chain in chains.values():
            for place, cell in enumerate(chain):
                if isinstance(cell, Box):
                    continue
                row = rows[find_row_number(rows, cell)]
                index = next(number for number, other in enumerate(row) if other is cell)
                left = row[index - 1].x + row[index - 1].width + GAP / 2 if index else MARGIN
                right = row[index + 1].x - GAP / 2 if index + 1 < len(row) else WIDTH - MARGIN
                center = cell.x + cell.width / 2
                for other in (chain[place + 1], chain[place - 1]):
                    low, high = find_port_range(other)
                    center = min(max(center, low), high)
                cell.x = min(max(center, left), right) - cell.width / 2

    def route_edges(self, rows, chains):
        points = {pair: [] for pair in chains}
        y = MARGIN
        for number, row in enumerate(rows):
            height = max((cell.height for cell in row if isinstance(cell, Box)), default=0)
            for cell in row:
                cell.y, cell.height = y, height
            y += height
            if number + 1 == len(rows):
                break
            segments = [
                (pair, chain[place], chain[place + 1]) for pair, chain in chains.items() for place in range(len(chain) - 1)
                if any(cell is chain[place] for cell in row)
            ]
            ports = self.choose_ports(segments)
            tracks = self.choose_tracks(ports)
            gap = ROW_GAP + TRACK_HEIGHT * max(0, max(tracks.values(), default=0) - 1)
            for pair, (top_x, bottom_x) in ports.items():
                points[pair].append((top_x, y))
                if top_x != bottom_x:
                    track_y = y + 20 + TRACK_HEIGHT * tracks[pair]
                    points[pair] += [(top_x, track_y), (bottom_x, track_y)]
                points[pair].append((bottom_x, y + gap))
            y += gap
        return points

    def choose_ports(self, segments):
        """線の出口と入口。まっすぐ下ろせるものから決め、重ならないように離す。"""
        used, ports = [], {}
        ranges = [(pair, find_port_range(top), find_port_range(bottom)) for pair, top, bottom in segments]

        def pick(low, high, wanted):
            wanted = min(max(wanted, low), high)
            for step in range(60):
                for x in (wanted + step * 6, wanted - step * 6):
                    if low <= x <= high and all(abs(x - other) >= MIN_PORT_DISTANCE for other in used):
                        used.append(x)
                        return x
            used.append(wanted)
            return wanted

        def find_overlap(entry):
            _, top, bottom = entry
            return min(top[1], bottom[1]) - max(top[0], bottom[0])

        for entry in sorted(ranges, key=lambda entry: (find_overlap(entry) < 0, find_overlap(entry))):
            pair, top, bottom = entry
            narrow = top if top[1] - top[0] < bottom[1] - bottom[0] else bottom
            if find_overlap(entry) >= 0:
                x = pick(max(top[0], bottom[0]), min(top[1], bottom[1]), sum(narrow) / 2)
                ports[pair] = (x, x)
            else:
                is_right = bottom[0] > top[1]
                bottom_x = pick(*bottom, bottom[0] + 40 if is_right else bottom[1] - 40)
                ports[pair] = (pick(*top, top[1] if is_right else top[0]), bottom_x)
        return ports

    def choose_tracks(self, ports):
        """横に走る線の高さ。重なるものは段をずらす。"""
        tracks, spans = {}, []
        for pair, (top_x, bottom_x) in sorted(ports.items(), key=lambda entry: abs(entry[1][0] - entry[1][1])):
            if top_x == bottom_x:
                continue
            low, high = sorted((top_x, bottom_x))
            track = 0
            while any(other == track and low - 8 < end and start - 8 < high for other, start, end in spans):
                track += 1
            spans.append((track, low, high))
            tracks[pair] = track
        return tracks

    def draw_label(self, pair, points, routes):
        text = self.edges[pair][1]
        if not text:
            return ""
        width = measure_text(text, 13, False)
        strokes = [
            (min(start[0], end[0]) - 1, min(start[1], end[1]) - 1, max(start[0], end[0]) + 1, max(start[1], end[1]) + 1)
            for line in routes.values() for start, end in zip(line, line[1:])
        ]
        lines = [(start, end) for start, end in zip(points, points[1:]) if start[0] == end[0] and abs(end[1] - start[1]) >= 26]
        for (x, top), (_, bottom) in reversed(lines):
            for y in (bottom - 24, top + 18, (top + bottom) / 2):
                for left in (x + 9, x - 9 - width):
                    place = (left - 3, y - 13, left + width + 3, y + 4)
                    is_blocked = place[0] < 0 or place[2] > WIDTH or any(is_overlapping(place, other) for other in strokes + self.label_places) or any(
                        is_overlapping(place, (box.x, box.y, box.x + box.width, box.y + box.height)) for box in self.boxes
                    )
                    if not is_blocked:
                        self.label_places.append(place)
                        return f'<text class="label" x="{left:.0f}" y="{y:.0f}">{html.escape(text)}</text>'
        return ""

    def draw_box(self, number, box):
        x, y = box.x + 16, box.y + 4
        shapes = []
        for kind, text, height in box.lines:
            y += height
            if kind == "divider":
                shapes.append(f'<path class="divider" d="M{x:.0f} {y - 2:.0f}H{box.x + box.width - 16:.0f}"/>')
            else:
                shapes.append(f'<text class="{kind}" x="{x:.0f}" y="{y:.0f}">{html.escape(text)}</text>')
        return (
            f'<a href="#{html.escape(self.find_route(box))}" data-box="{number}">'
            f'<rect x="{box.x:.0f}" y="{box.y:.0f}" width="{box.width:.0f}" height="{box.height:.0f}" rx="12"/>{"".join(shapes)}</a>'
        )


def find_port_range(cell):
    """線をつなげる横の範囲。"""
    center = cell.x + cell.width / 2
    return (cell.x + PORT_INSET, cell.x + cell.width - PORT_INSET) if isinstance(cell, Box) else (center, center)


def is_overlapping(place, other):
    return place[0] < other[2] and other[0] < place[2] and place[1] < other[3] and other[1] < place[3]


def draw_overview(boxes, graph, find_label, find_route):
    """箱の配置を決めて、SVGと、箱ごとのファイルの一覧を返す。"""
    edges, problems = find_edges(boxes, graph)
    return OverviewDrawer(boxes, edges, problems, find_label, find_route).draw(), problems
