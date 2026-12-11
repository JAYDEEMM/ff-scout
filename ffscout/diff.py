def _key(f: dict) -> tuple:
    return f["yahoo_id"], f["factor"], f["color"]


def changes(prev: list[dict], curr: list[dict]) -> list[dict]:
    if not prev:
        return []
    pk, ck = {_key(f) for f in prev}, {_key(f) for f in curr}
    return ([{"yahoo_id": f["yahoo_id"], "kind": "new", "flag": f} for f in curr if _key(f) not in pk]
            + [{"yahoo_id": f["yahoo_id"], "kind": "gone", "flag": f} for f in prev if _key(f) not in ck])
