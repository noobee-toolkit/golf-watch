# Golf Watch

Your golf YouTubers without the rest of YouTube. Personal use only.
Spec: https://claude.ai/artifact/GdGcZ4ppLLX2oBuCbabTST · Screens: https://claude.ai/artifact/RThPaTJLiLkuqjfAYMdeBt

- One back end (Python): fetches ~85 channels, sorts videos, groups multi-part matches and storylines, keeps a review queue.
- One web app for phone, PC and TV (`?tv=1` for the big-screen layout and remote control). Installable as an app.
- Video always plays in YouTube's own embedded player. Sponsor reads are skipped with SponsorBlock.
  YouTube's own ads only go away with YouTube Premium.
- Spoiler-free by default: results, scores and telling thumbnails stay hidden until you've watched.

## Run it (Windows, no Docker)

```powershell
cd $HOME\projects\golf-watch
py -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # then paste the golf-watch-fetcher key into YOUTUBE_API_KEY
python -m gw init
python -m gw seed
python -m gw import-research research\golfwatch_research_2026-12-19.json
python -m gw resolve-channels   # turns the 77 channel names into YouTube ids (uses API quota once)
python -m gw details            # durations and full descriptions
python -m gw tag; python -m gw stitch; python -m gw sponsors
python -m gw serve              # open http://localhost:8765
```

Keep it current with `python -m gw worker` in a second window (feeds every 20 min, SponsorBlock hourly, stitching daily).

## Run it with Docker (home server / PC later)

```bash
cp .env.example .env   # add the key
docker compose up -d   # app + worker + Postgres on http://<machine>:8765
docker compose exec app python -m gw seed
```
Free local AI for extraction (needs the 2080 Ti): `docker compose --profile ai up -d`
then `docker compose exec ollama ollama pull qwen2.5:7b-instruct`.

## On your phone, TV and away from home

- Same Wi-Fi: open `http://<computer-name>:8765` on the phone and "Add to Home screen".
- TV: open `http://<computer-name>:8765/?tv=1` in the TV's browser; arrows move, OK opens, Back returns.
- Away from home: install Tailscale on the machine running it and on your phone, then use its Tailscale name.

## Extraction (players, format, course, results)

Free by design: a local model through Ollama, not a paid API.
Transcripts come from yt-dlp (`GW_TRANSCRIPTS=ytdlp` in `.env`). That breaks YouTube's terms; it runs
slowly and the risk is to your own access. Anything the model is unsure of goes to **Review** in the app.

```
python -m gw extract 20     # 20 most recent matches/events
```

## Commands

`python -m gw help` lists them all.

## Status

| Iteration | State |
| --- | --- |
| 0 Foundations | Done: data model, research import, channel resolver, seeds (players, universes, UK and tour channels) |
| 1 Calm feed | Done: feeds, back catalogue, durations, SponsorBlock, video types, spoiler masking, player with resume and skipping, UK creators filter |
| 2 TV | Done in the web app (layout + remote). A native Android TV wrapper is optional later |
| 3 People and groupings | Done: player tagging, multi-part (incl. cross-channel), storyline proposals, review queue, channel settings |
| 4 Results | Engine done: transcripts, local-model extraction, head-to-heads, WHS handicap. Needs Ollama running, then a check on 20 matches you've watched |
| 5 Courses and products | Done: 32 courses with aliases, course pages, hole-by-hole jumps from description chapters, coordinates from OpenStreetMap, products and brands, my bag, sponsored flags |
| 6 Flagline and learning | Done: lesson library on Flagline's fault and Train-section map, `integrations/flagline` (one script tag adds a Watch page and `GolfWatch.openLessons(fault)`), personal OS module manifest draft, tour "this week" by category |
| 7 Personal extras | Done: range playlists with clips and play-through, offline copies (`GW_OFFLINE=on`) with frame stepping and slow motion |

After loading the research set, run `python -m gw all` once (players, groupings, courses, products, lessons),
and `python -m gw details` then `python -m gw courses` to pick up hole chapters from full descriptions.

Tests: `python -m pytest` (15).

## Apps

**Desktop (Windows).** Double-click `Install desktop app.cmd` once. Golf Watch appears on your desktop and in the
Start menu, and opens in its own window (Edge's app mode, no browser bars). It starts the server first if it
isn't running.

**Phone (Android).** Install `GolfWatch.apk` (in this folder) with APK Drop, or copy it to the phone and open it.
It opens the Golf Watch server on this PC over Tailscale (`http://dreammachine.tail11b0a5.ts.net:8765`), so the
phone needs the Tailscale app signed in to the same account. If it can't reach the PC it shows the address and a
Try again button. The source is in `android/`; build it with `gradle assembleRelease` there. Keep
`android/golfwatch.keystore`: updates must be signed with it to install over the old version.

**TV.** Coming later as a Google TV build of the same app. Until then, open the address in the TV's browser with `?tv=1`.

## Look

One shell, many skins: layout and type never change, but colour and texture come from what a screen is about.
Each player keeps one colour everywhere (`gw/skins.py`), storylines split the screen between two players,
universes are navy with pinstripes, formats are violet, and courses take their landscape (links, parkland,
desert, short). While a video plays the skin dims. Yellow hatching only ever means a hidden result.
Categories (formats, stakes and twists, series, course types) are read from titles in `gw/facets.py`.
