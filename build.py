"""Dựng phần IELTS mở (công khai): bài tự soạn trong noi-dung/ và kho bài đọc OneStopEnglish (CC BY-SA 4.0).

Chạy: F:\\English\\app\\.venv\\Scripts\\python.exe build.py <thư mục OneStopEnglishCorpus đã tải>
Ghi ra content.json, lines/, read/, audio/. Bản dịch lưu ở dich.json, giọng đọc có rồi thì không tạo lại.
"""

import csv
import io
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent / "app"
SRC = HERE / "noi-dung"
sys.path.insert(0, str(APP))

OSE_URL = "https://github.com/nishkalavallabhi/OneStopEnglishCorpus"
VOICES = {"A": "bf_emma", "B": "bm_george"}
# TOEIC nghe có đủ giọng Mỹ và Anh, như đề thật
TOEIC_VOICES = {"A": "af_heart", "B": "am_michael", "C": "bf_emma", "D": "bm_george", "E": "af_bella", "F": "am_adam"}
TOEIC_PLAN = ("t201 t301 t401 t302 t402 t701|t202 t303 t403 t304 t404 t702|t203 t305 t405 t306 t406 t703|"
              "t204 t307 t407 t308 t408 t704|t205 t309 t409 t310 t410 t705|t206 t311 t411 t312 t412 t706|"
              "t207 t313 t314|t208 t315 t316|t209 t317 t318|t210 t319 t320|t211 t321 t322|t212 t323 t324|"
              "t213 t325 t413 t326 t414|t214 t327 t415 t328 t416|t215 t329 t417 t330 t418|"
              "t216 t331 t419 t332 t420|t217 t333 t421 t334 t422|t218 t335 t423 t336 t424")
# tuần 19 trở đi: mỗi ngày một bài Part 2, Part 3 và Part 4, rải đều cho đến hết
def _tail():
    p2 = [f"t{n}" for n in range(219, 301)]
    p3 = [f"t{n}" for n in range(337, 401)]
    p4 = [f"t{n}" for n in range(425, 501)]
    days = []
    for d in range(len(p2)):
        day = [p2[d]]
        for lst in (p3, p4):
            lo, hi = d * len(lst) // len(p2), (d + 1) * len(lst) // len(p2)
            day += lst[lo:hi]
        days.append(" ".join(day))
    return "".join("|" + "/".join(days[i:i + 5]) for i in range(0, len(days), 5))
TOEIC_PLAN += _tail()
LABEL = re.compile(r"^\([A-D]\)\s*")
DAYS = ("s01 l01 r01 s02 l02|r02 s03 w01 l03 r03|s04 l04 s05 r04 w02|"
        "l05 r05 s06 s07 l06|r06 w03 s08 l07 r07|s09 l08 r08 s10 w04")

# ---------- tách câu ----------

ABBR = re.compile(r"(?:\b(?:Mr|Mrs|Ms|Dr|St|Prof|Sir|No|vs|Jr|approx|e\.g|i\.e)|\b[A-Z])\.$")


def split(text):
    out, start = [], 0
    for m in re.finditer(r"[.!?…]+[\"”’')\]]*\s+(?=[\"“‘'(\[]?[A-Z0-9£$€])", text):
        piece = text[start:m.end()].strip()
        if ABBR.search(piece) or re.fullmatch(r"\d+\.", piece):
            continue
        out.append(piece)
        start = m.end()
    if text[start:].strip():
        out.append(text[start:].strip())
    return out


# ---------- bài tự soạn ----------

def lessons(name):
    current = None
    text = "\n".join(f.read_text(encoding="utf-8") for f in sorted(SRC.glob(f"{name}*.txt")))
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            if current:
                yield current
            code, title = line[2:].split(" | ", 1)
            current = {"id": "p-" + code, "title": title, "rows": []}
        else:
            tag, rest = line.split(" ", 1)
            current["rows"].append((tag, rest.strip()))
    yield current


def pairs(rows):
    return [[x.strip() for x in v.split("||")] for t, v in rows if t == "V"]


def option(o):
    """"B B an order" → ["B", "An order"]; "C C" → ["C", "C"] (Part 2 không in chữ)."""
    letter, *words = o.strip().split(" ")
    if words and words[0] == letter:
        words = words[1:]
    text = " ".join(words)
    return [letter, text[:1].upper() + text[1:] if text else letter]


def question(tag, rest):
    if rest.startswith("= "):
        rest = " " + rest
    head, *options = rest.split(" | ")
    text, answer, why = head.split(" = ", 2)
    return {"q": tag, "text": text, "answer": answer, "why": why, "count": 1,
            **({"opts": [option(o) for o in options]} if options else {}),
            **({"opts": [[x, x] for x in ("TRUE", "FALSE", "NOT GIVEN")]} if answer in ("TRUE", "FALSE") else {}),
            **({"opts": [[x, x] for x in ("YES", "NO", "NOT GIVEN")]} if answer in ("YES", "NO") else {})}


def fix_not_given(questions):
    """NOT GIVEN dùng chung bộ lựa chọn với câu bên cạnh."""
    family = next((q["opts"] for q in questions if q["answer"] in ("TRUE", "FALSE", "YES", "NO")), None)
    for q in questions:
        if q["answer"] == "NOT GIVEN":
            q["opts"] = family


def shuffled(seed, script, questions):
    """Part 2: xáo thứ tự A, B, C của từng câu (cố định theo bài) để đáp án đúng rải đều."""
    import random
    rng = random.Random(seed)
    groups = []
    for who, text in script:
        if LABEL.match(text):
            groups[-1][1].append((who, LABEL.sub("", text)))
        else:
            groups.append(((who, text), []))
    assert len(groups) == len(questions), (seed, len(groups), len(questions))
    shift = rng.randrange(3)
    targets = [(i + shift) % 3 for i in range(len(groups))]
    rng.shuffle(targets)
    out = []
    for (question_line, replies), q, target in zip(groups, questions, targets):
        right = replies[ord(q["answer"]) - 65]
        others = [r for r in replies if r is not right]
        rng.shuffle(others)
        order = others[:target] + [right] + others[target:]
        q["answer"] = "ABC"[target]
        out.append(question_line)
        out += [(who, f"({'ABC'[i]}) {text}") for i, (who, text) in enumerate(order)]
    return out


def shuffle_options(seed, questions):
    """Part 3, 4: xáo bốn lựa chọn của từng câu, đáp án đúng rải đều A–D."""
    import random
    rng = random.Random("opt" + seed)
    shift = rng.randrange(4)
    for i, q in enumerate(questions):
        texts = [t for _, t in q["opts"]]
        right = texts[ord(q["answer"]) - 65]
        others = [t for t in texts if t != right]
        rng.shuffle(others)
        target = (i + shift) % 4
        order = others[:target] + [right] + others[target:]
        q["opts"] = [["ABCD"[n], t] for n, t in enumerate(order)]
        q["answer"] = "ABCD"[target]


def shuffled_photo(seed, number, script, questions):
    """Part 1: xáo bốn câu mô tả (đáp án đúng luôn viết đầu tiên), vị trí đúng rải đều A–D theo số bài."""
    import random
    rng = random.Random("p1" + seed)
    who = "ABCDEF"[number % 6]          # đổi giọng Mỹ/Anh, nam/nữ theo bài
    texts = [LABEL.sub("", t) for _, t in script]
    assert len(texts) == 4 and len(questions) == 1 and questions[0]["answer"] == "A", seed
    right, others = texts[0], texts[1:]
    rng.shuffle(others)
    target = (number + 1) % 4
    order = others[:target] + [right] + others[target:]
    questions[0]["answer"] = "ABCD"[target]
    questions[0]["opts"] = [[x, x] for x in "ABCD"]
    return [(who, f"({'ABCD'[i]}) {t}") for i, t in enumerate(order)]


def chunks(items, kind):
    """Chia danh sách dài thành từng nhóm 10 bài để dễ tìm."""
    if len(items) <= 12:
        return [{"title": f"{len(items)} bài {kind}", "lessons": items}]
    return [{"title": f"Bài {i + 1}–{min(i + 10, len(items))}", "lessons": items[i:i + 10]} for i in range(0, len(items), 10)]


def toeic():
    """TOEIC: nghe Part 2, 3, 4 (nhiều bài) và đọc Part 7."""
    courses, reads, tracks = [], {}, {}
    names = {"t1": ("Part 1 · Mô tả hình ảnh", "Nhìn ảnh, nghe bốn câu mô tả rồi chọn câu đúng nhất. Ảnh có giấy phép Creative Commons, mỗi ảnh ghi tên tác giả."),
             "t2": ("Part 2 · Hỏi và đáp", "Nghe câu hỏi rồi chọn câu đáp lại hợp nhất trong A, B, C. Mỗi bài 10 câu, đề không in chữ như đề thật."),
             "t3": ("Part 3 · Hội thoại ngắn", "Nghe cuộc trò chuyện giữa 2 đến 3 người ở chỗ làm, mỗi bài 3 câu hỏi 4 lựa chọn."),
             "t4": ("Part 4 · Bài nói ngắn", "Thông báo, tin nhắn thoại, quảng cáo, buổi giới thiệu... mỗi bài 3 câu hỏi 4 lựa chọn.")}
    credits = json.loads((HERE / "photo" / "credits.json").read_text(encoding="utf-8")) if (HERE / "photo" / "credits.json").exists() else {}
    for key, name in (("t1", "toeic-part1"), ("t2", "toeic-part2"), ("t3", "toeic-part3"), ("t4", "toeic-part4")):
        items = []
        for item in lessons(name):
            tip = next((v for t, v in item["rows"] if t == "TIP"), None)
            script = [(t, v) for t, v in item["rows"] if t in ("A", "B", "C", "D", "E", "F")]
            questions = [question(t, v) for t, v in item["rows"] if t.isdigit()]
            image = next((v for t, v in item["rows"] if t == "IMG"), None)
            if key == "t1":
                script = shuffled_photo(item["id"], int(item["id"][3:]), script, questions)
            elif key == "t2":
                script = shuffled(item["id"], script, questions)
            else:
                shuffle_options(item["id"], questions)
            lesson = {"id": item["id"], "title": item["title"], "kind": "listening", "tip": tip, "vocab": pairs(item["rows"]),
                      "tracks": [], "questions": questions, "pages": None,
                      "answer_pages": None,
                      "doc": {"type": "listening", "guide": next(v for t, v in item["rows"] if t == "G"),
                              "script": [[t, v] for t, v in script], "two": len({t for t, _ in script}) > 1,
                              **({"img": "photo/" + image, "credit": credits[image]} if image else {})}}
            tracks[item["id"]] = [(t, s) for t, v in script for s in split(LABEL.sub("", v))]
            lesson["tracks"] = [{"id": item["id"], "label": item["title"].split(" · ")[0], "note": None, "page": None}]
            items.append(lesson)
        title, desc = names[key]
        courses.append({"id": "p-" + key, "title": "TOEIC Listening " + title, "desc": desc, "sections": chunks(items, "nghe")})
    items = []
    for item in lessons("toeic-reading"):
        paras = [v for t, v in item["rows"] if t == "P"]
        items.append({"id": item["id"], "title": item["title"], "kind": "reading", "tip": next((v for t, v in item["rows"] if t == "TIP"), None),
                      "vocab": pairs(item["rows"]), "tracks": [], "questions": [question(t, v) for t, v in item["rows"] if t.isdigit()],
                      "pages": None, "answer_pages": None, "reader": item["id"],
                      "doc": {"type": "reading", "guide": next(v for t, v in item["rows"] if t == "G"), "paras": paras}})
        reads[item["id"]] = {"title": item["title"].split(" · ")[0], "keys": items[-1]["vocab"], "i": [split(p) for p in paras]}
    courses.append({"id": "p-t7", "title": "TOEIC Reading Part 7", "desc": "Email, thông báo, quảng cáo, bản ghi nhớ kèm câu hỏi dạng thi và chỗ chứng minh trong bài",
                    "sections": [{"title": f"{len(items)} bài đọc", "lessons": items}]})
    plan = []
    photos = iter(l["id"] for sec in courses[0]["sections"] for l in sec["lessons"])
    for week in TOEIC_PLAN.split("|"):
        ids = ["p-" + x for x in week.replace("/", " ").split()]
        if "/" in week:
            groups = [["p-" + x for x in d.split()] for d in week.split("/")]
        elif len(ids) == 15:
            groups = [ids[i:i + 3] for i in range(0, 15, 3)]
        else:
            groups = [[ids[0]], [ids[1], ids[2]], [ids[3]], [ids[4]], [ids[5]]] if len(ids) == 6 else [[x] for x in ids]
        known_now = {l["id"] for c in courses for sec in c["sections"] for l in sec["lessons"]}
        groups = [[x for x in g if x in known_now] for g in groups]
        groups = [g + [p] if (p := next(photos, None)) else g for g in groups]
        days = [{"lessons": g, "note": ""} for g in groups if g]
        if days:
            plan.append({"days": days})
    known = {l["id"] for c in courses for sec in c["sections"] for l in sec["lessons"]}
    used = [x for w in plan for d in w["days"] for x in d["lessons"]]
    assert sorted(used) == sorted(known), sorted(set(known) ^ set(used))
    return courses, plan, reads, tracks


def own():
    """Trả về (khoá học, bài đọc, track cần thu)."""
    courses, reads, tracks = [], {}, {}

    def base(item, kind):
        tip = next((v for t, v in item["rows"] if t == "TIP"), None)
        return {"id": item["id"], "title": item["title"], "kind": kind, "tip": tip, "vocab": pairs(item["rows"]),
                "tracks": [], "questions": [], "pages": None, "answer_pages": None}

    def course(key, title, desc, section, items):
        secs = [{"title": section, "lessons": items}] if section else chunks(items, "bài")
        courses.append({"id": "p-" + key, "title": title, "desc": desc, "sections": secs})

    items = []
    for item in lessons("speaking"):
        lesson, parts = base(item, "speaking"), []
        for tag, value in item["rows"]:
            if tag == "@":
                parts.append({"h": value, "qa": []})
            elif tag == "Q":
                parts[-1]["qa"].append([value, ""])
            elif tag == "A":
                parts[-1]["qa"][-1][1] = value
        for n, part in enumerate(parts, 1):
            tid = f"{item['id']}-{n}"
            tracks[tid] = [(who, s) for q, a in part["qa"] for who, text in (("B", q), ("A", a)) for s in split(text)]
            lesson["tracks"].append({"id": tid, "label": part["h"], "note": f"{len(part['qa'])} câu hỏi và bài mẫu", "page": None})
        lesson["doc"] = {"type": "speaking", "parts": parts}
        lesson["reader"] = item["id"]
        reads[item["id"]] = {"title": item["title"].split(" · ")[0], "keys": lesson["vocab"],
                             "i": [split(x) for p in parts for qa in p["qa"] for x in qa]}
        items.append(lesson)
    course("speaking", "Speaking", f"{len(items)} chủ đề hay gặp, đủ 3 phần thi, có bài mẫu để nghe và nhại", None, items)

    items = []
    for item in lessons("listening"):
        lesson = base(item, "listening")
        script = [(t, v) for t, v in item["rows"] if t in "AB"]
        lesson["doc"] = {"type": "listening", "guide": next(v for t, v in item["rows"] if t == "G"),
                         "script": [[t, v] for t, v in script], "two": len({t for t, _ in script}) > 1}
        lesson["questions"] = [question(t, v) for t, v in item["rows"] if t.isdigit()]
        tracks[item["id"]] = [(t, s) for t, v in script for s in split(v)]
        lesson["tracks"] = [{"id": item["id"], "label": item["title"].split(" · ")[0], "note": None, "page": None}]
        for q in lesson["questions"]:
            if not q.get("opts") and not any(v.lower().strip(".") for _, v in script):
                raise ValueError(q)
        items.append(lesson)
    course("listening", "Listening", f"{len(items)} bài nghe theo đủ 4 section, có lời thoại và giải thích đáp án", None, items)

    items = []
    for item in lessons("reading"):
        lesson = base(item, "reading")
        paras = [v for t, v in item["rows"] if t == "P"]
        lesson["doc"] = {"type": "reading", "guide": next(v for t, v in item["rows"] if t == "G"), "paras": paras}
        lesson["questions"] = [question(t, v) for t, v in item["rows"] if t.isdigit()]
        fix_not_given(lesson["questions"])
        lesson["reader"] = item["id"]
        reads[item["id"]] = {"title": item["title"].split(" · ")[0], "keys": lesson["vocab"], "i": [split(p) for p in paras]}
        items.append(lesson)
    course("reading", "Reading có câu hỏi", f"{len(items)} bài đọc kèm câu hỏi dạng thi, đáp án và chỗ chứng minh trong bài", f"{len(items)} bài đọc", items)

    items = []
    for item in lessons("writing"):
        lesson = base(item, "writing")
        task, *table = next(v for t, v in item["rows"] if t == "T").split(" || ")
        paras = [v for t, v in item["rows"] if t == "P"]
        lesson["doc"] = {"type": "writing", "task": task, "outline": [v for t, v in item["rows"] if t == "O"], "paras": paras,
                         "table": [[r.split(": ")[0], *r.split(": ")[1].split(" – ")] for r in table],
                         "min": 150 if "Task 1" in item["title"] else 250, "time": 20 if "Task 1" in item["title"] else 40}
        lesson["reader"] = item["id"]
        reads[item["id"]] = {"title": item["title"].replace("Task", "Writing Task"), "keys": lesson["vocab"], "i": [split(p) for p in paras]}
        items.append(lesson)
    course("writing", "Writing", f"{len(items)} đề có dàn ý, bài mẫu và chỗ tự viết có đếm từ, bấm giờ", f"{len(items)} đề", items)
    return courses, reads, tracks


# ---------- kho bài đọc OneStopEnglish ----------

def decode(raw):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", "replace")
    text = re.sub(r"[\x80-\x9f]", lambda m: bytes([ord(m[0])]).decode("cp1252", "replace"), text)
    text = text.translate(str.maketrans("\x18\x19\x1c\x1d\x13\x14", "‘’“”–—"))
    if re.search(r"\wÕ\w|[ÒÓ]", text):  # file gốc từ máy Mac
        text = text.translate(str.maketrans("ÕÔÒÓÐ", "’‘“”–"))
    return text.replace("\ufb01", "fi").replace("\ufb02", "fl").replace("¬", "€").replace("\u00a0", " ")


def words_in(text):
    return re.findall(r"[a-z]+", text.lower())


# chỗ vỡ chữ mà thuật toán không đoán được
BY_HAND = {"intensi ed": "intensified", "re ective": "reflective", "re ectivity": "reflectivity", "re ection": "reflection",
           "Black sh": "Blackfish", "in ltrated": "infiltrated", "’ s ": "’s ", "Mys_ajek": "Myslajek",
           "identi es": "identifies", "“ t”": "“fit”", "unjusti ed": "unjustified", "more un t": "more unfit", " o f ": " of ", "newly quali ed": "newly qualified",
           "rede ne": "redefine", "re llable": "refillable", "to re ll.": "to refill.", "be re lled": "be refilled", "diving re ex": "diving reflex",
           "millimetre ex in": "millimetre flex in", "terri c public": "terrific public"}


class Repair:
    """Chữ fi, fl, ffi bị rớt khi tách từ PDF, và vài chỗ dính chữ: sửa lại dựa trên từ xuất hiện trong cả kho."""

    def __init__(self, texts):
        seen = Counter(w for t in texts for w in set(words_in(t)))
        import dictionary
        book = {w for w in dictionary.entries() if w.isalpha()}
        self.freq = Counter(w for t in texts for w in words_in(t))
        self.ok = {w for w in seen if len(w) > 2 and (w in book or seen[w] >= 4)} - {"lms", "lm", "rst", "nd", "ned", "ght", "eld"}
        self.ok |= set("a i an as at be by do go he if in is it me my no of on or so to up us we am vs tv uk eu un".split())

    def known(self, w):
        w = w.lower()
        return w in self.ok or any(w.endswith(s) and w[:-len(s)] in self.ok for s in ("s", "es", "ed", "ing", "ly", "er", "d"))

    def __call__(self, text):
        # rớt ở đầu từ: để lại hai dấu cách
        def start(m):
            for lig in ("fi", "fl", "Fi", "Fl"):
                if self.known(lig + m[2]):
                    return f"{m[1]} {lig}{m[2]}"
            return m[0]
        text = re.sub(r"(^|[^\s]) {2}([a-z]+)", start, text)
        text = re.sub(r"\s+", " ", text)

        # rớt ở giữa từ: "ef ciency", "signifi cant", "scienti c"
        tokens, out = text.split(" "), []
        for token in tokens:
            joined = None
            if out and re.fullmatch(r"[a-z]+[^\w\s]*(?:s\b)?.*", token):
                a = re.search(r"[A-Za-z]+$", out[-1])
                b = re.match(r"[a-z]+", token)[0]
                if a and not (self.known(a[0]) and self.known(b)):
                    for lig in ("", "fi", "fl", "ff", "ffi"):
                        if (lig or re.search(r"f[fil]+$", a[0])) and self.known(a[0] + lig + b):
                            joined = out[-1] + lig + token
                            break
            if joined:
                out[-1] = joined
            else:
                out.append(token)
        text = " ".join(out)

        def glued(m):
            w = m[0]
            if self.known(w):
                return w
            cuts = [(min(self.freq[w[:i]], self.freq[w[i:]]), i) for i in range(2, len(w) - 1) if w[:i] in self.ok and w[i:] in self.ok]
            best = max(cuts, default=(0, 0))
            return f"{w[:best[1]]} {w[best[1]:]}" if best[0] >= 25 else w
        text = re.sub(r"\b[a-z]{5,}\b", glued, text)
        text = re.sub(r"(\w)- (?!and |or |to )(\w)", r"\1-\2", text)
        text = re.sub(r"\b(fi|fl) (?=[a-z])", r"\1", text)
        for old, new in BY_HAND.items():
            text = text.replace(old, new)
        return text.strip()


LOST = re.compile(r"\b(dont|isnt|doesnt|didnt|wasnt|arent|thats|youve|havent|wont|cant|Im|Ive|hes|shes|theyre|couldnt|Britains|worlds (?:best|most|largest|first))\b")


# Thứ tự hiển thị chủ đề (mã bài không đổi). Chủ đề chưa soạn cứ để sẵn, chưa có thì bỏ qua.
TOPIC_ORDER = [
    # 1. Xã hội và con người
    "Giáo dục", "Xã hội", "Gia đình và các mối quan hệ", "Tâm lý và hành vi", "Ngôn ngữ và giao tiếp",
    "Tội phạm và pháp luật", "Lịch sử và di sản", "Nghệ thuật và văn hoá", "Truyền thông và quảng cáo",
    # 2. Thiên nhiên và khoa học
    "Môi trường", "Thiên tai và thời tiết", "Động vật và thiên nhiên", "Năng lượng và tài nguyên",
    "Khoa học và vũ trụ", "Công nghệ", "Sức khoẻ", "Sức khoẻ tinh thần và cân bằng cuộc sống",
    # 3. Đời sống đô thị và du lịch
    "Thức ăn và nông nghiệp", "Thành phố và nhà ở", "Giao thông và vận tải", "Thể thao và du lịch", "Du lịch và khách sạn",
    # 4. Kinh tế và công việc
    "Việc làm và kinh doanh", "Mua sắm và tiêu dùng", "Tài chính cá nhân", "Bán hàng và kinh doanh nhỏ",
    "Kinh doanh và giao tiếp công việc", "Giao tiếp công sở nâng cao",
    # 5. Hội thoại thực tế
    "Hội thoại mua bán thường ngày", "Hội thoại: Đời sống hằng ngày", "Hội thoại: Ăn uống", "Hội thoại: Du lịch",
    "Hội thoại: Công việc", "Hội thoại: Giao tiếp xã hội", "Hội thoại: Sức khoẻ và y tế", "Hội thoại: Nhà ở",
    "Hội thoại: Ngân hàng và dịch vụ", "Hội thoại: Học tập và trường lớp",
    # 6. Từ vựng
    "Từ vựng: Giáo dục", "Từ vựng: Xã hội", "Từ vựng: Công việc", "Từ vựng: Kinh tế", "Từ vựng: Chính phủ",
    "Từ vựng: Môi trường", "Từ vựng: Khoa học", "Từ vựng: Công nghệ", "Từ vựng: Truyền thông", "Từ vựng: Sức khoẻ",
]


def library(corpus):
    folder = corpus / "Texts-Together-OneCSVperFile"
    tables = {p.stem: list(csv.reader(io.StringIO(decode(p.read_bytes())))) for p in folder.glob("*.csv")}
    fix = Repair([c for t in tables.values() for r in t for c in r])
    topics, reads = [], {}
    for line in (SRC / "bai-doc.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            topics.append({"title": line[2:], "items": []})
            continue
        if not line.strip():
            continue
        name, title, vi = line.split(" | ")
        header, *rows = tables[name if name in tables else name.rstrip()]
        order = [next(i for i, h in enumerate(header) if h.strip().lower().startswith(k)) for k in ("ele", "int", "adv")]
        levels = {k: [split(fix(r[i].replace("\n", " "))) for r in rows if i < len(r) and r[i].strip()] for k, i in zip("eia", order)}
        levels = {k: [p for p in v if p and p[0].lower().strip() not in ("elementary", "intermediate", "advanced")] for k, v in levels.items()}
        everything = " ".join(s for v in levels.values() for p in v for s in p)
        lost = len(LOST.findall(everything))
        if lost > 2:
            print("bỏ (mất dấu nháy):", name, lost)
            continue
        code = "rd-" + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
        reads[code] = {"title": title, "vi": vi, "ose": True, **levels}
        topics[-1]["items"].append([code, title, vi, *(len(re.findall(r"\w+", " ".join(s for p in levels[k] for s in p))) for k in "eia")])
        odd = [w for w in set(re.findall(r"(?<![\w’'-])[a-z]{1,}(?![\w’'-])", everything)) if not fix.known(w)]
        if odd:
            print(name, "·", " ".join(sorted(odd)[:14]))
    own_topics(topics, reads)
    hoithoai_topics(topics, reads)
    wordatlas_topics(topics, reads)
    merged = []
    for t in topics:  # cùng tên chủ đề (bài tự soạn nối thêm vào kho có sẵn) thì gộp, bài của kho có sẵn đứng trước
        same = next((m for m in merged if m["title"] == t["title"]), None)
        if same is None:
            merged.append(t)
        elif t["items"] and t["items"][0][0].startswith("rd-t"):
            same["items"].extend(t["items"])
        else:
            same["items"] = t["items"] + same["items"]
    topics[:] = merged
    topics.sort(key=lambda t: TOPIC_ORDER.index(t["title"]) if t["title"] in TOPIC_ORDER else len(TOPIC_ORDER))
    return topics, reads


def own_topics(topics, reads):
    """Chủ đề bài đọc tự soạn: noi-dung/chude-*.txt. Mỗi bài một mức (e dễ, i vừa, a khó).
    Dòng '# Tên chủ đề'; mỗi bài '@ mức | Tiêu đề | Nghĩa | từ=nghĩa; từ=nghĩa' rồi các đoạn văn, mỗi đoạn một dòng."""
    seen = {}
    for path in sorted(SRC.glob("chude-*.txt")):
        for block in re.split(r"(?m)^(?=# )", path.read_text(encoding="utf-8")):
            if not block.strip():
                continue
            head, *body = block.strip().split("\n@ ")
            title_t = head[2:].strip()
            if title_t not in seen:
                seen[title_t] = next((t for t in topics if t["title"] == title_t), None)
                if seen[title_t] is None:
                    seen[title_t] = {"title": title_t, "items": []}
                    topics.append(seen[title_t])
            topic, n_topic = seen[title_t], list(seen).index(title_t) + 1
            for piece in body:
                n = len(topic["items"]) + 1
                first, *paras = piece.strip().splitlines()
                lv, title, vi, keys = [x.strip() for x in (first.split("|") + [""])[:4]]
                assert lv in ("e", "i", "a") and title and vi, (path.name, first)
                paras = [x.strip() for x in paras if x.strip()]
                assert 2 <= len(paras) <= 4, (path.name, title)
                code = f"rd-t{n_topic:02d}-{n:02d}"
                kv = [k.split("=", 1) for k in keys.split(";") if "=" in k]
                reads[code] = {"title": title, "vi": vi, "keys": [[a.strip(), b.strip()] for a, b in kv], lv: [split(x) for x in paras]}
                words = len(re.findall(r"\w+", " ".join(paras)))
                topic["items"].append([code, title, vi, *(words if k == lv else 0 for k in "eia")])


HT = HERE / "nguon" / "ngoai" / "hoithoai" / "src" / "data"
HT_TOPICS = [("daily", "Hội thoại: Đời sống hằng ngày"), ("travel", "Hội thoại: Du lịch"), ("food", "Hội thoại: Ăn uống"),
             ("work", "Hội thoại: Công việc"), ("social", "Hội thoại: Giao tiếp xã hội")]
HT_LEVELS = {"beginner": "e", "intermediate": "i", "advanced": "a"}
HT_MAX = 30  # số hội thoại mỗi chủ đề, mỗi mức


def hoithoai_topics(topics, reads):
    """Hội thoại đời thường (lin-says/everyday-english-conversations, CC BY 4.0): mỗi hội thoại thành một bài đọc, cứ 2 câu một đoạn."""
    import csv
    if not (HT / "scenes.jsonl").exists():
        return
    phrases = {}
    for r in csv.DictReader(open(HT / "key_phrases.csv", encoding="utf-8", newline="")):
        phrases.setdefault(r["scene_id"], []).append((r["en"].strip().rstrip(".?!"), r["meaning_vi"].strip()))
    scenes = [json.loads(x) for x in open(HT / "scenes.jsonl", encoding="utf-8") if x.strip()]
    for ti, (key, name) in enumerate(HT_TOPICS, 1):
        topic = {"title": name, "items": []}
        for lvname, lv in HT_LEVELS.items():
            pick = [x for x in scenes if x["topic"] == key and x["level"] == lvname][:HT_MAX]
            for sc in pick:
                lines = [l["en"].strip() for l in sc["lines"] if l["en"].strip()]
                if not 4 <= len(lines) <= 14:
                    continue
                paras = [" ".join(lines[i:i + 2]) for i in range(0, len(lines), 2)]
                n = len(topic["items"]) + 1
                code = f"rd-h{ti}-{n:03d}"
                keys = [[a, b] for a, b in phrases.get(sc["id"], [])[:4] if a and b]
                reads[code] = {"title": sc["title"]["en"], "vi": sc["title"].get("vi", ""), "keys": keys, lv: [split(x) for x in paras]}
                words = len(re.findall(r"\w+", " ".join(paras)))
                topic["items"].append([code, sc["title"]["en"], sc["title"].get("vi", ""), *(words if k == lv else 0 for k in "eia")])
        topics.append(topic)


WA = HERE / "nguon" / "ngoai" / "wordatlas" / "src" / "data" / "word-atlas.json"
WA_TOPICS = [("education", "Từ vựng: Giáo dục"), ("society", "Từ vựng: Xã hội"), ("work", "Từ vựng: Công việc"),
             ("environment", "Từ vựng: Môi trường"), ("technology", "Từ vựng: Công nghệ"), ("health", "Từ vựng: Sức khoẻ"),
             ("economy", "Từ vựng: Kinh tế"), ("science", "Từ vựng: Khoa học"), ("media", "Từ vựng: Truyền thông"),
             ("government", "Từ vựng: Chính phủ")]
WA_PER_TOPIC = 60  # từ mỗi chủ đề (B1 → dễ, B2 → vừa, C1 → khó), 5 từ một bài


WA_EXTRA = {"environment": ["nature"], "media": ["arts", "technology"], "government": ["society"], "economy": ["work"],
            "technology": ["science"], "science": ["nature"], "work": ["economy"], "health": ["emotion"], "education": ["thinking"]}


def wordatlas_words():
    """Mỗi chủ đề lấy tới 100 từ cho từng mức: dễ = B1, A2, A1; vừa = B2; khó = C1, C2. Thiếu thì bù từ chủ đề gần nghĩa (WA_EXTRA)."""
    d = json.loads(WA.read_text(encoding="utf-8")) if WA.exists() else []
    out = []
    levels = {"e": ("B1", "A2", "A1"), "i": ("B2",), "a": ("C1", "C2")}
    for key, name in WA_TOPICS:
        chosen = {lv: [] for lv in levels}
        seen = set()
        for topic in [key] + WA_EXTRA.get(key, []):
            ws = [x for x in d if x["topic"] == topic and x["senses"] and x["ex"] and " " not in x["w"]]
            ws.sort(key=lambda x: x["w"])
            for lv, grades in levels.items():
                for g in grades:
                    for x in ws:
                        if x["cefr"] == g and x["w"] not in seen and len(chosen[lv]) < 100:
                            chosen[lv].append(x)
                            seen.add(x["w"])
        out.append((key, name, chosen))
    return out


def wordatlas_topics(topics, reads):
    """Từ vựng theo chủ đề (Word Atlas, CC BY 4.0): 5 từ một bài, đoạn văn là câu ví dụ, nghĩa tiếng Việt do máy dịch từ định nghĩa tiếng Anh."""
    dich = json.loads((HERE / "dich.json").read_text(encoding="utf-8")) if (HERE / "dich.json").exists() else {}
    label = {"e": "B1", "i": "B2", "a": "C1"}
    for ti, (key, name, chosen) in enumerate(wordatlas_words(), 1):
        topic = {"title": name, "items": []}
        for lv in "eia":
            group = chosen[lv]
            for at in range(0, len(group) - 4, 5):
                part = group[at:at + 5]
                n = len(topic["items"]) + 1
                code = f"rd-w{ti}-{n:03d}"
                paras = [x["ex"][0]["en"].strip() for x in part]
                paras = [" ".join(paras[:2]), " ".join(paras[2:4]), paras[4]]
                keys = [[x["w"], dich[x["senses"][0]["en"]].strip().rstrip(".")] for x in part if x["senses"][0]["en"] in dich]
                title = ", ".join(x["w"] for x in part)
                grade = label[lv]
                reads[code] = {"title": title, "vi": f"{name[9:]} ({grade})", "keys": keys, lv: [split(x) for x in paras]}
                words = len(re.findall(r"\w+", " ".join(paras)))
                topic["items"].append([code, title, f"{name[9:]} ({grade})", *(words if k == lv else 0 for k in "eia")])
        topics.append(topic)


# ---------- dịch, thu giọng ----------

def translate(texts):
    path = HERE / "dich.json"
    done = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    todo = sorted({t for t in texts if t not in done}, key=len)
    print("cần dịch", len(todo), "/", len(set(texts)), flush=True)
    if todo:
        import speech
        import translator
        speech._add_cuda_dlls()
        import ctranslate2
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(translator.MODEL, src_lang="eng_Latn")
        try:
            model = ctranslate2.Translator(str(translator.converted()), device="cuda", compute_type="int8")
            model.translate_batch([["▁Hello", "</s>", "eng_Latn"]], target_prefix=[["vie_Latn"]])
            print("dịch bằng GPU", flush=True)
        except Exception as error:
            print("dịch bằng CPU:", error, flush=True)
            model = ctranslate2.Translator(str(translator.converted()), device="cpu", compute_type="int8", intra_threads=8)
        for at in range(0, len(todo), 64):
            batch = todo[at:at + 64]
            result = model.translate_batch([tok.convert_ids_to_tokens(tok.encode(t)) for t in batch],
                                           target_prefix=[["vie_Latn"]] * len(batch), beam_size=4, max_batch_size=16,
                                           no_repeat_ngram_size=4, max_decoding_length=250)
            for t, r in zip(batch, result):
                done[t] = tok.decode(tok.convert_tokens_to_ids(r.hypotheses[0][1:]), skip_special_tokens=True)
            path.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")
            if at % 640 == 0:
                print(at + len(batch), "/", len(todo), flush=True)
    return done


def sid(text):
    """Mã câu (cyrb53, khớp với ielts.js) để đặt tên tệp audio từng câu của kho bài đọc."""
    m32 = 0xFFFFFFFF
    imul = lambda a, b: (a * b) & m32
    h1, h2 = 0xdeadbeef, 0x41c6ce57
    data = text.strip().encode("utf-16-le")
    for i in range(0, len(data), 2):
        ch = data[i] | data[i + 1] << 8
        h1 = imul(h1 ^ ch, 2654435761)
        h2 = imul(h2 ^ ch, 1597334677)
    h1 = imul(h1 ^ (h1 >> 16), 2246822507) ^ imul(h2 ^ (h2 >> 13), 3266489909)
    h2 = imul(h2 ^ (h2 >> 16), 2246822507) ^ imul(h1 ^ (h1 >> 13), 3266489909)
    n = 4294967296 * (2097151 & h2) + (h1 & m32)
    out = ""
    while n:
        n, r = divmod(n, 36)
        out = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + out
    return out or "0"


AUDIO2 = HERE.parent / "hoc-ielts-am-thanh" / "audio" / "s"  # kho phụ: mức Khó của bài OneStopEnglish


MOVED = ("rd-h", "rd-w", "rd-dl-", "rd-dn-", "rd-ha-", "rd-hn-", "rd-sg-", "rd-hu-", "rd-nt-", "rd-pq-", "rd-hl-", "rd-sh-", "rd-nb-", "rd-mt-", "rd-qb-", "rd-mn-", "rd-qn-", "rd-bm-", "rd-cd-", "rd-dc-") + tuple(f"rd-t{n:02d}-" for n in range(7, 40))  # chủ đề thêm sau 17/12/2026: audio ghi sang kho phụ


def folder_of(data, lv):
    return AUDIO2 if data["ose"] and lv == "a" or data["id"].startswith(MOVED) else HERE / "audio" / "s"


def sentences_of(data, lv):
    return [data["title"]] + [x[1] for x in data["lv"][lv]]


def record_sentences(scope, topics):
    """Thu từng câu của kho bài đọc (own = bài tự soạn, ose = OneStopEnglish mức vừa) thành audio/s/<mã>.mp3."""
    import numpy as np
    from kokoro import KPipeline
    (HERE / "audio" / "s").mkdir(exist_ok=True)
    todo = {}
    levels = os.environ.get("LEVELS", "i").split(",")
    only = {x[0] for x in topics[int(os.environ["TOPIC"])]["items"]} if os.environ.get("TOPIC") else None
    for f in sorted((HERE / "read").glob("rd-*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if scope == "own" and d["ose"] or scope == "ose" and not d["ose"] or only is not None and d["id"] not in only:
            continue
        for lv in d["lv"]:
            if scope == "ose" and lv not in levels:
                continue
            for t in sentences_of(d, lv):
                if not (folder_of(d, lv) / f"{sid(t)}.mp3").exists():
                    todo[sid(t)] = (t.strip(), folder_of(d, lv))
    k, n = (int(x) for x in os.environ.get("SHARD", "0/1").split("/"))
    ids = sorted(todo)[k::n]
    print("câu cần thu", len(ids), "/", len(todo), flush=True)
    if not ids:
        return
    AUDIO2.mkdir(parents=True, exist_ok=True)
    pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    for at, key in enumerate(ids, 1):
        text, out_dir = todo[key]
        wav = np.concatenate([np.asarray(a, np.float32) for _, _, a in pipe(text, voice="af_heart", speed=0.95)])
        pcm = np.concatenate([np.zeros(2400, np.float32), wav, np.zeros(3600, np.float32)]).tobytes()
        tmp = out_dir / f"{key}.tmp.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", "24000", "-ac", "1", "-i", "-", "-b:a", "64k", str(tmp)], input=pcm, check=True)
        tmp.replace(out_dir / f"{key}.mp3")
        if at % 50 == 0:
            print("thu", at, "/", len(ids), flush=True)


def record(tracks, vi):
    """Thu từng câu rồi ghép, nên biết chính xác câu nào nằm ở giây nào."""
    import numpy as np
    pipes = {}
    only = tuple(x for x in os.environ.get("CHI", "").split(",") if x)
    for tid, rows in tracks.items():
        if only and not tid.startswith(only):
            continue
        target, lines = HERE / "audio" / f"{tid}.mp3", HERE / "lines" / f"{tid}.json"
        voices = TOEIC_VOICES if tid.startswith("p-t") else VOICES
        if target.exists() and lines.exists() and [x[2] for x in json.loads(lines.read_text(encoding="utf-8"))] == [s for _, s in rows]:
            lines.write_text(json.dumps([[*x[:3], vi.get(x[2], "")] for x in json.loads(lines.read_text(encoding="utf-8"))],
                                        ensure_ascii=False), encoding="utf-8")
            continue
        from kokoro import KPipeline
        for lang in "ab":
            if lang not in pipes:
                pipes[lang] = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")
        parts, out, at, last = [], [], 0.4, None
        parts.append(np.zeros(int(24000 * 0.4), np.float32))
        for who, text in rows:
            gap = 0.0 if last is None else (0.75 if who != last else (1.2 if re.match(r'p-t(1\d\d|200)$', tid) else 0.35))
            parts.append(np.zeros(int(24000 * gap), np.float32))
            at += gap
            wav = np.concatenate([np.asarray(a, np.float32) for _, _, a in pipes["a" if voices[who][0] == "a" else "b"](text, voice=voices[who], speed=0.95)])
            out.append([round(at, 2), round(at + len(wav) / 24000, 2), text, vi.get(text, "")])
            parts.append(wav)
            at += len(wav) / 24000
            last = who
        pcm = np.concatenate([*parts, np.zeros(12000, np.float32)]).tobytes()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", "24000", "-ac", "1", "-i", "-", "-b:a", "64k", str(target)],
                       input=pcm, check=True)
        lines.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        print("thu", tid, round(at), "giây", flush=True)


def main():
    for folder in ("audio", "lines", "read"):
        (HERE / folder).mkdir(exist_ok=True)
    courses, reads, tracks = own()
    t_courses, t_plan, t_reads, t_tracks = toeic()
    reads.update(t_reads)
    tracks.update(t_tracks)
    topics, more = library(Path(sys.argv[1]))
    reads.update(more)
    plan = [{"days": [{"lessons": ["p-" + x for x in week.split()][n:n + 1], "note": ""} for n in range(5)]} for week in DAYS.split("|")]
    sp = sorted(l["id"] for c in courses if c["id"] == "p-speaking" for sec in c["sections"] for l in sec["lessons"])
    li = sorted(l["id"] for c in courses if c["id"] == "p-listening" for sec in c["sections"] for l in sec["lessons"])
    sp, li = [x for x in sp if int(x[3:]) > 10], [x for x in li if int(x[3:]) > 8]
    more_days = [[x for x in (sp[i:i + 1] + li[i:i + 1])] for i in range(max(len(sp), len(li)))]
    rd = sorted((l["id"] for c in courses if c["id"] == "p-reading" for sec in c["sections"] for l in sec["lessons"]), key=lambda x: int(x[3:]))
    wr = sorted((l["id"] for c in courses if c["id"] == "p-writing" for sec in c["sections"] for l in sec["lessons"]), key=lambda x: int(x[3:]))
    rd, wr = [x for x in rd if int(x[3:]) > 8], [x for x in wr if int(x[3:]) > 4]
    more_days += [[x for x in (rd[i:i + 1] + wr[i:i + 1])] for i in range(max(len(rd), len(wr)))]
    for i in range(0, len(more_days), 5):
        plan.append({"days": [{"lessons": d, "note": ""} for d in more_days[i:i + 5]]})
    known = {l["id"] for c in courses for s in c["sections"] for l in s["lessons"]}
    used = [x for w in plan for d in w["days"] for x in d["lessons"]]
    assert sorted(used) == sorted(known), set(known) ^ set(used)
    print("bài", len(known), "· bài đọc", len(more), "· track", len(tracks), flush=True)
    if "--thu" in sys.argv:
        return
    # bài đọc được trang web dịch trực tuyến khi mở, nên chỉ dịch sẵn câu của bài nghe và nói
    sentences = [s for rows in tracks.values() for _, s in rows]
    vi = translate(sentences)
    for code, r in reads.items():
        data = {"id": code, "title": r["title"], "vi": r.get("vi", ""), "keys": r.get("keys", []), "ose": bool(r.get("ose")),
                "lv": {k: [[n, s] for n, p in enumerate(r[k], 1) for s in p] for k in "eia" if k in r}}
        have = [k for k in data["lv"] if all((folder_of(data, k) / f"{sid(t)}.mp3").exists() for t in sentences_of(data, k))]
        data["au"] = [k for k in have if folder_of(data, k) != AUDIO2]
        data["au2"] = [k for k in have if folder_of(data, k) == AUDIO2]
        (HERE / "read" / f"{code}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    audio = {}
    for f in (HERE / "read").glob("rd-*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        audio[d["id"]] = "".join(k for k in "eia" if k in d["au"] + d["au2"])
    for topic in topics:
        for item in topic["items"]:
            item[6:] = [audio.get(item[0], "")]
    (HERE / "toeic.json").write_text(json.dumps({"courses": t_courses, "plan": t_plan}, ensure_ascii=False), encoding="utf-8")
    (HERE / "content.json").write_text(json.dumps({"courses": courses, "plan": plan, "library": topics}, ensure_ascii=False), encoding="utf-8")
    import tour  # bài nói hướng dẫn viên (noi-dung/tour/): thêm lại vào đầu kho bài đọc
    tour.main()
    if "--cau" in sys.argv:
        record_sentences(sys.argv[sys.argv.index("--cau") + 1], topics)
    else:
        record(tracks, vi)
    print("xong", flush=True)


if __name__ == "__main__":
    main()
