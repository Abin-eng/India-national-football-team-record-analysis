#!/usr/bin/env python3
"""
build_goals.py - import designated home/away teams and goal scorers for India's senior men's
team from the eight Wikipedia "India national football team results" pages into index.html.

Usage:   python3 build_goals.py index.html [index_out.html]
Needs:   Python 3.8+, internet access (reads raw wikitext via MediaWiki API).
"""

import json
import re
import sys
import urllib.parse
import urllib.request

PAGES = [
    "1938–1959",
    "1960–1969",
    "1970–1979",
    "1980–1989",
    "1990–1999",
    "2000–2009",
    "2010–2019",
    "2020–present",
]
API = "https://en.wikipedia.org/w/index.php?action=raw&title="

CODES = {
    "IND": "India", "AFG": "Afghanistan", "ARG": "Argentina", "AUS": "Australia",
    "AZE": "Azerbaijan", "BHR": "Bahrain", "BAN": "Bangladesh", "BLR": "Belarus",
    "BHU": "Bhutan", "BRU": "Brunei", "BUL": "Bulgaria", "BIR": "Burma",
    "MYA": "Myanmar", "CAM": "Cambodia", "CMR": "Cameroon", "CEY": "Ceylon",
    "SRI": "Sri Lanka", "CHN": "China", "CUW": "Curacao", "FIJ": "Fiji",
    "FIN": "Finland", "FRA": "France", "GHA": "Ghana", "GUM": "Guam",
    "GUY": "Guyana", "HKG": "Hong Kong", "HUN": "Hungary", "ISL": "Iceland",
    "IDN": "Indonesia", "INA": "Indonesia", "IRN": "Iran", "IRQ": "Iraq",
    "ISR": "Israel", "JAM": "Jamaica", "JPN": "Japan", "JOR": "Jordan",
    "KEN": "Kenya", "KUW": "Kuwait", "KGZ": "Kyrgyzstan", "LAO": "Laos",
    "LBN": "Lebanon", "LIB": "Lebanon", "MAC": "Macau", "MAS": "Malaysia",
    "MAL": "Malaysia", "MDV": "Maldives", "MRI": "Mauritius", "MNG": "Mongolia",
    "MGL": "Mongolia", "MAR": "Morocco", "NAM": "Namibia", "NEP": "Nepal",
    "NZL": "New Zealand", "PRK": "North Korea", "OMA": "Oman", "PAK": "Pakistan",
    "PLE": "Palestine", "PER": "Peru", "PHI": "Philippines", "POL": "Poland",
    "PUR": "Puerto Rico", "QAT": "Qatar", "KSA": "Saudi Arabia", "SIN": "Singapore",
    "KOR": "South Korea", "SKN": "St. Kitts/Nevis", "SUR": "Suriname", "SYR": "Syria",
    "TPE": "Taiwan", "TJK": "Tajikistan", "THA": "Thailand", "TRI": "Trinidad/Tobago",
    "TUN": "Tunisia", "TKM": "Turkmenistan", "UAE": "UA Emirates", "URU": "Uruguay",
    "UZB": "Uzbekistan", "VAN": "Vanuatu", "VIE": "Vietnam", "VNM": "Vietnam",
    "YEM": "Yemen", "ZAM": "Zambia", "ZIM": "Zimbabwe", "URS": "Soviet Union",
    "YUG": "Yugoslavia", "VSO": "South Vietnam", "YAR": "North Yemen", "MLY": "Malaya",
    "KHM": "Cambodia",
}

SAME = {
    "burma": "myanmar",
    "ceylon": "srilanka",
    "malaya": "malaysia",
    "uaemirates": "unitedarabemirates",
    "unitedarabemirates": "unitedarabemirates",
    "uae": "unitedarabemirates",
    "kyrgyzrepublic": "kyrgyzstan",
    "northyemen": "yemen",
    "southvietnam": "vietnam",
    "khmerrepublic": "cambodia",
    "trinidadtobago": "trinidadandtobago",
    "stkittsnevis": "saintkittsandnevis",
    "hongkongchina": "hongkong",
}

MONTHS = {
    name: idx + 1
    for idx, name in enumerate(
        "january february march april may june july august september october november december".split()
    )
}


def norm(s):
    cleaned = re.sub(r"[^a-z]", "", (s or "").lower().replace("&", "and"))
    return SAME.get(cleaned, cleaned)


def fetch(title):
    url = API + urllib.parse.quote(f"India_national_football_team_results_({title})")
    req = urllib.request.Request(
        url, headers={"User-Agent": "india-football-db-builder/1.2 (personal archive)"}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8")


def templates(text, prefix="football box"):
    """Yield top-level {{...}} templates whose name starts with prefix (case-insensitive)."""
    cleaned_text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    i = 0
    n = len(cleaned_text)
    while i < n:
        j = cleaned_text.find("{{", i)
        if j < 0:
            return
        depth = 0
        k = j
        while k < n - 1:
            two = cleaned_text[k : k + 2]
            if two == "{{":
                depth += 1
                k += 2
            elif two == "}}":
                depth -= 1
                k += 2
                if depth == 0:
                    break
            else:
                k += 1
        body = cleaned_text[j:k]
        head = re.match(r"\{\{\s*([^|}\n]+)", body)
        if head and head.group(1).strip().lower().startswith(prefix):
            yield body
        i = k if depth == 0 else j + 2


def split_fields(box):
    inner = box[2:-2]
    fields, depth, cur = [], 0, ""
    for idx, ch in enumerate(inner):
        two = inner[idx : idx + 2]
        if two in ("{{", "[["):
            depth += 1
        elif two in ("}}", "]]"):
            depth -= 1
        if ch == "|" and depth == 0:
            fields.append(cur)
            cur = ""
        else:
            cur += ch
    fields.append(cur)
    out = {}
    for field in fields[1:]:
        if "=" in field:
            k, v = field.split("=", 1)
            out[k.strip().lower()] = v.strip()
    return out


def parse_date(v):
    m = re.search(
        r"\{\{\s*(?:start date|start-date|dts)\s*\|\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})",
        v,
        re.I,
    )
    if m:
        return "%04d-%02d-%02d" % tuple(map(int, m.groups()))
    m = re.search(r"(\d{1,2})(?:\s*[–\-]\s*\d{1,2})?\s+([A-Za-z]+)\s+(\d{4})", v)
    if m and m.group(2).lower() in MONTHS:
        return "%04d-%02d-%02d" % (int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
    m = re.search(r"([A-Za-z]+)\s+(\d{1,2})(?:\s*[–\-]\s*\d{1,2})?,?\s+(\d{4})", v)
    if m and m.group(1).lower() in MONTHS:
        return "%04d-%02d-%02d" % (int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
    return None


def strip_markup(s):
    s = re.sub(r"<ref[^>]*?/>|<ref[^>]*?>.*?</ref>", "", s, flags=re.S | re.I)
    for _ in range(4):
        prev = s
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
        if s == prev:
            break
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    return re.sub(r"'''?|&nbsp;|\s+", " ", s).strip(" ,;*:–-")


def team_name(v):
    m = re.search(
        r"\{\{\s*(?:fb|fb-rt|fbaicon|flagicon|flagu|flag|fbu|flagcountry)[^|}]*\|\s*([A-Za-z]{3})\b",
        v,
    )
    code = m.group(1).upper() if m else ""
    if code in CODES:
        return CODES[code]
    m = re.search(
        r"\[\[([^\]|]+?)(?:\s+(?:men's\s+)?(?:national|olympic)[^\]|]*)?(?:\|([^\]]*))?\]\]",
        v,
    )
    if m and not m.group(1).lower().startswith(("file:", "image:")):
        t = (m.group(2) or m.group(1)).strip()
        return "India" if t.lower() in ("india", "ind") else t
    t = strip_markup(v)
    return t or None


def parse_goals(v):
    goals = []
    v = re.sub(r"<ref[^>]*?/>|<ref[^>]*?>.*?</ref>", "", v, flags=re.S | re.I)
    for seg in re.split(r"<br\s*/?>|\n|^\*|\n\*", v):
        gts = list(re.finditer(r"\{\{\s*(?:goal|gs)\s*\|([^{}]*)\}\}", seg, re.I))
        if not gts:
            continue
        for idx, gt in enumerate(gts):
            prev_end = gts[idx - 1].end() if idx > 0 else 0
            raw_before = seg[prev_end : gt.start()]
            parts = re.split(r"[;,]", raw_before)
            candidate_name = strip_markup(parts[-1]) if parts else ""
            if not candidate_name and idx > 0 and goals:
                candidate_name = goals[-1]["player"]
            if not candidate_name:
                continue

            last = None
            for token in [x.strip() for x in gt.group(1).split("|")]:
                mm = re.match(r"^(\d{1,3}(?:\s*\+\s*\d{1,2})?)\s*['\u2032\u2019]?$", token)
                if mm:
                    minute_clean = re.sub(r"\s+", "", mm.group(1))
                    last = {"player": candidate_name, "minute": minute_clean, "type": None}
                    goals.append(last)
                elif last is not None:
                    if re.search(r"\bo\.?\s?g\.?\b", token, re.I):
                        last["type"] = "og"
                    elif re.search(r"\bpen\.?\b", token, re.I):
                        last["type"] = "pen"
    return goals


def archive_opponent_and_india_score(m):
    if m.get("home_team") == "India":
        opp = m.get("away_team", "")
        ind_g = int(m.get("home_score", 0))
        opp_g = int(m.get("away_score", 0))
    elif m.get("away_team") == "India":
        opp = m.get("home_team", "")
        ind_g = int(m.get("away_score", 0))
        opp_g = int(m.get("home_score", 0))
    else:
        opp = m.get("away_team", "")
        ind_g = int(m.get("home_score", 0))
        opp_g = int(m.get("away_score", 0))
    return opp, ind_g, opp_g


def seed_from_notes(matches):
    seeded = {}
    for m in matches:
        opp, _, _ = archive_opponent_and_india_score(m)
        notes = (m.get("notes") or "").strip()
        pm = re.search(r"\b([A-Z][A-Za-z.'-]+)\s+(pen\.?|o\.?g\.?)\s*(\d{1,3}(?:\+\d{1,2})?)", notes)
        if pm:
            gtype = "pen" if "pen" in pm.group(2).lower() else "og"
            seeded[f"{m['date']}|{opp}"] = {
                "home": m.get("home_team", "India"),
                "source": "Archive note",
                "goals": [{"player": pm.group(1), "minute": pm.group(3), "type": gtype, "team": "India"}],
            }
    return seeded


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 build_goals.py index.html [index_out.html]", file=sys.stderr)
        sys.exit(1)

    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else src
    with open(src, encoding="utf-8") as f:
        html = f.read()

    match_block = re.search(r'<script id="match-data"[^>]*>(.*?)</script>', html, re.S)
    if not match_block:
        raise RuntimeError("Could not find <script id=\"match-data\"> in input HTML.")

    matches = json.loads(match_block.group(1))
    by_date = {}
    sample_archive_dates = []
    for m in matches:
        by_date.setdefault(m["date"], []).append(m)
        if len(sample_archive_dates) < 5:
            sample_archive_dates.append((m["date"], archive_opponent_and_india_score(m)[0]))

    print("Sample archive dates:", sample_archive_dates)

    out = seed_from_notes(matches)
    gm = re.search(r'(<script id="goals-data"[^>]*>)(.*?)(</script>)', html, re.S)
    if gm and gm.group(2).strip():
        existing = json.loads(gm.group(2))
        existing.update(out)
        out = existing

    stats = {"boxes": 0, "matched": 0, "skipped": 0, "with_goals": len(out)}
    skipped = []

    for title in PAGES:
        try:
            text = fetch(title)
        except Exception as exc:
            print("!! could not fetch", title, exc)
            continue

        for box in templates(text):
            fields = split_fields(box)
            stats["boxes"] += 1

            date = parse_date(fields.get("date", ""))
            t1 = team_name(fields.get("team1", ""))
            t2 = team_name(fields.get("team2", ""))
            sc = re.search(r"(\d+)\s*[–\-—]\s*(\d+)", strip_markup(fields.get("score", "")))
            if not (date and t1 and t2 and sc) or "India" not in (t1, t2):
                continue

            opp_wiki = t2 if t1 == "India" else t1
            cands = [
                m
                for m in by_date.get(date, [])
                if norm(archive_opponent_and_india_score(m)[0]) == norm(opp_wiki)
            ]
            if len(cands) != 1:
                stats["skipped"] += 1
                same_opp_dates = [
                    m["date"]
                    for m in matches
                    if norm(archive_opponent_and_india_score(m)[0]) == norm(opp_wiki)
                ]
                hint = f" (archive dates for {opp_wiki}: {same_opp_dates[:4]})" if same_opp_dates else ""
                skipped.append((date, t1, t2, f"no unique archive match{hint}"))
                continue

            m = cands[0]
            opp_arch, ind_arch, opp_arch_g = archive_opponent_and_india_score(m)
            a, b = int(sc.group(1)), int(sc.group(2))
            ind_w, opp_w = (a, b) if t1 == "India" else (b, a)

            if (ind_w, opp_w) != (ind_arch, opp_arch_g):
                stats["skipped"] += 1
                skipped.append(
                    (date, t1, t2, f"score {ind_w}-{opp_w} differs from archive {ind_arch}-{opp_arch_g}")
                )
                continue

            g1 = parse_goals(fields.get("goals1", ""))
            g2 = parse_goals(fields.get("goals2", ""))
            goals = [dict(x, team=t1) for x in g1] + [dict(x, team=t2) for x in g2]

            n_ind = sum(1 for x in goals if x["team"] == "India")
            n_opp = len(goals) - n_ind
            if n_ind > ind_arch or n_opp > opp_arch_g:
                goals = []
                skipped.append((date, t1, t2, "more goals listed than score allows - scorers dropped"))

            key = f"{date}|{opp_arch}"
            if goals or key not in out:
                out[key] = {
                    "home": t1,
                    "source": f"Wikipedia: India national football team results ({title})",
                    "goals": goals,
                }
            stats["matched"] += 1
            if goals:
                stats["with_goals"] += 1

    serialized = (
        '<script id="goals-data" type="application/json">'
        + json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        + "</script>"
    )

    if gm:
        updated_html = html[: gm.start()] + serialized + html[gm.end() :]
    else:
        after_match_end = match_block.end()
        updated_html = html[:after_match_end] + "\n\n" + serialized + html[after_match_end:]

    with open(dst, "w", encoding="utf-8") as f:
        f.write(updated_html)

    print(stats)
    for item in skipped:
        print("skipped:", item)


if __name__ == "__main__":
    main()
