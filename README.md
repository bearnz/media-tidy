# media-tidy

Tidies Jellyfin media under N:\.plex into TV/Movies/Standups naming conventions, with dry-run plans, quarantine and undo.

## What it does

`media-tidy plan` looks at four places under the library root (default `N:\.plex`, or the `MEDIA_TIDY_ROOT` environment variable):

- **`_incoming\`**: a drop folder for new downloads. Anything with an episode code (`S01E02`, `Series 2 Episode 3`) goes to TV; anything else with a year goes to Movies.
- **`TV\`**: existing shows. Episodes are renamed to `Show\Season N\Show S01E02 - Title.ext` (keeping the show's own "Season"/"Series" word; season 0 lives in `Specials`). Extras folders (`Trailers`, `Deleted Scenes`, `Behind The Scenes`, `Featurettes`, `Interviews`, `Scenes`, `Shorts`, `Other`, `Extras`) and anything nested under `Specials` are left alone.
- **`Movies\`**: any folder that isn't already `Title (Year)` with matching file names becomes `Title (Year)\Title (Year).ext`. `EXTENDED`/`THEATRICAL`/`IMAX`/`UNRATED`/`Director's Cut` in the release name makes it a Jellyfin version: `Title (Year)\Title (Year) - Extended.ext`, beside any other versions in the same folder. Older Plex-style `Title (Year) {edition-Extended}` folders are moved into that layout. Other tags such as `{tmdb-532}` stay, since Jellyfin reads them.
- **`Standups\`**: stand-up specials, for a Jellyfin Movies-type library, grouped by comedian: `Comedian\Comedian - Show (Year)\Comedian - Show (Year).ext`. The year is dropped when the name has none (flagged `no year`). The comedian comes from the folder the special sits in, then a ` - ` in the name, then an existing comedian folder whose name starts the release name; failing those, the first two words are taken and the row is flagged `comedian guessed`. A comedian folder is one with a plain name (no year or release tags) and no video directly inside. Images in a special's folder (a `poster.jpg` you added, say) move with it rather than being quarantined. A comedian folder also claims that comedian's specials from `Movies\`: anything there whose name starts with the comedian's name moves across, keeping its name if it's already a tidy `Title (Year)` folder (so an existing online match and any `{tmdb-...}` tag survive). To move a comedian who has no folder yet, create an empty one, e.g. `Standups\Frankie Boyle`. New standups go straight into `Standups\`; `_incoming` only sorts into TV and Movies.

Along the way:

- Subtitles move next to their video as `.en.srt` (`.en.2.srt` for extra tracks, `.en.forced.srt` for short partial tracks).
- Release junk (`RARBG.txt`, screenshots, `.nfo`, samples, advert subtitles) goes to `_quarantine\junk\`.
- Before a movie's or special's `.nfo` goes, it is read for three facts: a labelled year (`Year`, `Retail date`, `Air date`, `Recorded`; never `Release date`, which is when the rip came out), a TMDB or IMDb title link (added to the folder name as `{tmdb-...}` or `{imdb-tt...}`, which Jellyfin uses to match), and a `Stand Up` genre (flagged on a Movies row). The year is used only when the name has none, and every fact taken is noted on the plan row. An `.nfo` is untrusted text: it is read as bytes, never run or parsed as markup, and only digits and `tt` ids can come out of it.
- Duplicates keep the higher resolution (read from the file header), or the newer file on a tie; the loser goes to `_quarantine\_duplicates\`.
- Nothing is ever deleted, and nothing overwrites an existing file.

Names come from the file names alone: there is no online lookup. Check the plan before applying, especially rows marked `new show`, `comedian guessed` or `no year`, and edit the `to` column of the CSV to fix any name (e.g. `Dune - Part Two (2024)` to match TMDB's punctuation).

## Running

```
uv run media-tidy plan            # dry run: writes N:\.plex\_media-tidy\plan.csv, changes nothing
uv run media-tidy apply           # carries out plan.csv, logging every move
uv run media-tidy undo            # reverses the latest apply
uv run media-tidy --root D:\media plan   # a different library root
```

Undo logs are `N:\.plex\_media-tidy\moves-<timestamp>.jsonl`.

Jellyfin's libraries have real-time monitoring on, so it picks up moves by itself. It keeps watch history against TMDB/IMDb ids as well as the item, so history for anything matched online should follow a rename. Something with no online match (most standups) is only known by its path, so get its name right before Jellyfin first sees it.

To rename the library root itself, stop Jellyfin, rename the folder, leave a directory junction at the old path (`mklink /J N:\.plex N:\<new name>`) so Jellyfin's library paths still resolve, start Jellyfin, and set `MEDIA_TIDY_ROOT` to the new path.

## Testing

```
uv run pytest
```

## Copyright

Copyright (c) 2026 Josh (github.com/bearnz). All rights reserved.

No licence is granted. You are welcome to read this code and to fork it on
GitHub; you may not use, copy, modify or redistribute it without permission.
See [NOTICE](NOTICE) for the terms, and open an issue if you would like to use
any of it.
