# SwaraVeda commercial (30 s)

`SwaraVeda_Commercial.mp4`: 1920x1080, 30 fps, 30.0 s, H.264 + AAC, -13 LUFS, true peak -1.2 dBTP.

A punchy, minimal ad: big type on black, cuts on the beat, and the real site shown on a laptop
and phones drawn in CSS (generic devices, no brand hardware). Every screen is a real screenshot
of swara-veda.vercel.app; the numbers are real (2011 Census mother tongues, 140 dialects on the
shelf, CER 44.6% to 37.7% on 100 FLEURS Odia utterances). Text only, no voice-over.

| Time | Scene |
|---|---|
| 0-8 s | 19,569 mother tongues. Many were never written down. Their stories live only in voices. Until now. |
| 8 s | Drop: the स्वरवेद logo |
| 10-15.5 s | Record any voice, with the speaker's consent (laptop); right in your browser, even offline (phone) |
| 15.5-18 s | Vani writes it down: the verified Beary passage in Kannada script, transliteration, English |
| 18-20.5 s | People make it right: review queue and a verified recording |
| 20.5-23 s | 140 dialects: the shelf |
| 23-26 s | Our research: 44.6% to 37.7% |
| 26-30 s | End card: logo, tagline, swara-veda.vercel.app |

The music is original jazz: `make_music.py` synthesises a small band from scratch (FM electric
piano, walking upright bass, vibraphone, ride cymbal, brushes, finger snaps) playing medium swing
at 120 BPM in D, with the chord changes landing on the cuts. Nothing is sampled, so it is free of
copyright.

Rebuild:

```
SWARAVEDA_EMAIL=... SWARAVEDA_PASSWORD=... node ../video/capture.js desk   # desktop screenshots
SWARAVEDA_EMAIL=... SWARAVEDA_PASSWORD=... node capture_phone.js phone     # phone screenshots
python3 prepare_assets.py desk phone      # -> assets/
python3 make_music.py music.wav
node render.js music.wav SwaraVeda_Commercial.mp4
```

`ad.html` holds every scene; `render.js` steps it frame by frame in Chromium (Playwright) and
pipes the frames to ffmpeg. It loads Inter Tight, Newsreader and Noto Sans Kannada from Google Fonts.
