"""Jellyfin conventions: editions as versions in one folder; .nfo files read for hints, then junked."""

from conftest import mkv_bytes, put

from media_tidy.planner import build_plan

# Shaped like the real HAGGiS nfo for this release (CP437 art, labelled fields).
SCENE_NFO = ("\u2588\u2593\u2592 HAGGiS \u2592\u2593\u2588\r\n  Retail date : 2010-11-18\r\n"
             "  Release date : 2010-11-22\r\n  Genre : Stand Up\r\n"
             "  http://www.imdb.com/name/nm1056947/\r\n").encode("cp437")


def rows(plan, root):
    return {(r.action, str(r.src.relative_to(root)), str(r.dst.relative_to(root)) if r.dst else None)
            for r in plan.rows}


def test_release_edition_becomes_a_version_file(lib):
    put(lib.incoming / "Aliens.1986.EXTENDED.1080p.BluRay.x264.mkv")
    [row] = build_plan(lib).actions
    assert str(row.dst.relative_to(lib.root)) == r"Movies\Aliens (1986)\Aliens (1986) - Extended.mkv"


def test_plex_edition_folders_merge_into_one_folder_of_versions(lib):
    for ed, ext in (("Extended", "mkv"), ("Theatrical", "mp4")):
        name = f"The Lord of the Rings - The Fellowship of the Ring (2001) {{edition-{ed}}}"
        put(lib.movies / name / f"{name}.{ext}")
    put(lib.movies / "Tenet (2020) {edition-IMAX}" / "Tenet (2020) {edition-IMAX}.en.srt", b"1\n")
    put(lib.movies / "Tenet (2020) {edition-IMAX}" / "Tenet (2020) {edition-IMAX}.mp4")
    got = {str(r.dst.relative_to(lib.root)) for r in build_plan(lib).actions}
    lotr = r"Movies\The Lord of the Rings - The Fellowship of the Ring (2001)\The Lord of the Rings - The Fellowship of the Ring (2001)"
    assert got == {lotr + " - Extended.mkv", lotr + " - Theatrical.mp4",
                   r"Movies\Tenet (2020)\Tenet (2020) - IMAX.mp4", r"Movies\Tenet (2020)\Tenet (2020) - IMAX.en.srt"}


def test_version_folder_and_tmdb_tags_are_tidy(lib):
    d = lib.movies / "Aliens (1986)"
    put(d / "Aliens (1986) - Extended.mkv")
    put(d / "Aliens (1986) - Theatrical.mkv")
    put(d / "Aliens (1986) - Extended.en.srt")
    put(lib.movies / "Wallace & Gromit - A Close Shave (1996) {tmdb-532}" / "Wallace & Gromit - A Close Shave (1996) {tmdb-532}.mp4")
    assert build_plan(lib).actions == []


def test_duplicates_compare_within_a_version_only(lib):
    put(lib.movies / "Aliens (1986)" / "Aliens (1986) - Extended.mkv", mkv_bytes(1920, 1080))
    put(lib.incoming / "Aliens.1986.EXTENDED.720p.WEB" / "Aliens.1986.EXTENDED.720p.WEB.mkv", mkv_bytes(1280, 720))
    put(lib.incoming / "Aliens.1986.THEATRICAL.720p.WEB" / "Aliens.1986.THEATRICAL.720p.WEB.mkv", mkv_bytes(1280, 720))
    by_action = {r.action: r for r in build_plan(lib).actions}
    assert "EXTENDED" in str(by_action["quarantine"].src) and "_duplicates" in str(by_action["quarantine"].dst)
    assert by_action["move"].dst.name == "Aliens (1986) - Theatrical.mkv"


def test_episode_sidecar_keeps_a_dot_in_the_title(lib):
    put(lib.tv / "Show" / "Season 1" / "Show S01E01 - Vol. 2.mkv")
    put(lib.tv / "Show" / "Season 1" / "Show.S01E01.idx")
    [row] = build_plan(lib).actions
    assert row.dst.name == "Show S01E01 - Vol. 2.idx"


def test_nfo_year_names_a_standup_then_the_nfo_is_quarantined(lib):
    rel = lib.standups / "Lee.Mack.Going.Out.Live.DVDRip.XviD-HAGGiS"
    put(rel / "lee.mack.going.out.live.dvdrip.xvid-haggis.avi")
    put(rel / "lee.mack.going.out.live.dvdrip.xvid-haggis.nfo", SCENE_NFO)
    plan = build_plan(lib)
    move = next(r for r in plan.actions if r.action == "move")
    assert move.dst.parent.name == "Lee Mack - Going Out Live (2010)"     # retail date, not the release date
    assert "year from its .nfo" in move.note and "no year" not in move.note
    assert any(r.action == "quarantine" and r.src.suffix == ".nfo" for r in plan.actions)


def test_nfo_year_and_id_rescue_a_movie_and_flag_stand_up(lib):
    rel = lib.incoming / "Some.Special.DVDRip.XviD-GRP"
    put(rel / "Some.Special.DVDRip.XviD-GRP.avi")
    put(rel / "grp.nfo", b"Year......: 2011\r\nGenre.....: Comedy / Stand-Up\r\nhttps://www.imdb.com/title/tt1234567/\r\n")
    move = next(r for r in build_plan(lib).actions if r.action == "move")
    assert str(move.dst.relative_to(lib.root)) == \
        r"Movies\Some Special (2011) {imdb-tt1234567}\Some Special (2011) {imdb-tt1234567}.avi"
    assert "stand-up" in move.note


def test_release_date_alone_is_not_trusted(lib):
    rel = lib.incoming / "Old.Special.DVDRip.XviD-GRP"
    put(rel / "Old.Special.DVDRip.XviD-GRP.avi")
    put(rel / "grp.nfo", b"Release date : 2019-01-01\r\n")
    plan = build_plan(lib)
    assert [r.action for r in plan.rows] == ["leave"]


def test_hostile_nfo_can_only_supply_digits(lib):
    rel = lib.incoming / "Some.Special.DVDRip.XviD-GRP"
    put(rel / "Some.Special.DVDRip.XviD-GRP.avi")
    put(rel / "evil.nfo", b"\x00\xff\xfe Title: ..\\..\\Windows\r\n=cmd|' /C calc'!A1\r\n<script>x</script>\r\n"
                        b"Year: 2011 && del /q *\r\nimdb.com/title/tt1234567/../../../etc\r\n"
                        b"themoviedb.org/movie/99;rm -rf /\r\n" + b"A" * 200_000)
    plan = build_plan(lib)
    move = next(r for r in plan.actions if r.action == "move")
    assert move.dst.parent.name == "Some Special (2011) {tmdb-99}"
    assert lib.movies in move.dst.parents
    assert all(set(r.note) <= set("abcdefghijklmnopqrstuvwxyz -;.'") for r in plan.rows)
