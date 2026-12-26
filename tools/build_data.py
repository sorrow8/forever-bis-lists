# Builds ForeverBisLists/Data.lua from the Wowhead Forever BiS guides of every class.
# Run: python -I tools/build_data.py
# Every slot table of a guide becomes a ranked list, in the guide's own order.
import concurrent.futures
import datetime
import json
import os
import re
import urllib.request

BASE = "https://www.wowhead.com/forever/"
# class token, spec key, tab name, guide[, the guide's own tab when it lists several builds]
GUIDES = [
    ("WARRIOR", "arms", "Arms", "guide/classes/warrior/arms/bis-gear"),
    ("WARRIOR", "fury", "Fury", "guide/classes/warrior/fury/bis-gear"),
    ("WARRIOR", "protection", "Protection", "guide/classes/warrior/protection/bis-gear"),
    ("PALADIN", "holy", "Holy", "guide/classes/paladin/holy/bis-gear"),
    ("PALADIN", "protection", "Protection", "guide/classes/paladin/protection/bis-gear"),
    ("PALADIN", "retribution", "Retribution", "guide/classes/paladin/retribution/bis-gear"),
    ("HUNTER", "beast-mastery", "Beast Mastery", "guide/classes/hunter/beast-mastery/bis-gear"),
    ("HUNTER", "marksmanship", "Marksmanship", "guide/classes/hunter/marksmanship/bis-gear"),
    ("HUNTER", "survival-weaving", "Survival Weaving", "guide/classes/hunter/survival/bis-gear", "Melee Weaving"),
    ("HUNTER", "survival-melee", "Survival Melee", "guide/classes/hunter/survival/bis-gear", "Full Melee"),
    ("ROGUE", "assassination", "Assassination", "guide/classes/rogue/assassination/bis-gear"),
    ("ROGUE", "combat", "Combat", "guide/classes/rogue/combat/bis-gear"),
    ("ROGUE", "subtlety", "Subtlety", "guide/classes/rogue/subtlety/bis-gear"),
    ("PRIEST", "discipline", "Discipline", "guide/classes/priest/discipline/bis-gear"),
    ("PRIEST", "holy", "Holy", "guide/classes/priest/holy/bis-gear"),
    ("PRIEST", "shadow", "Shadow", "guide/classes/priest/shadow/bis-gear"),
    ("SHAMAN", "elemental", "Elemental", "guide/classes/shaman/elemental/bis-gear"),
    ("SHAMAN", "enhancement", "Enhancement", "guide/classes/shaman/enhancement/bis-gear"),
    ("SHAMAN", "restoration", "Restoration", "guide/classes/shaman/restoration/bis-gear"),
    ("MAGE", "arcane", "Arcane", "guide/classes/mage/arcane/bis-gear"),
    ("MAGE", "fire", "Fire", "guide/classes/mage/fire/bis-gear"),
    ("MAGE", "frost", "Frost", "guide/classes/mage/frost/bis-gear"),
    ("WARLOCK", "affliction", "Affliction", "guide/classes/warlock/affliction/bis-gear"),
    ("WARLOCK", "demonology", "Demonology", "guide/classes/warlock/demonology/bis-gear"),
    ("WARLOCK", "destruction", "Destruction", "guide/classes/warlock/destruction/bis-gear"),
    ("DRUID", "balance", "Balance", "guide/classes/druid/balance/bis-gear"),
    ("DRUID", "feral-dps", "Feral DPS", "guide=35234"),
    ("DRUID", "feral-tank", "Feral Tank", "guide=35308"),
    ("DRUID", "restoration", "Restoration", "guide/classes/druid/restoration/bis-gear"),
]
UA = {"User-Agent": "Mozilla/5.0"}
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "ForeverBisLists", "Data.lua")
CACHE = os.path.join(HERE, ".cache")
BS = chr(92)
TAG = re.compile(r"\[/?[a-z0-9]+[^\]]*\]")
WS = re.compile(r"\s+")
ENT = re.compile(r"\[(npc|quest|zone|currency|faction|spell|skill|object|item)=(\d+)[^\]]*\]")
SIDE = re.compile(r"side_(alliance|horde)|icons/(alliance|horde)\.png|(27798)\.png")

# heading keyword -> (label, inventory slots); the first match wins
SLOT_KEYS = [
    ("Non-Dagger Main-Hand", "Main Hand (no dagger)", [16]), ("Dagger Main-Hand", "Main Hand (dagger)", [16]),
    ("Main-Hand", "Main Hand", [16]), ("Two-Handed", "Two-Hand", [16]), ("One-Handed", "One-Hand", [16]),
    ("Off-Hand", "Off Hand", [17]), ("Offhand", "Off Hand", [17]), ("Off Hand", "Off Hand", [17]),
    ("Shield", "Shield", [17]),
    ("Ranged", "Ranged", [18]), ("Wand", "Wand", [18]), ("Libram", "Libram", [18]), ("Idol", "Idol", [18]),
    ("Relic", "Relic", [18]), ("Weapon", "Weapon", [16]),
    ("Head", "Head", [1]), ("Neck", "Neck", [2]), ("Shoulder", "Shoulders", [3]), ("Back", "Back", [15]),
    ("Chest", "Chest", [5]), ("Wrist", "Wrists", [9]), ("Hand", "Hands", [10]), ("Waist", "Waist", [6]),
    ("Leg", "Legs", [7]), ("Feet", "Feet", [8]), ("Ring", "Rings", [11, 12]), ("Trinket", "Trinkets", [13, 14]),
]
ORDER = ["Head", "Neck", "Shoulders", "Back", "Chest", "Wrists", "Hands", "Waist", "Legs", "Feet", "Rings", "Trinkets",
         "Weapon", "Main Hand", "Main Hand (no dagger)", "Main Hand (dagger)", "One-Hand", "Two-Hand", "Off Hand",
         "Shield", "Ranged", "Wand", "Libram", "Idol", "Totem", "Relic"]


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")


# Names --------------------------------------------------------------------

os.makedirs(CACHE, exist_ok=True)
NAMES_FILE = os.path.join(CACHE, "names.json")
try:
    NAMES = json.load(open(NAMES_FILE, encoding="utf-8"))
except Exception:
    NAMES = {}


def lookup(kind, ident):
    key = "%s:%s" % (kind, ident)
    had = NAMES.get(key)
    if key in NAMES and not (kind == "item" and had and "lv" not in had):
        return had
    val = None
    if kind in ("item", "npc", "quest", "zone", "currency", "spell", "object"):
        try:
            d = json.loads(fetch("https://nether.wowhead.com/forever/tooltip/%s/%s" % (kind, ident)))
            if d.get("name"):
                val = {"n": d["name"], "q": d.get("quality"), "i": d.get("icon")}
                zone = (d.get("map") or {}).get("zone") if kind == "npc" else None
                if zone:
                    val["z"] = zone
                if kind == "item":
                    text = WS.sub(" ", re.sub(r"<[^>]+>", " ", d.get("tooltip") or ""))
                    val["req"] = re.findall(r"Requires ([A-Z][A-Za-z' ]+?) - (Friendly|Honored|Revered|Exalted)", text)
                    lv = re.search(r"Item Level (\d+)", text)
                    val["lv"] = int(lv.group(1)) if lv else 0
                    drop = re.search(r"Dropped by: (.+?) Drop Chance", text)
                    val["drop"] = drop.group(1).strip() if drop else ""
        except Exception:
            val = None
    if val is None and kind == "quest":
        # a guide sometimes writes an npc id into a quest tag
        try:
            d = json.loads(fetch("https://nether.wowhead.com/forever/tooltip/npc/%s" % ident))
            if d.get("name"):
                val = {"n": d["name"], "npc": True}
        except Exception:
            val = None
    if val is None and had:
        return had  # the request failed: keep what was known, and ask again next time
    NAMES[key] = val
    return val


# names the guide pages themselves print in their links (factions and skills have no tooltip)
PAGE_NAMES = {}


def read_page_names(html):
    pat = r'/forever/(faction|skill|zone|item|npc|quest|spell|object|currency)=(\d+)(?:/([a-z0-9-]+))?"[^>]*>([^<]*)</a>'
    for kind, ident, slug, text in re.findall(pat, html):
        # a link can carry any text the author typed: take it only when it is the thing's own name
        text = text.strip()
        if text and slug and re.sub(r"[^a-z0-9]+", "-", text.lower().replace("'", "")).strip("-") == slug:
            PAGE_NAMES["%s:%s" % (kind, ident)] = text
    small = {"Of", "The", "And", "In"}
    for kind, ident, slug in re.findall(r"/forever/(faction|skill|zone)=(\d+)/([a-z0-9-]+)", html):
        words = slug.replace("-", " ").title().split()
        words = [w.lower() if k and w in small else w for k, w in enumerate(words)]
        PAGE_NAMES.setdefault("%s:%s" % (kind, ident), " ".join(words))


UNRESOLVED = set()


def name_of(kind, ident):
    key = "%s:%s" % (kind, ident)
    val = NAMES.get(key)
    name = val["n"] if val else PAGE_NAMES.get(key)
    if not name:
        UNRESOLVED.add(key)  # the guide links something Wowhead has no name for: leave it out
        return ""
    if kind == "quest" and not (val and val.get("npc")):
        return "Quest: " + name
    return name


def prefetch(keys):
    # an item cached before its level and "Dropped by" line were kept is asked for again
    todo = [k for k in sorted(set(keys)) if "%s:%s" % k not in NAMES
            or (k[0] == "item" and NAMES["%s:%s" % k] and "lv" not in NAMES["%s:%s" % k])]
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda k: lookup(*k), todo))
    json.dump(NAMES, open(NAMES_FILE, "w", encoding="utf-8"))


# Parsing ------------------------------------------------------------------

def unescape(s):
    s = s.replace(BS + "r" + BS + "n", "\n").replace(BS + "n", "\n").replace(BS + "/", "/").replace(BS + '"', '"')
    return re.sub(re.escape(BS) + "u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), s)


def plain(s):
    return WS.sub(" ", TAG.sub("", s)).strip()


def side_in(text):
    # the faction a piece of text is marked for; marks of both factions in it mean "everyone"
    found = set()
    for m in SIDE.finditer(text):
        word = m.group(1) or m.group(2)
        found.add("A" if (m.group(3) or word == "alliance") else "H")
    return found.pop() if len(found) == 1 else ""


def cell_lines(raw):
    return [x for x in raw.replace("[br]", "\n").split("\n") if x.strip()]


def parse_items(raw):
    # items of a cell in order, each with its faction mark and the note written next to it
    tokens = []
    for m in re.finditer(r"side_(alliance|horde)|icons/(alliance|horde)\.png|(27798)\.png|\[item=(\d+)", raw):
        if m.group(4):
            tokens.append(("item", int(m.group(4))))
        else:
            tokens.append(("side", side_in(m.group(0))))
    items = [t[1] for t in tokens if t[0] == "item"]
    sides = {}
    marks_first = bool(tokens) and tokens[0][0] == "side"
    pending, last = "", None
    for kind, val in tokens:
        if kind == "side":
            if marks_first:
                pending = val
            elif last is not None:
                sides[last] = val
        else:
            last = val
            if marks_first and pending:
                sides[val] = pending
                pending = ""
    notes, current = {}, None
    for line in cell_lines(raw):
        ids = re.findall(r"\[item=(\d+)", line)
        text = plain(re.sub(r"\[item=\d+[^\]]*\]", "", line))
        if ids:
            current = int(ids[-1])
        if text and current is not None:
            notes[current] = (notes.get(current, "") + " " + text).strip()
    # "Set:" followed by a set link has no text left once the link is gone
    notes = {i: re.sub(r"\s*\b[A-Za-z]+:\s*$", "", n).strip() for i, n in notes.items()}
    return [(i, sides.get(i, ""), notes.get(i, "")) for i in items]


def parse_source(raw):
    # lines of a source cell: text with entity ids still in it, faction mark, reputation ids
    out = []
    for line in cell_lines(raw):
        stripped = line.strip()
        text = re.sub(r"\[url=[^\]]*\](.*?)\[/url\]", r"\1", stripped)
        text = re.sub(r"\[icon[^\]]*\]|\[/icon\]|\[img[^\]]*\]", "", text)
        entry = {"raw": text, "side": side_in(stripped), "factions": re.findall(r"\[faction=(\d+)", stripped)}
        if not entry["side"]:
            words = {(a or b).lower() for a, b in re.findall(r"\((Alliance|Horde)(?: only)?\)|\b(Alliance|Horde) only\b", plain(stripped), re.I)}
            if len(words) == 1:
                entry["side"] = "A" if words.pop() == "alliance" else "H"
        small = stripped.startswith("[small]")
        if small and out:
            out[-1].setdefault("extra", []).append(text)
            out[-1]["factions"] += entry["factions"]
            out[-1]["side"] = out[-1]["side"] or entry["side"]
        elif TAG.sub("", text).strip() or ENT.search(text):
            out.append(entry)
    return out


def source_text(entry):
    def fmt(t):
        t = ENT.sub(lambda m: name_of(m.group(1), m.group(2)), t)
        t = plain(t)
        t = re.sub(r"\(\s*\)", "", t)  # brackets left empty by a name that could not be resolved
        t = WS.sub(" ", t).strip(" -/,:")
        whole = re.fullmatch(r"\(([^()]*)\)", t)
        return whole.group(1).strip() if whole else t
    text = fmt(entry["raw"])
    extra = [x for x in (fmt(e) for e in entry.get("extra", [])) if x]
    if extra:
        text = "%s (%s)" % (text, ", ".join(extra)) if text else ", ".join(extra)
    return text


# Raid instances: a row that drops there belongs to phase 1, not to the pre-raid list.
# Mount Hyjal is the open zone around the two Forever raids: its quests and vendors are not raid loot.
RAID_ZONES = {"Molten Core", "Onyxia's Lair", "Blackwing Lair", "Zul'Gurub", "Ruins of Ahn'Qiraj", "Temple of Ahn'Qiraj",
              "Ahn'Qiraj", "Naxxramas", "Hyjal Summit", "The Barrow Deeps", "Barrow Deeps"}
# "The Watchers" is the reputation of the Barrow Deeps raid; "Raid Drop" is what a guide writes while
# the boss is not known yet.
RAID_WORDS = re.compile("Molten Core|Onyxia|Blackwing Lair|Zul'Gurub|Ahn'Qiraj|Naxxramas|Hyjal Summit|Barrows? Deeps?|"
                        "The Watchers|Raid Drop|Not Currently Available", re.I)
# names of the bosses that live in a raid, filled once the names are fetched: a guide sometimes
# types a boss's name as plain text, with no link and no raid next to it
RAID_BOSSES = set()


def learn_raid_bosses(specs):
    for key, val in NAMES.items():
        if val and key.startswith("npc:") and val.get("z") and name_of("zone", val["z"]) in RAID_ZONES:
            RAID_BOSSES.add(val["n"])
    # Wowhead gives no zone for some bosses (Onyxia): a line that links one and names the raid tells
    for sp in specs:
        for s in sp["slots"]:
            for r in s["rows"]:
                for line in r["src"]:
                    raw = " ".join([line["raw"]] + line.get("extra", []))
                    npcs = [i for k, i in ENT.findall(raw) if k == "npc"]
                    if len(npcs) == 1 and RAID_WORDS.search(source_text(line)):
                        boss = NAMES.get("npc:" + npcs[0])
                        if boss and not boss.get("z"):
                            RAID_BOSSES.add(boss["n"])


# A guide that does not know yet where a new item comes from writes this, or nothing at all.
NO_SOURCE = re.compile(r"(unknown|unconfirmed|tbd|\?+)?\.?", re.I)
RAID_LEVEL = 65  # item level of the first raid tier; dungeon loot with no source given is lower
NEW_ITEMS = 100000  # ids from here on are items made for Forever; an old world drop can be level 65 too


def row_phase(r):
    if r.get("raid"):
        return 1  # the guide lists it under its own raid tab
    text = " ".join(source_text(line) for line in r["src"])
    if RAID_WORDS.search(text) or any(boss in text for boss in RAID_BOSSES):
        return 1
    tips = [NAMES.get("item:%d" % iid) or {} for iid, _, _ in r["items"]]
    # the item's own tooltip names the raid boss it drops from
    if any(tip.get("drop") in RAID_BOSSES for tip in tips):
        return 1
    # no source in the guide and raid-level gear: a raid item the guide has not placed yet
    # (a link Wowhead has no name for is a source all the same; an item whose tooltip names a
    # dungeon boss is that boss's)
    linked = any(ENT.search(t) for line in r["src"] for t in [line["raw"]] + line.get("extra", []))
    blank = all(NO_SOURCE.fullmatch(source_text(line).strip()) for line in r["src"])
    if blank and not linked and any(
            iid >= NEW_ITEMS and (tip.get("lv") or 0) >= RAID_LEVEL and not tip.get("drop")
            for (iid, _, _), tip in zip(r["items"], tips)):
        return 1
    for line in r["src"]:
        for t in [line["raw"]] + line.get("extra", []):
            for kind, ident in ENT.findall(t):
                zone = ident if kind == "zone" else (NAMES.get("npc:" + ident) or {}).get("z") if kind == "npc" else None
                if zone and name_of("zone", zone) in RAID_ZONES:
                    return 1
    return 0


def slot_of(title, cls):
    head = re.sub(r" for .*$", "", plain(title))
    for key, label, inv in SLOT_KEYS:
        if key in head:
            if label == "Idol" and cls == "SHAMAN":
                label = "Totem"
            return label, list(inv)
    return None


# the small icon a guide puts under a rank in place of the build's name
ICON_WORDS = {"spell_shadow_shadowbolt": "Shadow", "spell_fire_soulburn": "Fire"}


def rank_text(cell):
    # "BiS" with "Raid BiS" in small print under it reads "BiS (Raid BiS)"
    smalls = []

    def take(m):
        inner = m.group(1)
        word = plain(inner)
        if not word:
            icon = re.search(r"\[icon name=([a-z0-9_]+)", inner)
            word = ICON_WORDS.get(icon.group(1), "") if icon else ""
        word = re.fullmatch(r"\((.*)\)", word).group(1) if re.fullmatch(r"\((.*)\)", word) else word
        word = re.sub(r"\s*\(([^()]*)\)", r", \1", word)  # "Raid BiS (set)" inside brackets: "Raid BiS, set"
        if word:
            smalls.append(word)
        return " "
    main = plain(re.sub(r"\[small\](.*?)\[/small\]", take, cell, flags=re.S).replace("[br]", " "))
    if smalls:
        return ("%s (%s)" % (main, ", ".join(smalls))) if main else ", ".join(smalls)
    return main


def table_rows(sec):
    rows = []
    for table in re.findall(r"\[table[^\]]*\](.*?)\[/table\]", sec, re.S):
        trs = re.findall(r"\[tr\](.*?)\[/tr\]", table, re.S)
        if not trs:
            continue
        head = [plain(x) for x in re.findall(r"\[td[^\]]*\](.*?)\[/td\]", trs[0], re.S)]
        if "Item" not in head or "Source" not in head:
            continue
        ci, cs = head.index("Item"), head.index("Source")
        cr = 0 if ci > 0 else None
        for tr in trs[1:]:
            tds = re.findall(r"\[td[^\]]*\](.*?)\[/td\]", tr, re.S)
            if len(tds) <= max(ci, cs):
                continue
            items = parse_items(tds[ci])
            if not items:
                continue
            rank = rank_text(tds[cr]) if cr is not None else "Other option"
            row = {"rank": rank or "Other option", "items": items, "src": parse_source(tds[cs]),
                   "low": (tds[cs] + tds[ci]).lower()}
            if rows and rows[-1] == row:
                continue  # the guide wrote the same line twice in a row
            rows.append(row)
    return rows


def tab_block(sec, tab):
    # a guide with several builds gives each slot one tab per build: only the build asked for
    m = re.search(r'\[tab name="%s"\]' % re.escape(tab), sec)
    if not m:
        return sec
    rest = sec[m.end():]
    end = re.search(r"\[tab name=|\[/tabs\]", rest)
    return rest[:end.start()] if end else rest


def tab_chunks(sec):
    # a slot's text cut at its tabs: (tab name or None, how many tabs came before it, text)
    out, name, pos, count = [], None, 0, 0
    for m in re.finditer(r"""\[tab\b[^\]]*?\bname=["']([^"']*)["'][^\]]*\]|\[/tabs\]""", sec):
        out.append((name, max(count - 1, 0), sec[pos:m.start()]))
        pos = m.end()
        name = m.group(1)
        count = count + 1 if name is not None else 0
    out.append((name, max(count - 1, 0), sec[pos:]))
    return out


# a tab holding a guide's pre-raid list: "Pre-Raid", "Pre-BiS", "Full Melee pre-BiS", "True Pre-Raid BiS"
PRE = re.compile(r"\bpre-?(raid|bis)\b", re.I)


def build_slots(sec, tab, slot, cls):
    # A guide with one tab per build and phase in every slot ("Full Melee P1 BiS", "Full Melee
    # pre-BiS"): only the tabs of the build asked for, weapons split once more under h4 headings.
    # The phase tab is the raid list; the pre-BiS tab is shown only before the raid, unless the build
    # has no raid list in the slot yet.
    parts = [(n, text) for n, _, text in tab_chunks(sec) if n and n.lower().startswith(tab.lower() + " ")]
    has_raid = any(not PRE.search(n) for n, _ in parts)
    acc = {}
    for n, text in parts:
        sub = re.split(r"\[h4[^\]]*\](.*?)\[/h4\]", text)
        pieces = [(slot, sub[0])] + [(slot_of(sub[j], cls) or slot, sub[j + 1]) for j in range(1, len(sub) - 1, 2)]
        for sl, piece in pieces:
            rows = table_rows(piece)
            for r in rows:
                if not PRE.search(n):
                    r["raid"] = True
                elif has_raid:
                    r["preraid"] = True
            if rows:
                acc.setdefault(sl[0], (sl, []))[1].extend(rows)
    return [{"label": sl[0], "inv": sl[1], "rows": rows} for sl, rows in acc.values()]


def slot_rows(sec):
    # Every table of the slot, tab after tab. A tab named for the raid ("Raid BiS Head") holds the
    # picks that count from phase 1 on; a later tab named for one build ("Fast Weapons (Shockadin)")
    # gets that build written next to its ranks.
    # A slot split into build tabs next to a "Pre-Raid" tab ("Unsealed Wrath", "Shockadin",
    # "Pre-Raid"): the build tabs are the raid picks, the second build gets its name next to its
    # ranks, and an item a build tab already listed is not listed again by the next build. The
    # Pre-Raid tab is its own list with its own ranks, shown only before the raid (upto = 0).
    chunks = tab_chunks(sec)
    named = [name for name, _, _ in chunks if name]
    by_build = any(PRE.search(n) for n in named) and any(not PRE.search(n) for n in named)
    rows, seen, builds = [], set(), 0
    for name, before, text in chunks:
        found = table_rows(text)
        if by_build and name and not PRE.search(name):
            builds += 1
            keep = []
            for r in found:
                key = tuple(sorted(iid for iid, _, _ in r["items"]))
                if key in seen:
                    continue
                seen.add(key)
                r["raid"] = True
                if builds > 1 and name.lower() not in r["rank"].lower():
                    r["rank"] = "%s (%s)" % (r["rank"], name)
                keep.append(r)
            rows += keep
            continue
        if by_build and name and PRE.search(name):
            for r in found:
                r["preraid"] = True  # the guide's pre-raid list: left out once the raid list counts
        if name and re.match(r"raids?\b", name, re.I):
            for r in found:
                r["raid"] = True
        build = re.search(r"\(([^()]+)\)\s*$", name or "")
        if build and before > 0:
            for r in found:
                if build.group(1).lower() not in r["rank"].lower():
                    r["rank"] = "%s (%s)" % (r["rank"], build.group(1))
        rows += found
    return rows


# Gear planner sets ---------------------------------------------------------
# A guide may give its raid set only as a gear planner link, with no table row for the items
# (Retribution, December 2026). The link's last part ends in a list of slots: a flag (B = an
# enchant follows), the slot's letter (A + inventory slot), the item id and the enchant, each a
# number of 1 to 5 base64 characters whose first bits say how many characters it takes.
B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
PLANNER_SIZES = [(32, 31, 0), (48, 15, 32), (56, 7, 1056), (60, 3, 33824), (62, 1, 1082400)]


def planner_number(code, i):
    first = B64.index(code[i])
    for size, (limit, mask, base) in enumerate(PLANNER_SIZES, 1):
        if first < limit:
            value = first & mask
            for ch in code[i + 1:i + size]:
                value = value * 64 + B64.index(ch)
            if i + size > len(code):
                raise ValueError
            return value + base, i + size
    raise ValueError


def planner_items(code):
    # (inventory slot, item id) of a planner link; [] if its end does not read as a list of slots
    for start in range(len(code)):
        i, last, out = start, 0, []
        try:
            while i < len(code):
                flag, slot = code[i], B64.index(code[i + 1])
                if flag not in "AB" or not last < slot <= 19:
                    raise ValueError
                item, i = planner_number(code, i + 2)
                if item < 1000:
                    raise ValueError
                if flag == "B":
                    _, i = planner_number(code, i)
                out.append((slot, item))
                last = slot
        except (ValueError, IndexError):
            continue
        if len(out) >= 8:
            return out
    return []


def planner_rows(body, slots):
    # the items of the raid sets that no table of their slot lists, put first in the slot as "BiS"
    sets = []
    for name, chunk in re.findall(r'\[tab name="([^"]*)"\](.*?)(?=\[tab name=|\[/tabs\])', body, re.S):
        link = re.search(r"\[gear-planner=[^\]]*/([A-Za-z0-9_-]+)\]", chunk)
        if not link or re.search(r"pre-?raid|pre-?bis|level|pvp", name, re.I):
            continue
        if not re.search(r"best in slot|bis|raid|phase", name, re.I):
            continue
        build = re.search(r"\(([^()]+)\)\s*$", name)
        sets.append((build.group(1) if build else "", planner_items(link.group(1))))
    sets = [x for x in sets if x[1]]
    added = {}
    for build, items in sets:
        for inv, iid in items:
            slot = next((s for s in slots if inv in s["inv"]), None)
            if not slot or any(iid == i for r in slot["rows"] if not r.get("planner") for i, _, _ in r["items"]):
                continue
            row = added.get((id(slot), iid))
            if not row:
                row = {"rank": "BiS", "items": [(iid, "", "")], "src": [], "low": "", "raid": True, "planner": True, "builds": []}
                added[(id(slot), iid)] = row
                slot["rows"].insert(sum(1 for r in slot["rows"] if r.get("planner")), row)
            if build not in row["builds"]:
                row["builds"].append(build)
    for row in added.values():
        builds = [b for b in row.pop("builds") if b]
        if builds and len(builds) < len(sets):
            row["rank"] = "BiS (%s)" % ", ".join(builds)


def parse(html, cls, tab=None):
    i = html.find("[h2")
    body = unescape(html[i:html.find("</script>", i)])
    parts = re.split(r"\[h3[^\]]*\](.*?)\[/h3\]", body)
    slots = []
    for k in range(1, len(parts) - 1, 2):
        slot = slot_of(parts[k], cls)
        if not slot:
            continue
        sec = parts[k + 1].split("[h2")[0]
        if tab and any(n and n.lower().startswith(tab.lower() + " ") for n, _, _ in tab_chunks(sec)):
            slots += build_slots(sec, tab, slot, cls)
            continue
        chunks = [(slot, sec)]
        if tab:
            # inside a build's tab the weapons are split once more, under h4 headings
            sub = re.split(r"\[h4[^\]]*\](.*?)\[/h4\]", tab_block(sec, tab))
            chunks = [(slot, sub[0])] + [(slot_of(sub[j], cls) or slot, sub[j + 1]) for j in range(1, len(sub) - 1, 2)]
        for sl, text in chunks:
            rows = table_rows(text) if tab else slot_rows(text)
            if rows:
                slots.append({"label": sl[0], "inv": sl[1], "rows": rows})
    labels = [s["label"] for s in slots]
    for s in slots:
        # no off hand list: the one-handers of a dual wielder go in either hand
        if s["label"] == "One-Hand" and "Off Hand" not in labels and "Shield" not in labels and cls in ("HUNTER", "ROGUE", "WARRIOR"):
            s["inv"] = [16, 17]
    slots.sort(key=lambda s: ORDER.index(s["label"]) if s["label"] in ORDER else 99)
    planner_rows(body, slots)
    mod = re.search(r'"dateModified":"(\d{4}-\d{2}-\d{2})', html)
    return slots, (mod.group(1) if mod else "?")


SIDE_BY_NAME = {}


def resolve_sides(specs):
    rows = [r for sp in specs for s in sp["slots"] for r in s["rows"]]
    # 1. learn which side a reputation belongs to from the rows a guide marks itself
    votes = {}
    for r in rows:
        if len(r["src"]) == len(r["items"]):
            for (_, side, _), line in zip(r["items"], r["src"]):
                side = side or line["side"]
                if side and len(line["factions"]) == 1:
                    votes.setdefault(line["factions"][0], set()).add(side)
        for line in r["src"]:
            if line["side"] and len(line["factions"]) == 1:
                votes.setdefault(line["factions"][0], set()).add(line["side"])
    side_of = {f: next(iter(s)) for f, s in votes.items() if len(s) == 1}
    by_name = {name_of("faction", f): side for f, side in side_of.items()}
    SIDE_BY_NAME.update(by_name)
    # 2. the side of an item. Its own tooltip decides when it asks for a reputation: one side's
    #    reputation makes it that side's item, both sides' (Don Julio's Band) make it everyone's.
    #    Where the tooltip is silent, the guide's marks and wording are used.
    for r in rows:
        items = []
        paired = len(r["src"]) == len(r["items"])
        for k, (iid, side, note) in enumerate(r["items"]):
            req = {by_name[n] for n, _ in ((NAMES.get("item:%d" % iid) or {}).get("req") or []) if n in by_name}
            if len(req) == 1:
                side = next(iter(req))
            elif len(req) == 2:
                side = ""
            else:
                if not side and paired and len(r["items"]) > 1:
                    side = r["src"][k]["side"]
                if not side and len(r["items"]) == 1:
                    if "alliance only" in r["low"]:
                        side = "A"
                    elif "horde only" in r["low"]:
                        side = "H"
            items.append((iid, side, note))
        r["items"] = items
        # a reputation line of one side: the other faction does not see it (Don Julio's Band
        # lists Stormpike Guard and Frostwolf Clan, each player gets their own)
        for line in r["src"]:
            sides = {side_of.get(f, "?") for f in line["factions"]}
            if not line["side"] and len(sides) == 1 and "?" not in sides:
                line["side"] = sides.pop()
            elif len(sides) > 1:
                line["side"] = ""  # one line naming the reputations of both sides
    return side_of


def lua_str(s):
    return '"' + s.replace(BS, BS + BS).replace('"', BS + '"') + '"'


def main():
    def load(g):
        cls, key, name, path = g[:4]
        html = fetch(BASE + path)
        read_page_names(html)
        slots, modified = parse(html, cls, g[4] if len(g) > 4 else None)
        return {"class": cls, "key": cls.lower() + "-" + key, "name": name, "url": BASE + path, "modified": modified, "slots": slots}

    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        specs = list(ex.map(load, GUIDES))
    empty = [sp["class"] + " " + sp["name"] for sp in specs if not sp["slots"]]
    specs = [sp for sp in specs if sp["slots"]]  # a guide with no items yet gets no tab

    keys, item_ids = [], []
    for sp in specs:
        for s in sp["slots"]:
            for r in s["rows"]:
                for iid, _, _ in r["items"]:
                    if iid not in item_ids:
                        item_ids.append(iid)
                for line in r["src"]:
                    for t in [line["raw"]] + line.get("extra", []):
                        keys += ENT.findall(t)
    keys += [("item", str(i)) for i in item_ids]
    prefetch(keys)
    side_of = resolve_sides(specs)
    npc_zones = {str(v["z"]) for k, v in NAMES.items() if v and k.startswith("npc:") and v.get("z")}
    prefetch([("zone", z) for z in npc_zones])
    learn_raid_bosses(specs)

    L = []
    L.append("-- GENERATED by tools/build_data.py from the Wowhead Forever BiS guides. Do not edit by hand.")
    L.append("-- Lists keep the guide's own order: row 1 is the guide's first pick for the slot.")
    L.append("local _, ns = ...")
    L.append("ns.data = {")
    L.append("  built = %s," % lua_str(datetime.date.today().isoformat()))
    L.append("  items = {")
    missing = []
    for iid in sorted(item_ids):
        t = NAMES.get("item:%d" % iid) or {}
        if not t.get("n"):
            missing.append(iid)
        L.append("    [%d] = { n = %s, q = %d, i = %s }," % (
            iid, lua_str(t.get("n") or ("item " + str(iid))), int(t.get("q") or 1),
            lua_str(t.get("i") or "inv_misc_questionmark")))
    L.append("  },")
    L.append("  specs = {")
    raid_rows = 0
    for sp in specs:
        L.append("    { class = %s, key = %s, name = %s, url = %s, modified = %s, slots = {" % (
            lua_str(sp["class"]), lua_str(sp["key"]), lua_str(sp["name"]), lua_str(sp["url"]), lua_str(sp["modified"])))
        for s in sp["slots"]:
            L.append("      { label = %s, inv = { %s }, rows = {" % (lua_str(s["label"]), ", ".join(str(x) for x in s["inv"])))
            for r in s["rows"]:
                items = []
                for iid, side, note in r["items"]:
                    f = "{ %d" % iid
                    if side or note:
                        f += ", " + (lua_str(side) if side else "nil")
                    if note:
                        f += ", " + lua_str(note)
                    items.append(f + " }")
                src, seen = [], {}
                for line in r["src"]:
                    text = source_text(line)
                    if not text:
                        continue
                    if text in seen:
                        # the two faction versions of a quest carry the same name: one line for both
                        if seen[text]["side"] != line["side"]:
                            seen[text]["side"] = ""
                        continue
                    seen[text] = {"text": text, "side": line["side"]}
                    src.append(seen[text])
                if len(src) != len(r["items"]) and len(r["src"]) == len(r["items"]) and len(r["items"]) > 1:
                    # keep one line per item so the game can pair them
                    src = [{"text": source_text(line) or "?", "side": line["side"]} for line in r["src"]]
                if len(r["items"]) == 1:
                    # an item of both factions whose guide names one side's reputation only:
                    # the other side gets its line from the item's own tooltip
                    req = [(n, st, SIDE_BY_NAME[n]) for n, st in ((NAMES.get("item:%d" % r["items"][0][0]) or {}).get("req") or []) if n in SIDE_BY_NAME]
                    have = {x["side"] for x in src}
                    if len({x[2] for x in req}) == 2 and "" not in have and len(have) == 1:
                        for n, st, sd in req:
                            if sd not in have:
                                src.append({"text": "%s with %s" % (st, n), "side": sd})
                if not src and r.get("planner"):
                    # a planner set names no source: the item's own tooltip names its boss
                    drop = (NAMES.get("item:%d" % r["items"][0][0]) or {}).get("drop")
                    if drop:
                        src = [{"text": drop, "side": ""}]
                src_lua = ", ".join("{ %s%s }" % (lua_str(x["text"]), (", " + lua_str(x["side"])) if x["side"] else "") for x in src)
                phase = 0 if r.get("preraid") else row_phase(r)
                raid_rows += phase
                L.append("        { rank = %s, items = { %s }, src = { %s }%s }," % (
                    lua_str(r["rank"]), ", ".join(items), src_lua,
                    ", phase = 1" if phase else (", upto = 0" if r.get("preraid") else "")))
            L.append("      } },")
        L.append("    } },")
    L.append("  },")
    L.append("}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    for sp in specs:
        print("%-8s %-14s %s | %2d slots %3d rows | %s" % (
            sp["class"], sp["name"], sp["modified"], len(sp["slots"]), sum(len(s["rows"]) for s in sp["slots"]),
            " ".join("%s:%d" % (s["label"].replace(" ", ""), len(s["rows"])) for s in sp["slots"])))
    print("items", len(item_ids), "| missing item names", missing)
    print("reputation sides learned:", {name_of("faction", f): s for f, s in side_of.items()})
    print("names left out (unknown to Wowhead):", sorted(UNRESOLVED))
    print("guides with no items yet:", empty)
    print("rows tagged phase 1 (raid):", raid_rows)
    print("raid bosses known by name:", sorted(RAID_BOSSES))
    print("zones the listed npcs live in:", sorted({name_of("zone", z) for z in npc_zones}))


if __name__ == "__main__":
    main()
