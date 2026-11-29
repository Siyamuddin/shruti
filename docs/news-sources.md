# Bengali news sources

**MVP decision:** Enable five first-party RSS feeds for **private, local, non-commercial headline reading only**. Keep the other five publishers disabled. This is a registry recommendation, not a license from any publisher. Never export, publish, or narrate the feed content on the strength of this audit.

## Registry inputs

Use the exact URL (including the trailing slash where present), `language=bn`, and the publisher's Bengali display name. The feed host and allowed item-link host are both the exact host in the third column. Do not add alternative article hosts or fall back to a webpage, a sitemap, or a feed generator.

| Publisher | Exact enabled feed URL | Canonical site / allowed HTTPS host | RSS items / Bengali headlines / accepted same-host links | Latest feed item UTC (age at check) |
| --- | --- | --- | --- | --- |
| Prothom Alo (প্রথম আলো) | `https://www.prothomalo.com/stories.rss` [31] | `www.prothomalo.com` | 62 / 62 / 57 | 2026-11-29 09:35:09Z (24.1 min) |
| Bangla Tribune (বাংলা ট্রিবিউন) | `https://www.banglatribune.com/feed/` [15] | `www.banglatribune.com` | 100 / 100 / 100 | 2026-11-29 09:55:55Z (1.8 min) |
| Jago News 24 (জাগো নিউজ ২৪) | `https://www.jagonews24.com/rss/rss.xml` [16] | `www.jagonews24.com` | 100 / 100 / 100 | 2026-11-29 09:57:21Z (0.4 min) |
| Ittefaq (ইত্তেফাক) | `https://www.ittefaq.com.bd/feed/` [46] | `www.ittefaq.com.bd` | 100 / 100 / 100 | 2026-11-29 09:54:52Z (4.4 min) |
| bdnews24 Bangla (বিডিনিউজ২৪ বাংলা) | `https://bangla.bdnews24.com/stories.rss` [47] | `bangla.bdnews24.com` | 50 / 50 / 41 | 2026-11-29 09:55:36Z (3.6 min) |

Observed from the local host on **2026-11-29 UTC**. Bangla Tribune and Jago News 24 were requested at **09:57:43Z**.[15][16]
The three other exact enabled URLs were requested at **09:59:14Z**.[31][46][47]

The feed probe used plain GET without cookies, auth, or browser challenge handling, a 5 s socket timeout, a 10 s body-read time budget, and a 1 MiB feed-response cap. It checked HTTPS, the publisher host, and port before each redirect. All five exact enabled URLs returned `200` and parsed as RSS 2.0 (`rss` → `channel` → `item`), with no redirects; channel links and RSS self-links agreed with the site/feed hosts. Bengali script was checked in every headline and real Bengali news headlines were spot-checked. Freshness is based on the maximum parsed item `pubDate` normalized to UTC, not response time or feed update time. Every item had a parseable zoned publication date; none was future-dated. For item URLs, only the HTTPS scheme and exact canonical host were checked; the article pages were not fetched.

- **Prothom Alo:** the proposed `https://www.prothomalo.com/feed/` returned a same-host `302` to `/stories.rss`; use the direct URL. Reject the five items on `nagorik.prothomalo.com`, `www.bondhushava.com`, `www.haal.fashion`, and `www.kishoralo.com`. Newest retained item: `2026-11-29T09:32:54Z`; 54 of 57 retained items were less than 24 hours old. The observed body was 866,138 bytes and included `content:encoded` and media fields; discard those fields.[11][31]
- **bdnews24 Bangla:** `/feed/` returned a same-host `301` to `/feed`, then HTML. Use `/stories.rss`. Reject all nine items on `hello.bdnews24.com` rather than misattribute them. All 41 retained items were within 24 hours; newest retained `2026-11-29T09:55:36Z`. Ignore RSS full text and media.[20][47]
- **Ittefaq:** `/rss.xml` returned `403`; the first-party `/feed/` worked.[19][46]
  All 100 retained items were within 24 hours, as were all 100 items each for Bangla Tribune and Jago News 24.[46][15][16]

## Publisher content policy

For every enabled source, retain the unaltered plain-text headline, original publisher attribution, original same-host URL, publication timestamp, and minimal feed IDs/category metadata. Link readers to the publisher. Do not retain feed descriptions/excerpts, encoded article bodies, images, or other media; do not display upstream logos, hotlink, visit article pages from the backend, or enable TTS, export, or redistribution. Discard raw feed bytes after parsing. Seek separate permission before any broader use.

| Publisher | Robots and terms evidence | Local MVP policy |
| --- | --- | --- |
| Prothom Alo | `robots.txt` allowed the feed. The publisher's `/terms` explicitly includes RSS, limits use to personal/private/non-commercial, and restricts sharing and derivative works. `/terms-of-use` is for Haal Fashion, not the applicable page.[1][48][49] | Headline + link, personal local reading only; no copied article/excerpt or derivative content. |
| Bangla Tribune | `robots.txt` returned `403`. Official `/terms` was unavailable by direct GET. Indexed snippets of that publisher page indicate personal viewing/caching and a republication restriction; full terms were not verified. `/privacy` returned a Cloudflare challenge and was not pursued. Feed carries a copyright notice.[5][52][66][15] | Headline + link, personal local reading only; no reuse beyond that assumed. |
| Jago News 24 | `robots.txt` allowed ordinary feed access and expressly blocks several named crawlers. Policy paths including the indexed `/privacy-policy` returned `403`; no broader reuse grant was verified. Feed has channel and item rights notices.[6][53][54][55][16] | Headline + link, personal local reading only. Respect publisher bot restrictions; do not masquerade as another crawler. |
| Ittefaq | `robots.txt`, `/terms` and `/privacy-policy` returned `403`; their content was not verified. The live feed includes a copyright notice.[9][58][57][46] | Headline + link, personal local reading only; no broader reuse assumed. |
| bdnews24 Bangla | `robots.txt` allowed the feed for a general reader and blocks certain named crawlers. The publisher's Disclaimer & Privacy Policy limits content to personal information, not commercial use.[10][59] | Headline + link, personal local reading only. |

An HTTP `403` for `robots.txt` is an unavailable file, not a readable allow/disallow rule (RFC 9309 §2.3.1.3).[65] Ittefaq and Bangla Tribune separately served their exact public feed URLs without requiring a challenge. Recheck robots and publisher terms periodically; stop if an applicable rule disallows access or the feed itself returns auth, challenge, or rate-limit responses. Do not bypass access controls.

## Keep disabled

The host below is the publisher website checked, **not** a verified canonical feed host. A `403` records what this network could see; it does not prove the publisher has no feed. Standard paths were tested on the original hosts, and searches found no alternative that passed verification. No article scraping, third-party feed generators, or access-control workarounds were used.

| Publisher | Host checked | First-party paths checked | Result |
| --- | --- | --- | --- |
| Jugantor | `www.jugantor.com` | `/feed/rss.xml` (planned), `/rss.xml`, `/rss`, `/feed/`, `/stories.rss` | All `403`; readable `robots.txt` had no matching deny rule.[12][32][33][34][60][2] |
| Kaler Kantho | `www.kalerkantho.com` | `/rss.xml` (planned), `/rss/rss.xml`, `/rss`, `/feed/`, `/stories.rss` | All `403`; `robots.txt` also `403`.[13][35][36][37][61][3] |
| Samakal | `samakal.com` | `/feed` (planned), `/rss.xml`, `/rss`, `/feed/`, `/stories.rss` | All `403`; `robots.txt` also `403`.[14][38][39][62][4] |
| Banglanews24 | `www.banglanews24.com` | `/rss/rss.xml` (planned), `/rss.xml`, `/rss`, `/feed/`, `/stories.rss` | All `403`; readable `robots.txt` had no matching deny rule.[17][40][41][42][63][7] |
| Bangladesh Pratidin | `www.bd-pratidin.com` | `/rss.xml`, `/rss`, `/feed/`, `/rss/rss.xml`, `/stories.rss` | All `403`; `robots.txt` also `403`.[18][43][44][45][64][8] |

## Refresh and safety notes

Use code-defined exact HTTPS feed URLs, short timeouts, capped decompressed bodies, and a small per-source concurrency/retry budget. The exact working URLs need no redirect at present; if redirects are ever permitted, validate each hop before requesting it and reject other hosts, downgrades, credentials, non-default ports, and private/reserved destinations. Treat XML and all fields as untrusted; never resolve external entities or render feed HTML. Use conditional requests when validators are supplied. Both `/stories.rss` feeds and Ittefaq sent `Last-Modified` in this snapshot.[31][47][46]
Bangla Tribune also sent `Last-Modified`; Jago News 24 did not.[15][16]
No `ETag` was observed, and `304` support was not tested. Honor publisher polling guidance and `Retry-After`: the two `/stories.rss` feeds declare hourly updates and Jago News 24 declares a 15-minute TTL.[31][47][16]

## Sources

[1] https://www.prothomalo.com/robots.txt
[2] https://www.jugantor.com/robots.txt
[3] https://www.kalerkantho.com/robots.txt
[4] https://samakal.com/robots.txt
[5] https://www.banglatribune.com/robots.txt
[6] https://www.jagonews24.com/robots.txt
[7] https://www.banglanews24.com/robots.txt
[8] https://www.bd-pratidin.com/robots.txt
[9] https://www.ittefaq.com.bd/robots.txt
[10] https://bangla.bdnews24.com/robots.txt
[11] https://www.prothomalo.com/feed
[12] https://www.jugantor.com/feed/rss.xml
[13] https://www.kalerkantho.com/rss.xml
[14] https://samakal.com/feed
[15] https://www.banglatribune.com/feed
[16] https://www.jagonews24.com/rss/rss.xml
[17] https://www.banglanews24.com/rss/rss.xml
[18] https://www.bd-pratidin.com/rss.xml
[19] https://www.ittefaq.com.bd/rss.xml
[20] https://bangla.bdnews24.com/feed
[31] https://www.prothomalo.com/stories.rss
[32] https://www.jugantor.com/rss.xml
[33] https://www.jugantor.com/rss
[34] https://www.jugantor.com/feed
[35] https://www.kalerkantho.com/rss/rss.xml
[36] https://www.kalerkantho.com/rss
[37] https://www.kalerkantho.com/feed
[38] https://samakal.com/rss.xml
[39] https://samakal.com/rss
[40] https://www.banglanews24.com/rss.xml
[41] https://www.banglanews24.com/rss
[42] https://www.banglanews24.com/feed
[43] https://www.bd-pratidin.com/rss
[44] https://www.bd-pratidin.com/feed
[45] https://www.bd-pratidin.com/rss/rss.xml
[46] https://www.ittefaq.com.bd/feed
[47] https://bangla.bdnews24.com/stories.rss
[48] https://www.prothomalo.com/terms
[49] https://www.prothomalo.com/terms-of-use
[52] https://www.banglatribune.com/terms
[53] https://www.jagonews24.com/terms-of-use
[54] https://www.jagonews24.com/privacy-policy
[55] https://www.jagonews24.com/terms
[57] https://www.ittefaq.com.bd/privacy-policy
[58] https://www.ittefaq.com.bd/terms
[59] https://bangla.bdnews24.com/privacy-policy
[60] https://www.jugantor.com/stories.rss
[61] https://www.kalerkantho.com/stories.rss
[62] https://samakal.com/stories.rss
[63] https://www.banglanews24.com/stories.rss
[64] https://www.bd-pratidin.com/stories.rss
[65] https://www.rfc-editor.org/rfc/rfc9309.html
[66] https://www.banglatribune.com/privacy
