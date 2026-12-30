"""Collect candidate specimen photos from Wikimedia Commons.

For each specimen in specimens.json:
  * list files in its Commons categories (plus one level of sensible subcategories)
  * run full-text file searches, including ones targeted at photographers known
    for clean specimen shots
  * rank, keep the top N, download small thumbnails and build a numbered
    contact sheet for manual review.

Usage:  python tools/crawl.py [ids...] [--n 40] [--force]
Output: tools/cache/<id>/candidates.json, tools/cache/<id>/thumbs/NN.jpg,
        tools/sheets/<id>.jpg
"""
import json, re, sys, time, io, argparse, html
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
API = "https://commons.wikimedia.org/w/api.php"
S = requests.Session()
S.headers["User-Agent"] = "RockIDTrainer/1.0 (educational study tool; python-requests)"

GOOD_AUTHORS = ["lavinsky", "irocks", "st. john", "st john", "descouens", "géry", "gery",
                "ra'ike", "weinrich", "archaeodontosaurus", "eurico zimbres", "james st",
                "jjharrison", "parent", "didier", "hannes grobe", "siim sepp", "sepp",
                "kevin walsh", "dave dyet", "jonathan zander", "géry parent", "ji-elle",
                "nmnh", "smithsonian", "chip clark", "usgs", "aram dulyan", "orbital"]
BAD_WORDS = ["map", "diagram", "structure", "lattice", "mine", "mining", "quarry", "church",
             "building", "house", "castle", "street", "sign", "stamp", "coin", "logo",
             "chart", "graph", "spectrum", "xrd", "thin section", "micrograph", "sem ",
             "jewel", "necklace", "pendant", "earring", "bracelet", "ring ", "brooch",
             "faceted", "cut stone", "statue", "sculpture", "vase", "tomb", "altar",
             "relief", "bust", "carving", "carved", "bowl", "plate", "table", "floor",
             "wall", "pillar", "column", "portrait", "painting", "panorama", "landscape",
             "beach", "cliff", "mountain", "valley", "aerial", "satellite", "tunnel",
             "factory", "plant", "tool", "arrowhead", "knife", "axe", "artifact",
             "formula", "molecule", "svg", "label", "museum hall", "exhibition hall",
             "crusher", "truck", "train", "ship", "river", "lake", "road", "bridge",
             "powder", "pill", "tablet", "bottle", "jar"]
BAD_SUBCATS = re.compile(r"mine|quarr|building|architect|sculpt|art\b|in art|jewel|map|"
                         r"stamp|coin|landscape|outcrop|cliff|beach|mountain|church|"
                         r"street|use|industry|product|tool|artifact|artefact|"
                         r"\bby country\b|people|portrait|logo|drawing|crystal struct|"
                         r"history|company|museum building|town|village", re.I)


_last = [0.0]


def api(params):
    """Rate-limited GET: at most ~1 request/second, honouring Retry-After."""
    params = {**params, "format": "json", "formatversion": "2", "maxlag": "5"}
    for attempt in range(8):
        wait = 1.1 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            r = S.get(API, params=params, timeout=30)
            if r.status_code == 429 or r.status_code >= 500:
                ra = r.headers.get("retry-after", "")
                time.sleep((int(ra) if ra.isdigit() else 10) + 2 * attempt)
                continue
            r.raise_for_status()
            d = r.json()
            if d.get("error"):  # maxlag, "search is too busy": wait and retry, never treat as "no results"
                print("  waiting:", d["error"].get("code"), flush=True)
                time.sleep(5 + 3 * attempt); continue
            return d
        except (requests.RequestException, ValueError):
            time.sleep(3 * (attempt + 1))
    print("  API gave up:", params.get("gsrsearch"), flush=True)
    return {}


def search_info(query, limit=50):
    """One request: full-text file search plus image info for every hit."""
    d = api({"action": "query", "generator": "search", "gsrnamespace": "6", "gsrlimit": str(limit),
             "gsrsearch": query, "prop": "imageinfo|categories",
             "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "330",
             "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl|ImageDescription",
             "cllimit": "max", "clshow": "!hidden"})
    info = {}
    for p in d.get("query", {}).get("pages", []):
        ii = (p.get("imageinfo") or [None])[0]
        if not ii:
            continue
        em = ii.get("extmetadata", {})
        g = lambda k: re.sub(r"<[^>]+>", "", html.unescape(em.get(k, {}).get("value", ""))).strip()
        info[p["title"]] = {
            "title": p["title"], "url": ii.get("url"), "thumb": ii.get("thumburl"),
            "w": ii.get("width", 0), "h": ii.get("height", 0), "mime": ii.get("mime", ""),
            "page": ii.get("descriptionurl"), "artist": g("Artist")[:120],
            "license": g("LicenseShortName"), "license_url": em.get("LicenseUrl", {}).get("value", ""),
            "desc": g("ImageDescription")[:300],
            "cats": [c["title"][9:] for c in p.get("categories", [])],
            "rank": p.get("index", 99),
        }
    return info


OTHER_NAMES = []


def score(c, terms, sources):
    t = (c["title"] + " " + c["desc"]).lower()
    s = 0.0
    title = c["title"].lower()
    own = " ".join(terms).lower()
    for nm in OTHER_NAMES:
        if nm in title and nm not in own:
            s -= 2.5
    a = c["artist"].lower()
    if any(g in a or g in c["title"].lower() for g in GOOD_AUTHORS):
        s += 5
    if any(k in " ".join(c["cats"]).lower() for k in ["quality images", "featured pictures", "valued images"]):
        s += 3
    if any(term.lower().split()[0] in c["title"].lower() for term in terms):
        s += 2
    s += min(len(sources), 3)
    short = min(c["w"], c["h"])
    if short >= 1500: s += 1.5
    elif short >= 900: s += 1
    elif short < 500: s -= 4
    for w in BAD_WORDS:
        if w in t:
            s -= 3
    if re.search(r"\b(mineral|specimen|crystal|sample|rock|ore)\b", t):
        s += 1
    return s


def ok_file(c):
    if not c.get("thumb") or c["mime"] not in ("image/jpeg", "image/png", "image/webp", "image/tiff"):
        return False
    lic = c["license"].lower()
    if not lic or "fair use" in lic or "nc" in lic.split("-") or "-nd" in lic:
        return False
    return min(c["w"], c["h"]) >= 400


PHOTOGS = '(Lavinsky OR "St. John" OR Descouens OR "Parent Géry" OR "Ra\'ike" OR specimen)'


def collect(sp, n):
    terms = sp["q"]
    cats = sp.get("cats", [sp["name"]])
    if sp["kind"] == "Rock":
        queries = [("samples", f'deepcategory:"{c} samples" filetype:bitmap') for c in cats]
        for q in terms:
            queries.append(("stjohn", f'intitle:"{q}" insource:"St. John" filetype:bitmap'))
            queries.append(("plain", f'"{q}" (sample OR specimen OR rock) filetype:bitmap'))
    else:
        queries = [("cat", f'incategory:"{c}" filetype:bitmap') for c in cats]
        for q in terms:
            queries.append(("plain", f'"{q}" filetype:bitmap'))
            queries.append(("photog", f'"{q}" {PHOTOGS} filetype:bitmap'))
    info, sources = {}, {}
    for label, q in queries:
        for t, c in search_info(q).items():
            info.setdefault(t, c)
            sources.setdefault(t, set()).add(label)
    cands = [c for c in info.values() if ok_file(c)]
    for c in cands:
        src = sources[c["title"]]
        c["score"] = score(c, terms, src) - c.pop("rank", 0) * 0.03 + (3 if src & {"samples", "stjohn"} else 0)
        c["sources"] = sorted(src)
    cands.sort(key=lambda c: -c["score"])
    return cands[:n], len(info)


def fetch(url, dest):
    if dest.exists():
        return True
    for attempt in range(5):
        try:
            r = S.get(url, timeout=60)
            if r.status_code == 429:
                ra = r.headers.get("retry-after", "")
                time.sleep((int(ra) if ra.isdigit() else 5) + 3 * attempt); continue
            r.raise_for_status()
            dest.write_bytes(r.content)
            return True
        except requests.RequestException:
            time.sleep(2 * (attempt + 1))
    return False


def sheet(sp, cands, thumbdir, out, offset=0):
    cols, tile = 8, 170
    rows = (len(cands) + cols - 1) // cols
    img = Image.new("RGB", (cols * tile, rows * tile + 30), (30, 30, 30))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arialbd.ttf", 18)
        hfont = ImageFont.truetype("arialbd.ttf", 20)
    except OSError:
        font = hfont = ImageFont.load_default()
    d.text((6, 4), f"{sp['name']} ({sp['kind']}, {sp['cls']})", fill=(255, 255, 0), font=hfont)
    for i, c in enumerate(cands):
        p = thumbdir / f"{i + offset:02d}.jpg"
        x, y = (i % cols) * tile, (i // cols) * tile + 30
        try:
            im = Image.open(p).convert("RGB")
            im.thumbnail((tile - 4, tile - 4))
            img.paste(im, (x + (tile - im.width) // 2, y + (tile - im.height) // 2))
        except Exception:
            d.rectangle([x + 2, y + 2, x + tile - 2, y + tile - 2], outline=(255, 0, 0))
        d.rectangle([x, y, x + 30, y + 22], fill=(0, 0, 0))
        d.text((x + 3, y + 1), str(i + offset), fill=(255, 255, 255), font=font)
    img.save(out, quality=82)


def extra(sp, queries, n):
    """Extra candidates from hand-written queries, numbered after the main ones."""
    cdir = ROOT / "cache" / sp["id"]
    base = json.loads((cdir / "candidates.json").read_text(encoding="utf-8"))
    seen = {c["title"] for c in base}
    info = {}
    for q in queries:
        for t, c in search_info(q).items():
            if t not in seen:
                info.setdefault(t, c)
    cands = [c for c in info.values() if ok_file(c)]
    for c in cands:
        c["score"] = score(c, sp["q"], {"extra"}) - c.pop("rank", 0) * 0.03
        c["sources"] = ["extra"]
    cands.sort(key=lambda c: -c["score"])
    cands = cands[:n]
    off = len(base)
    thumbdir = cdir / "thumbs"
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(lambda ic: fetch(ic[1]["thumb"], thumbdir / f"{ic[0] + off:02d}.jpg"), enumerate(cands)))
    (cdir / "extra.json").write_text(json.dumps(cands, indent=1, ensure_ascii=False), encoding="utf-8")
    sheet(sp, cands, thumbdir, ROOT / "sheets" / f"{sp['id']}_extra.jpg", offset=off)
    print(f"{sp['id']} extra: {len(cands)} candidates numbered {off}-{off + len(cands) - 1}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extra", nargs="+", metavar=("ID", "QUERY"), help="extra candidates: id then queries")
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    specs = json.loads((ROOT / "specimens.json").read_text(encoding="utf-8"))
    names = set()
    for sp in specs:
        for q in sp["q"] + [sp["name"]]:
            for part in q.lower().split("/"):
                w = part.split(" (")[0].strip()
                if len(w) > 3 and w not in ("rock", "mineral"):
                    names.add(w)
    OTHER_NAMES.extend(sorted(names))
    if args.extra:
        sp = next(s for s in specs if s["id"] == args.extra[0])
        extra(sp, args.extra[1:], args.n)
        return
    if args.ids:
        specs = [s for s in specs if s["id"] in args.ids]
    (ROOT / "sheets").mkdir(exist_ok=True)
    for sp in specs:
        cdir = ROOT / "cache" / sp["id"]
        cfile = cdir / "candidates.json"
        if cfile.exists() and not args.force:
            print(f"{sp['id']}: cached"); continue
        thumbdir = cdir / "thumbs"
        thumbdir.mkdir(parents=True, exist_ok=True)
        for old in thumbdir.glob("*.jpg"):
            old.unlink()
        cands, total = collect(sp, args.n)
        with ThreadPoolExecutor(2) as ex:
            list(ex.map(lambda ic: fetch(ic[1]["thumb"], thumbdir / f"{ic[0]:02d}.jpg"), enumerate(cands)))
        cfile.write_text(json.dumps(cands, indent=1, ensure_ascii=False), encoding="utf-8")
        sheet(sp, cands, thumbdir, ROOT / "sheets" / f"{sp['id']}.jpg")
        print(f"{sp['id']}: {total} files found, {len(cands)} candidates", flush=True)


if __name__ == "__main__":
    main()
