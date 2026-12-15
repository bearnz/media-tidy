"""One-off: move Jellyfin's libraries from N:\\.plex to N:\\.media without losing watch history.

Jellyfin derives every item's id from its path: MD5 of the UTF-16LE bytes of "<type full name><path>", read as a
GUID (checked against all 3,188 items under N:\\.plex on 2026-12-12). Re-pathing a library therefore gives every
item a new id, and watch state stored only under the old id is lost. Because the new ids are predictable, the
watch state can be exported before the move and written back onto the new items after Jellyfin has rescanned.

Run with Jellyfin stopped (the phase scripts do that):
  repath.py export  <jellyfin.db> <export.json>          watch state of every item under OLD, with its new id
  repath.py config  <root\\default dir>                   library paths in *.mblink and options.xml: OLD -> NEW
  repath.py restore <jellyfin.db> <export.json> [--apply] write it back onto the rescanned items (dry run without
                                                         --apply)
"""

import hashlib
import json
import shutil
import sqlite3
import sys
import tempfile
import uuid
from pathlib import Path

OLD, NEW = "N:\\.plex", "N:\\.media"


def item_id(type_name: str, path: str) -> str:
    """Jellyfin's id for an item, in the database's form (upper-case GUID with dashes)."""
    return str(uuid.UUID(bytes_le=hashlib.md5((type_name + path).encode("utf-16-le")).digest())).upper()


def _under_old(path: str | None) -> bool:
    return bool(path) and (path == OLD or path.startswith(OLD + "\\"))


def _query_copy(db: Path, sql: str) -> tuple[list[str], list[tuple]]:
    """Run a read on a copy of db. Opening the live database, even read-only, leaves -shm/-wal files behind owned by
    whoever ran this (Administrators), and Jellyfin's account can then no longer write to its own database."""
    with tempfile.TemporaryDirectory() as tmp:
        for f in (db, db.with_name(db.name + "-wal")):
            if f.exists():
                shutil.copy2(f, tmp)
        con = sqlite3.connect(Path(tmp) / db.name)
        try:
            cur = con.execute(sql)
            return [d[0] for d in cur.description], cur.fetchall()
        finally:
            con.close()


def export(db: Path, out: Path) -> None:
    cols, found = _query_copy(
        db, "select u.*, b.Type as _type, b.Path as _path from UserData u join BaseItems b on b.Id = u.ItemId")
    rows, unpredictable = [], 0
    for r in found:
        row = dict(zip(cols, r))
        if not _under_old(row["_path"]):
            continue
        if item_id(row["_type"], row["_path"]) != row["ItemId"].upper():
            unpredictable += 1          # id isn't from the path; can't know its new id
            continue
        row["_new_path"] = NEW + row["_path"][len(OLD):]
        row["_new_id"] = item_id(row["_type"], row["_new_path"])
        rows.append(row)
    out.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    watched = sum(1 for r in rows if r["Played"] or r["PlaybackPositionTicks"] or r["IsFavorite"])
    print(f"exported {len(rows)} user-data rows ({watched} with watch state) to {out}; {unpredictable} skipped")
    if unpredictable:
        sys.exit(1)


def config(root_default: Path) -> None:
    changed = 0
    for f in sorted(list(root_default.glob("*/*.mblink")) + list(root_default.glob("*/options.xml"))):
        data = f.read_bytes()
        new = data.replace(OLD.encode() + b"\\", NEW.encode() + b"\\")
        if new != data:
            f.write_bytes(new)
            changed += 1
            print(f"  {f.relative_to(root_default)}")
    print(f"rewrote {changed} library config files")
    if changed != 6:
        sys.exit("expected 6 (3 libraries x .mblink + options.xml) - check before starting Jellyfin")


def _empty(r) -> bool:
    return not (r["Played"] or r["PlayCount"] or r["PlaybackPositionTicks"] or r["IsFavorite"] or r["Rating"] is not None)


def restore(db: Path, export_file: Path, apply: bool) -> None:
    rows = json.loads(export_file.read_text(encoding="utf-8"))
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    fields = [k for k in rows[0] if not k.startswith("_")] if rows else []
    stats = dict(restored=0, already_there=0, kept_newer=0, item_missing=0, nothing_to_restore=0)
    missing = set()
    for r in rows:
        if _empty(r):
            stats["nothing_to_restore"] += 1
            continue
        new_id = r["_new_id"]
        found = con.execute("select Path from BaseItems where Id = ?", (new_id,)).fetchone()
        if not found or found["Path"] != r["_new_path"]:
            stats["item_missing"] += 1
            missing.add(r["_new_path"])
            continue
        # The id-shaped key moves with the item; provider keys (tmdb/imdb/tvdb ids) stay as they were.
        key = new_id.lower() if r["CustomDataKey"].lower() == r["ItemId"].lower() else r["CustomDataKey"]
        vals = {**{k: r[k] for k in fields}, "ItemId": new_id, "CustomDataKey": key, "RetentionDate": None}
        have = con.execute("select * from UserData where ItemId = ? and UserId = ? and CustomDataKey = ?",
                           (new_id, r["UserId"], key)).fetchone()
        if have is None:
            con.execute(f"insert into UserData ({','.join(fields)}) values ({','.join('?' * len(fields))})",
                        [vals[k] for k in fields])
            stats["restored"] += 1
        elif _empty(have):
            sets = [k for k in fields if k not in ("ItemId", "UserId", "CustomDataKey")]
            con.execute(f"update UserData set {','.join(k + '=?' for k in sets)} "
                        "where ItemId = ? and UserId = ? and CustomDataKey = ?",
                        [vals[k] for k in sets] + [new_id, r["UserId"], key])
            stats["restored"] += 1
        elif all(have[k] == vals[k] for k in ("Played", "PlayCount", "PlaybackPositionTicks", "IsFavorite")):
            stats["already_there"] += 1      # Jellyfin reattached it by provider id
        else:
            stats["kept_newer"] += 1         # watched since the move; leave Jellyfin's state alone
    print(", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in stats.items()))
    for p in sorted(missing)[:20]:
        print(f"  not in Jellyfin yet: {p}")
    if apply:
        con.commit()
        print("applied")
    else:
        con.rollback()
        print("dry run - nothing written (add --apply)")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    if cmd == "export":
        export(Path(args[0]), Path(args[1]))
    elif cmd == "config":
        config(Path(args[0]))
    elif cmd == "restore":
        restore(Path(args[0]), Path(args[1]), "--apply" in args)
    else:
        sys.exit(__doc__)
