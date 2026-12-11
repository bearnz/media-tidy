"""Jellyfin conventions: editions as versions in one folder, metadata .nfo files kept."""

from conftest import mkv_bytes, put

from media_tidy.planner import build_plan

NFO = b'<?xml version="1.0" encoding="utf-8"?>\n<movie><title>Going Out Live</title><year>2010</year></movie>\n'
SCENE_NFO = b"  ___  HAGGiS presents  ___\r\nRelease: Lee.Mack.Going.Out.Live\r\n"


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
    put(d / "movie.nfo", NFO)
    put(lib.movies / "Wallace & Gromit - A Close Shave (1996) {tmdb-532}" / "Wallace & Gromit - A Close Shave (1996) {tmdb-532}.mp4")
    assert build_plan(lib).actions == []


def test_duplicates_compare_within_a_version_only(lib):
    put(lib.movies / "Aliens (1986)" / "Aliens (1986) - Extended.mkv", mkv_bytes(1920, 1080))
    put(lib.incoming / "Aliens.1986.EXTENDED.720p.WEB" / "Aliens.1986.EXTENDED.720p.WEB.mkv", mkv_bytes(1280, 720))
    put(lib.incoming / "Aliens.1986.THEATRICAL.720p.WEB" / "Aliens.1986.THEATRICAL.720p.WEB.mkv", mkv_bytes(1280, 720))
    by_action = {r.action: r for r in build_plan(lib).actions}
    assert "EXTENDED" in str(by_action["quarantine"].src) and "_duplicates" in str(by_action["quarantine"].dst)
    assert by_action["move"].dst.name == "Aliens (1986) - Theatrical.mkv"


def test_metadata_nfo_follows_the_movie_and_scene_nfo_is_junk(lib):
    rel = lib.incoming / "Chef.2014.1080p.WEB"
    put(rel / "Chef.2014.1080p.WEB.mkv")
    put(rel / "Chef.2014.1080p.WEB.nfo", NFO)
    put(rel / "movie.nfo", NFO)
    put(rel / "release.nfo", SCENE_NFO)
    m = rows(build_plan(lib), lib.root)
    assert ("move", r"_incoming\Chef.2014.1080p.WEB\Chef.2014.1080p.WEB.nfo", r"Movies\Chef (2014)\Chef (2014).nfo") in m
    assert ("move", r"_incoming\Chef.2014.1080p.WEB\movie.nfo", r"Movies\Chef (2014)\movie.nfo") in m
    assert any(a == "quarantine" and s.endswith("release.nfo") for a, s, _ in m)


def test_tv_nfos_kept_and_episode_nfo_follows_its_episode(lib):
    show = lib.tv / "QI"
    put(show / "tvshow.nfo", b"<tvshow><title>QI</title></tvshow>")
    put(show / "Series 6" / "season.nfo", b"<season/>")
    put(show / "Series 6" / "QI.S06E03.Flotsam.and.Jetsam.XL.mkv")
    put(show / "Series 6" / "QI.S06E03.Flotsam.and.Jetsam.XL.nfo", b"<episodedetails/>")
    put(show / "Series 6" / "QI.S06E04.release.nfo", SCENE_NFO)
    m = rows(build_plan(lib), lib.root)
    assert ("move", r"TV\QI\Series 6\QI.S06E03.Flotsam.and.Jetsam.XL.nfo",
            r"TV\QI\Series 6\QI S06E03 - Flotsam and Jetsam XL.nfo") in m
    assert any(a == "quarantine" and s.endswith("QI.S06E04.release.nfo") for a, s, _ in m)
    assert not any("tvshow.nfo" in s or "season.nfo" in s for _, s, _ in m)


def test_episode_nfo_keeps_a_dot_in_the_title(lib):
    put(lib.tv / "Show" / "Season 1" / "Show S01E01 - Vol. 2.mkv")
    put(lib.tv / "Show" / "Season 1" / "Show.S01E01.nfo", b"<episodedetails/>")
    [row] = build_plan(lib).actions
    assert row.dst.name == "Show S01E01 - Vol. 2.nfo"


def test_standup_with_nfo_and_poster_is_tidy(lib):
    d = lib.standups / "Lee Mack" / "Lee Mack - Going Out Live"
    put(d / "Lee Mack - Going Out Live.avi")
    put(d / "movie.nfo", NFO)
    put(d / "poster.jpg")
    assert build_plan(lib).actions == []
