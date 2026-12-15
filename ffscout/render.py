from datetime import datetime
from html import escape as e
from zoneinfo import ZoneInfo

CSS = """
:root{color-scheme:light dark;--bg:#fafaf7;--fg:#1b1b18;--mute:#6b6b63;--line:#e4e3dc;--red:#c0392b;--green:#1e8449;--card:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#141412;--fg:#ecebe4;--mute:#9a998f;--line:#2c2b27;--red:#ff6b5b;--green:#4cd384;--card:#1c1c19}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.4 -apple-system,system-ui,sans-serif}
main{max-width:640px;margin:0 auto;padding:16px 14px 48px}
h1{font-size:20px;margin:0}.upd{color:var(--mute);font-size:14px;margin:2px 0 16px}
h2{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mute);margin:24px 0 8px}
.banner{background:#f6e7c1;color:#5c4400;border-radius:8px;padding:10px 12px;font-size:14px;margin-bottom:12px}
.p{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin-bottom:8px}
.p.done{opacity:.5}.top{display:flex;gap:8px;align-items:baseline}.pos{font-weight:700;min-width:34px;color:var(--mute);font-size:13px}
.nm{font-weight:600;flex:1}.meta{color:var(--mute);font-size:13px;white-space:nowrap}
ul{list-style:none;margin:6px 0 0;padding:0}li{font-size:14px;margin:3px 0;padding-left:20px;position:relative}
li:before{position:absolute;left:0;top:.45em;width:10px;height:10px;border-radius:50%;content:""}
li.red:before{background:var(--red)}li.green:before{background:var(--green)}li.new:before{background:var(--red)}li.gone:before{background:var(--mute)}
.reps{margin-top:8px;border-top:1px dashed var(--line);padding-top:6px;font-size:14px}.reps b{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}
.rep{display:flex;justify-content:space-between;gap:8px;margin-top:4px}.tag{font-size:12px;color:var(--mute);white-space:nowrap}
.none{color:var(--mute);font-size:14px}
"""


PICKUP_TAGS = {"FA": "Add now", "W": "Waivers", "check": "Check availability"}


def _local(iso_or_dt, tz: str) -> str:
    dt = datetime.fromisoformat(iso_or_dt) if isinstance(iso_or_dt, str) else iso_or_dt
    return dt.astimezone(ZoneInfo(tz)).strftime("%a %-I:%M %p")


def _game(f: dict, tz: str) -> str:
    g = f["game"]
    if g["status"] == "bye":
        return "BYE"
    vs = ("vs " if g["home"] else "@ ") + g["opponent"]
    return f"{vs} · Played" if g["status"] == "played" else f"{vs} · {_local(g['kickoff_utc'], tz)}"


def _flag_li(fl: dict) -> str:
    return f'<li class="{fl["color"]}">{e(fl["reason"])}</li>'


def _player(f: dict, flags: list[dict], reps: list[dict] | None, tz: str) -> str:
    done = " done" if f["game"]["status"] == "played" else ""
    out = [f'<div class="p{done}"><div class="top"><span class="pos">{e(f["pos"])}</span>'
           f'<span class="nm">{e(f["name"])} <span class="meta">{e(f["nfl_team"])}</span></span>'
           f'<span class="meta">{e(_game(f, tz))}</span></div>']
    if flags:
        out.append("<ul>" + "".join(_flag_li(x) for x in sorted(flags, key=lambda x: x["color"] != "red")) + "</ul>")
    if reps:
        rows = "".join(
            f'<div class="rep"><span>{e(r["facts"]["name"])} <span class="meta">{e(r["facts"]["nfl_team"])} · '
            f'{r["score"]:.1f}</span></span><span class="tag">'
            f'{PICKUP_TAGS.get(r["facts"]["owner"], "Waivers")}</span></div>' for r in reps)
        out.append(f'<div class="reps"><b>Pickups</b>{rows}</div>')
    return "".join(out) + "</div>"


def render(roster: list[dict], flags: list[dict], reps: dict, changes: list[dict], *, generated_at: datetime,
           tz: str, unavailable: list[str], error: str | None, notes: list[str] = ()) -> str:
    by_id: dict[str, list[dict]] = {}
    for fl in flags:
        by_id.setdefault(fl["yahoo_id"], []).append(fl)
    names = {f["yahoo_id"]: f["name"] for f in roster}
    notes = list(notes) + [f"{u} unavailable" for u in unavailable] + ([error] if error else [])
    banner = f'<div class="banner">{"<br>".join(e(n) for n in notes)}</div>' if notes else ""
    if changes:
        ch = "<ul>" + "".join(
            f'<li class="{c["kind"]}"><b>{e(names.get(c["yahoo_id"], "?"))}</b>: '
            f'{"" if c["kind"] == "new" else "no longer: "}{e(c["flag"]["reason"])}</li>' for c in changes) + "</ul>"
    else:
        ch = '<p class="none">No changes.</p>'
    sections = []
    for title, keep in (("Starters", lambda s: s not in ("BN", "IR")), ("Bench", lambda s: s == "BN"),
                        ("IR", lambda s: s == "IR")):
        rows = [_player(f, by_id.get(f["yahoo_id"], []), reps.get(f["yahoo_id"]), tz) for f in roster if keep(f["slot"])]
        if rows:
            sections.append(f"<h2>{title}</h2>" + "".join(rows))
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>ff-scout</title>'
            f'<style>{CSS}</style></head><body><main><h1>ff-scout</h1>'
            f'<p class="upd">Updated {_local(generated_at, tz)}</p>{banner}'
            f'<h2>Changed since yesterday</h2>{ch}{"".join(sections)}</main></body></html>')
