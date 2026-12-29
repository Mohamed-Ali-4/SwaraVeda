# SwaraVeda introductory video (25 s)

`SwaraVeda_Intro.mp4`: 1920x1080, 30 fps, 25.0 s, H.264 + AAC stereo, -16 LUFS.

It walks through the live site at swara-veda.vercel.app: sign-in, home and archive,
the three-step recording wizard with its two consents, a verified recording with
Vani's timed transcript (Kannada script, transliteration, English), the review queue,
exact-word search, the dialect shelf, the proxy-language result on Odia (CER 44.6% to 37.7%),
and an end card. Every feature is explained by on-screen captions; there is no voice-over.

The music is original: `make_music.py` synthesises it from sine waves, noise and a
plucked-string model (tanpura-style drone, a melody in raga Bhupali, light tabla-like
percussion), so there is no copyright or licence to worry about.

Rebuild:

```
SWARAVEDA_EMAIL=... SWARAVEDA_PASSWORD=... node capture.js shots   # real screenshots of the live site
python3 make_music.py music.wav
python3 make_video.py shots music.wav SwaraVeda_Intro.mp4
```

`capture.js` needs Playwright and ffmpeg, an ordinary contributor account, and network access to
swara-veda.vercel.app, swaraveda-api.onrender.com and the project's Supabase storage host. It fills
in the recording wizard but never uploads anything. The chart scene is drawn by `make_video.py`
from the numbers in `docs/paper/experiments/`; it is shown as a separate panel, not as a page of the site.
