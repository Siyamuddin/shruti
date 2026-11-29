# Shruti design research

## Evidence and decisions

| Surface | What the public reference shows | Shruti implementation |
| --- | --- | --- |
| Home and discovery | The official site puts a listening action alongside a cover-led catalog. The App Store Explore screenshot uses large, differentiated category tiles plus search.[1][2] | A Bengali date and greeting anchor the news desk. Dawn/dusk edition art signals the briefing times; Discover labels results by actual publication order rather than implying popularity. |
| Library and return to listening | The App Store imagery calls out recents, recommendations and bestsellers; the listing describes bookmarks and picking up across devices.[2] | Recent saves and Continue Listening link to local data, with separate Library views for saved stories, queue, history and samples. There is no account or cross-device syncing. |
| Reader | The App Store reader illustration puts text first, with highlighting and a small playback-speed overlay.[2] | A narrow column, locally bundled Bengali serif, font-size/theme controls and an explicit original-publisher link. Demo timing highlights only available paragraphs; there is no word-level sync or synthetic news narration. |
| Full and mini players | The App Store montage shows the title/voice chip, a central play/pause affordance, progress and times, a compact waveform control and a sleep timer.[2] | Shruti separates transport from settings, with 15-second buttons, fixed mobile mini player above navigation, and the same native audio element across routes. The desktop queue panel only opens on request. |
| Voices | Voice names, styles and avatars appear prominently in the public promotion.[1][2] | Fictional Bengali profiles use original geometric tiles and an explicit Planned badge; no face imagery or preview buttons. |
| Type, color and transitions | The public screenshots use bold sans-serif marketing type, open margins, cream/white reading surfaces and more saturated catalog art. They are static marketing composites, not enough to establish animation behavior or exact in-app navigation.[2] | Use Noto Sans Bengali Variable and Noto Serif Bengali Variable from local Fontsource; warm `#F8F7F4` paper and `#171717` ink or charcoal `#141414` at night. Muted indigo `#40385D` accents controls. Short color transitions respect reduced-motion settings. |

The 6 a.m./6 p.m. Bangladesh broadcast rhythm is the distinctive element: a sunrise/sunset orb, signal arcs, timing grid, and original waveform are drawn in SVG, with no reproduction of ElevenReader assets, likenesses, branding or copy. Article artwork is category-based and original; the app does not hotlink publisher images. Follow preferences are personal and do not enable feeds.

## Visual QA

The eight PNGs in [`screenshots/`](screenshots/) were captured in system Chrome using deterministic test routes. Publisher names, headlines and excerpts shown there are explicitly UI fixtures, not published news. The media fixture is a locally produced WAV test tone. The automated layout checks cover 375, 390, 768, 1280 and 1440 CSS pixels; desktop and mobile reference captures use 1440 and 390 pixels respectively.

## Sources

[1] https://elevenreader.io — ElevenReader official product site
[2] https://apps.apple.com/kr/app/elevenreader-read-books-aloud/id6479373050 — ElevenReader App Store listing
