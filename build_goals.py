#!/usr/bin/env python3
"""
build_goals.py - import fixture designation (home/away) and goal scorers for India's senior men's
team from the eight Wikipedia "India national football team results" pages into index.html.

Usage:   python3 build_goals.py index.html [index_out.html]
Needs:   Python 3.8+, internet access (reads each page's raw wikitext via the MediaWiki API).

What it does
  * finds every {{Football box}} template, keeps those where India is team1 or team2;
  * matches each to a row in the page's match-data block by date + opponent, and only when the
    box's score agrees with the archive's score (anything else is skipped and listed);
  * records team1 as the designated home team, plus stadium, kick-off, referee, attendance and every
    scorer, minute, (pen.) and (o.g.); a corrected date is stored as "replaces" and a Wikipedia
    match missing from the archive as "add";
  * writes them into <script id="goals-data">. Existing entries for other matches are kept.
It never invents data: boxes that list no scorers produce no scorer rows (those matches stay
"unrecorded", except 0-0 draws which are genuinely goalless).
"""
import json, re, sys, urllib.parse, urllib.request

PAGES = ["1938–1959", "1960–1969", "1970–1979", "1980–1989", "1990–1999", "2000–2009", "2010–2019", "2020–present"]
API = "https://en.wikipedia.org/w/index.php?action=raw&title="

# FIFA/IOC codes seen in {{fb}} / {{fb-rt}} flag templates -> names used in the archive
CODES = {"IND":"India","AFG":"Afghanistan","ARG":"Argentina","AUS":"Australia","AZE":"Azerbaijan","BHR":"Bahrain","BAN":"Bangladesh","BLR":"Belarus","BHU":"Bhutan","BRU":"Brunei","BUL":"Bulgaria","BIR":"Burma","MYA":"Myanmar","CAM":"Cambodia","CMR":"Cameroon","CEY":"Ceylon","SRI":"Sri Lanka","CHN":"China","CUW":"Curacao","FIJ":"Fiji","FIN":"Finland","FRA":"France","GHA":"Ghana","GUM":"Guam","GUY":"Guyana","HKG":"Hong Kong","HUN":"Hungary","ISL":"Iceland","IDN":"Indonesia","INA":"Indonesia","IRN":"Iran","IRQ":"Iraq","ISR":"Israel","JAM":"Jamaica","JPN":"Japan","JOR":"Jordan","KEN":"Kenya","KUW":"Kuwait","KGZ":"Kyrgyzstan","LAO":"Laos","LBN":"Lebanon","LIB":"Lebanon","MAC":"Macau","MAS":"Malaysia","MAL":"Malaysia","MDV":"Maldives","MRI":"Mauritius","MNG":"Mongolia","MGL":"Mongolia","MAR":"Morocco","NAM":"Namibia","NEP":"Nepal","NZL":"New Zealand","PRK":"North Korea","OMA":"Oman","PAK":"Pakistan","PLE":"Palestine","PER":"Peru","PHI":"Philippines","POL":"Poland","PUR":"Puerto Rico","QAT":"Qatar","KSA":"Saudi Arabia","SIN":"Singapore","KOR":"South Korea","SKN":"St. Kitts/Nevis","SUR":"Suriname","SYR":"Syria","TPE":"Taiwan","TJK":"Tajikistan","THA":"Thailand","TRI":"Trinidad/Tobago","TUN":"Tunisia","TKM":"Turkmenistan","UAE":"UA Emirates","URU":"Uruguay","UZB":"Uzbekistan","VAN":"Vanuatu","VIE":"Vietnam","VNM":"Vietnam","YEM":"Yemen","ZAM":"Zambia","ZIM":"Zimbabwe","URS":"Soviet Union","YUG":"Yugoslavia","VSO":"South Vietnam","YAR":"North Yemen","MLY":"Malaya","KHM":"Cambodia"}
# archive names that are the same team under another name (used only for matching)
SAME = {"burma":"myanmar","ceylon":"srilanka","malaya":"malaysia","uaemirates":"unitedarabemirates","kyrgyzrepublic":"kyrgyzstan",
        "kyrgyzstan":"kyrgyzstan","northyemen":"yemen","southvietnam":"vietnam","khmerrepublic":"cambodia",
        "trinidadtobago":"trinidadandtobago","trinidadandtobago":"trinidadandtobago",
        "stkittsnevis":"saintkittsandnevis","saintkittsandnevis":"saintkittsandnevis",
        "unitedarabemirates":"unitedarabemirates","uae":"unitedarabemirates","hongkongchina":"hongkong",
        "chinesetaipei":"taiwan","taiwan":"taiwan","ussr":"sovietunion","sovietunion":"sovietunion"}

def norm(s):
    s = re.sub(r"[^a-z]", "", s.lower().replace("&", "and"))
    return SAME.get(s, s)

def fetch(title):
    url = API + urllib.parse.quote("India_national_football_team_results_(" + title + ")")
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "india-football-db-builder/1.0 (personal project)"})
            return urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
        except Exception as e:
            last_err = e
            import time
            time.sleep(1.5 * (attempt + 1))
    raise last_err

def templates(text, names=("football box",)):
    """Yield the text of top-level {{...}} templates whose name starts with one of names."""
    i = 0
    while True:
        j = text.find("{{", i)
        if j < 0: return
        depth, k = 0, j
        while k < len(text):
            if text.startswith("{{", k): depth += 1; k += 2
            elif text.startswith("}}", k):
                depth -= 1; k += 2
                if depth == 0: break
            else: k += 1
        body = text[j:k]
        head = re.match(r"\{\{\s*([^|}\n]+)", body)
        if head and head.group(1).strip().lower().startswith(names): yield body
        i = k if depth == 0 else j + 2

def split_fields(box):
    inner = box[2:-2]
    fields, depth, cur = [], 0, ""
    for ch_i, ch in enumerate(inner):
        two = inner[ch_i:ch_i + 2]
        if two in ("{{", "[["): depth += 1
        elif two in ("}}", "]]"): depth -= 1
        if ch == "|" and depth == 0: fields.append(cur); cur = ""
        else: cur += ch
    fields.append(cur)
    out = {}
    for f in fields[1:]:
        if "=" in f:
            k, v = f.split("=", 1); out[k.strip().lower()] = v.strip()
    return out

MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}
def parse_date(v):
    m = re.search(r"\{\{\s*(?:start date|start-date|dts)\s*\|\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})", v, re.I)
    if m: return "%04d-%02d-%02d" % tuple(map(int, m.groups()))
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", v)
    if m and m.group(2).lower() in MONTHS: return "%04d-%02d-%02d" % (int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
    m = re.search(r"([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})", v)
    if m and m.group(1).lower() in MONTHS: return "%04d-%02d-%02d" % (int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
    return None

def strip_markup(s):
    s = re.sub(r"<ref[^>]*?/>|<ref[^>]*?>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    return re.sub(r"'''?|&nbsp;|\s+", " ", s).strip(" ,;*:–-")

def team_name(v):
    m = re.search(r"\{\{\s*(?:fb|fb-rt|fbaicon|flagicon|flagu|flag|fbu)[^|}]*\|\s*([A-Z]{3})", v)
    if m and m.group(1) in CODES: return CODES[m.group(1)]
    m = re.search(r"\[\[([^\]|]+?)(?:\s+(?:men's\s+)?(?:national|olympic)[^\]|]*)?(?:\|([^\]]*))?\]\]", v)
    if m and not m.group(1).lower().startswith(("file:", "image:")):
        t = (m.group(2) or m.group(1)).strip()
        return "India" if t.lower() in ("india", "ind") else t
    t = strip_markup(v)
    return t or None

def parse_goals(v):
    goals = []
    v = re.sub(r"<ref[^>]*?/>|<ref[^>]*?>.*?</ref>", "", v, flags=re.S)
    segs = []
    for seg in re.split(r"<br\s*/?>|\n", v):
        seg = seg.strip()
        if not seg:
            continue
        if seg.startswith("*"):
            segs.append(seg.lstrip("* ").strip())
        else:
            segs.append(seg)
    for seg in segs:
        gts = list(re.finditer(r"\{\{\s*(?:goal|gs)\s*\|([^{}]*)\}\}", seg, re.I))
        if not gts:
            continue
        raw_name = seg[:gts[0].start()]
        mlink = re.search(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", raw_name)
        if mlink:
            full = mlink.group(1).strip()
            short = (mlink.group(2) or full).strip()
            full_clean = re.sub(r"\s*\([^)]*(?:footballer|born|soccer)[^)]*\)", "", full, flags=re.I).strip()
            name = full_clean if len(full_clean) >= len(short) else short
        else:
            name = strip_markup(raw_name)
        name = re.sub(r"^[\s*•·]+", "", name).strip(" ,;*:–-")
        if not name:
            continue
        for gt in gts:
            last = None
            for a in [x.strip() for x in gt.group(1).split("|")]:
                mm = re.match(r"^(\d{1,3}(?:\+\d{1,2})?)\s*['\u2032\u2019]?$", a)
                if mm:
                    last = {"player": name, "minute": mm.group(1), "type": ""}
                    goals.append(last)
                elif a == "" and last is not None:
                    pass  # empty slot in {{goal|12||32|pen.|60}}
                elif last is not None:
                    if re.search(r"o\.?\s?g", a, re.I):
                        last["type"] = "og"
                    elif re.search(r"pen", a, re.I):
                        last["type"] = "pen"
    return goals

def clean_paren(s):
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{(?:fb|flagicon|flag)[^{}]*\}\}", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s.replace("'''", "").replace("''", "")).strip()

def parse_referee(v):
    v = re.sub(r"<ref[^>]*?/>|<ref[^>]*?>.*?</ref>", "", v, flags=re.S)
    t = clean_paren(v)
    m = re.match(r"(.*?)\s*\(([^()]*)\)\s*$", t)
    return (m.group(1).strip(), m.group(2).strip()) if m else (t, "")

def one_line(v):
    return strip_markup(re.sub(r"<br\s*/?>", ", ", v))

def parse_shootout(f, t1, t2):
    """Best effort. Returns [] unless every kick carries an explicit scored/missed marker."""
    out = []
    for field, tm in (("penalties1", t1), ("penalties2", t2)):
        for seg in re.split(r"<br\s*/?>|\n", f.get(field, "")):
            name = strip_markup(re.sub(r"\{\{[^{}]*\}\}", "", seg))
            if not name: continue
            if re.search(r"scored|check|goal", seg, re.I): ok = True
            elif re.search(r"miss|saved|cross|fail", seg, re.I): ok = False
            else: return []
            out.append({"team": tm, "player": name, "scored": ok})
    return out

def main():
    from datetime import date as D, timedelta
    src = sys.argv[1]; dst = sys.argv[2] if len(sys.argv) > 2 else src
    html = open(src, encoding="utf-8").read()
    matches = json.loads(re.search(r'<script id="match-data" type="application/json">(.*?)</script>', html, re.S).group(1))
    by_date = {}
    for m in matches: by_date.setdefault(m["date"], []).append(m)
    gm = re.search(r'(<script id="goals-data" type="application/json">)(.*?)(</script>)', html, re.S)
    out = json.loads(gm.group(2) or "{}")
    stats = dict(boxes=0, matched=0, date_fixed=0, added=0, skipped=0, with_goals=0)
    notes, claimed = [], set()
    for title in PAGES:
        try: text = fetch(title)
        except Exception as e: print("!! could not fetch", title, e); continue
        src_label = "Wikipedia: India national football team results (%s)" % title
        for box in templates(text):
            f = split_fields(box); stats["boxes"] += 1
            date, t1, t2 = parse_date(f.get("date", "")), team_name(f.get("team1", "")), team_name(f.get("team2", ""))
            sc = re.search(r"(\d+)\s*[–\-—]\s*(\d+)", strip_markup(f.get("score", "")))
            if not (date and t1 and t2 and sc) or "India" not in (t1, t2): continue
            opp = t2 if t1 == "India" else t1
            a, b = int(sc.group(1)), int(sc.group(2))
            ind, oo = (a, b) if t1 == "India" else (b, a)
            cands = [m for m in by_date.get(date, []) if norm(m["opp"]) == norm(opp) and m["date"] + "|" + m["opp"] not in claimed]
            replaces = None
            if not cands:   # same opponent and score within 3 days: the archive date is off
                y, mo, d = map(int, date.split("-")); base = D(y, mo, d)
                for off in range(-3, 4):
                    k = (base + timedelta(days=off)).isoformat()
                    for m in by_date.get(k, []):
                        if norm(m["opp"]) == norm(opp) and (m["ind"], m["oppg"]) == (ind, oo) and m["date"] + "|" + m["opp"] not in claimed:
                            cands = [m]; replaces = m["date"] + "|" + m["opp"]
            venue = ", ".join(x for x in (one_line(f.get("stadium", "")), one_line(f.get("location", ""))) if x)
            ref, refc = parse_referee(f["referee"]) if f.get("referee") else ("", "")
            att = re.sub(r"[^\d]", "", strip_markup(f.get("attendance", "")).split("(")[0])
            goals = [dict(x, team=t1) for x in parse_goals(f.get("goals1", ""))] + [dict(x, team=t2) for x in parse_goals(f.get("goals2", ""))]
            n1 = sum(1 for x in goals if x["team"] == "India")
            if n1 > ind or len(goals) - n1 > oo:
                goals = []; notes.append((date, t1, t2, "more goals listed than the score allows - scorers dropped"))
            m = cands[0] if len(cands) == 1 else None
            entry = {"home": t1 if t1 == "India" else (m["opp"] if m else opp), "source": src_label, "goals": goals}
            if venue: entry["stadium"] = venue
            if ref: entry["referee"] = ref
            if refc: entry["refereeCountry"] = refc
            if att: entry["attendance"] = int(att)
            if f.get("time"): entry["time"] = strip_markup(f["time"])
            so = parse_shootout(f, t1, t2)
            if so: entry["shootout"] = so
            if m:
                if (ind, oo) != (m["ind"], m["oppg"]):
                    stats["skipped"] += 1; notes.append((date, t1, t2, "score %d-%d differs from archive %d-%d - not imported" % (ind, oo, m["ind"], m["oppg"]))); continue
                claimed.add(m["date"] + "|" + m["opp"])
                if replaces: entry["replaces"] = replaces; stats["date_fixed"] += 1; notes.append((date, t1, t2, "archive date " + replaces.split("|")[0] + " replaced"))
                out[date + "|" + m["opp"]] = entry
            elif not cands:
                entry["add"] = {"ind": ind, "oppg": oo, "comp": strip_markup(f.get("round", ""))}
                out[date + "|" + opp] = entry; stats["added"] += 1; notes.append((date, t1, t2, "not in archive - added as a new row"))
            else:
                stats["skipped"] += 1; notes.append((date, t1, t2, "ambiguous archive match - not imported")); continue
            stats["matched"] += 1; stats["with_goals"] += 1 if goals else 0
    for _e in out.values():
        for _g in _e.get("goals") or []:
            if _g.get("type") is None:
                _g["type"] = ""
    new = gm.group(1) + json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + gm.group(3)
    open(dst, "w", encoding="utf-8").write(html[:gm.start()] + new + html[gm.end():])
    print(stats)
    for n in notes: print("note:", n)
    unmatched = [k for k in (m["date"] + "|" + m["opp"] for m in matches) if k not in claimed]
    print("archive rows with no Wikipedia box:", len(unmatched))

if __name__ == "__main__":
    main()
