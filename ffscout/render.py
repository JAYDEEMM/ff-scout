"""The phone page: three switchable layouts (Wristband, Gridiron, Broadcast) over the same facts, flags and moves."""
import json
from datetime import datetime
from html import escape as e
from zoneinfo import ZoneInfo

from ffscout.moves import lineup_moves

FONTS = ("https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;800&family=Barlow:wght@400;600"
         "&family=Saira+Condensed:wght@600;800&family=Saira:wght@400;600"
         "&family=Big+Shoulders+Display:wght@900&family=Public+Sans:wght@400;700&display=swap")

CSS = """
*{box-sizing:border-box}body{margin:0;font:15px/1.4 system-ui,sans-serif;background:#13294B}
.sr{position:absolute;opacity:0;pointer-events:none}
.dd,.a .cell .dd{display:inline;margin:0;font-weight:700;font-size:12px}.dd.up{color:#007a3b}.dd.dn{color:#b3001f}
.a .cell ul.news{display:block;overflow:visible}
.news{list-style:none;margin:4px 0 0;padding:0;font-size:12px;line-height:1.35}.news li{margin-top:2px}.news .h{font-weight:700}.news a{color:#13294B}
nav{position:sticky;top:0;z-index:5;display:flex;gap:4px;padding:8px;background:#0d1d36}
nav label{flex:1;text-align:center;padding:8px 0;border-radius:6px;color:#c6d0e0;font:600 14px/1 system-ui;cursor:pointer}
#tab-a:checked~nav [for=tab-a],#tab-b:checked~nav [for=tab-b],#tab-c:checked~nav [for=tab-c]{background:#fff;color:#13294B}
#tab-a:focus-visible~nav [for=tab-a],#tab-b:focus-visible~nav [for=tab-b],#tab-c:focus-visible~nav [for=tab-c]{outline:3px solid #FFD100;outline-offset:2px}
.view{display:none;min-height:100vh;padding-bottom:40px}
#tab-a:checked~#view-a,#tab-b:checked~#view-b,#tab-c:checked~#view-c{display:block}
.view>*{max-width:640px;margin-left:auto;margin-right:auto}
.note{padding:9px 14px;font-size:14px;background:#f6e7c1;color:#5c4400}
.ch{list-style:none;margin:0;padding:0 16px}.ch li{padding:5px 0;font-size:14px}
.ch li.gone{opacity:.7}
.empty{padding:6px 16px;margin:0;font-size:14px;opacity:.75}

/* A. Wristband */
.a{--n:#13294B;--r:#E4002B;--y:#FFD100;--g:#00A651;--m:#4a5a78;background:#F5F7FA;color:var(--n);font-family:Barlow,system-ui,sans-serif}
.a header{background:var(--n);color:#fff;padding:16px 16px 14px;max-width:none}
.a header h1{font:800 38px/0.92 'Barlow Condensed',system-ui;margin:0}
.a header p{margin:6px 0 0;font-size:14px;opacity:.8}
.a h2{font:800 22px/1 'Barlow Condensed',system-ui;margin:20px 16px 8px}
.a .mv{display:grid;grid-template-columns:58px 1fr auto;gap:0 10px;align-items:center;padding:10px 16px;border-bottom:2px solid #dfe4ec}
.a .verb{font:800 16px/1 'Barlow Condensed',system-ui;text-align:center;padding:9px 0;border-radius:4px;color:#fff;background:var(--g)}
.a .verb.out{background:var(--r)}.a .verb.look{background:var(--y);color:var(--n)}
.a .mv b{font:700 19px/1.1 'Barlow Condensed',system-ui;display:block}
.a .mv small{display:block;color:var(--m);font-size:13.5px;margin-top:2px}
.a .pts{font:800 22px/1 'Barlow Condensed',system-ui;color:var(--g)}
.a .band{display:grid;grid-template-columns:1fr 1fr;gap:4px;padding:0 16px}
.a .cell{display:grid;grid-template-columns:44px 1fr;min-height:60px;border-radius:4px;overflow:hidden;background:#fff;border:1px solid #d5dbe5}
.a .cell .s{font:800 17px/1 'Barlow Condensed',system-ui;display:grid;place-items:center;color:#fff;background:#7f8ba0}
.a .cell.g .s{background:var(--g)}.a .cell.w .s{background:var(--y);color:var(--n)}
.a .cell.x .s,.a .cell.r .s{background:var(--r)}.a .cell.d{opacity:.55}
.a .cell>div{padding:7px 8px}.a .cell b{font:700 16px/1.05 'Barlow Condensed',system-ui;display:block}
.a .cell span{font-size:12px;color:var(--m);display:block;margin-top:3px}
.a .cell ul{list-style:none;margin:4px 0 0;padding:0;font-size:12.5px;line-height:1.3;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.a .cell li.red{color:#b3001f}.a .cell li.green{color:#007a3b}
.a .key{display:flex;gap:14px;font-size:12.5px;padding:10px 16px 0;color:var(--m)}
.a .key i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}
.a .pk{display:flex;justify-content:space-between;gap:10px;padding:9px 16px;border-bottom:1px solid #dfe4ec}
.a .pk b{font:700 17px 'Barlow Condensed',system-ui}.a .pk span{color:var(--m);font-size:13px}.a .pk span:last-child{text-align:right}

/* B. Gridiron */
.b{--t:#2E6B3F;--d:#1F4D2C;--c:#F2F5EF;--f:#F7D046;--p:#FF6B5E;background:var(--d);color:var(--c);font-family:Saira,system-ui,sans-serif}
.b header{padding:16px 16px 4px}.b header h1{font:800 30px/1 'Saira Condensed',system-ui;margin:0}
.b header p{margin:4px 0 0;opacity:.75;font-size:14px}
.b h2{font:800 20px 'Saira Condensed',system-ui;margin:22px 16px 6px}
.b .field{margin:12px 12px 0;padding:14px 4px 10px;border-radius:6px;border:2px solid #ffffff55;
  background:repeating-linear-gradient(0deg,transparent 0 59px,#ffffff2e 59px 61px),var(--t)}
.b .row{display:flex;justify-content:space-evenly;align-items:flex-start;padding:8px 0}
.b .row.los{border-bottom:2px solid var(--f);padding-bottom:12px;margin-bottom:6px}
.b .tok{width:82px;text-align:center}
.b .ring{width:46px;height:46px;margin:0 auto;border-radius:50%;display:grid;place-items:center;background:var(--c);color:var(--d);
  font:800 14px 'Saira Condensed',system-ui;box-shadow:0 0 0 4px var(--c)}
.b .tok.r .ring{box-shadow:0 0 0 4px var(--p)}.b .tok.g .ring{box-shadow:0 0 0 4px #6FD08C}
.b .tok.x .ring{background:var(--p);color:#fff;box-shadow:0 0 0 4px var(--p)}.b .tok.d{opacity:.5}
.b .tok b{display:block;font:600 12.5px/1.1 'Saira Condensed',system-ui;margin-top:7px;text-shadow:0 1px 2px #0008}
.b .side{display:flex;justify-content:space-between;padding:6px 8px 0;font:600 13px 'Saira Condensed',system-ui;opacity:.9}
.b .mv{margin:0 12px 8px;padding:11px 13px;background:#ffffff12;border-left:5px solid var(--f);border-radius:3px}
.b .mv.out{border-color:var(--p)}.b .mv.look{border-color:#ffffff66}
.b .mv b{font:600 17px/1.2 'Saira Condensed',system-ui;display:block}.b .mv small{opacity:.8;font-size:13.5px}
.b .rep{margin:0 16px;padding:8px 0;border-bottom:1px solid #ffffff22}
.b .rep b{font:600 16px 'Saira Condensed',system-ui}.b .rep small{opacity:.7}
.b .rep ul{list-style:none;margin:2px 0 0;padding:0;font-size:13.5px}
.b .rep li:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:7px;background:#6FD08C}
.b .rep li.red:before{background:var(--p)}
.b .pk{display:flex;justify-content:space-between;gap:10px;margin:0 16px;padding:8px 0;border-bottom:1px solid #ffffff22}
.b .pk span:last-child{opacity:.75;font-size:13px;text-align:right}

/* C. Broadcast */
.c{--bb:#0B2A5B;--sy:#FFC72C;--rd:#D7263D;--sl:#5B6B82;background:#EEF1F6;color:var(--bb);font-family:'Public Sans',system-ui,sans-serif}
.c header{background:var(--bb);color:#fff;padding:16px 16px 0;max-width:none}
.c header>*{max-width:608px;margin-left:auto;margin-right:auto}
.c header h1{font:900 34px/0.95 'Big Shoulders Display',system-ui;margin:0}
.c header p{margin:6px auto 0;font-size:14px;opacity:.8}
.c .bug{display:flex;margin-top:14px}
.c .bug div{flex:1;padding:8px 10px;font:700 13px/1.2 'Public Sans',system-ui;border-top:3px solid var(--sy)}
.c .bug div+div{border-left:1px solid #ffffff30}
.c .bug strong{display:block;font:900 26px/1 'Big Shoulders Display',system-ui}
.c h2{font:900 22px 'Big Shoulders Display',system-ui;margin:22px 16px 6px}
.c .lt{margin:12px 12px 0;display:grid;grid-template-columns:8px 1fr;background:#fff;box-shadow:0 1px 0 #0b2a5b22}
.c .lt>i{background:var(--t)}.c .lt>div{padding:10px 12px}
.c .tag{display:inline-block;font:700 12px 'Public Sans',system-ui;background:var(--bb);color:#fff;padding:2px 7px;margin-bottom:5px}
.c .tag.out{background:var(--rd)}.c .tag.look{background:var(--sy);color:var(--bb)}
.c .lt b{font:900 21px/1.05 'Big Shoulders Display',system-ui;display:block}
.c .lt small{display:block;color:var(--sl);font-size:13.5px;margin-top:3px}
.c .tl{margin:0 16px 0 22px;border-left:3px solid var(--bb)}
.c .slot{position:relative;padding:4px 0 10px 14px}
.c .slot:before{content:"";position:absolute;left:-9px;top:7px;width:15px;height:15px;border-radius:50%;background:var(--sy);border:3px solid var(--bb)}
.c .slot.done:before{background:#c5ccd8}
.c .slot h3{margin:0 0 4px;font:900 17px 'Big Shoulders Display',system-ui}
.c .pl{display:grid;grid-template-columns:6px 1fr auto;gap:0 9px;align-items:start;padding:6px 0}
.c .pl>i{align-self:stretch;background:var(--t)}.c .pl.d{opacity:.5}
.c .pl b{font-weight:700}.c .pl span{color:var(--sl);font-size:13px;display:block}
.c .pl em{font-style:normal;font-weight:700;font-size:13px;white-space:nowrap}
.c .pl .why{color:var(--rd)}.c .pl .why.g{color:#1B7A43}
.c details{margin:14px 16px 0}.c summary{font:900 19px 'Big Shoulders Display',system-ui;cursor:pointer}
.c .pk{display:flex;justify-content:space-between;gap:10px;margin:0 16px;padding:8px 0;border-bottom:1px solid #0b2a5b1f}
.c .pk span:last-child{color:var(--sl);font-size:13px;text-align:right}
.c .ch li.new b{color:var(--rd)}

/* league picker on team pages */
.lg{display:flex;gap:8px;align-items:center;padding:8px 8px 0;background:#0d1d36}
.lg .mk{flex:none;border-radius:50%;background:#fff}
.lg a{color:#fff;font:600 14px system-ui;padding:6px 4px}
.lg select{flex:1;min-width:0;font:600 14px system-ui;padding:6px;border-radius:6px;border:0}

/* extras shared by all views */
.a{--soft:#007a3b;--tough:#b3001f}.b{--soft:#6FD08C;--tough:#FF6B5E}.c{--soft:#1B7A43;--tough:#D7263D}
.wk{display:inline-block;margin:3px 4px 0 0;padding:1px 6px;border-radius:3px;font-size:12.5px;border:1px solid;opacity:.85}
.wk.soft{color:var(--soft);opacity:1}.wk.tough{color:var(--tough);opacity:1}
.cw{margin:0 16px;padding:7px 0;border-bottom:1px solid #8882}
.mu{display:flex;margin:12px 12px 0;border:2px solid currentColor;border-radius:4px}
.mu div{flex:1;padding:8px 10px;min-width:0}.mu div+div{border-left:2px solid currentColor}
.mu b{display:block;font-size:12.5px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mu strong{display:block;font-size:24px;line-height:1.1}
.mud{margin:4px 16px 0}.mud summary{cursor:pointer;font-weight:600;padding:4px 0}.mud .pk{margin:0;padding-left:0;padding-right:0}
"""

SCRIPT = """<script>
(function(){var k="ffscout-view",s=localStorage.getItem(k),t=s&&document.getElementById(s);if(t)t.checked=true;
document.querySelectorAll("input[name=view]").forEach(function(r){r.addEventListener("change",function(){localStorage.setItem(k,r.id)})})})();
</script>"""

TEAM_COLORS = {
    "ARI": "#97233F", "ATL": "#A71930", "BAL": "#241773", "BUF": "#00338D", "CAR": "#0085CA", "CHI": "#0B162A",
    "CIN": "#FB4F14", "CLE": "#311D00", "DAL": "#003594", "DEN": "#FB4F14", "DET": "#0076B6", "GB": "#203731",
    "HOU": "#03202F", "IND": "#002C5F", "JAX": "#006778", "KC": "#E31837", "LV": "#000000", "LAC": "#0080C6",
    "LA": "#003594", "MIA": "#008E97", "MIN": "#4F2683", "NE": "#002244", "NO": "#D3BC8D", "NYG": "#0B2265",
    "NYJ": "#125740", "PHI": "#004C54", "PIT": "#FFB612", "SF": "#AA0000", "SEA": "#002244", "TB": "#D50A0A",
    "TEN": "#4B92DB", "WAS": "#5A1414",
}
PICKUP_TAGS = {"FA": "Add now", "W": "Waivers", "check": "Check availability"}
BENCH = ("BN", "IR")
VERBS = {"swap": "Swap", "out": "Out", "look": "Watch"}


def _local(iso_or_dt, tz: str, fmt: str = "%a %-I:%M %p") -> str:
    dt = datetime.fromisoformat(iso_or_dt) if isinstance(iso_or_dt, str) else iso_or_dt
    return dt.astimezone(ZoneInfo(tz)).strftime(fmt)


def _vs(f: dict) -> str:
    g = f["game"]
    return "BYE" if g["status"] == "bye" else ("vs " if g["home"] else "@ ") + g["opponent"]


def _game(f: dict, tz: str) -> str:
    g = f["game"]
    if g["status"] == "bye":
        return "BYE"
    return f"{_vs(f)} · Played" if g["status"] == "played" else f"{_vs(f)} · {_local(g['kickoff_utc'], tz)}"


def _slot(slot: str) -> str:
    return "FLX" if "/" in slot else slot


def _short(name: str) -> str:
    parts = name.split()
    return name if len(parts) < 2 or name.endswith("Defense") else f"{parts[0][0]}. {' '.join(parts[1:])}"


def _proj(f: dict) -> str:
    if f.get("projection") is None:
        return ""
    rng = f" ({f['range'][0]:.0f}–{f['range'][1]:.0f})" if f.get("range") else ""
    return f'{f["projection"]:.1f}{rng}'


def _delta(f: dict) -> str:
    d = f.get("proj_change")
    if not d:
        return ""
    return (f' <span class="dd {"up" if d > 0 else "dn"}" title="Projected points vs yesterday">'
            f'{"▲" if d > 0 else "▼"}{abs(d):.1f}<span class="sr"> vs yesterday</span></span>')


def _news(f: dict) -> str:
    items = "".join(f'<li><a href="{e(n["url"])}" target="_blank" rel="noopener">{e(n["title"])}</a> · {e(n["source"])}</li>'
                    for n in f.get("news") or [])
    return f'<ul class="news"><li class="h">Latest news</li>{items}</ul>' if items else ""


def _is_out(f: dict) -> bool:
    return isinstance(f.get("injury"), dict) and f["injury"].get("status") in ("Out", "IR", "Doubtful", "Sus", "PUP")


def _state(f: dict, flags: list[dict]) -> str:
    """x = out, r = red flag, g = only green flags, w = nothing to report, d = already played."""
    if f["game"]["status"] == "played":
        return "d"
    if _is_out(f):
        return "x"
    colors = {fl["color"] for fl in flags}
    return "r" if "red" in colors else "g" if "green" in colors else "w"


def _tag(r: dict) -> str:
    return PICKUP_TAGS.get(r["facts"]["owner"], "Waivers")


def _move_text(m: dict, tz: str) -> tuple[str, str, str]:
    """(title, detail, right-hand number) for a lineup move."""
    s, b, p = m["starter"]["name"], m["bench"], m["pickup"]
    m = {**m, "reason": m["reason"].rstrip(".")}  # AI reasons often end with a period already
    lock = f'Locks {_local(m["locks_utc"], tz)}.'
    if m["kind"] == "swap":
        why = f' {m["reason"]}.' if m["reason"] else ""
        return f'Start {b["name"]} over {s}', f'+{m["delta"]:.1f} projected.{why} {lock}', f'+{m["delta"]:.1f}'
    if m["kind"] == "out":
        if b:
            return f'Start {b["name"]} for {s}', f'{s} is {m["reason"]}. {lock}', ""
        add = f' Add {p["facts"]["name"]} ({p["facts"]["pos"]}, {_tag(p).lower()}).' if p else " No bench option."
        return f'Replace {s} at {_slot(m["slot"]).lower()}', f'{m["reason"]}.{add} {lock}', ""
    add = f' Consider {p["facts"]["name"]} ({_tag(p).lower()}).' if p else ""
    return f"{s} is a weak start", f'{m["reason"]}.{add} {lock}', ""


def _pickups(roster: list[dict], reps: dict, limit: int = 6) -> list[tuple[dict, str]]:
    names = {f["yahoo_id"]: f["name"] for f in roster}
    seen, out = set(), []
    for yid, rs in reps.items():
        for r in rs:
            if r["facts"]["yahoo_id"] not in seen:
                seen.add(r["facts"]["yahoo_id"])
                out.append((r, names.get(yid, "")))
    return sorted(out, key=lambda x: -x[0]["score"])[:limit]


def _pk_rows(picks: list[tuple[dict, str]]) -> str:
    if not picks:
        return '<p class="empty">No pickups needed right now.</p>'
    return "".join(
        f'<div class="pk"><span><b>{e(r["facts"]["name"])}</b> {e(r["facts"]["pos"])} {e(r["facts"]["nfl_team"])}</span>'
        f'<span>{r["score"]:.1f} projected, for {e(_short(who))}<br>{_tag(r)}</span></div>' for r, who in picks)


def _changes(changes: list[dict], names: dict) -> str:
    if not changes:
        return '<p class="empty">No changes.</p>'
    return '<ul class="ch">' + "".join(
        f'<li class="{c["kind"]}"><b>{e(names.get(c["yahoo_id"], "?"))}</b>: '
        f'{"" if c["kind"] == "new" else "no longer: "}{e(c["flag"]["reason"])}</li>'
        for c in changes) + "</ul>"


def _flag_list(flags: list[dict]) -> str:
    if not flags:
        return ""
    return "<ul>" + "".join(f'<li class="{x["color"]}">{e(x["reason"])}</li>'
                            for x in sorted(flags, key=lambda x: x["color"] != "red")) + "</ul>"


def _matchup(ctx: dict) -> str:
    m = ctx["extras"].get("matchup")
    if not m:
        return ""
    rows = "".join(f'<div class="pk"><span><b>{e(f["name"])}</b> {e(_slot(f["slot"]))} {e(_vs(f))}</span>'
                   f'<span>{_proj(f) or "?"}</span></div>' for f in m["starters"])
    return (f'<div class="mu"><div><b>You</b><strong>{m["me"]:.1f}</strong></div>'
            f'<div><b>{e(m["name"])}</b><strong>{m["them"]:.1f}</strong></div>'
            f'<div><b>Chance</b><strong>{m["win"]}%</strong></div></div>'
            f'<p class="empty">{m["win"]}% to win, from projected points of both starting lineups.</p>'
            f'<details class="mud"><summary>Their starters</summary>{rows}</details>')


def _extras(ctx: dict) -> str:
    """Coming weeks, trending adds and streaming options; each section only when there is something to show."""
    x, names = ctx["extras"], {f["yahoo_id"]: f for f in ctx["roster"]}
    out = []
    if x.get("streamers") and any(x["streamers"].values()):
        rows = [(r, "") for pos in ("DEF", "K") for r in x["streamers"].get(pos, [])]
        out.append("<h2>Streaming defense and kicker</h2>" + "".join(
            f'<div class="pk"><span><b>{e(f["name"])}</b> {e(f["pos"])} {e(_vs(f))}</span>'
            f'<span>{_proj(f) or "?"} projected<br>{PICKUP_TAGS.get(f["owner"], "Waivers")}</span></div>' for f, _ in rows))
    if x.get("trending"):
        out.append("<h2>Trending adds</h2>" + "".join(
            f'<div class="pk"><span><b>{e(t["name"])}</b> {e(t["pos"])} {e(t["team"])}</span>'
            f'<span>{t["adds"]:,} adds in 24 hours</span></div>' for t in x["trending"]))
    if x.get("coming"):
        rows = []
        for yid, weeks in x["coming"].items():
            if yid not in names:
                continue
            chips = "".join(
                f'<span class="wk">Week {w["week"]} Bye</span>' if w.get("bye") else
                f'<span class="wk {w["tier"] or ""}">Week {w["week"]} {"vs" if w["home"] else "@"} {e(w["opp"])}'
                f'{" (" + w["tier"] + ")" if w["tier"] else ""}</span>' for w in weeks)
            rows.append(f'<div class="cw"><b>{e(names[yid]["name"])}</b><br>{chips}</div>')
        if rows:
            out.append("<h2>Coming weeks</h2>" + "".join(rows))
    return "".join(out)


def _first_lock(ctx: dict, fmt: str = "%a %-I:%M %p") -> str:
    return _local(ctx["moves"][0]["locks_utc"], ctx["tz"], fmt) if ctx["moves"] else ""


# ---------- A. Wristband: the moves, then every slot as a colored cell ----------

def _wristband(ctx: dict) -> str:
    moves, tz = ctx["moves"], ctx["tz"]
    head = f"{len(moves)} move{'s' if len(moves) != 1 else ''} to make" if moves else "Your lineup looks set"
    sub = f'Updated {_local(ctx["generated_at"], tz)}' + (f". First lock {_first_lock(ctx)}" if moves else "")
    rows = []
    for m in moves:
        title, detail, pts = _move_text(m, tz)
        rows.append(f'<div class="mv"><span class="verb {m["kind"]}">{VERBS[m["kind"]]}</span><div><b>{e(title)}</b>'
                    f'<small>{e(detail)}</small></div><span class="pts">{e(pts)}</span></div>')
    sections = []
    for title, keep in (("Starters", lambda s: s not in BENCH), ("Bench", lambda s: s == "BN"), ("IR", lambda s: s == "IR")):
        cells = []
        for f in ctx["roster"]:
            if not keep(f["slot"]):
                continue
            fl = ctx["by_id"].get(f["yahoo_id"], [])
            label = f["pos"] if f["slot"] in BENCH else _slot(f["slot"])
            proj = f" · {e(_proj(f))}{_delta(f)}" if _proj(f) else ""
            cells.append(f'<div class="cell {_state(f, fl)}"><span class="s">{e(label)}</span><div><b>{e(f["name"])}</b>'
                         f'<span>{e(_game(f, tz))}{proj}</span>{_flag_list(fl)}{_news(f)}</div></div>')
        if cells:
            sections.append(f'<h2>{title}</h2><div class="band">{"".join(cells)}</div>')
    key = ('<div class="key"><span><i style="background:#00A651"></i>Boost</span><span><i style="background:#FFD100">'
           '</i>Nothing flagged</span><span><i style="background:#E4002B"></i>Problem</span></div>')
    return (f'<header><h1>{e(head)}</h1><p>{e(sub)}</p></header>{ctx["notes"]}{_matchup(ctx)}{"".join(rows)}'
            f'<h2>Changed since yesterday</h2>{ctx["changes"]}{"".join(sections)}{key}'
            f'<h2>Pickups to check</h2>{_pk_rows(ctx["picks"])}{_extras(ctx)}')


# ---------- B. Gridiron: starters in formation on a field ----------

def _gridiron(ctx: dict) -> str:
    tz, roster, by_id = ctx["tz"], ctx["roster"], ctx["by_id"]
    starters = [f for f in roster if f["slot"] not in BENCH]

    def tok(f: dict) -> str:
        st = _state(f, by_id.get(f["yahoo_id"], []))
        label = f'{_short(f["name"])}{" · Out" if st == "x" else ""}'
        return f'<div class="tok {st}"><div class="ring">{e(_slot(f["slot"]))}</div><b>{e(label)}</b></div>'

    rows = [("los", [f for f in starters if f["slot"] in ("WR", "TE")]),
            ("", [f for f in starters if f["slot"] == "QB"]),
            ("", [f for f in starters if f["slot"] == "RB"]),
            ("", [f for f in starters if "/" in f["slot"]])]
    placed = {f["yahoo_id"] for _, fs in rows for f in fs}
    field = "".join(f'<div class="row {c}">{"".join(tok(f) for f in fs)}</div>' for c, fs in rows if fs)
    side = "".join(
        f'<span>{e(f["slot"])} {e(_short(f["name"]))}'
        f'{", " + e(_local(f["game"]["kickoff_utc"], tz, "%a")) if f["game"]["status"] == "upcoming" else ""}</span>'
        for f in starters if f["yahoo_id"] not in placed)
    moves = "".join('<div class="mv {0}"><b>{1}</b><small>{2}</small></div>'.format(
        m["kind"], *(e(x) for x in _move_text(m, tz)[:2])) for m in ctx["moves"])
    report = "".join(
        f'<div class="rep"><b>{e(f["name"])}</b> <small>{e(f["slot"] if f["slot"] in BENCH else _slot(f["slot"]))}</small>'
        f'{_flag_list(by_id[f["yahoo_id"]])}</div>' for f in roster if by_id.get(f["yahoo_id"]))
    sub = f'{len(ctx["moves"])} moves to make. First lock {_first_lock(ctx)}' if ctx["moves"] else "Your lineup looks set"
    return (f'<header><h1>Your lineup</h1><p>{e(sub)}</p></header>{ctx["notes"]}{_matchup(ctx)}'
            f'<div class="field">{field}<div class="side">{side}</div></div>'
            f'<h2>Moves to make</h2>{moves or "<p class=empty>Nothing to change.</p>"}'
            f'<h2>Scouting report</h2>{report or "<p class=empty>Nothing flagged.</p>"}'
            f'<h2>Changed since yesterday</h2>{ctx["changes"]}<h2>Pickups to check</h2>{_pk_rows(ctx["picks"])}'
            f'{_extras(ctx)}')


# ---------- C. Broadcast: score bug, lower-third moves, kickoff timeline ----------

def _broadcast(ctx: dict) -> str:
    tz, roster, by_id, moves = ctx["tz"], ctx["roster"], ctx["by_id"], ctx["moves"]
    starters = [f for f in roster if f["slot"] not in BENCH]
    flagged = sum(_state(f, by_id.get(f["yahoo_id"], [])) in "xr" for f in starters)
    bug = (f'<div class="bug"><div><strong>{len(moves)}</strong>moves to make</div><div><strong>{flagged}</strong>'
           f'starters flagged</div><div><strong>{e(_first_lock(ctx, "%a") or "None")}</strong>first lock</div></div>')
    lts = "".join(
        '<div class="lt" style="--t:{c}"><i></i><div><span class="tag {k}">{v}</span><b>{t}</b><small>{d}</small></div></div>'.format(
            c=TEAM_COLORS.get(m["starter"]["nfl_team"], "#0B2A5B"), k=m["kind"], v=VERBS[m["kind"]],
            t=e(_move_text(m, tz)[0]), d=e(_move_text(m, tz)[1])) for m in moves)

    def row(f: dict) -> str:
        fl = by_id.get(f["yahoo_id"], [])
        st = _state(f, fl)
        why = min(fl, key=lambda x: x["color"] != "red") if fl else None
        why_html = f'<span class="why{" g" if why["color"] == "green" else ""}">{e(why["reason"])}</span>' if why else ""
        right = "Out" if st == "x" else "Final" if st == "d" else _proj(f)
        label = f["slot"] if f["slot"] in BENCH else _slot(f["slot"])
        return (f'<div class="pl{" d" if st == "d" else ""}" style="--t:{TEAM_COLORS.get(f["nfl_team"], "#0B2A5B")}"><i></i>'
                f'<div><b>{e(f["name"])}</b><span>{e(label)} {e(_vs(f))}</span>{why_html}{_news(f)}</div><em>{e(right)}{"" if st in ("x", "d") else _delta(f)}</em></div>')

    groups: dict[str, list[dict]] = {}
    for f in sorted(starters, key=lambda f: f["game"].get("kickoff_utc") or "9"):
        k = _local(f["game"]["kickoff_utc"], tz) if f["game"].get("kickoff_utc") else "Bye"
        groups.setdefault(k, []).append(f)
    tl = "".join(f'<div class="slot{" done" if all(x["game"]["status"] == "played" for x in fs) else ""}">'
                 f'<h3>{e(k)}</h3>{"".join(row(f) for f in fs)}</div>' for k, fs in groups.items())
    rest = [f for f in roster if f["slot"] in BENCH]
    bench = f'<details><summary>Bench and IR</summary>{"".join(row(f) for f in rest)}</details>' if rest else ""
    return (f'<header><h1>Game plan</h1><p>Updated {e(_local(ctx["generated_at"], tz))}</p>{bug}</header>{ctx["notes"]}{_matchup(ctx)}'
            f'{lts or "<h2>Your lineup looks set</h2>"}<h2>Changed since yesterday</h2>{ctx["changes"]}'
            f'<h2>Kickoff order</h2><div class="tl">{tl}</div>{bench}<h2>Pickups to check</h2>{_pk_rows(ctx["picks"])}{_extras(ctx)}')


def render(roster: list[dict], flags: list[dict], reps: dict, changes: list[dict], *, generated_at: datetime,
           tz: str, unavailable: list[str], error: str | None, notes: list[str] = (), extras: dict | None = None,
           league: dict | None = None, ask_url: str | None = None) -> str:
    by_id: dict[str, list[dict]] = {}
    for fl in flags:
        by_id.setdefault(fl["yahoo_id"], []).append(fl)
    msgs = list(notes) + [f"{u} unavailable" for u in unavailable] + ([error] if error else [])
    ctx = {"roster": roster, "by_id": by_id, "tz": tz, "generated_at": generated_at, "extras": extras or {},
           "moves": lineup_moves(roster, flags, reps), "picks": _pickups(roster, reps),
           "changes": _changes(changes, {f["yahoo_id"]: f["name"] for f in roster}),
           "notes": f'<div class="note">{"<br>".join(e(n) for n in msgs)}</div>' if msgs else ""}
    tabs = "".join(f'<input class="sr" type="radio" name="view" id="tab-{k}"{" checked" if k == "c" else ""}>' for k in "abc")
    nav = "".join(f'<label for="tab-{k}">{n}</label>' for k, n in (("a", "Wristband"), ("b", "Gridiron"), ("c", "Broadcast")))
    views = "".join(f'<section class="view {k}" id="view-{k}">{fn(ctx)}</section>'
                    for k, fn in (("a", _wristband), ("b", _gridiron), ("c", _broadcast)))
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>Moneyball Analytics</title>'
            f'{_icons("../" if league else "")}<link rel="preconnect" href="https://fonts.googleapis.com"><link href="{FONTS}" rel="stylesheet">'
            f'<style>{CSS}</style></head><body>{_picker(league)}{_ask(league, ask_url)}{tabs}<nav aria-label="Layout">{nav}</nav>{views}{SCRIPT}'
            f'</body></html>')


TEAM_JS = ("localStorage.setItem('ffscout-team',this.value);"
           "location.href='{base}'+encodeURIComponent(this.value)+'/'")


def _options(teams: list[tuple[str, str]], current: str | None = None) -> str:
    return "".join(f'<option value="{e(s)}"{" selected" if s == current else ""}>{e(n)}</option>' for n, s in teams)


ASK_CSS = """
.ask{display:flex;gap:6px;padding:8px;background:#0d1d36}
.ask input{flex:1;min-width:0;font:15px system-ui;padding:8px 10px;border-radius:6px;border:0}
.ask button{font:600 15px system-ui;padding:8px 14px;border-radius:6px;border:0;background:#FFD100;color:#13294B;cursor:pointer}
.ask button:disabled{opacity:.6;cursor:wait}
.ask input:focus-visible,.ask button:focus-visible{outline:3px solid #FFD100;outline-offset:2px}
.ans{position:relative;background:#fff;color:#13294B;padding:12px 40px 12px 14px;font:15px/1.45 system-ui;border-bottom:3px solid #FFD100}
.ans[hidden]{display:none}.ans .x{position:absolute;top:4px;right:4px;width:36px;height:36px;border:0;background:none;font-size:20px;cursor:pointer;color:#5B6B82}
.ans .err{color:#b3001f}.ans small{display:block;margin-top:6px;color:#5B6B82}.ans ul{margin:6px 0 0;padding-left:18px;font-size:13px}.ans a{color:#0B2A5B}
"""

ASK_JS = """<script>
(function(){var f=document.querySelector('form.ask'),a=document.querySelector('.ans');if(!f)return;
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x)e.textContent=x;return e}
function show(nodes){var x=el('button','x','\u00d7');x.type='button';x.setAttribute('aria-label','Close answer');
x.onclick=function(){a.hidden=true};a.replaceChildren.apply(a,[x].concat(nodes));a.hidden=false}
f.addEventListener('submit',async function(ev){ev.preventDefault();var q=f.q.value.trim(),b=f.querySelector('button');if(!q)return;
b.disabled=true;show([el('div','','Thinking\u2026')]);
try{var r=await fetch(f.dataset.url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({team:f.dataset.team,question:q})});
var d=await r.json().catch(function(){return{}});
if(!r.ok||!d.answer){show([el('span','err',d.error||'Something went wrong. Try again.')]);return}
var n=[el('div','',d.answer)];if(d.note)n.push(el('small','',d.note));
if(d.sources&&d.sources.length){var ul=el('ul');d.sources.forEach(function(s){if(!/^https?:/.test(s.url))return;
var li=el('li'),l=el('a','',s.title);l.href=s.url;l.target='_blank';l.rel='noopener';li.append(l);ul.append(li)});n.push(ul)}
n.push(el('small','','AI answer from this page\u2019s data'+(d.sources&&d.sources.length?' and the web':'')+'; it can make mistakes.'));show(n)}
catch(e){show([el('span','err','Could not reach the Ask service. Try again.')])}finally{b.disabled=false}})})();
</script>"""


def _ask(league: dict | None, ask_url: str | None) -> str:
    if not (league and ask_url):  # the Worker looks teams up by their league page address
        return ""
    return (f'<style>{ASK_CSS}</style><form class="ask" data-url="{e(ask_url)}" data-team="{e(league["current"])}">'
            f'<input name="q" maxlength="300" required autocomplete="off" aria-label="Ask a question about this team" '
            f'placeholder="Ask: should I start Daniels or Goff?"><button>Ask</button></form>'
            f'<div class="ans" hidden aria-live="polite"></div>{ASK_JS}')


def _icons(base: str) -> str:
    return f'<link rel="icon" href="{base}favicon.png"><link rel="apple-touch-icon" href="{base}logo-mark.png">'


def _picker(league: dict | None) -> str:
    if not league:
        return ""
    return (f'<div class="lg"><img class="mk" src="../logo-mark.png" alt="Moneyball Analytics" width="32" height="32">'
            f'<a href="../">League</a><select aria-label="Team" '
            f'onchange="{TEAM_JS.format(base="../")}">{_options(league["teams"], league["current"])}</select></div>')


LEAGUE_CSS = """
*{box-sizing:border-box}body{margin:0;background:#EEF1F6;color:#0B2A5B;font:15px/1.4 'Public Sans',system-ui,sans-serif}
main{max-width:640px;margin:0 auto;padding-bottom:40px}
.brand{background:#fff;text-align:center;padding:14px 16px 6px}.brand img{width:200px;height:auto}
header{background:#0B2A5B;color:#fff;padding:18px 16px 16px}
h1{font:900 34px/0.95 'Big Shoulders Display',system-ui;margin:0}header p{margin:6px 0 0;opacity:.8;font-size:14px}
.pick{padding:14px 16px;background:#fff;border-bottom:3px solid #FFC72C}
.pick label{display:block;font-weight:700;margin-bottom:6px}
.pick select{width:100%;font:600 16px system-ui;padding:10px;border-radius:6px;border:2px solid #0B2A5B;background:#fff}
#mine{display:none;margin-top:10px;padding:10px;text-align:center;background:#0B2A5B;color:#fff;border-radius:6px;font-weight:700;text-decoration:none}
h2{font:900 22px 'Big Shoulders Display',system-ui;margin:22px 16px 6px}
.tm{display:grid;grid-template-columns:1fr auto;gap:0 10px;padding:10px 16px;border-bottom:1px solid #0b2a5b1f;color:inherit;text-decoration:none}
.tm b{font-size:16px}.tm span{color:#5B6B82;font-size:13px;display:block}.tm em{font-style:normal;text-align:right;font-size:13px}
.tm em strong{display:block;font:900 22px/1 'Big Shoulders Display',system-ui}.tm em .bad{color:#D7263D}
a:focus-visible,select:focus-visible{outline:3px solid #FFC72C;outline-offset:2px}
"""


def render_league(rows: list[dict], *, generated_at: datetime, tz: str) -> str:
    """The league home: pick your team (remembered), then every team's lineup health this week."""
    def row(r: dict) -> str:
        vs = f'vs {e(r["opp"])}' if r["opp"] else "Bye"
        win = f' · {r["win"]}% to win' if r["win"] is not None else ""
        flagged = "?" if r["flagged"] is None else r["flagged"]
        moves = "?" if r["moves"] is None else r["moves"]
        return (f'<a class="tm" href="{e(r["slug"])}/"><div><b>{e(r["name"])}</b><span>{vs}{win}</span></div>'
                f'<em><strong class="{"bad" if r["flagged"] else ""}">{flagged}</strong>flagged, {moves} '
                f'move{"" if moves == 1 else "s"}</em></a>')
    names = {r["slug"]: r["name"] for r in rows}
    remember = ("<script>(function(){var s=localStorage.getItem('ffscout-team'),n=" + json.dumps(names).replace("<", "\\u003c")
                + ";if(s&&n[s]){var a=document.getElementById('mine');a.href=encodeURIComponent(s)+'/';"
                "a.textContent='Open '+n[s];a.style.display='block'}})();</script>")
    teams = [(r["name"], r["slug"]) for r in rows]
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>Moneyball Analytics league</title>'
            f'{_icons("")}<link rel="preconnect" href="https://fonts.googleapis.com"><link href="{FONTS}" rel="stylesheet">'
            f'<style>{LEAGUE_CSS}</style></head><body><main>'
            f'<div class="brand"><img src="logo.jpg" alt="Moneyball Analytics" width="480" height="420"></div>'
            f'<header><h1>Your league this week</h1><p>Updated {e(_local(generated_at, tz))}</p></header>'
            f'<div class="pick"><label for="team">Pick your team</label><select id="team" '
            f'onchange="{TEAM_JS.format(base="")}"><option value="" disabled selected>Choose a team</option>'
            f'{_options(teams)}</select><a id="mine" href="#"></a></div>'
            f'<h2>Every lineup</h2>{"".join(row(r) for r in rows)}</main>{remember}</body></html>')
