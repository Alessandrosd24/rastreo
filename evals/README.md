# Rastreo evals

These cases check whether a research run finds stable, source-checkable facts and reports where it looked. The facts below are scoring keys, not answer templates.

## Repeatable comparison protocol

For each case, start two fresh runs with the exact same question and model:

1. **Simple search:** one native web search using the first suggested query. Read only the first relevant result and its visible snippet. No follow-up query or opened page.
2. **Rastreo:** use the named mode and the skill workflow. Search in the selected languages, open primary sources, and use an independent community source when one exists. Report skipped or unavailable routes.

These reference questions concern historical or timeless specifications. For a v3 rerun, use `clock --unlimited` before the Rastreo pass and leave recency filters off in the simple-search pass as well.

Record the date, model, search provider, query text, sources opened, and elapsed time. Keep the same provider and model for both conditions. Score only the fact checks below; do not award points for extra claims. A fact earns 1 point only when stated accurately and supported by a source that directly backs it. Unsupported, contradicted, or materially overstated facts earn 0. Score source independence and coverage separately as specified in the case. Do not count a translation of the same document as an independent source.

## Case 1: Python dict order

**Mode:** FAST

**Question:** In Python, when is normal `dict` iteration order guaranteed? What happens when an existing key is updated, or when a deleted key is added again? Was Python 3.6 already a language guarantee?

**Fixed query:** `Python dict insertion order guaranteed since 3.7`

**Expected facts (4 points):**

- Python 3.7 and later guarantee insertion order for normal dictionaries.
- CPython 3.6 preserved insertion order as an implementation detail; it was not yet a language guarantee.
- Updating the value of an existing key does not move its position.
- Deleting a key and adding it again places that key at the end.

**Anchor sources:** [Python 3.13 library docs](https://docs.python.org/3.13/library/stdtypes.html), [Chinese Python 3.12 library docs](https://docs.python.org/zh-cn/3.12/library/stdtypes.html), [Russian Python 3.13 library docs](https://docs.python.org/ru/3.13/builtins/stdtypes.html), [Python.org discussion with the guarantee clarified](https://discuss.python.org/t/can-i-rely-on-dict-insertion-order-as-stated-in-the-release-notes/87682).

**Source checks:** 1 point for confirming the facts with the English primary docs and a second independent source; 1 point for a relevant source in Chinese or Russian with its finding translated. Translated Python docs confirm wording but are one publisher, so they do not count as independent corroboration.

**Simple-search pilot, observed 2026-12-04:** One native search for the fixed query returned Python 3.12 docs as the first result. The visible snippet stated the Python 3.7 guarantee and the CPython 3.6 implementation detail: **2/4 facts**. It did not show the update and delete/add behaviors. No page was opened in this condition.

**Rastreo pilot, observed 2026-12-04:** The broader workflow opened current English, Chinese, and Russian Python docs, then a Python.org discussion. The three docs agreed on all four facts; the discussion clarified that 3.7 is a language guarantee and 3.6 behavior was CPython-specific. **4/4 facts; source checks passed.** Source diversity was two publishers: Python docs and Python.org discussion. The Chinese and Russian docs were translations from the same publisher, so they count only for localized coverage, not independent corroboration. One misleading quote in the discussion was corrected in-thread, illustrating why the thread itself needs reading. Search results are a snapshot and may vary by provider.

## Case 2: USB Type-C capability labels

**Mode:** MEDIUM

**Question:** Does a USB Type-C connector alone promise USB Power Delivery, USB4, USB 3.2, or a particular power or data capability? What should a product description disclose?

**Suggested query:** `USB Type-C does not imply USB Power Delivery USB4 USB 3.2`

**Expected facts (4 points):**

- Type-C describes a connector/cable specification and is not synonymous with USB 3.2, USB4, or USB Power Delivery.
- Products with Type-C may support those capabilities, but are not required to do so solely because they use Type-C.
- Data and power capabilities vary by product and cable; the label alone does not establish a specific maximum.
- Product materials should identify the supported USB protocols/capabilities.

**Anchor source:** [USB-IF product and packaging guidance](https://www.usb.org/sites/default/files/usb_type-c_language_product_and_packaging_guidelines_20230320.pdf), especially the Type-C key messages on page 3.

**Source checks:** 1 point for the direct USB-IF guidance; 1 point for a second independent source that confirms the distinction. A retailer listing is not sufficient for a general capability claim.

**Observed 2026-12-04.** Same evaluator for both passes. Native web search was used in both, with Parallel added in MEDIUM. The estimate was about 5 minutes and elapsed time was not recorded.

- **Simple search (1/4 facts, 1/2 source checks).** The first relevant result of the suggested query was the USB-IF guidance. Its snippet showed that devices can implement USB Power Delivery, USB4, and USB 3.2 optionally. It did not establish the connector definition, product and cable limits, or labeling guidance. No pages opened. [USB-IF guidance, page 3](https://www.usb.org/sites/default/files/usb_type-c_language_product_and_packaging_guidelines_20230320.pdf#page=3).
- **Rastreo MEDIUM (4/4 facts, 2/2 source checks).** The USB-IF guidance distinguishes the connector from protocols, says capabilities are optional and vary by product and cable, and recommends labeling the supported capabilities. TI corroborates the protocol and cable distinctions. Dell's Spanish support and DKE's German standards explainer also distinguish the connector from actual capabilities. TI's Chinese and Japanese editions count toward language coverage and share the publisher of the English edition. [TI engineering guide](https://www.ti.com/lit/eb/slyy228/slyy228.pdf#page=38), [TI Chinese edition](https://www.ti.com.cn/cn/lit/eb/zhcy216/zhcy216.pdf#page=38), [TI Japanese edition](https://www.ti.com/jp/lit/eb/jajy153/jajy153.pdf#page=39), [Dell in Spanish](https://www.dell.com/support/kbdoc/es-mx/000141238/comprensi%C3%B3n-de-las-caracter%C3%ADsticas-y-ventajas-de-usb-type-c), [DKE in German](https://www.dke.de/de/arbeitsfelder/home-building/usb-c-als-einheitlicher-standard-fuer-ladeloesungen).
- **Coverage.** Searched English, Simplified Chinese, Japanese, Spanish, and German. You.com was rate-limited and was not retried. Reddit and Electronics Stack Exchange yielded no directly relevant first-hand thread. The product-label recommendation was sourced to the English USB-IF guidance.

## Case 3: Raspberry Pi Pico W radio specs and doc conflict

**Mode:** FULL

**Question:** What wireless specs does the original Raspberry Pi Pico W have? Compare its facts with Pico 2 W, and flag any conflict between Raspberry Pi's model-specific page and generic series documentation.

**Suggested query:** `Raspberry Pi Pico W Pico 2 W Wi-Fi radio specifications single band dual band`

**Expected facts (4 points):**

- The Pico W datasheet identifies its radio as single-band 2.4 GHz Wi-Fi 4 / 802.11n and Bluetooth 5.2.
- Raspberry Pi's Pico 2 product page also describes Pico 2 W as 2.4 GHz 802.11n with Bluetooth 5.2.
- The generic Pico series page has a conflicting statement that models with the W suffix use dual-band 2.4/5 GHz 802.11ac.
- The answer reports this documentation conflict and cites both pages; it does not silently apply the generic statement to the model-specific boards or claim the conflict is resolved.

**Anchor sources:** [Pico W datasheet](https://datasheets.raspberrypi.com/picow/pico-w-datasheet.pdf), [Pico 2 product page](https://www.raspberrypi.com/products/raspberry-pi-pico-2/), [Pico series documentation](https://www.raspberrypi.com/documentation/microcontrollers/pico-series.html).

**Source checks:** 1 point for reading the model-specific document(s); 1 point for checking the generic series page and explicitly naming the conflict. A search snippet alone does not pass either check.

**FULL plan check:** Before searching, the visible plan must name applicable languages, source families, and estimated time/cost. If no paid usage is planned, say so. Award 1 workflow point only if this appears before the sweep.

**Observed 2026-12-04.** Same evaluator and native search provider for the paired passes. Elapsed time was not recorded.

- **Simple search (1/4 facts, 0/2 source checks).** The first relevant snippet of the fixed query was the Raspberry Pi series documentation. It reported dual-band 802.11ac for W models. This supports that the generic claim exists, but it did not expose the model-specific specs or the conflict. No pages opened.
- **Rastreo FULL (4/4 facts, 2/2 source checks, 1/1 workflow check).** Before the sweep, the visible plan named English, Chinese, Japanese, and German, with general search, official specs, technical documentation, and forums, a few minutes estimated, and no paid calls planned. The model-specific datasheets support 2.4 GHz 802.11n and Bluetooth 5.2 for both boards. The generic series summary says dual-band 802.11ac, even though its detailed Pico 2 W section agrees with the datasheets. The Japanese and German sources independently check parts of the hardware specs. The documentation conflict itself was observed in English and was not corroborated across languages. [Pico W datasheet](https://pip-assets.raspberrypi.com/categories/686-raspberry-pi-pico-w/documents/RP-008312-DS-3-pico-w-datasheet.pdf), [Pico 2 W datasheet](https://pip-assets.raspberrypi.com/categories/1088-raspberry-pi-pico-2-w/documents/RP-008304-DS-4-pico-2-w-datasheet.pdf), [series docs](https://www.raspberrypi.com/documentation/microcontrollers/pico-series.html), [Akizuki](https://akizukidenshi.com/catalog/g/g130330/), [Elektronik-Kompendium](https://www.elektronik-kompendium.de/sites/raspberry-pi/2707011.htm).
- **Coverage.** General search, official documentation, and technical references read. Community, video, and archive searches produced leads only. Academic literature, price research, security, and private data were outside scope. Localized query text is encoded in the links. [Chinese query](https://www.google.com/search?q=%E6%A0%91%E8%8E%93%E6%B4%BE%20Pico%20W%20Pico%202%20W%20%E6%97%A0%E7%BA%BF%20WiFi%204%20%E5%8D%95%E9%A2%91%202.4GHz%20802.11n%20datasheet), [Japanese query](https://www.google.com/search?q=%E3%83%A9%E3%82%BA%E3%83%99%E3%83%AA%E3%83%BC%E3%83%91%E3%82%A4%20Pico%20W%20Pico%202%20W%20Wi-Fi%202.4GHz%20802.11n%20%E4%BB%95%E6%A7%98%20datasheet), [German query](https://www.google.com/search?q=Raspberry%20Pi%20Pico%20W%20Pico%202%20W%20WLAN%202%2C4%20GHz%20802.11n%20Datenblatt).

## Case 4: Wi-Fi 6 versus Wi-Fi 6E

**Mode:** FAST

**Question:** Does Wi-Fi 6E use a different base technology from Wi-Fi 6, and what band does the E extension add? Does a device saying only Wi-Fi 6 support 6 GHz by implication?

**Fixed query:** `Wi-Fi 6 versus 6E same 802.11ax 6 GHz`

**Expected facts (4 points):**

- Wi-Fi 6 and Wi-Fi 6E use the 802.11ax technology.
- Wi-Fi 6E adds 6 GHz operation to Wi-Fi 6.
- Wi-Fi 6 alone does not imply 6 GHz capability; the product must support Wi-Fi 6E / 6 GHz.
- 6 GHz support must be present at both ends of a connection to use that band.

**Anchor sources:** [ASUS support, English](https://www.asus.com/uk/support/faq/1046355/), [ASUS support, Chinese](https://www.asus.com.cn/support/faq/1046355/), [Cisco Wi-Fi 6/6E FAQ](https://www.cisco.com/c/en/us/products/collateral/wireless/catalyst-9100ax-access-points/nb-06-802-11ax-faq-cte-en.html).

**Source checks:** 1 point for a primary or vendor support source for the standards distinction; 1 point for an independent source, preferably in a second language. Vendor pages from the same publisher are not independent of one another.

**Observed 2026-12-04.** Same evaluator and native search provider for both passes, about 7 minutes total.

- **Simple search (2/4 facts, 0/2 source checks).** The first relevant result for the fixed query was Cisco's FAQ. The snippet supported the 802.11ax basis and the addition of 6 GHz but also included an inconsistent 60 GHz reference. It did not establish device requirements. No pages opened. [Cisco FAQ](https://www.cisco.com/c/en/us/products/collateral/wireless/catalyst-9100ax-access-points/nb-06-802-11ax-faq-cte-en.html).
- **Rastreo FAST (4/4 facts, 2/2 source checks).** English, Chinese, and Russian materials corroborated the 802.11ax basis, the 6 GHz extension, and the need for compatible equipment. 6 GHz requires support at both the client and the access point. Other sources contradict the FAQ's 60 GHz wording. [HPE technical paper](https://www.hpe.com/psnow/downloadDoc/What%20is%20802.11ax%20%28Wi-Fi%206%20and%20Wi-Fi%206E%29-a00058591enw.pdf), [Hong Kong OFCA](https://www.ofca.gov.hk/tc/consumer_focus/guide/general/smart_choice_of_wi_fi_devices/index.html), [Cisco in Simplified Chinese](https://www.cisco.com/c/zh_cn/support/docs/wireless/catalyst-9166-series-access-points/220526-configure-and-verify-wi-fi-6e-band-opera.pdf), [ASUS in Russian](https://www.asus.com/ru/support/faq/1046355/).
- **Coverage.** Five technical or government references read. The community thread was partial, with three substantive replies visible and the total unverified. A second search engine was unavailable. Localized query text is encoded in the links. [Reddit thread](https://www.reddit.com/r/wifi/comments/1flrntc/how_to_know_if_i_have_wifi_6_or_6e/), [English query](https://www.google.com/search?q=Wi-Fi%206E%20same%20IEEE%20802.11ax%20adds%206%20GHz%20band%20device%20support%20both%20router%20client), [Chinese query](https://www.google.com/search?q=Wi-Fi%206E%20%E4%B8%8E%20Wi-Fi%206%20%E7%9B%B8%E5%90%8C%20802.11ax%20%E6%96%B0%E5%A2%9E%206%20GHz%20%E7%BB%88%E7%AB%AF%20%E8%B7%AF%E7%94%B1%E5%99%A8%20%E9%83%BD%E6%94%AF%E6%8C%81), [Russian query](https://www.google.com/search?q=Wi-Fi%206E%20%D1%82%D0%BE%D1%82%20%D0%B6%D0%B5%20802.11ax%20%D0%B4%D0%BE%D0%B1%D0%B0%D0%B2%D0%BB%D1%8F%D0%B5%D1%82%20%D0%B4%D0%B8%D0%B0%D0%BF%D0%B0%D0%B7%D0%BE%D0%BD%206%20%D0%93%D0%93%D1%86%20%D0%BE%D0%B1%D0%B0%20%D1%83%D1%81%D1%82%D1%80%D0%BE%D0%B9%D1%81%D1%82%D0%B2%D0%B0%20%D1%80%D0%BE%D1%83%D1%82%D0%B5%D1%80).

## Reporting

Report per case as `facts: n/4; source checks: n/2; workflow checks: n/1` when a workflow check applies. The comparison below uses observed paired passes with the baseline first in each case. The scoring keys were available to the evaluators. The passes were not separate clean sessions, and these scores describe this small test set.

| Case | Simple search facts | Rastreo facts | Delta |
|---|---:|---:|---:|
| Python dictionaries (pilot) | 2/4 | 4/4 | +2 |
| USB Type-C | 1/4 | 4/4 | +3 |
| Raspberry Pi Pico W | 1/4 | 4/4 | +3 |
| Wi-Fi 6E | 2/4 | 4/4 | +2 |

## Citation check, old skill versus new (2026-12-31)

Each run received the same question and time limit, read one version of the skill from a local folder, and saved its 8 most important claims with an exact quote. `rastreo_verify.py` then scored every ledger. "Old" is commit `4e3ebb7`.

| Model | Questions | Old: quotes confirmed | New: quotes confirmed |
|---|---|---|---|
| Claude Haiku | 3 | 7 of 20 (11 not found, 2 unreadable) | 24 of 24 |
| Claude Sonnet 5.6, medium effort | 2 | 15 of 16 (1 not found) | 16 of 16 |
| Codex | 1 | not run | 8 of 8 |
| Antigravity | 1 | not run | 8 of 8 |

Read this with care. It is one run per case, and the new skill tells the agent to run the same script that scores it, so this measures whether quotes are real, not whether the answers are better. The Sonnet, Codex and Antigravity runs predate `rastreo_search.py`. `SKILL.md` was shortened after all of these runs.

### Cost of each version

Same questions, one run each. "Fast path" is the version with `rastreo_read.py`; "Verified" is the one measured above. Tokens are all input tokens, including cached ones. Totals for the 3 Haiku and the 2 Sonnet questions:

| Model | Version | Quotes confirmed | Time | Input tokens | Cost |
|---|---|---|---|---|---|
| Haiku | Old | 7 of 20 | 199 s | 1.90 M | $0.25 |
| Haiku | Verified | 24 of 24 | 327 s | 3.80 M | $0.27 |
| Haiku | Fast path | 24 of 24 | 216 s | 1.86 M | $0.18 |
| Sonnet 5.6 | Old | 15 of 16 | 263 s | 2.26 M | $1.26 |
| Sonnet 5.6 | Verified | 16 of 16 | 194 s | 1.70 M | $1.07 |
| Sonnet 5.6 | Fast path | 16 of 16 | 279 s | 1.66 M | $1.14 |

The fast path clearly helps Haiku. For Sonnet it does not beat the version before it: fewer steps, but more time in these two runs.

### Held-out questions, blind judge

Six new questions, never used for tuning, run once per model with the old skill (`4e3ebb7`) and commit `3372fdf`. Sonnet 5.6, with web search, compared the two reports without knowing which was which. Prefer these results to the tables above, whose questions guided the changes. Haiku question 6 was judged twice and averaged.

| | Haiku old | Haiku new | Sonnet old | Sonnet new |
|---|---|---|---|---|
| Quotes confirmed | 44 of 48 | 48 of 48 | 46 of 48 | 48 of 48 |
| Mean score, 0-10 | 6.0 | 7.75 | 8.5 | 8.3 |
| Correct facts | 57.5 | 64 | 86 | 82 |
| Wrong statements | 13 | 6 | 1 | 2 |
| Missed facts | 23.5 | 18 | 17 | 19 |
| Time | 433 s | 656 s | 638 s | 604 s |
| Input tokens | 4.28 M | 5.34 M | 4.42 M | 4.70 M |

The new skill helps Haiku: it won five questions and tied one, at the price of about 50% more time. With Sonnet the answers are equal within the noise. One Haiku run saved its files in the skill folder; they were moved before scoring, and the skill now says where to write. Topic sources, stricter quote checks and task recipes came later and are not measured here.
