# Marketing Research Dossier — PersProtect.com

**Version:** 2026-11-06 (v2, built on 2026-10-02) · **Market:** United States for removal; test traffic also runs in AU, CA, GB, where there is no removal (PR11) · **Campaign language:** US English · **Channel focus:** Meta (Facebook Reels first)
**Built from:** public research (Reddit, Trustpilot / App Store / BBB reviews, YouTube comments, AARP / Bogleheads / MetaFilter / AgingCare forums, competitor sites, Meta Ad Library, FTC / FBI / AARP / Pew data) plus PersProtect internal funnel data (marked **INTERNAL**).
**Raw evidence files:** `raw/` next to this file (project path `outputs/research-dossier-2026-10-02/raw/`: `reddit.md`, `reviews.md`, `market.md`, `competitors.md`, `ads.md`, `internal.md`). Every quote below is verbatim from those files.
**v2 (06.11.2026):** corrected by the 05.11 audit (`outputs/dossier-audit-2026-11-05/DECISION.md`) and the default rulings in `outputs/dossier-v2-2026-11-06/RULINGS.md`. The promise table (PR01–PR24, §19) is the source of truth for what copy may promise. Edit log: `outputs/dossier-v2-2026-11-06/parts/CHANGES_C.md`.

> **⚠ OUTDATED IN PART — 11.11.2026 (Max: "the dossier is outdated; we do the same things as Guardio").** The product limits below (rule 1, §19 PR06 and the "never" list) date from 05–06.11 and are not current. The live site (`persprotect` gitlab/master `8f39e93f`, 11.11.2026) now claims: apps for iOS and Android plus a browser extension for Chrome, Safari and Edge (`components/secure/homepage2026/content.ts`); blocked links and "PersProtect blocked this site" (homepage stories, `/q/quizg`); "more than 1.2 million people" (`/q/quizg`); a paid trial of $4.99 for 3 days (`lib/email/registry.ts`); a mobile blocklist exists in code (`app/api/mobile/blocklist`). Before you cite a limit from this file, check the live site and code. Not updated here yet: the promise table PR01–PR24.

**Legend:** ✅ confirmed by a source · ⚠️ hypothesis (logic explained) · ❓verify (own estimate or unconfirmed claim) · 🔒 needs a proof asset before use · **INTERNAL** = PersProtect admin / Meta / quiz data, not public.

> **Read this first — four rules that shape everything below**
> 1. **Promise only what the product does today** (promise table §19). Free, in every country: a short check of your **email** against known data breaches (PR01). Paid plan: in the **US only**, removal *requests* to people-search / data-broker sites as your authorized agent (PR02, PR11), and we keep checking — no cadence number until Max confirms it (PR03); everywhere: breach alerts, password check, AI assistant (PR16–PR18). App and browser extension: they block bad links and scam sites and filter phishing texts, as the site says (PR06, updated 11.11). Trial: paid, 3 days (PR33). Insurance and credit monitoring are paid US add-ons, never part of the base plan or the free check (PR15). Never "blocks every scam" (an absolute) or "you've been hacked" as fact. (RULINGS 06.11; truth.md 05.11.)
> 2. **Spam is the symptom, scam is the danger, a public listing can be part of the cause.** Our buyers live with the symptom (calls), fear the danger (losing money), and pay to be harder to find. Every angle should touch at least two of the three. Say "may", "many" or "some" about the cause, never "usually" or a general law (FTC: "Sometimes telemarketing calls are random").
> 3. **Talk to a 65+ adult as a peer, never as "a senior".** Plain words ("sites that sell your number", not "data broker"), no blame, no youth slang.
> 4. **One thought per banner.** A banner carries one idea a tired reader gets in about 2 seconds. How removal works (requests, "at the source", authorized agent, re-checks) belongs in the quiz and on the paywall, not on the banner.

> **Quick start for generation prompts** — paste this block together with §15 (Copy brief).
> - **Product scope:** free = a check of your **email** against known data breaches, every country (PR01). Paid plan = in the **US only**, removal *requests* to people-search / data-broker sites as your authorized agent (PR02, PR11), and we keep checking (no number — PR03); everywhere: breach alerts, password check, AI assistant (PR16–PR18). App: homepage wording only, not in stores (PR06). Not insurance or credit monitoring in the base plan (paid US add-ons — PR15). Not a guaranteed end to calls (PR05).
> - **Allowed proof:** public stats with their source and year only (FTC, FBI, AARP, Pew, YouMail, Hiya), cited without agency logos; on-site trust numbers exactly as on the site (PR07, allowed by Max 06.11, the factory warns). The refund is not proof in the ad (PR09, Max 06.11).
> - **Never:** "calls will stop" or "no more spam calls" (PR05), "blocks every scam" (PR06: blocking bad links, sites and texts is fine since 11.11), site counts (499/500+; say "dozens of sites" — PR04), a re-check number ("every 30 days", "monthly" — PR03), removal promises outside the US (PR11), "you've been hacked/scammed" as fact, the viewer's age, other brands or logos, Medicare/agency look-alikes or an incoming-call screen (PR13), price (PR10), "about $1" (PR21), the Cloaked "58%" survey (PR22), "No federal law stops it" (PR12), first-person product results or invented customers (PR08), the word "seniors".
> - **Price copy:** PAYWALL / LP / CRM ONLY — never in ads or video (PR10).
> - **No disclaimer lines on creatives:** the paid-plan disclaimer was cancelled by Max 02.10 and the on-frame story label by Max 05.10 (`factory/docs/decisions.md:24,44`). "Free" goes only next to the email check, in the CTA.
> - **Where to look:** promise table §19 · personas §3 · journey §4 · objections §8 · messaging §9 · angles §11 · hooks §12 · stories §13 · claims & live-funnel fixes §14 · copy brief §15 · evidence history §18.

---

## 1. Product snapshot

### What it is
PersProtect.com is a subscription that makes a person harder to find and harder to target. In the US it looks for the people-search and data-broker sites that list your name, phone number, home address and relatives, sends removal requests on your behalf as your authorized agent, and keeps checking because listings come back (PR02, PR03). In every country it watches for your email in new data breaches, checks passwords and explains what to do, with an AI assistant (PR16–PR18). The homepage also describes app protection layers ("Seven layers, one app": spam calls labeled, scam texts and bad links flagged); on 05.11 there is no PersProtect app in the App Store or Google Play, so copy uses only the site's wording (PR06; owner-ok Max 04.11).

The entry point is free: a short quiz, then a free check of your email against known data breaches with a plain-English risk picture (PR01). The paid plan does the removal work, in the US only. Plans are per person (1, 2 or 5 people): 4 weeks, 3 months or 6 months, with 40% off the first payment and a 30-day money-back guarantee on every payment, renewals included (PR09). ✅ (prices and −40% seen on the live paywall 28–29.09 and again 05.11; `/legal/refund` 05.11; `raw/internal.md` §5.2). The quizo / Onyx funnel has its own grid: 4 / 12 / 24 weeks, first period half price, refund of the first payment only (RULINGS answer 5; Notion state 02.11 §2).

**The paid step today (code and Notion, 05.11):** after paying, the person fills in `/welcome` (name, city/state, birth year, phone) and signs the authorized-agent consent; on 06.10, 70% had completed the profile and 52% the consent; since 02.11 the consent request goes to every payer (Notion ЛК §3; state 02.11 §6). Real removal requests run on 88 of the 499 catalogue sites, so copy says "dozens of sites" (PR04; `data/array-broker-map.json`); the other dashboard statuses are demo and are not proof (PR23). The real re-check in code runs every 3 months (`lib/array/lifecycle.ts:36`, `RECHECK_MONTHS = 3`); Notion says about 30 days and the homepage "every day, automatically", so copy says "we keep checking" until Max confirms (PR03). Some sites need a last step from the person (`/legal/terms`, 05.11). Non-US residents get no scan or removal (`lib/array/engine.ts:44`, `lib/secure/non-us.ts:10-16`; PR11). Live for US payers as paid add-ons: $1M identity-theft insurance, Experian credit monitoring, Neighborhood Watch; SSN watch (US) and document watch are live too (Notion «Фичи» 05.10; PR15). The AI assistant is real for all payers (Notion onboarding pp. 36, 72; PR16).

### For whom
US adults 45+, in practice 65+: in Meta data, 65+ is 71% of spend and 83% of purchases (22.08–21.09), 79% of purchases (12–29.09). **INTERNAL** ✅. Median payer age 71; 87% of payers are over 60 (Notion ЛК §1, 06.10). They are worn down by spam and scam calls and texts, have already tried blocking, and want someone to "do it for them".

### Job-to-be-done
1. **When** my phone rings ten times a day with fake "Medicare", "car warranty" and "bank" calls, **I want** to get my number off the lists scammers buy from, **so that** I can answer my phone again without dread.
2. **When** I or someone I know almost got scammed by a caller who knew too much, **I want** to find out what about me is out there and get it removed, **so that** I'm not the easy target next time.
3. **When** I see an ad, a breach letter or a news story about stolen data, **I want** a quick, free way to check if I'm exposed, **so that** I know whether I need to act — without becoming a tech expert.

### Main use cases
1. Get my phone number and address off people-search sites (Whitepages, Spokeo, MyLife-type sites) — US only (PR11).
2. Understand why I suddenly get so many spam / scam calls and texts.
3. Find out if my email and passwords were in a data breach.
4. Hand the opt-out paperwork to someone else ("do everything for me": 51.5% of registrants, 60.0% of payers — **INTERNAL** ✅).
5. Keep listings from coming back (we keep checking; cadence unconfirmed — PR03).
6. Reduce the chance of a convincing scam call (caller knows name, address, relatives).
7. React to a trigger: breach letter, recent move, a near-miss scam, Medicare season.
8. Cover a spouse (2-person plan; sold, but 0 of 36 payers had added a second person by 06.10 — Notion ЛК §3).

### What we are NOT (category boundaries)
- Not *just* a call blocker (Robokiller, Truecaller, Hiya, Nomorobo, carrier filters, iOS 26): removal requests are the core; the homepage describes phone-level layers, but there is no PersProtect app in the App Store or Google Play yet (05.11; PR06).
- Not a full antivirus suite (Norton, McAfee).
- Not an identity-theft insurance or credit-monitoring suite (Aura, LifeLock): $1M insurance and Experian credit monitoring exist only as paid add-ons in the US, never in the base plan or the free check (PR15; Notion «Фичи» 05.10).
- Not a way to remove data from the dark web or from Google itself (Google only removes from Search; we act at the source sites).
- Not a guarantee that calls stop. Fewer listings mean fewer ways to reach and fool you; that's the honest promise.

### Assumptions / unknowns (be honest about these in copy)
- ✅ answered 05.11 **Real removal coverage.** 88 of the 499 catalogue sites run real removal; the other 403 are demo statuses (`data/array-broker-map.json`, map 16.07 checked against master 29.10). Copy may say "dozens of sites", never a count (PR04).
- ✅ answered 05.11 **Per-site dashboard.** The screen exists, but statuses are partly demo; Notion itself says not to show demo statuses as proof. Not a proof asset (PR23).
- ✅ measured **Activation.** `/welcome` (name, city/state, birth year, phone) plus consent: profile 70%, consent 52% on 06.10; consent sent to every payer since 02.11 (Notion ЛК §3; state 02.11 §6).
- ❓verify **Free check scope.** HIBP checks email (and domain) only, not phone, name or address. The quiz loader animation says "Scanning 499 broker & people-search sites". Copy must not promise a phone-number or name scan in the free step.
- ❓ **Re-check cadence.** Code: every 3 months (`lib/array/lifecycle.ts:13,36`, `engine.ts:164`); monthly runs only in the demo schedule; Notion: about 30 days; homepage: "every day, automatically". Copy says "we keep checking" with no number until Max and the developers confirm (PR03; DECISION question 1). Images that say "30 days" do not go to ads.
- ❓ **App.** No PersProtect app in the App Store (search 05.11: 0 results) or Google Play; `/mobile-app` describes a free toolkit without call blocking; the iOS app was rejected by Apple in September (Notion «Фичи»). Max 04.11: don't ban it, so use only what the homepage says, never "blocks calls" (PR06).
- ❓ **Trust numbers and testimonials on the site.** No source in project files; NOT allowed in new creatives (PR07; history note in §18).
- ✅ known **Outside the US.** No removal for non-US residents, while tests run in AU, CA, GB (55% of spend, 29.10–04.11, Ilham). Removal creatives go to the US only (PR11; RULINGS answer 2).

### What people actually buy (not features — feelings)

- **Feature: removal requests to people-search sites (US only)**
  → "We ask the sites that sell your number and address to remove them"
  → "Fewer strangers can look you up and call you by name"
  → "The next caller has less to fool you with"
  → **Emotional payoff: "I'm not an easy target anymore" — safety and control.**

- **Feature: done-for-you, as your authorized agent**
  → "We file the opt-outs, follow up, re-file"
  → "You answer a few questions once; we handle the opt-out forms for you"
  → "No more hours lost to something you don't understand"
  → **Emotional payoff: "Someone finally has my back" — relief, dignity, not feeling stupid.** (VoC: "They are doing what I could never do on my own and doing it quickly." — Incogni review, 5★)

- **Feature: we keep checking (cadence unconfirmed — PR03)**
  → "We look again over time and ask again if you reappear"
  → "You're not paying for a one-time clean-up that quietly undoes itself"
  → "You don't have to keep checking"
  → **Emotional payoff: "I can stop thinking about it" — peace of mind.** (VoC: "I like the constant removal of data, but I don't like that there has to be constant removal of data." — OneRep review, 3★)

- **Feature: free breach check before you pay**
  → "You see a real result for your own email before any card"
  → "You know what's actually out there, not a scary guess"
  → "You decide with facts"
  → **Emotional payoff: "I'm not being sold to, I'm being shown" — trust.** (VoC: "hey, having a payed subscription is fine and all that, but maybe try telling me BEFORE i put all my information in" — Truecaller review, 1★)

- **Feature: breach alerts**
  → "You hear about it when your email turns up in a new breach"
  → "You know which password to change"
  → "You're not the last to find out"
  → **Emotional payoff: "I won't be the last to know" — vigilance without anxiety.**

- **Feature: call, text and link protection layers as the homepage describes them (app)**
  → "Spam calls labeled before you pick up; scam texts and bad links flagged"
  → "You don't have to judge every ring and every message alone"
  → "Fewer moments where one tap or one 'yes' could cost you"
  → **Emotional payoff: "A second set of eyes on my phone" — calm, not constant suspicion.** (the app and extension block bad links and texts — PR06, 11.11; never "blocks every scam")

---

## 2. Category & market context

### How people name the problem (their words)
- "why am I getting so many spam calls" / "…all of a sudden" / "…every day" / "…about medicare today" (Google autocomplete, US, 02.10) ✅
- "how did scammers get my phone number" / "…my address" / "…my social security number" (autocomplete) ✅
- "remove my phone number from spam calls" / "…from call lists" — they think of it as **getting off a list** ✅
- "I'd love to know how they got my phone numbers." / "100% harassment at this point" (YouTube, Medicare-call video) ✅
- "We are on the national do not call list but that doesn't seem to help." (AARP community) ✅
- "protection racket sites like MyLife and Spokeo" / "Whack a Mole" (MetaFilter) ✅
- "my mom keeps getting scammed" / "my elderly mother is being scammed" (autocomplete) ✅
- Payers' own answer to "Where do you think spammers get your number?": **"Someone sold it"** — 51.4% of registrants, **65.7% of payers** (spam-a, 12–29.09) **INTERNAL** ✅

### How people name the solution
"data removal service", "delete yourself from the internet", "remove yourself from people search sites", "opt out". They enter the paid category through skepticism: "is incogni legit", "is deleteme worth it", "is aura worth it" (autocomplete) ✅. Outside the comparison crowd, searches name the outcome, not the category: "stop spam calls for good", "remove my phone number from call lists" (autocomplete). On Reddit: "data removal service", "opt-out service", "scrub my info", "get my info off the internet" ✅.

### Category segments
1. Automated data-removal subscriptions (Incogni, OneRep, Optery, Privacy Bee, Malwarebytes Personal Data Remover). Incogni and Optery are now one group: Surfshark bought a controlling stake in Optery in September 2026 (surfshark.com/blog/surfshark-acquires-optery).
2. Human-assisted removal (DeleteMe, Kanary for high-risk people).
3. Identity-theft suites with removal inside (Aura, LifeLock / Norton, McAfee+, Coveron — removal via Incogni in higher tiers, coveron.com/pricing).
4. Privacy suites with removal + call screening (Cloaked, Control+).
5. Anti-scam device / browser protection without removal (Guardio).
6. Call blockers and caller ID (Robokiller, Truecaller, Hiya, Nomorobo, carrier tools, iOS).
7. Free public tools (Do Not Call Registry, California DROP, Google "Results about you", Have I Been Pwned).

### Trends (sourced)
- **Losses are rising, especially 60+.** FBI IC3 2025: complainants 60+ filed 201,266 complaints with **$7.748B** in losses (+59%), average loss $38,500 ✅ (ic3.gov 2025 report). FTC: reported fraud losses about **$16B in 2025, highest on record** ✅.
- **The phone is the expensive channel for older adults.** Median loss for 60+ when fraud started with a phone call: **$3,000**, vs $599 when it started on social media (FTC Protecting Older Consumers 2025–2026, report 19.10.2026, 2025 data) ✅. For 80+, phone calls remain the #1 contact method by losses ✅ (same report). Per person the phone costs most; in total, social media costs more, so write "per person".
- **Volume is huge and steady.** 52.5B US robocalls in 2025 (YouMail) ✅; Americans get **9.9 unwanted calls a week** (Hiya 2026, vendor survey) ✅; **95% of adults 50+** got a scam or illegal robocall in the past year, 39% daily or almost daily (AARP Research 2025) ✅.
- **AI voices are now mainstream fear.** 1 in 4 Americans got a deepfake voice call in 12 months (Hiya 2026) ✅; 84% of 50+ worry about AI-generated fake voices (AARP 2025) ✅.
- **Text scams and impersonation grow.** Government-imposter reports +40% in 2025, partly driven by overdue-toll texts (FTC alert, May 2026) ✅.
- **Free removal is arriving by law, state by state.** California DROP: one free request to 600+ registered brokers, live since 01.01.2026, brokers must process every 45 days from 01.08.2026; 500,000+ Californians registered (CalPrivacy, 25.08.2026) ✅. California residents only.
- **Independent tests are mixed.** Consumer Reports (2024): paid services removed 35% of found people-search profiles in 4 months vs ~70% for manual opt-outs ✅. PETS 2025 (peer-reviewed): 48.2% average in 30 days, best service 76.6% ✅. Skeptics quote these.
- **Phone-level blocking got better and free.** iOS 26 "Screen Unknown Callers" asks callers why they're calling before the phone rings ✅ (support.apple.com/111106). Carrier tools are free. Blocking is no longer a reason to pay — **the "why do they have my number" question is.**

### Substitutes
- **Don't answer unknown numbers** — the #1 self-remedy ("If it's important they will leave a message." — YouTube, 993 likes) ✅. Cost: about 8 in 10 say they ignored important calls or texts out of fear (Truecaller 2026 vendor survey: 80% in the headline, 82% in the text) ✅.
- **Block numbers / blocking apps / carrier filters** — 89% of spam-a registrants already tried ("Tried — calls still come" 56.5%, "Blocked a few numbers" 32.6%) **INTERNAL** ✅.
- **Do Not Call Registry** — 258.5M registrations, but FTC itself: "being on the Registry won't stop calls from scammers making illegal calls" ✅.
- **Manual opt-outs** — free, effective but slow: "I've put in a good several dozen hours manually removing myself…" (Bogleheads) ✅; BADBOOL list says you'll "need to opt out multiple times" ✅.
- **Change the number** — common family fix ("I'm thinking it's time to change her phone number and start over fresh." — AgingCare) ✅.
- **Identity suites** (Aura, LifeLock) bought instead of standalone removal.
- **California DROP** (CA only, free).
- **Do nothing** — see §5 "Substitutes & do nothing".

---

## 3. Audience map

One buyer and three layers around him. **Persona 1 is the buyer**: the money comes from spam-call ads. Persona 2 ("already burned") and Persona 3 ("calm checker") are states of mind that P1 buyers carry, not separate people. Persona 4 is moved to tests: it has no payers.

How to read this section:
- Numbers have a date. Quiz answers of payers exist only for 12–29.09.2026 (70–87 payers). The CP book has 307 purchases on 05.11.2026. The product base had 397 payers on 06.10.2026. There is no person-level export, so the share of money per persona is an estimate, not a fact [outputs/dossier-audit-2026-11-05/audience.md:46].
- Every quote says who speaks: **paying customer, after purchase** (our buyers; words from the account research of 06.10.2026) · **quiz registrant** · **market (stranger, not our customer)**. Market quotes are real and checked against their pages, but they are other people's words [outputs/dossier-audit-2026-11-05/quotes.md:7].
- Ages below are facts about our buyers. **Ad copy never mentions the viewer's age** and never says "seniors": ads addressed to "seniors" cost $499 per payment vs $174 for general videos [outputs/research-dossier-2026-10-02/raw/internal.md:192].
- Cells of the transformation maps are our wording, not customer quotes.
- Promises follow the promise table (PR01–PR24). In short: removal **requests**, US only; "we keep checking" with no number; never a promise that the calls end (PR05).

| Persona | Direction it buys through | Proof in money (CP book 05.11) |
|---|---|---|
| P1 | Spam calls (SP) | 237 of 307 purchases come from concepts that send to spam-call quizzes; all 5 concepts with Result 2+ are SP [outputs/dossier-v2-2026-11-06/parts/calc_sold.py] |
| P2, P3 | Inside the spam quiz; direct quizzes are weak | Scam calls & texts (SC) $797 → 2 purchases; Data brokers (DB) $1,437 → 2 [outputs/dossier-v2-2026-11-06/parts/calc_sold.py] |
| P4 | none | "My parents": 3 of 1,137 registrants in spam quizzes, 0 payers [outputs/dossier-audit-2026-11-05/audience.md:89] |

Fake sites (FS) and Identity (ID) have no persona and no data: FS $733 → 3 purchases, ID $153 → 0 [outputs/dossier-v2-2026-11-06/parts/calc_sold.py].

### Persona 1 — "The Worn-Down Phone Owner" (core buyer)

- **Who they are:** Our buyer. Median age 71 among payers with a known birth year (294 of 397); 57% are over 70 and 86% over 60 [Notion LK 06.10 §1; shares computed from its age table]. In Meta, people 65+ brought 78.9% of purchases on 76.2% of spend (12–29.09) [outputs/dossier-audit-2026-11-05/audience.md:63]. Men buy cheaper: men 65+ 50 purchases on $6,197 ($124 each) vs women 65+ 38 on $7,129 ($188) [outputs/research-dossier-2026-10-02/raw/internal.md:87-88]. Buys for themselves: "Just me" 88.6% of payers [outputs/research-dossier-2026-10-02/raw/internal.md:252]. Same phone number 10+ years: 41.4% of payers [outputs/research-dossier-2026-10-02/raw/internal.md:239]. On a phone, inside Facebook: 65% open the account from a phone (Android more than iPhone), 48% of first account visits come from the Facebook in-app browser [Notion LK 06.10 §1]. Buys on the spot: 110 of 113 paid the day they registered [outputs/research-dossier-2026-10-02/raw/internal.md:177]. Not at home with tech words: "data broker" means nothing to them [Notion personas 14.08 §6].
- **Main goal:** In their own words: make the calls stop, and have someone else do the work ("Do everything for me": 60.0% of payers vs 51.5% of registrants) [outputs/research-dossier-2026-10-02/raw/internal.md:263]. This is their wish, not our promise: an ad may say we send removal requests for them (PR02, US only) and that this means fewer ways to reach them (PR05, a feeling, not a result).
- **What they think they bought:** A call blocker. Payers "bought it so the calls would stop", and some are sure they bought a blocker ("Block all spam calls and unknown numbers") [Notion LK 06.10 Summary, §4.1]. About 70% of payers with a known quiz came through spam quizzes, and those quizzes set the expectation "we'll stop spam calls" [Notion LK 06.10 §1]. **What it really is:** removal requests to sites that sell their number, sent as their authorized agent, US only (PR02); this lowers calls slowly and not to zero [Notion LK 06.10 §4.1]; plus a free check of their email against known breaches (PR01) and alerts on new breaches (PR17). Neither the quiz nor the account explains this gap today [Notion LK 06.10 §4.1].
- **Pains our payers tell us after purchase:** the calls did not stop: 26 of 64 people who wrote to the assistant ask about calls, numbers or the phone, and 13 of 22 unhappy survey comments are about spam calls; cancellations say the same [Notion LK 06.10 §4.1] · "it keeps asking for money": three separate complaints, two more about a double charge [Notion LK 06.10 §4.4] · they paid for a spouse or a second number and cannot add it: 0 of 36 did [Notion LK 06.10 §3, §4.2] · "is it even working?" [Notion LK 06.10 §4.3].
- **Pains:**
  - *Functional:* calls every day. Payers' first answer in the main spam quiz: "The calls just won't stop" 50.0% (78 payers, 12–29.09) [outputs/dossier-audit-2026-11-05/audience.md:50]. Blocking failed: 91% of payers tried it ("Tried — calls still come" 55.7%, "Blocked a few numbers" 35.7%) [outputs/research-dossier-2026-10-02/raw/internal.md:250-251]; 8 of 9 payers of the short spam quiz got the same call again from a new number [outputs/research-dossier-2026-10-02/raw/internal.md:307]. The buyer is the middle, not the loudest: "A few" calls this week pays 14.6% vs 5.7% for "10+" (all spam-a campaigns) [outputs/dossier-audit-2026-11-05/audience.md:158].
  - *Emotional:* tired, angry, dread at every ring; scared to miss a real call and scared to pick up a fake one. Older payers care most that "someone is handling it": 67% of payers 70+ say they are happy vs 52% under 70 [Notion LK 06.10 §5].
  - *Social:* misses real calls from the doctor, pharmacy, family; family tells them not to pick up.
  - *Financial:* the main fear is losing money [Notion personas 14.08 §1]. Every extra charge after the first one reads as a trick: "IT SEEMS THAT EVERY REQUEST WANTS MORE MONEY" (paying customer, after purchase) [Notion LK 06.10 §4.4].
- **Triggers:** a day with a burst of calls; a blocked number calling back from a new number; a call that knows their name; fake "Medicare" calls during Open Enrollment (Oct 15–Dec 7; the topic is live until Dec 7, 2026) [outputs/research-dossier-2026-10-02/DOSSIER.md:336]; a near-miss scam, theirs or a friend's; a breach letter; ⚠️ a recent move or new job (strong in July's 13 payers, not checked since) [outputs/research-dossier-2026-10-02/raw/internal.md:143; outputs/dossier-audit-2026-11-05/audience.md:174]; our ad in Reels at the moment of irritation.
- **Current solutions:** not answering, blocking (91% of payers tried), Do Not Call, the carrier's spam filter, yelling at callers, changing the number.
- **What annoys them about current solutions:** the same pitch comes back from a new number; filters miss spoofed calls and sometimes block the doctor; Do Not Call does not stop scammers ("That do not call list is total BS" — market, YouTube) [outputs/research-dossier-2026-10-02/raw/market.md:138]; apps start free and then charge ("" Get an app" 100% of the time, you have to pay for the app." — market, YouTube, 73 likes) [outputs/research-dossier-2026-10-02/raw/market.md:248].
- **Barriers:** "Is this another scam?"; fixed income; fear of a trial that turns into a yearly charge; a second payment after the first looks like fraud to them [Notion LK 06.10 §4.4]; hard to come back: 98 payers only ever entered the account from the Facebook browser, 31 used "forgot password" [Notion LK 06.10 §1].
- **On screen vs buyer:** the person on screen does not have to be the buyer's age. The top seller PP_036_v3 shows a young woman [outputs/research-dossier-2026-10-02/raw/internal.md:432]; PP_51-1 shows a woman 55+ (28 purchases); PP_73-6 a man about 40 (8 purchases) [outputs/dossier-audit-2026-11-05/audience.md:162]. Actor age is not tagged and was never tested ❓. Factory hero cards are mostly women (51 of 71) while men buy cheaper [outputs/dossier-audit-2026-11-05/audience.md:160].
- **Voice of Customer:**
  - "I’m still getting 6-8 spam messages on my phone per day. Can you do something about it?" — paying customer, after purchase; assistant chat, before 06.10.2026; a week later the same person wrote "I like to cancel" [Notion LK 06.10 §4.1]
  - "Block all spam calls and unknown numbers" — paying customer, after purchase; what they expected the product to do; before 06.10.2026 [Notion LK 06.10 §4.1]
  - "how will I know my spam call are being blocked?" — paying customer, after purchase; assistant chat, before 06.10.2026 [Notion LK 06.10 §4.1]
  - "Is it working. Will the calls and email quit" — paying customer, after purchase; assistant chat, before 06.10.2026 [Notion LK 06.10 §4.3]
  - "It doesn’t delete my number automatically I’m having to do it myself." — paying customer, after purchase; account survey, before 06.10.2026 [Notion LK 06.10 §4.1]
  - "We get 8 to 15 spam phone calls Monday through Friday!" — market (stranger, not our customer), likely older; AARP community [outputs/research-dossier-2026-10-02/DOSSIER.md:166]
  - "They start calling me early in the morning. I wake to scam callers 😡 Every morning My question is how do I make them stop?" — market (stranger, not our customer), likely older; YouTube [outputs/research-dossier-2026-10-02/DOSSIER.md:167]
  - "I got between 8 and 15 calls each day mostly Medicare sales." — market (stranger, not our customer), likely older; Incogni review 1★, 04.02.2026 [outputs/research-dossier-2026-10-02/DOSSIER.md:168]
  - "I've tried cussing them out… I've even gone so far as to buy a air horn" — market (stranger, not our customer), likely older; AARP community, 03.10.2025 [outputs/research-dossier-2026-10-02/DOSSIER.md:169]
  - "Blocking doesn't help, after blocking Im getting 10 times more calls and messages" — market (stranger, not our customer), age not visible; YouTube [outputs/research-dossier-2026-10-02/DOSSIER.md:171]
  - "Being older and having to endure doc appointments and testing and such - just can't take a chance on missing one of the important calls." — market (stranger, not our customer), says they are older; r/iphone, 04.09.2026 [outputs/research-dossier-2026-10-02/DOSSIER.md:177]
  - "If you're not in my contact list, I don't pick up and I'm 73" — market (stranger, not our customer), says 73; r/Scams, 25.09.2025 [outputs/research-dossier-2026-10-02/DOSSIER.md:178]

**Transformation map — P1**

| | BEFORE | AFTER (honest version) |
|---|---|---|
| What they do | Screen every ring, block, delete voicemails, let real calls go to voicemail | Answered a few questions once; removal requests go out for them to sites that sell their number (US only), and the sites are checked again over time |
| How they feel | Hunted, irritated, a little ashamed of being "on every list" | Less alone with it; "someone is handling it" |
| What they say | "Where do they even get my number?" | "My number was on sites that sell it, and removal requests went out." |
| Their day | Morning starts with "Potential Spam"; lunch interrupted; dread when the doctor's office should call | Calls still come, but they know removal requests are out for them and they do not have to do it themselves |
| To friends | "Don't bother calling, I don't pick up." | "My number was on sites that sell it. Someone sends the removal requests for me now." |

Do not turn the AFTER column into a promise of a silent phone (PR05): that expectation is exactly what makes payers complain and cancel [Notion LK 06.10 §4.1, §5].

**Situational moments — P1**
1. 6:30–8:00 a.m.: the first fake "Medicare" or "car warranty" call wakes them (more of these until Dec 7).
2. Lunch or dinner: three calls in a row, all "Potential Spam".
3. Waiting for the doctor, pharmacy or lab to call and seeing "Unknown": picking up is scary, not picking up is scary too.
4. They block a number, and an hour later the same pitch comes from a new number (8 of 9 short-quiz payers lived this) [outputs/research-dossier-2026-10-02/raw/internal.md:307].
5. Scrolling a long list of blocked numbers and asking where they even got the number (65.7% of payers answer "Someone sold it") [outputs/research-dossier-2026-10-02/raw/internal.md:244].
6. A grandchild tells them to stop answering those calls (our scene, not a quote; men buy cheaper, so a grandfather works too).
7. ⚠️ The hour after renewing a driver's license online or applying for a mortgage, when new calls start ("I've received 9 spam calls in the one hour since sharing my number." — market, r/mildlyinfuriating) [outputs/research-dossier-2026-10-02/DOSSIER.md:196]; the move/new-job link to buying is unconfirmed [outputs/dossier-audit-2026-11-05/audience.md:174].

### Persona 2 — "The Scam-Shaken" (a layer on Persona 1: "already burned")

- **Who they are:** Not a separate buyer: a state many P1 buyers carry. 60.0% of spam-quiz payers say they or someone close was scammed by a call, and so do 58.3% of registrants; the answer does not change who pays (registration to payment: "No" 8.1%, "Almost" 8.0%, "Yes" 8.3%) [outputs/research-dossier-2026-10-02/raw/internal.md:257-259]. A direct "I've already been scammed" quiz gave 50 registrations and 2 payments in the month to 23.09.2026 [outputs/research-dossier-2026-10-02/raw/internal.md:609]. The Scam calls & texts (SC) direction has 4 concepts, $797 and 2 purchases in the CP book on 05.11 [outputs/dossier-v2-2026-11-06/parts/calc_sold.py]. ⚠️ Sub-segment hypothesis: men 50–70 living alone; a romance-scam story ad with the hero "Mark, 51, divorced" made 3 purchases (tiny sample); who bought is unknown [outputs/research-dossier-2026-10-02/raw/internal.md:495-503]. Use this layer as a line inside a spam-call ad ("the caller knew my name"), not as its own audience.
- **Main goal:** not be fooled again; take away what made the scam convincing (their name, street, relatives).
- **Pains:**
  - *Functional:* scammers knew their name, address, bank or grandkids' names; they can't tell real from fake anymore.
  - *Emotional:* shame, fear, anger; "they play on your emotions".
  - *Social:* fear that family will think they're losing it.
  - *Financial:* money lost or almost lost; details in breaches.
- **Triggers:** the scam or near-miss itself; a call that used their name or a relative's name; a "your data was exposed" letter; a fake call from a bank "fraud department"; a toll or package text; a friend's story.
- **Current solutions:** a credit freeze, a code word with family, going to the bank branch, changing passwords, identity-theft suites.
- **What annoys them:** tools that cost more after sign-up; fear that the protection is itself a scam; "What good is it to find out if your SS number was stolen? … Can you steal it back?" (market, YouTube, 32 likes) [outputs/research-dossier-2026-10-02/DOSSIER.md:212].
- **Barriers:** distrust of any online offer; shame about admitting they were fooled; "I just have been scammed one time to many !!!" (market, Control+ App Store review 4★, 19.08.2026) [outputs/research-dossier-2026-10-02/DOSSIER.md:213].
- **Evidence base:** one quiz question plus public quotes. No quote from our own paying customers is about a scam they lived through. The quote "Please be kind. I know it was foolish." is removed: its author is a man in his early thirties [outputs/dossier-audit-2026-11-05/quotes.md:171].
- **Voice of Customer:**
  - "I am an 82 yr old grandmother had this experience 2 days ago thank God they did not get the money but it has left me and my husband emotionally Traumatized." — market (stranger, not our customer), says 82; YouTube, 60 Minutes [outputs/research-dossier-2026-10-02/DOSSIER.md:215]
  - "Being an older person, my awareness of different people who call, email or text may be smooth enough I would not catch on it is a scam." — market (stranger, not our customer), says they are older; Incogni review 5★, 28.09.2026 [outputs/research-dossier-2026-10-02/DOSSIER.md:218]
  - "It seems that everything is a scam these days and I do mean everything. Any extra protection is a comfort." — market (stranger, not our customer), says they are older; LifeLock review 5★, 17.07.2025 [outputs/research-dossier-2026-10-02/DOSSIER.md:219]
  - "How did they know my car and my phone number which I recently changed?" — market (stranger, not our customer), age not visible; YouTube [outputs/research-dossier-2026-10-02/DOSSIER.md:217]
  - "I have experienced several scams in last four months that has caused major anxiety for me." — market (stranger, not our customer), age not visible; McAfee review 5★, 13.04.2026 [outputs/research-dossier-2026-10-02/DOSSIER.md:220]
  - "I'm terrified of being scammed because it's happened to us before." — market (stranger, not our customer), age not visible; r/Scams, 30.04.2025 [outputs/research-dossier-2026-10-02/DOSSIER.md:222]
  - "$5,000 later and a phone call from her granddaughter saying she was at school the whole time, it was too late; she felt like an idiot." — market (stranger, not our customer), a relative telling about an older person; YouTube [outputs/research-dossier-2026-10-02/DOSSIER.md:216]

**Transformation map — P2**

| | BEFORE | AFTER |
|---|---|---|
| What they do | Second-guess every call and text; tell family they're fine | Know which of their details were public, and removal requests are running for them (US only) |
| How they feel | Ashamed, jumpy, "they know everything about me" | "It wasn't me, my info was public"; more in control |
| What they say | "I can't believe I almost fell for it." | "They knew my street because it was listed. I asked for it to come down." |
| Their day | Avoids answering, checks the bank app twice a day | Still careful; recognises the script and hangs up |
| To friends | Says nothing (shame) | "If it can happen to me, it can happen to anyone. Check what's out there about you." |

**Situational moments — P2**
1. Opening a "your data was exposed" letter.
2. A caller uses their name or a relative's name.
3. A toll or package text, "and I don't even drive" (market, YouTube) [outputs/research-dossier-2026-10-02/DOSSIER.md:241].
4. A fake call from the bank's "fraud department".
5. The first hour after a near-miss call, the phone still in their hand (needs an object in frame to work as a scene) [outputs/dossier-audit-2026-11-05/audience.md:115].

### Persona 3 — "The Exposure Checker" (⚠️ hypothesis: a calm state of mind inside the spam audience, not a separate buyer)

- **Who they are:** A calmer P1: few calls so far, wants to look before acting. The evidence is one quiz answer inside the spam quiz: "Just checking how exposed I am" paid 11.6% vs 7.2% for "The calls just won't stop" (main spam quiz, 5_WEB, 12–29.09) [outputs/research-dossier-2026-10-02/raw/internal.md:228-231]; on all spam-a campaigns 10.0% vs 6.7%, and the chance that this is noise is about 8% [outputs/dossier-audit-2026-11-05/audience.md:141]. Nearby calm answers also pay more: "A few" calls 14.6% vs 5.7% for "10+", "Daily summary" 9.8% vs 7.0% for "Instantly", "Soon" 10.5% vs 7.5% for "ASAP" [outputs/dossier-audit-2026-11-05/audience.md:158]. Whether these are the same people is unknown: there is no person-level export [outputs/dossier-audit-2026-11-05/audience.md:200]. They came from spam-call ads, not from "check yourself" ads. Their age, device and habits are unknown: the old portrait (age band, desktop, comparison tabs, weekend admin time) had no source and is removed [outputs/dossier-audit-2026-11-05/audience.md:143].
- **Main goal:** see what is out there before deciding, without pressure.
- **Pains:**
  - *Functional:* doesn't know what is exposed or where; doing opt-outs by hand never ends.
  - *Emotional:* uneasy, skeptical, tired of being sold to.
  - *Social:* worry that a spouse is listed on the same sites.
  - *Financial:* wary of subscriptions, yearly prepay and renewal jumps.
- **Triggers:** our spam-call ad on a calm day; a breach letter; seeing their own listing. Direct "check yourself" ads do not sell: the data-broker quiz got 30 registrations and 0 payments (12–29.09) [outputs/research-dossier-2026-10-02/raw/internal.md:604]; "Google yourself" PP_28-1 went from $725 → 5 in the test to $1,100 → 0 on scale [outputs/research-dossier-2026-10-02/raw/internal.md:606]; "check yourself" openings in `_WEB` campaigns $614 → 1 [outputs/dossier-audit-2026-11-05/sales.md:130]; Notion in July: "curious without a symptom" 0 payers [Notion personas 14.08 §4].
- **Current solutions:** manual opt-outs, free scans from competitors, Google's own removal tool, a competitor subscription.
- **What annoys them:** no proof that anything changed; reports that say "clean" when they are not; yearly billing shown as a monthly price.
- **Barriers:** "They ARE the data broker." (market, YouTube, 577 likes) [outputs/research-dossier-2026-10-02/DOSSIER.md:257]; "what happens when I cancel?"; cheaper competitors.
- **Evidence base:** one quiz answer and nearby answers. All quotes below are market voices from savvy forums and review sites; none of the authors states an age [outputs/dossier-audit-2026-11-05/quotes.md:138]. We have no words from payers who answered "Just checking". Two UK quotes from the old version are removed.
- **Voice of Customer:**
  - "And how do you verify these brokers actually remove your information? That's my main issue with services like this." — market (stranger, not our customer), age not visible; YouTube, 386 likes [outputs/research-dossier-2026-10-02/DOSSIER.md:259]
  - "The very first thing I thought when seeing ads for those companies was 'and what happens when you cancel your service?'" — market (stranger, not our customer), age not visible; YouTube, 3.5K likes [outputs/research-dossier-2026-10-02/DOSSIER.md:260]
  - "I will throw money at this annoyance if there's a reputable company that will take care of all of them for me, so I don't have to check it myself every few months as new ones pop up." — market (stranger, not our customer), age not visible; Ask MetaFilter, 2020 [outputs/research-dossier-2026-10-02/DOSSIER.md:261]
  - "This is an eye opener .i would never have dreamed I was so vulnerable" — market (stranger, not our customer), age not visible; Control+ App Store review 5★, 03.08.2026 [outputs/research-dossier-2026-10-02/DOSSIER.md:263]
  - "I recently searched my name and was honestly shocked at how many people finder and data broker sites had my full profile, age, previous addresses, phone numbers, relatives, the whole thing." — market (stranger, not our customer), age not visible; r/privacy, 02.03.2026 [outputs/research-dossier-2026-10-02/DOSSIER.md:265]
  - "These services that require a monthly subscription also feel like a scam. Like paying the mafia to protect me from the mafia." — market (stranger, not our customer), age not visible; r/Scams, 02.12.2025 [outputs/research-dossier-2026-10-02/DOSSIER.md:266]

**Transformation map — P3**

| | BEFORE | AFTER |
|---|---|---|
| What they do | Takes the quiz "just to see", doesn't commit | Has a real result for their own email and removal requests sent for them (US only) |
| How they feel | Uneasy, skeptical, "everyone's selling me something" | Informed; trusts what they can see for themselves |
| What they say | "Is this legit?" | "They showed me what they found before I paid." |
| Their day | Reads a breach letter or a news story and worries for a minute | Gets an email if their email shows up in a new breach, instead of checking |
| To friends | "They're all scams." | "I saw what they found, and they keep checking." |

**Situational moments — P3**
1. Reading a breach notification email.
2. Searching their own name and finding their home address on a people-search site (⚠️ the free check does not do this: it checks email only, PR01).
3. A quiet day with only a couple of calls; they see our spam-call ad and think "let me just see".
4. The quiz asks how many calls they got this week, and the honest answer is "A few" (the best-paying answer) [outputs/dossier-audit-2026-11-05/audience.md:158].
5. A renewal email from another privacy service arrives.

### Persona 4 — "The Adult Child Guardian" ⚠️ hypothesis (moved to tests; not for production)

- **Who they are:** 40–60, worried about a parent 70+. **Not a buyer today:** in spam quizzes 3 of 1,137 registrants picked "My parents" and 0 paid; "The whole family" also 0 payers [outputs/dossier-audit-2026-11-05/audience.md:89]. By age, people under 60 are at most 14% of payers (40 of 294 with a known birth year) [Notion LK 06.10 §1]. Notion: 1 of 13 bought for family, "do not build creatives on this without a test" [Notion personas 14.08 §5]. Of 36 payers on 2- or 5-person plans, 0 added a second person [Notion LK 06.10 §3]. The need is real in public data: about 16% of FTC reports for people 80+ are filed by someone else [outputs/research-dossier-2026-10-02/DOSSIER.md:289]. Status: one test with a 1–2 person offer, and only after a second person can really be added; no new hero cards for this persona until then [outputs/dossier-audit-2026-11-05/audience.md:187].
- **Main goal:** stop the parent being targeted without taking away their independence.
- **Pains:**
  - *Functional:* the parent answers every call.
  - *Emotional:* guilt, worry, frustration that the parent won't listen.
  - *Social:* feeling powerless; the parent trusts strangers more than their own children.
  - *Financial:* money lost or at risk; paying for the wrong fixes.
- **Triggers:** the parent's near-miss or loss; a visit where the phone rings all day; power-of-attorney paperwork.
- **Current solutions:** code words, changing the parent's number, a blocking app on the parent's phone, talking to them.
- **What annoys them about current solutions:** the parent keeps answering; filters cut off hospitals ("I decided to keep it off after a hospital was getting blocked with a call about my mom." — market, an adult child, r/iphone, 29.07.2026) [outputs/research-dossier-2026-10-02/DOSSIER.md:294].
- **Barriers:** the parent's dignity and fear of change ("Can't ditch the number because she's had it since 1985." — market, an adult child, r/AgingParents) [outputs/research-dossier-2026-10-02/DOSSIER.md:295]; the "whole family" answer preselects the 5-person plan [outputs/research-dossier-2026-10-02/raw/internal.md:186].
- **Voice of Customer:**
  - "I have to keep after my elderly mother that if she doesn't recognize a number on the caller ID-- DONT PICK UP." — market (stranger, not our customer), an adult child about a parent; YouTube [outputs/research-dossier-2026-10-02/DOSSIER.md:298]
  - "She still answers every phone call she gets and it is usually just another scammer asking for her credit card…" — market (stranger, not our customer), an adult child about a parent; AgingCare [outputs/research-dossier-2026-10-02/DOSSIER.md:299]
  - "My mother is in her late 80s and has lived in the same house for sixty-three years. She has had the same phone number for almost that long. She receives endless scam calls all day long." — market (stranger, not our customer), an adult child about a parent; r/AgingParents, 20.05.2026 [outputs/research-dossier-2026-10-02/DOSSIER.md:303]
  - "I'd love to do it for my parents who seem to be endlessly harassed (elderly)." — market (stranger, not our customer), an adult child about parents; r/privacy, 24.08.2026 [outputs/research-dossier-2026-10-02/DOSSIER.md:304]
  - "This happened to both my folks! We have a password setup - no password, no cashword!" — market (stranger, not our customer), an adult child about parents; YouTube [outputs/research-dossier-2026-10-02/DOSSIER.md:302]

**Transformation map — P4** ⚠️ hypothesis persona: untested, not for generation at scale.

| | BEFORE | AFTER (untested) |
|---|---|---|
| What they do | Nag "don't pick up", change Mom's number, worry at every call | Sit with Mom once and run the free check of her email; removal requests for her go out (US only). Adding a second person is not proven to work yet (0 of 36) |
| How they feel | Guilty, powerless, "she trusts strangers more than me" | Relieved that something is being done without taking over |
| What they say | "Mom, hang up — it's a scam!" | "We asked the sites that sell her details to take them down, and she still runs her own life." |
| Their day | Calls Mom and hears about another fake call | Less checking in about calls |
| To friends | "My mom's phone never stops." | "Check what's out there about your parents." |

**Situational moments — P4**
1. A call with Mom where she mentions another fake "Medicare" call.
2. A holiday dinner at the parent's house with the phone ringing through the meal (also works for P1).
3. Right after a parent's near-miss ("My dad called me this morning saying his bank account had been compromised…" — market, r/AgingParents) [outputs/research-dossier-2026-10-02/DOSSIER.md:310].
4. Handling a parent's accounts with power of attorney, when the calls start coming to them too [outputs/research-dossier-2026-10-02/DOSSIER.md:311].
5. After a news story about a fake "grandchild in trouble" call.

## 4. Trigger-to-purchase journey

- **Triggers ("last straw"):**
  - a flood of calls in one day ("I had 24 calls on Tuesday." — YouTube ✅);
  - a call that knew their name, street or bank;
  - a near-miss or actual loss (self, spouse, parent, friend);
  - a breach letter or news (Pentagon DMDC SSN breach, 30.09.2026 ✅; history: past news, an example, not a live trigger);
  - a move, house purchase or job change ("After going through the process of buying a house, my robo calls went up to 12-15 PER DAY" — Nomorobo review ✅);
  - sharing the number with a DMV, lender or car dealer ("I renewed my Driver's License online today, which required providing my phone number. I've received 9 spam calls in the one hour since sharing my number." — r/mildlyinfuriating, s=826 ✅);
  - seeing an ad at the moment of irritation (Reels).
- **Seasonal / calendar triggers:** Medicare Open Enrollment **Oct 15–Dec 7** (FTC: health-insurance scams "pick up during Open Enrollment" ✅); holiday package-delivery texts (late Nov–Dec ⚠️); tax season IRS impersonation (Jan–Apr 15, IRS "Dirty Dozen" 2026 ✅); Valentine's / romance (early Feb); breach news cycles (ad hoc).
- **First action:** for our buyers it's mostly **an ad in the feed**, not a search — 110 of 113 payers paid on the day they registered (**INTERNAL** ✅): this is an impulse-with-relief purchase. Searchers start on Google ("why am I getting so many spam calls"), YouTube how-tos, AARP articles, or ask family.
- **Typical searches:** "why am I getting so many spam calls", "how did scammers get my phone number", "remove my phone number from call lists", "remove my address from the internet", "stop scam calls for free", "is incogni legit", "is deleteme worth it" ✅ (autocomplete).
- **How they compare:** does it stop the calls (#1 question), price and how it's billed (monthly vs annual), whether it's a scam itself, proof it works, ease (no app, no captcha), human support, cancellation. Editors compare broker counts, automation vs human, re-scan cadence, proof/reporting, price, ownership conflicts ✅ (PCMag, CR, Security.org).
- **Enough proof:** a real result for their own data; a clear "what you pay today / then"; a refund; a real company that won't call them; a peer who looks like them; for P3 — third-party evidence and visible per-site proof.
- **Decision moment:** the reveal screen with their own breach list + "do everything for me". Registrants with 1+ breaches pay about twice as often as 0-breach registrants (7.0–10.5% vs 4.1–5.3%, correlation) **INTERNAL** ✅.
- **Last-minute drop-off:** checkout → payment attempt is only **18–26%** **INTERNAL** ✅ — the biggest hole after the quiz. Likely reasons (⚠️ hypotheses, no Stripe events to confirm): price shown only after giving email ("maybe try telling me BEFORE i put all my information in" ✅); the per-week price vs the actual charge; the renewal jump ($29.99 → $49.99); fear it's a scam; FB in-app browser friction (36 of 38 iOS payments went through it); "free scan" fatigue ("Why not call it for what it is? 'Create 100% Free Account'?" — r/privacy ✅).
- **Cancel / refund reasons (category, reviews):** "still getting the calls" (#1, 433 keyword hits in 3,996 low-star reviews); billing traps / annual prepay (297); more spam after signing up (170); no human support (114); confusion / bought by mistake (113); refund window shorter than results ("The website says to give it 30 to 45 days but they only offer a refund after 30 days." — Incogni review ✅).

---

## 5. Competitor landscape

Snapshot 02.10.2026. Active US Meta ads: Cloaked 3,208 · Guardio 1,539 (+542 on 9 unbranded "news" pages) · LifeLock 170 · Norton 80 · Aura 79 · DeleteMe 46 · Incogni 37 · Privacy Bee 35 · McAfee 31 · Onyx 27 · Control+ 1 · Truecaller 0 in US · Optery / Robokiller not found on Meta US ✅ (Meta Ad Library via project monitor + MCP, `ads.md`). **Correction 05.11:** OneRep was on Meta US already on 02.10 (23 branded + 21 unbranded ads); Coveron, OfficerPrivacy and Serus were missed by the 02.10 snapshot. **Update 05.11:** Cloaked 2,664 · Guardio 2,137 · Aura 101 · Norton 91 · LifeLock 85 · Coveron 71 · CallApp 63 · McAfee 42 · DeleteMe 35 · OneRep 12 + 28 unbranded · Control+ 23 · Privacy Bee 23 · Onyx 22 · Sync.me 16 · Incogni 14 (`competitors/data/monitor.sqlite`, `page_counts`).

### Direct competitors

**Guardio — the volume king of scam stories (no data removal)**
- *Targets / self-description:* everyone online; "Protect everything you do and own online"; scams made smarter by AI.
- *Main promise:* "Scammers use AI to turn your public data into targeted attacks. Guardio predicts, detects, and blocks them before they can reach you." ✅
- *Mechanism:* browser extension + email/SMS phishing filter + leak alerts. Plans list **no broker removal** ✅.
- *Price:* free tier; Individual $18.99/mo or $143.88/yr (raised from $14.99 / $119.88 since 22.09; checked from a non-US IP, verify) ✅.
- *Strengths:* first-person scam stories older people relate to; quiz with an "exposure score"; huge reach. 5★ language: "As a senior citizen, I don't have the time or knowledge to weed out every cyber threat. Guardio does it for me." ✅
- *Weaknesses:* trial-to-annual billing complaints ("I am 72 year old retired veteran and this charged my account for a year subscription when it was only to be 6 day trial ." ✅); score shown even without a scan; doesn't remove the data scammers use.
- *Where vulnerable:* "Guardio blocks the link; we also ask the sites that list you to take it down." We go after the cause, not just the symptom (our app layers are not in stores yet — PR06).
- *How they advertise:* #1 ad every day 24.09–02.10 is a selfie video, "Here's why you should never block your spam calls." (ID 1040456075347458) ✅; romance / daughter / grandparent advertorials ("The day my daughter messaged me twice was the day my trust in the internet cracked." — #1 on its page, 156 days) ✅; "WOMEN AGED 55+" cards; "Click to Read 👉" headline on 259 creatives. Funnel: video/advertorial → `guard.io/n/quiz` → phone → score → plans.

**Cloaked — owns "spam calls ← your number is sold" on Meta**
- *Targets:* US/Canada adults sick of spam; "Put an end to spam." (buy LP) ✅
- *Mechanism:* phone scan with SMS code → removal from broker databases + Call Guard screening + masked numbers/emails + $1M insurance.
- *Price:* $14.99/mo or $119.99/yr; checkout countdown that resets on reload ✅.
- *Strengths:* actually screens calls; bundle value; 150-day #1 ad: "Data brokers may be selling your personal information to scammers and robocallers. Run a free privacy scan…" (ID 1862881711058129) ✅.
- *Weaknesses:* Trustpilot 3.7; feature sprawl; SMS-code friction; Call Guard blocks family ("My husband was calling me (and yes, he's in my contacts) it kept blocking him and he couldn't leave a voicemail. I am way too old for this Crap 💩" ✅); "After just putting in my number. About 15 minutes later I was getting Spam calls." ✅
- *Where vulnerable:* simplicity, no SMS code, consistent honest numbers. ⚠️ Our homepage also describes phone-level layers, but there is no app in stores yet (PR06) — compete on clarity for 65+, not on feature count.
- *How they advertise:* podcast-mic talking heads, "Spam Likely" call-log stacks, grandma pranks, "THE LONGER YOU'VE KEPT YOUR NUMBER, THE WORSE IT IS." (🏆) ✅, a new SSN / credit-card line since 23.09.

**Incogni — the volume leader in removal, cheapest mainstream price**
- *Targets:* everyone; AARP partner page: "The more scammers know about you, the easier it is to rob you" ✅.
- *Mechanism:* automated requests to 420+ brokers, re-sent every 60/90 days (per reviews; the site itself says "regularly"); Deloitte-assessed process ✅.
- *Price:* $7.99/mo billed $95.88/yr; AARPDEAL −60% first year ($76.70); 30-day refund ✅.
- *Strengths:* price, third-party verification, creator engine, anti-blocking narrative ("Blocking doesn't fix this. Removing your data does.") ✅.
- *Weaknesses:* sponsor fatigue ("yet another instance to reinforce why you shouldn't trust youtube sponsors" — 26K likes ✅); annual billing shown as monthly; 30-day refund vs 30–90-day results; no before/after proof.
- *Where vulnerable:* no annual push; plain proof; no sponsored-YouTuber baggage. (A re-check cadence comparison waits until our own cadence is confirmed — PR03.)
- *How they advertise:* discount statics, "Your home address is on 47 websites you've never heard of." (#1) ✅; "Don't just trust. Verify." (since 29.09) ✅ — they are moving to proof.

**DeleteMe — the incumbent, human-assisted**
- *Promise:* "Your Personal Data is Yours Again with DeleteMe." ✅; experts remove listings all year; quarterly reports.
- *Price:* annual / 2-year only — $129/yr; creator codes; "100% Satisfaction Guarantee" ✅.
- *Strengths:* since 2011, press, human help; couples plan by default.
- *Weaknesses:* no monthly plan, quarterly cadence (a free scan does exist: `joindeleteme.com/scan`, name, city, state, age, email — seen 05.11, start date unknown; the 02.10 "no free scan" was wrong); "they basically responded saying 'too bad. we can't guarantee a reduction in spam calls'… so I asked them what exactly I was paying for" ✅.
- *Where vulnerable:* short commitment; honest scope. Their free scan searches broker sites; ours checks only email breaches (say so, never imply more).
- *How they advertise:* creator whitelisting with codes ("#ad I audited 14 subscriptions and cancelled 11…") ✅.

**Aura — identity suite that sells hardest to 60+ on Meta**
- *Promise:* "All-in-one protection for your identity, credit & finances"; removal from 425+ brokers inside ✅.
- *Price:* $12/mo annual; Meta LPs $5/mo or $35.99/yr; 14-day trial; 60-day refund on annual ✅.
- *Strengths:* insurance + credit + removal in one; phone support; heavy 60+ creative ("WHO SCAMMERS ROB MOST? ADULTS 60+") ✅.
- *Weaknesses:* BBB 1.14/5 with 197 complaints in 3 years ✅; renewal hikes ("I got an email that my membership renewal would be $199. It was $108 a year." ✅); spam-call protection is a paid add-on ✅.
- *Where vulnerable:* one simple job, a clear price, no add-on surprise.
- *How they advertise:* 79 active US ads (up from 49 in 8 days); price in 40 of 77 openers ("$5/mo"); #1 is a creator broker-removal video running 155 days; new "ADULTS 60+" statistic statics ✅.

**OneRep — trial + phone-first scan, reputational baggage**
- *Targets / self-description:* individuals, families, plus business/API and "Dating" use cases; H1 "Remove information about your [family] from Google, and 870+ sites" ✅.
- *Main promise:* find and remove your profiles from people-search sites and non-public brokers; re-scan monthly ✅.
- *Mechanism:* "We scan 317 data broker websites… we persist until the profile is removed… Every month, we revisit the 317 data broker sites" ✅.
- *Price / offer:* $14.95/mo or $99.95/yr ($8.33/mo); Pro $29.95/mo or $191.40/yr; Family (6) $27.95/mo or $179.95/yr; **5-day free trial**; money-back guarantee (30 days, 22.09) ✅.
- *Strengths:* monthly re-scan; cheap annual; trial lowers first-payment fear; Meta landing pages start with a phone-number field — the same promise as our spam angle ✅. Trustpilot 4.6 (572 reviews, 05.11; 4.7 / 555 on 02.10) ✅.
- *Weaknesses:* its founder ran people-search sites; Mozilla dropped the partnership (KrebsOnSecurity 2024, 2025) ✅ → feeds "they ARE the data broker"; inconsistent site counts (870+ / 876 / 317); refund friction ("You shouldn't need to send a separate email to get a refund once you cancel." — BBB review ✅).
- *Where vulnerable:* "We don't run any people-search site" — **only if true for Nexpanse** ❓verify.
- *How they advertise:* on Meta US after all — 12 branded + 28 unbranded ads on 05.11 (23 + 21 already on 02.10; the old "not found" came from a 22.09 name search); on Google: "opt-out from people-search sites", scan by name + location, −50% annual ✅.

**Optery — reviewers' favourite, radically honest FAQ**
- *Targets / self-description:* individuals, families, business, high-risk communities; H1 "Remove your home address, phone and other private info from Google, and 950+ sites" ✅.
- *Main promise:* removal with visible proof — "Live Screenshots Prove Our Work" ✅.
- *Mechanism:* free account (first and last name, city, state, birth year) → Exposure Report by email "within a few hours" → paid plan automates monthly scans and removals, "Humans + Machines" ✅.
- *Price / offer:* free Basic; Core $3.99/mo or $39/yr ($3.25/mo); Extended $14.99/mo or $149/yr; Ultimate $24.99/mo or $249/yr ("MOST POPULAR" on the most expensive); 30-day money-back ✅.
- *Strengths:* screenshot proof, free tier, monthly cadence, #1 in Consumer Reports' test (68%), PCMag Editors' Choice ✅. Honesty: "Optery is not an 'off' switch for unwanted email spam and robo calls." ✅ (buried in the FAQ).
- *Weaknesses:* account before value; captchas ("as a 78 year old I could not read nor enlarge" ✅); full coverage only at $249/yr; no breach monitoring; no Meta presence; "I don't enjoy paying for a service where I have to constantly double check their work." (Reddit ✅).
- *Where vulnerable:* nobody turns this honesty into a headline for 65+.
- *How they advertise:* no active Meta US ads (02.10); on Google, a "DeleteMe vs Optery" comparison ad offering a free scan to check what a rival left behind ✅.

**Privacy Bee — longest-running ads in the niche**
- *Targets / self-description:* consumers and business; H1 "Protect Your Privacy. Erase Your Exposures." ✅.
- *Main promise:* scrub you from root sources so telemarketers, spammers, scammers and stalkers can't buy your data; "24/7/365 Privacy Protection, On Autopilot" ✅.
- *Mechanism:* scans 1,149 brokers; automation plus human analysts; a "Privacy Risk Score" that drops over time ✅.
- *Price / offer:* Essentials ~$8/mo, Pro ~$16/mo, Signature ~$67/mo, all "approx when billed annually"; free scan + "Unlimited free monitoring"; 30-day money-back (not on Signature) ✅.
- *Strengths:* the most explicit "why you get spam calls" storytelling ("Telemarketers didn't dial your number randomly: they bought your info from a Data Broker") ✅; free monitoring as a lead magnet.
- *Weaknesses:* "approx" pricing; the "100% Free Scan" turns into account creation ("Why not call it for what it is? 'Create 100% Free Account'?" — Reddit ✅); coverage claims disputed.
- *Where vulnerable:* a real result without an account wall.
- *How they advertise:* 35 active US ads on a near-autopilot page; "🚨 Your Data Is For Sale — Scan For Free" running up to 368 days; "Fight Back Against Spam" #1; near-miss on our white space — chat mock "Hey, John I heard you just moved into a new home?" (368 days) ✅.

**Control+ — the closest copy of our funnel**
- *Targets / self-description:* "Control+ Anti-Scam"; quiz imagery of people 55+; up to 4 people per account "to protect your parents and children too" ✅.
- *Main promise:* "1 in 2 Americans get hacked" (unsourced) ✅; delete your info + protect calls and SMS; "Quiet phone. Quiet mind." ✅.
- *Mechanism:* daily dark-web scans for name, address, phone and passwords; removal requests; call and SMS protection; a "Control Score" dashboard ✅.
- *Price / offer:* quiz paywall $99.99 / 6 months for a household (crossed-out $333.99); public list price $333 / 6 months; 30-day outcome-framed refund ("If your phone isn't protected in 30 days, we'll give you a full refund") ✅.
- *Strengths:* senior-tailored 40+ screen quiz; one price for the household; no data asked until payment ✅. Trustpilot 4.2 (699 stated) ✅.
- *Weaknesses:* shows "35 websites found" **before any data is entered** ✅ (a deception risk); older buyers didn't understand the price ("I'm a 75 year old living on a fixed income and didn't realize what I was subscribing for and the cost of $99.99." ✅); stuck progress counters ("The scan has been showing 24/300 for a month." ✅).
- *Where vulnerable:* "We show you what we actually found — for your own email."
- *How they advertise:* 1 active US ad (podcast "TECH FOR OLD PEOPLE - EXPOSING SCAMMERS", 30.09); insider-advertorial headlines ("I Bought and Sold Scam Call Lists for Six Years…") ran from ~23.09 and were paused within 9 days ✅.

**Norton Privacy Monitor Assistant / LifeLock (Gen Digital)**
- *Targets / self-description:* brand-loyal households; PMA "removes your personal information from over 2,000 data broker sites and databases. We'll do the work for you." ✅; LifeLock = identity-theft protection with up to $1M coverage ✅.
- *Main promise:* we do the removal work; we restore your identity if it's stolen.
- *Mechanism:* free email dark-web scan → risk level High / Medium / Low → matching plan (the same mechanic as ours) ✅; agents handle removal requests; **rescans every 90 days** ✅.
- *Price / offer:* PMA $109.99/yr or $12.99/mo ("Renewal prices may be higher"); LifeLock Core $124.99/yr, Advanced $199.99, Total $349.99; refund 60 days (annual) / 14 days (monthly) ✅.
- *Strengths:* brand trust with 65+, insurance and restoration, free scan, 60-day guarantee.
- *Weaknesses:* 90-day cadence; renewal hikes; Gen Digital BBB 1.12/5 with 911 complaints in 3 years ✅; removal is an add-on inside an upsell machine.
- *Where vulnerable:* focus on one job. (A cadence comparison waits until our own cadence is confirmed — PR03.)
- *How they advertise:* LifeLock 170 active US ads — "IDENTITY THEFT COST ME $8,000 AND 100HRS OF MY LIFE.", "Data brokers are selling your info online.", UGC labelled "Actor portrayal of simulated review." (a compliant model); Norton 80 active, discount-led ("up to 60% OFF your first year") ✅.

**McAfee+ (Personal Data Cleanup)** — secondary data only (mcafee.com blocked our fetches).
- *Promise / mechanism:* scan → review and approve → removal and monitoring inside McAfee+ Advanced / Ultimate ✅.
- *Price:* Advanced $89.99 first year → $199.99 renewal (secondary, 2026-07-30) ⚠️.
- *Weaknesses:* Trustpilot 1.3 ✅; renewal shock ("Paid $85 for service last year. This year they were going to charge $199 plus taxes while I was on auto renewal." ✅).
- *How they advertise:* new "Safer Than Safe" brand campaign from 01.10 with seniors and family imagery (31 active) ✅.

**Call blockers (Robokiller, Truecaller, Hiya, Nomorobo)**
- *Targets / promise:* anyone with spam calls — "Block spam & scam calls" ✅.
- *Mechanism:* caller-ID databases and screening on the phone.
- *Price:* Robokiller reported going from $2.99–5.99 to $12.99–18/mo; Truecaller premium $74.99/yr; Nomorobo $10–59/yr (reviews, Reddit) ⚠️ user-reported.
- *Strengths:* App Store 4.45–4.54 ✅; instant relief — the richest "success" vocabulary in the corpus ("I could not use my phone. This is my first day in a year of peace." ✅).
- *Weaknesses:* Trustpilot 1.3–2.0 ✅; they block hospitals and family; trial-to-annual traps; weekly pricing ("Look closely at the price. That's WEEKLY." ✅); "Can't the iPhone already do most of what this app does minus the answer bots?" ✅.
- *Where vulnerable:* "blocking alone" never touches why they have your number.
- *How they advertise:* Truecaller runs 0 ads in the US (130 abroad); Robokiller, Hiya, Nomorobo not found on Meta US (02.10) ✅; but CallApp (63 ads) and Sync.me (16) now advertise on Meta US with "Answer Only Real Calls" and "100% Free" (05.11).

**New entrants to watch:** IdentityProtect.com (9 ads on 02.10, peak 33 on 11.10, 0 since 24.10), MySudo exposure scan ✅.

**Short notes added 05.11 (not full cards):**
- **Coveron** — the most direct pitch at 65+ savings: retirement, a known face (Suze Orman, #1 for 77 days, ID 2018130828875733), "Romance scams target people over 60… I almost sent it" (ID 4428578937448394). Data removal only in higher tiers, "provided through Incogni"; $4.99–9.99/mo on 2-year billing; insurance up to $2M (coveron.com/pricing).
- **Malwarebytes Personal Data Remover** — a direct rival: $99.99/yr, 500+ brokers, 60-day refund; 27 live ads lead to the remover page and 27 to a footprint check (`malwarebytes.com/personal-data-remover`; AdRadar 03.11 mislabels it as another niche).
- **Onyx** — the fastest tester: 736 ads in 8 weeks, half live 2 days or less; the whole line is about parents and savings; AI scenes carry the label "FICTIONAL STORY. AI-GENERATED VIDEO AND CHARACTERS" (ID 2170026213549849). Price unknown (the funnel stops at email). Since 02.11 our own new creatives also go to an Onyx-style quizo funnel.

### Substitutes & "do nothing"
- **Manual:** don't answer; block; DNC; opt-out forms (BADBOOL); credit freeze; a family code word; change the number.
- **Adapted products:** carrier filters (T-Mobile Scam Shield, Verizon Call Filter, AT&T ActiveArmor — "Spam call blocking isn't turned on automatically" ✅), iOS 26 call screening, Google "Results about you" (removes from Search only ✅), Have I Been Pwned (a free breach check ✅ — **our free check is a commodity; the interpretation and the removal plan are the value**), California DROP (free, CA only).
- **Why people stay as they are (inertia):**
  1. "It's never really deleted" — "once you stop paying Incogni, you're no longer a customer, so why wouldn't the company then sell your data back to the same brokers they removed it from?" (4.2K likes) ✅
  2. Ownership distrust — "They ARE the data broker." ✅ / "Like paying the mafia to protect me from the mafia." (Reddit) ✅
  3. No proof — CR 35% / PETS 48% give skeptics ammunition ✅
  4. Futility — "you slay a dragon, 3 more will pop out" ✅
  5. It should be free / it's someone else's job — "You dont need incogni or deleteme or whatever to delete your data. You need the European Union" (13K likes) ✅
  6. Subscription fatigue, annual prepay.
  7. Self-reliance — "Simply, I don't answer my phone unless I absolutely know who's calling." (993 likes) ✅
  8. Low self-value — "Selling my info would be worthless".
  9. Shame climate — loud victim-blaming makes victims hide losses (55% of people who lost money to a romance scam never reported it — AARP 2026 ✅).

### What the market already promises (don't lead with these)
1. "Remove your info from N+ data brokers" (420+ … 2,000+) — an unwinnable number war, and **banned for us**.
2. "Reduce spam calls, scams and identity theft."
3. "Free scan / free check" (27 of 166 competitor winners open with it).
4. "Your data / number is for sale" (incl. price-tag variants: "$0.47", "for as little as $1").
5. "Blocking doesn't work — remove at the source" (Guardio #1, Cloaked, Incogni, Control+).
6. "Set it and forget it / on autopilot".
7. Breach-count alarms ("You might have 46 passwords on the dark web").
8. "AI is making scams smarter."
9. 30- or 60-day money-back; "We never sell your data"; SOC 2.
10. FBI / FTC loss statistics as fear anchors ($12.5B, $7.7B, "1 in 4").
11. Editor badges and Trustpilot widgets.
12. New since October 2026: "look before you pay" (Incogni, Cloaked, DeleteMe, Serus), "harder to find" (Incogni, Cloaked, Aura), honest limits ("You can't stop every dialer" — Cloaked, ID 961798899858659), and 60+ people on screen (Aura, Control+, Onyx).

**Implication:** "blocking doesn't work" is saturated but still works for us — our best concepts PP_036, PP_31 and the static PP_056 "F*CK SPAM CALLS" say exactly this (**INTERNAL** ✅). Win on *execution and specificity* (Medicare season until Dec 7, a real result, honest limits, plain words), not on a new claim category: 65+ faces and honest limits are no longer ours alone.

---

## 6. Awareness level map (Eugene Schwartz)

Shares are a ❓verify **working segmentation, not measured audience shares** — built from proxy quiz answers (**INTERNAL**): 89% already tried blocking (solution-aware about *blocking*), 51% already believe "someone sold" their number, 59% think selling numbers is legal, but almost nobody knows removal services or PersProtect by name. "Awareness" below is measured against *"my listing is the cause and removal is the fix"*.

### Unaware
- **Description:** annoyed by calls but thinks it's random dialing or "just how phones are now"; doesn't connect the calls to public listings.
- **Share of our audience:** ~10% ❓verify (6.9% answer "Random dialing").
- **Strategy:** problem revelation through story and curiosity — "how did they know my name?", "same number for 20 years".
- **Hook types:** Confession, Curiosity Gap, Story, Situational.
- **Formulas:** Hero's Journey, Hook-Story-Offer, story advertorial (no on-frame label — Max 05.10).
- **CTA approach:** soft — "Take the free check" / "See what's exposed".
- **Best channels:** Facebook Reels, FB Feed; advertorial "Click to Read" format.

### Problem Aware
- **Description:** fed up, has tried blocking or DNC, suspects their number is "on lists", doesn't know what to do.
- **Share:** ~50% ❓verify (the 56.5% "Tried — calls still come" bloc).
- **Strategy:** name the pain in their words, agitate the danger (spam → scam), reveal the cause, offer the free check.
- **Hook types:** Problem-Agitate, Question, Fear/Warning, Situational, Permission.
- **Formulas:** PAS, BAB.
- **CTA approach:** "Find out what's exposed" → free check.
- **Best channels:** Reels (talking head / AI-presenter how-to, skits), notification-style statics.

### Solution Aware
- **Description:** knows blockers and maybe removal services exist (has seen Incogni, Aura, Cloaked ads); weighing whether any of them work.
- **Share:** ~28% ❓verify.
- **Strategy:** differentiate on mechanism and honesty — removal requests in the US, ongoing checks (no number — PR03), a real result first.
- **Hook types:** Contrarian, Comparison, New Mechanism, Before/After.
- **Formulas:** FAB, 4Ps.
- **CTA approach:** "See your real result first" / "Compare before you pay".
- **Best channels:** Reels + Feed; Google search later (spam-call queries — a Google test has not been launched).

### Product Aware
- **Description:** has seen PersProtect, took the quiz or reached the paywall, didn't pay (checkout → attempt is 18–26%).
- **Share:** ~10% ❓verify.
- **Strategy:** proof, objection handling, risk reversal: what you pay today and then, 30-day refund (PR09), cancel anytime (❓ "two clicks": in the refund text, path not checked — PR19), "nobody will call you" (❓ no source), a dashboard (statuses partly demo — PR23).
- **Hook types:** Social Proof (public stats with source only; on-site trust numbers and testimonials NOT allowed — PR07), Data/Number, Result, Objection-reframe.
- **Formulas:** AIDCA, Star-Chain-Hook (only with real, consented testimonials).
- **CTA approach:** on the paywall, LP or CRM only: "Start with 40% off your first payment" (never in an ad, PR10); the refund is not named in the ad either (PR09, Max 06.11).
- **Best channels:** retargeting (the account has no saved audiences today — **INTERNAL**), email/CRM (the A1 sequence had 5 payments from 632 sends).

### Most Aware
- **Description:** wants it and needs the last push (in-app browser friction, typing the card).
- **Share:** ~2% ❓verify.
- **Strategy:** an easy, clear offer; the paywall countdown is approved (Max 02.10); in ads, urgency comes from real reasons (Medicare season, breach news).
- **Hook types:** Command, Time-based (real seasonal reasons, e.g., Medicare season), Offer.
- **Formulas:** Direct offer.
- **CTA approach:** "Get my plan" / "Finish my removal plan".
- **Best channels:** retargeting, CRM.

---

## 7. Value proposition & differentiation

### UVP options
1. "PersProtect helps people who are tired of scam calls **have removal requests sent to the sites that sell their name, number and address** — **without** filling in opt-out forms." (US only — PR11)
2. "PersProtect helps you **become harder to find and harder to fool** — **without** learning anything technical."
3. "PersProtect helps you **check, for free, whether your email shows up in known data breaches** — and with a paid plan in the US **sends removal requests to the sites that list you and keeps checking** — **without** an annual lock-in by default." *(No disclaimer line: cancelled by Max 02.10. Cadence number only after Max confirms — PR03.)*
4. "PersProtect helps adults who've had the same number for years **get removal requests sent to the lists scammers buy from** — **without** changing their number." (US only — PR11)
5. "PersProtect helps families **take away what makes a scam call convincing** — **without** turning anyone into a tech expert."

### Differentiation hypotheses

| # | Hypothesis | What must be proven | Confidence |
|---|---|---|---|
| D1 | We keep checking after the first requests. ❓ Cadence unknown: code re-checks every 3 months (`lib/array/lifecycle.ts:36`), Notion says ~30 days, the homepage "every day". Competitors for reference: Incogni 60/90 days (per reviews), DeleteMe quarterly, Norton / LifeLock 90 days, OneRep and Optery monthly, Cloaked ~28 days. | Max and the developers confirm the real cadence (DECISION question 1); then it must be visible to the user. Never claim "only we". | ❓ waits for the cadence answer (PR03) |
| D2 | We show a **real result for your own email before you pay** — Control+ simulates "35 websites found" with no input. Since October, Incogni ("Look before you pay"), Cloaked, DeleteMe and Serus also show a check before payment; theirs search broker sites, ours checks only email breaches. | That our reveal is the real HIBP result (config says so) and readable for 65+; never imply the free check finds listings. | ✅ ours is real (PR01); ⚠️ no longer rare (verify the 0-breach screen) |
| D3 | **Two layers in one plan:** removal requests in the US plus the call / text / link protection the homepage describes. Cloaked and Control+ bundle both. ❓ No PersProtect app in the App Store or Google Play on 05.11 (PR06). | The app must be in a store before this is a differentiator; how screening treats contacts. | ❓ app not released |
| D4 | **No annual lock-in by default:** 4-week and 3-month plans, while most rivals push annual and charge a premium for monthly (DeleteMe has no monthly plan at all). | Clear "today / then" disclosure; renewal price visible. Never claim "unlike others, no contract" — most rivals do offer monthly plans, usually cheaper than our 4-week renewal. | ⚠️ |
| D5 | We speak to **65+ as peers**. ⚠️ No longer unique: Aura (three friends on a sofa, ID 2109209283814670), Control+ (older presenter, ID 1255118441028510) and Onyx now do it (03.11). | Execution only: a calm 65+ voice, no fear, plain words; avoid "senior" addressing (failed internally). | ❌ not unique; ⚠️ performance |
| D6 | We map **scam scripts → the exposed detail that made them work** (the bank caller knew your address; the grandson scam knew the grandkid's name). ⚠️ No longer unique: Cloaked, Onyx, Serus, LifeLock ("That's how spam calls can know your name") and Aura use it. | Copy only; no promise of preventing scams. | ❌ not unique |
| D7 | **Honest limits as a headline:** "We can't stop every call. Here's exactly what we do." ⚠️ No longer unique: Cloaked ("You can't stop every dialer", ID 961798899858659; "any that promises it is overselling", ID 2017827275428510) and Aura ("helps reduce unwanted calls over time", ID 1052930294462958) say it in ads. | Legal/brand OK; test whether honesty converts with 65+. | ❌ not unique |
| D8 | **"We will never call you."** Nobody in the market says it (0 live ads, 03.11). | ❓ No source: no written no-outbound-calls policy found; the refund page only says cancelling needs "no calls" (`/legal/refund`, 05.11). | ❓ no source |
| D9 | **We don't run any people-search site** (OneRep's founder did). | An ownership statement for Nexpanse ❓verify. | ❌ not confirmed |
| D10 | Medicare-season relevance: 0 of 1,144 competitor creatives mention Medicare, while 83.5% of spam-b registrants mark "Medicare" calls. | Compliance review (no Medicare affiliation implied); creative test — our Medicare static PP_047 failed ($191, 0 purchases), our Medicare skit PP_036 is the best earner. | ✅ gap still open on 03.11 (6 of 2,570 live competitor files mention Medicare); ⚠️ execution; topical until Dec 7 |

### Supporting pillars
1. **Benefit:** "Harder to find, harder to fool." **Mechanism:** we file opt-outs as your authorized agent at the sites that list your name, number, address and relatives. **Proof type:** a real dashboard recording (🔒 statuses partly demo today — PR23), plain explainer of the legal right to opt out (paywall FAQ).
2. **Benefit:** "Someone finally has your back — we do the paperwork." **Mechanism:** done-for-you filing and follow-up; no opt-out paperwork (a few questions once). **Proof type:** demo of the setup (🔒), a testimonial from a real member 65+ (🔒, consented, FTC-compliant).
3. **Benefit:** "You can stop worrying about it coming back." **Mechanism:** we keep checking and ask again if you reappear (❓ cadence unconfirmed — PR03). **Proof type:** once the cadence is confirmed: a comparison vs named 60/90-day competitors (LP only, with sources) and a later-month dashboard screenshot (🔒).
4. **Benefit:** "You see the truth before you pay." **Mechanism:** a free check of your email against known breaches, explained in plain English. **Proof type:** screen recording of the real check (✅ possible now, using a team member's email with consent).
5. **Benefit:** "No risk, no tricks." **Mechanism:** the 30-day refund lives on the paywall, not in the ad (PR09, Max 06.11); cancel anytime (❓ "two clicks" is in the refund text, path not checked — PR19); ❓ "nobody will call you" has no source. **Proof type:** policy text; a "today / then" price card.

---

## 8. Objections & friction

Formula for objection copy: **[ACKNOWLEDGE] → [REFRAME] → [NEW PERSPECTIVE]**. Each objection below ends with a ready A→R→NP line.

### Doubts about the result
1. **"Will this actually stop the calls?"** → *Root:* burned by blockers, DNC, apps; "still getting the calls" is the #1 complaint in the category (433 keyword hits in 3,996 low-star reviews). → *Removed by:* honest scope, a list of the requests filed (🔒 statuses partly demo — PR23), 30-day refund. Never promise outcomes.
   *Copy:* "Nothing stops every call." → "Many calls come from lists numbers are sold on." → "We ask the sites to take yours down — and keep checking."
2. **"The data just comes back."** → *Root:* futility; CR / YouTube "whack-a-mole". → *Removed by:* agree, then explain that we keep checking (no cadence number — PR03).
   *Copy:* "You're right, listings come back." → "That's why one clean-up is never enough." → "So we keep checking and ask again when you show up."
3. **"Results take longer than the refund window."** (Incogni pattern: "The website says to give it 30 to 45 days but they only offer a refund after 30 days.") → *Root:* fear of a trap. → *Removed by:* early visible progress (a list of the requests filed — 🔒 product), timeline language without deadlines.
   *Copy:* "Removal takes time." → "So you shouldn't have to wait to see us working." → "You'll see what we've filed, not just a promise."

### Doubts about price / value
4. **"Why should I pay for my own privacy? It should be free."** → *Root:* injustice ("dystopian"). → *Removed by:* validate the anger; show what the free tools do and don't do (DNC "won't stop calls from scammers" — FTC); value math vs one phone scam ($3,000 median phone-scam loss for 60+ — FTC, 2025 data).
   *Copy:* "It should be free. We agree." → "Free tools only filter or register." → "We do the part they don't: file and re-file the removals."
5. **"Others are $8 a month."** → *Root:* comparison shopping (P3). → *Removed by:* no annual lock-in by default, ongoing checks, done-for-you; never claim cheapest and never compare commitment terms with named rivals. ⚠️ Real vulnerability: our renewal ($13.89–$27.17/mo equivalent) is above the entry annual price of every removal specialist ($3.25–$10.75/mo).
   *Copy:* "Yes, some are cheaper per month — if you pay a year upfront." → "We start with 3 months." → "Try it, see what we file, cancel anytime." *(PAYWALL / LP / CRM ONLY — pricing comparisons stay out of ads)*
6. **"The weekly price looks small — what will I actually be charged?"** → *Root:* billing-trap fear (297 keyword hits). → *Removed by:* "$29.99 today, then $49.99 every 3 months, cancel anytime" next to the button. **PAYWALL / LP / CRM ONLY.**
   *Copy:* "Fair question." → "Here's the exact charge, today and later." → "No surprises: $29.99 today, then $49.99 every 3 months." *(PAYWALL / LP / CRM ONLY)*

### Distrust of the category
7. **"They ARE the data broker / you'll sell my data."** → *Root:* conflict-of-interest stories (OneRep). → *Removed by:* "We never sell your data — we're in the business of deleting it" (site wording, persprotect.com/about 05.11) + an ownership statement (❓verify) + a privacy-policy link.
   *Copy:* "Some in this industry did run people-search sites." → "That's exactly why you should ask." → "We never sell data; our job is getting it taken down." (+ ownership line once verified)
8. **"All the reviews are sponsored."** → *Root:* sponsor fatigue ("Anytime something becomes a YouTube sponsor, I immediately begin to question it." — 6.6K likes). → *Removed by:* no influencer reads; real members only; point to the person's own free result; on-site ratings and testimonials are NOT allowed as proof (no source — PR07).
   *Copy:* "You've seen a lot of paid reviews." → "So don't take anyone's word for it, ours included." → "Take the free check and judge by your own result."
9. **"Is this a scam itself?"** → *Root:* everything feels like a scam; ScamAdviser flags our domain as very young. → *Removed by:* "There is no salesperson and nobody will call you. The price you see is the price you pay." (spam-b FAQ; ❓ no operations source for "nobody will call you"), Stripe checkout, refund, visible company details.
   *Copy:* "Smart to ask — scammers are who we deal with all day." → "So check us the way you'd check them." → "A real result first, Stripe checkout, a 30-day refund."

### Fear of complexity / time
10. **"I'm not tech-savvy."** → *Root:* fear of looking stupid; captchas, setup (reviews: "I'm 81 years old and don't know how to do those things"). → *Removed by:* "No opt-out paperwork. We file it." (app: not in stores yet — PR06) Large type, one decision per screen; be honest that the `/welcome` step asks a few questions once.
    *Copy:* "You don't need to be a tech person." → "You answer a few questions once." → "We handle the forms, site by site."

### Bad experience with competitors
11. **"I paid Incogni / DeleteMe and still got calls."** → *Root:* oversold outcome. → *Removed by:* honest scope + a list of the requests filed (statuses partly demo — PR23) + ongoing checks (PR03).
    *Copy:* "If you were promised silence, you were oversold." → "Removal reduces exposure; it isn't an off switch." → "We tell you what we filed — and we keep checking."
12. **"My blocker app blocked my doctor."** → *Root:* aggressive screening. → *Removed by:* removal at the source means fewer unknown callers to screen in the first place; the app layers the homepage describes are not in stores yet (PR06).
    *Copy:* "Blockers have to guess who to stop." → "We start earlier, with the sites that may list your number." → "Fewer listings, fewer strangers to screen."
13. **"I got more spam after signing up."** → *Root:* data-harvesting fear (170 hits). → *Removed by:* state exactly what happens to the email; no marketing calls (❓ no operations source).
    *Copy:* "That happens in this category." → "Here's what we do with your email: check it, show you, never sell it." → "Then what happens next is your call."

### Identity-based ("not for me")
14. **"I don't fall for scams. I just don't answer."** → *Root:* self-reliance. → *Removed by:* "Not answering costs you real calls" (about 8 in 10 ignored important calls or texts out of fear — Truecaller 2026 vendor survey) + "the next caller may already know your name and street".
    *Copy:* "Not answering works — until the doctor calls." → "And callers who know your name are harder to spot." → "Take away what they know."
15. **"I have nothing worth stealing."** → *Root:* low self-value. → *Removed by:* "They're not after what you own — they're after your trust." Reported losses of 60+: $7.7B (FBI IC3 2025).
    *Copy:* "You may think you're not worth targeting." → "Scammers don't need a lot — just your trust and a convincing story." → "Make the story harder to tell."
16. **"This is for old people / for people who got scammed."** → *Root:* stigma. → *Removed by:* never say "seniors"; frame it as "anyone who's had the same number for years".
    *Copy:* "This isn't about age." → "It's about how long your number has been out there." → "The longer, the more lists."

### Privacy / security
17. **"What will you do with my email?"** → *Root:* fear of being sold on. → *Removed by:* "We check it against known breaches, show you the result, and never sell it." An explicit consent line.
    *Copy:* "Your email is the one thing we ask for first." → "We use it for one job: checking known breaches." → "Then it's yours to decide."
18. **"I'll have to give you even more personal info."** → *Root:* "protect your data, by giving us your data, then paying us to protect it!" (1.6K likes). → *Removed by:* explain why each detail is needed (to find *your* listings and prove you asked), encryption ("encrypted in transit and at rest" — /paywall-spam-a, 05.11), never sold (/about).
    *Copy:* "It feels backwards, we know." → "We need your details to find your listings and file in your name." → "Encrypted, used for that only, never sold."

### Timing ("not now")
19. **"It's annoying but not urgent."** → *Root:* habituation. → *Removed by:* a real seasonal reason (Medicare Open Enrollment Oct 15–Dec 7, FTC alert), new breach news (use until Dec 7, 2026). The FAQ claim "brokers re-list people every 30–90 days" has no source and is not used.
    *Copy:* "You've lived with it for years." → "This is the season it gets worse." → "Start with a free check today."
20. **"I'll do it myself later."** → *Root:* DIY optimism. → *Removed by:* "You can — it's your right. It takes hours, and you'll redo it when they re-list you." (BADBOOL: "you'll need to opt out multiple times" ✅).
    *Copy:* "You can do it yourself." → "Site by site, form by form — and again when they re-list you." → "Or let us do it for you."

---

## 9. Messaging architecture

### One-line positioning
1. **"Spam calls are how many scams find you. PersProtect makes you harder to find."**
2. **"Blocking stops one caller. Your number may still be for sale."**
3. **"Harder to find. Harder to fool. Done for you."**

*Banner rule:* one thought per banner; how removal works (requests, "at the source", authorized agent, re-checks) goes in the quiz and on the paywall, not on the banner. The mechanism and proof strings below are quiz / paywall / LP copy.

### Core promise (no fluff)
"You become harder to find and harder to fool, and someone else does the paperwork." Start with a free check of your email against known data breaches (PR01). *Quiz / paywall layer only (US): we look for the people-search sites that list your name, phone number and address, send removal requests as your authorized agent and keep checking (PR02, PR03, PR11). No disclaimer line (cancelled by Max 02.10).*

### Messaging strings

**Problem statements**
1. "You've blocked hundreds of numbers. They call from the next one."
2. "Many scam callers don't have to guess. Some sites list phone numbers next to names and addresses." (many / some, not a general law; FastPeopleSearch searches by name, phone and address for free)
3. "Ignoring unknown calls has a cost: the doctor, the pharmacy, the grandkids end up in voicemail too."
4. "The Do Not Call list only stops companies that follow the law. Scammers don't."
5. "The longer you've had your number, the more places it may have been shared." ⚠️ (soft; only our own quiz copy backs it)
6. "A scam call is convincing when the caller already knows your name, your street and your family."

**Solution statements**
1. "We ask the sites that sell your number and address to take them down — you don't fill in the forms." (US only — PR02, PR11)
2. "We file the opt-outs for you — no opt-out forms, no captchas, no faxing your ID. You answer a few questions once."
3. "Listings come back, so we keep checking and ask again when you show up." (no cadence number — PR03)
4. "Start free: see which known breaches your email is in before you pay." (PR01)
5. "Removal requests need nothing installed — you answer a few questions once." ✅ (`/welcome`, Notion ЛК §3; US only)
6. "One plan can cover you and your spouse."

**Benefit statements (emotional payoff)**
1. "Pick up the phone without bracing yourself." *(feeling, not an outcome promise)*
2. "Stop feeling like an easy target."
3. "Let someone else handle the paperwork for once."
4. "Know what's out there — and know it's being dealt with."
5. "Stop worrying it'll quietly come back."
6. "If they found you, it's not your fault. Now make it harder for them."

**Mechanism statements** (quiz / paywall / LP layer only — not banner text)
1. "Most of these sites accept opt-out requests, and some states give you a legal right to deletion. As your authorized agent, we file each request the way the site requires; some sites need a last step from you." (US only) (❓legal — our paywall FAQ claims more; VoC disputes it: "we have no enforcement powers because you have no enforceable rights" — YouTube, 2.1K likes)
2. "Some sites list people again from public records, so removal is not a one-time job. We keep checking." (PR03; "listings come back" — Notion onboarding p. 31)
3. "Your free check compares your email with known data breaches and shows which breaches it appeared in, when, and what kinds of data were exposed (for example, passwords or addresses)." ✅ (HIBP-based)
4. "Blocking filters one ringing number. Removal requests go to the sites where numbers like yours may be listed."

**Proof statements** (what we need; most must be created)
1. 🔒 "Here's a real member's dashboard: each site, the date we filed, the date it came down." (not yet: statuses are partly demo — PR23)
2. ✅ "The FTC says the Do Not Call Registry won't stop calls from scammers." (consumer.ftc.gov)
3. ✅ "Over 60, the typical phone-scam loss reported to the FTC was $3,000 in 2025." (FTC Protecting Older Consumers, report 19.10.2026, 2025 data, median — PR14)
4. 🔒 "Watch the free check on a real email, start to finish." (screen recording, consented)
5. The 30-day refund is live policy but stays out of the ad (PR09, Max 06.11) · ❓ "Cancel in two clicks" — in the refund text, the path is not checked; not proof yet (PR19)

**Urgency statements** (real reasons only — no fake timers)
1. "Medicare Open Enrollment runs Oct 15–Dec 7 — the FTC warns health-insurance scams pick up now." ✅ (use until Dec 7, 2026)
2. "Government-imposter reports rose 40% in 2025, partly from fake toll texts." ✅ (FTC, May 2026)
3. "Big breaches keep landing. See which known breaches your email is in." ✅ only with a dated breach story under 2 weeks old; the body says the free check covers *email* only — never promise an SSN check.

### RTBs (Reasons to Believe)

| Pillar | Have now | Must create |
|---|---|---|
| Harder to find | Legal-right explainer (paywall FAQ); authorized-agent consent at sign-up | 🔒 Real dashboard recording (statuses partly demo — PR23); coverage known: 88 of 499 live, so "dozens of sites" (PR04) |
| Done for you | "Do everything for me" answer pattern; no opt-out paperwork | 🔒 Setup walkthrough (how long `/welcome` takes); real member story 65+ with consent |
| Keep-checking loop | Notion "listings come back" (onboarding p. 31); competitor cadences (public) | ❓ The real cadence (code 3 months vs Notion ~30 days — PR03); then proof that the re-check runs |
| Real result first | Live HIBP reveal | 🔒 Screen recording of the check; readable 0-breach screen copy |
| No risk / no tricks | 30-day refund on every payment (PR09); Stripe; "We never sell your data" (site /about) | ❓ Verify the two-click cancel path (PR19); ownership statement; "we never call you" policy. On-site trust numbers and testimonials are NOT allowed proof (PR07) |

### Offer framing
*Price never appears in creatives (CP rule). Every line in this block is **PAYWALL / LP / CRM ONLY**, always with the renewal.*
- **Value math:** 3-month plan = $29.99 today = **$2.31 a week** for the first 3 months, then $49.99 every 3 months ($3.85/week) ✅ (live paywall 28.09). "Less than a cup of coffee a week" is only true for the first period — say "about $2 a week for your first 3 months".
- **Comparison framing:** vs the cost of one successful phone scam for someone 60+ — $3,000 median (FTC, 2025 data) — or vs the hours of DIY opt-outs ("several dozen hours" — Bogleheads VoC; our own "40+ hours" FAQ claim ❓verify).
- **Don't compare to competitors on price** — Incogni $7.99/mo, OneRep $8.33/mo, Cloaked $10/mo (annual). We lose on price; we win on commitment length, cadence and plain proof.
- **ROI framing:** "Every month your number stays listed, it can be sold again." (soft, no numbers)
- **Risk reversal:** "Cancel anytime. Nobody will call you." (the refund stays on the paywall, PR09, Max 06.11) (❓verify the cancel flow and the no-call policy first)
- **Disclosure line (mandatory):** "$29.99 today, then $49.99 every 3 months. Cancel anytime."

### Tone & voice
- **Sound like:** a calm, sharp neighbour who figured it out — plain, warm, a little indignant at the scammers, never at the reader. US English, 6th–8th grade reading level, short sentences, big type, faces of the matching age.
- **Say "scam" for the danger, "spam calls" for the symptom** (CEO note 01.10: lean into "scam"; data: the spam-calls entry is what pays).
- **Words to avoid:** game-changer, revolutionary, very, really, just, actually, basically, unlock, supercharge, seamless, cutting-edge, military-grade, bank-level, AI-powered (as a selling point), digital footprint, PII, data broker (in hooks — say "sites that sell your number"), dark web (overused, and we can't remove from it), erase / delete forever, permanently, guaranteed, 100%, stop all calls, calls will stop, 499 / 500+ / any site count, verified, #1, trusted by millions, seniors, elderly, "you've been hacked", "you were scammed", FREE trial (there is none), hurry / only today (fake urgency).
- **Category-specific traps:** "free" next to "removal" (removal is paid); "scan your number" (free check is email-based); "we found you on X sites" before any real check; brand names (Amazon, USPS, banks, Medicare logos); "Purse Protect" pronunciation.

**So yes / so no**

| So yes | So no |
|---|---|
| "Your number may be listed on sites that sell it." | "Your number is on 499 broker sites." |
| "Fewer listings, fewer ways to reach you." | "Make spam calls stop for good." |
| "Take the free email check." | "Free data removal!" |
| "If a scammer fooled you, it's not your fault — details like these are often public." | "Don't be the next idiot who falls for it." |
| "Had the same number for 20 years?" | "ATTENTION SENIORS!" |
| "We ask the sites that sell your number to take it down." (US only, PR11) | "Never get a scam call again." |
| "I stopped answering my own phone." | "PersProtect stopped my calls!" |

*Last row: first person about the pain is fine; first person about a product result, or an invented customer praising it, is not (PR08).*

---

## 10. Psychological triggers

1. **Loss Aversion** — *Category:* Fear.
   *Why it works:* our buyers fear losing savings far more than they want convenience; the main fear in the Notion persona notes is "losing money" (**INTERNAL**).
   *Apply:* tie the listing to the possible loss, not to annoyance.
   *Phrasing:* "One convincing call can cost more than years of protection." / "They're not after your phone. They're after your savings."
2. **Fear of Judgment (reversed into validation)** — *Category:* Social.
   *Why:* victims feel stupid and hide losses (55% of people who lost money to a romance scam never reported it — AARP 2026).
   *Apply:* remove blame explicitly, without stating the viewer was scammed.
   *Phrasing:* "You're not careless. Details like yours are often public." / "Smart people get fooled when the caller knows everything."
3. **Power / Control** — *Category:* Desire.
   *Why:* after years of helplessness, buying is a way to fight back ("Fight back" is the frame of Privacy Bee's and Aura's long-running ads).
   *Apply:* frame the plan as going on offence against the lists, not as defence on the phone.
   *Phrasing:* "Ask the sites selling your number to take it down." / "Take your number back from the lists."
4. **Convenience (done-for-you)** — *Category:* Desire.
   *Why:* "Do everything for me" is chosen by 60% of payers (**INTERNAL**).
   *Apply:* show the opt-out paperwork we do, and be honest about the one short step they do.
   *Phrasing:* "We file the opt-outs. You answer a few questions once." / "No opt-out paperwork."
5. **Relatability** — *Category:* Social.
   *Why:* a 65+ peer with the same ringing phone; no removal brand shows one (`ads.md` §2.5).
   *Apply:* cast a 65–75 presenter speaking first-person; never say "seniors".
   *Phrasing:* "If your phone rings like mine, listen." / "I've had this number since 1998."
6. **Authority** — *Category:* Social.
   *Why:* FTC / FBI statements carry weight with 65+ and are verifiable.
   *Apply:* quote the agency, attribute it, and never imply we work with it.
   *Phrasing:* "Even the FTC says Do Not Call won't stop scammers." / "FBI: Americans over 60 reported losing $7.7 billion last year."
7. **Curiosity Gap** — *Category:* Cognitive.
   *Why:* "How did they know my name?" is the question every P2 asks.
   *Apply:* open the loop in the hook, close it with "numbers like yours are often listed for sale".
   *Phrasing:* "Here's how callers may know your name." / "Where scam callers get your number."
8. **Contrast / Comparison** — *Category:* Cognitive.
   *Why:* blocking vs removal; simulated results vs real ones; a one-time clean-up vs ongoing checks.
   *Apply:* side-by-side visuals, no competitor names in ads.
   *Phrasing:* "Blocking: one number at a time. Removal requests: at the sites that sell it."
9. **Immediate Relief** — *Category:* Pain/Pleasure.
   *Why:* buyers decide the same day (110 of 113 paid the day they registered — **INTERNAL**).
   *Apply:* make the free check the first, easy win; show it on screen.
   *Phrasing:* "See which breaches your email shows up in — free, today."
10. **Current Identity Validation** — *Category:* Identity.
    *Why:* "I'm careful, I'm not a fool" — they did everything right (blocked, registered on DNC).
    *Apply:* list what they already did, then add the missing piece.
    *Phrasing:* "You already blocked, registered, ignored. This is the part you couldn't do alone."

### Recommended trigger stacks
1. **Authority + Contrast** → the FTC quote removes DNC as a solution and opens the door to removal. → "The FTC says Do Not Call won't stop scammers. Here's what goes after the sites that sell your number."
2. **Validation + Control** → removes shame, then hands back power (P2). → "If they had your address, it's not your fault. Now go after the listing."
3. **Relatability + Curiosity** → a peer asks the question the viewer has (P1). → "I'm 71. I finally found out where they got my number."
4. **Loss Aversion + Immediate Relief** → fear of loss resolved by a free first step today. → "One call can cost thousands. Your free check takes a few minutes." (❓verify timing)
5. **Convenience + Contrast** → DIY grind vs done-for-you. → "You could fill in the forms yourself. Every site. Again and again. Or we do it."
6. **Curiosity + Situational** → a timestamped moment that triggers recognition. → "6:58 a.m. A fake 'Medicare' call again. Here's why numbers like yours get called."

---

## 11. Marketing angles

**Distribution:** 5 pain (A1–A5) · 4 aspiration (A6–A9) · 3 contrarian (A10–A12) · 3 social proof / credibility (A13–A15) · 2 fear (A16–A17) · 2 new mechanism (A18–A19) · 2 comparison (A20–A21) · 2 situational (A22–A23) · 1 curiosity / story (A24) = 24 angles. "Internal test" notes past results so the team doesn't repeat a loser in the same form.

**A1. Blocking alone is a losing game**
- *Thought:* Blocking hides one caller; your number is still on the lists. · *Direction:* SP · *Bundle:* L6 · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests to sites that sell the number (US); PR03 we keep checking (no number) · *Money (dated):* sells: $23,494 / 202 purchases / CPA $116, 7 files with 5+ purchases; by meaning (blocking doesn't work) $7,579 / 62 / $122 and holds winner PP_73-6 (CP book, 05.11) [audit/sales.md:47-49]
- *Type:* Pain / New mechanism · *Persona:* P1 · *Awareness:* Problem → Solution aware
- *Core message:* You blocked hundreds of numbers and the same pitch came back from a new one. Blocking hides callers; your number is still on the lists.
- *Emotional trigger:* frustration → vindication.
- *Mechanism:* the same script from a new number proves it's your number they have, not one caller.
- *Proof assets:* real call-log screenshot (team phone), FTC DNC quote, screen recording of the free check.
- *Formula:* PAS · *Format:* phone skit — a fake caller vs the hero, on-screen hook "HOW TO GET RID OF SPAM CALLS" (the PP_036 pattern, without its violations — see A3); AI presenter how-to; rude-headline poster static (PP_056 pattern — a poster, not a notification).
- *VoC:* "Blocking doesn't help, after blocking Im getting 10 times more calls and messages" (YouTube) · 93.5% of spam-b registrants: blocked a number, then got the same call from a new one (**INTERNAL**).
- *Internal test:* our best concepts — PP_036 "HOW TO GET RID OF SPAM CALLS" (CP book export 25.09: $5,028 / 53 purchases / $95 CPA; Meta weekly rows to 28.09: $7,382 / 75 / $98), PP_31 "3 years blocking spam calls like an idiot" ($1,401 / 16 / $88) and the static PP_056 "F*CK SPAM CALLS" ($1,326 / 16 / $83 on Meta weekly rows) (**INTERNAL**, Meta). All fatigue within 1–2 weeks (PP_036_v4: 0 purchases on $440 in 24–28.09; PP_31: "strong start… then a collapse") — plan fresh executions weekly. Saturated in market (Guardio #1, Cloaked) — keep iterating, don't abandon.
- *Source:* `raw/ads.md` §3; `raw/internal.md` §2.3, §3.1–3.2; `raw/market.md` §3 Theme G; `raw/reddit.md` §2(a), §2(c).

**A2. The phone you're afraid to answer**
- *Thought:* Scam calls made you stop answering, and real calls go to voicemail. · *Direction:* SP · *Bundle:* L6 · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US); PR05 fewer ways to reach you, as a feeling only · *Money (dated):* not tested: $0–$100, 0 purchases (CP book, _WEB, to 05.11) [audit/sales.md:58]
- *Type:* Pain · *Persona:* P1 · *Awareness:* Problem aware
- *Core message:* Scam calls didn't just waste your time — they made you stop answering, and now the doctor and the grandkids end up in voicemail.
- *Emotional trigger:* loss of connection, dread.
- *Mechanism:* fewer listings = fewer ways to reach you, so the phone becomes yours again (feeling, not promise).
- *Proof:* Truecaller vendor survey (about 8 in 10 ignored important calls or texts), relatable skit.
- *Formula:* BAB · *Format:* UGC skit (missed pharmacy call), text-heavy static.
- *VoC:* "Spam calls and texts have gotten out of control. It's getting harder to contact real people too, because they don't pick up when it's an unknown number." (YouTube, 339 likes)
- *Source:* `raw/market.md` §1c, §3 Theme G; `raw/reddit.md` §2(c), §2(g).

**A3. Fake "Medicare" season**
- *Thought:* Fake "Medicare" calls pick up during Open Enrollment, until Dec 7. · *Direction:* SP · *Bundle:* L8 · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39]; partial match: the quiz does not open on Medicare · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US); PR13 Medicare only in quotes as the fake caller · *Money (dated):* first frame $100 / 0 (pp_047_v2); static PP_047 $191 / 0; inside spam "Medicare" $170 of spend (CP book, 05.11) [audit/sales.md:57, :122; audit/nikita.md:147]. Expires 07.12.2026
- *Type:* Pain / Situational · *Persona:* P1 · *Awareness:* Problem aware
- *Core message:* Medicare Open Enrollment (Oct 15–Dec 7) is when fake "Medicare" calls pick up. Numbers like yours may be listed for sale next to names and addresses.
- *Emotional trigger:* irritation + fear of a costly mistake.
- *Mechanism:* the FTC warns health-insurance scams pick up during Open Enrollment; public listings make it easy to find people to call.
- *Proof:* FTC alert 28.09.2026; quiz stat (83.5% of spam-b registrants mark "Medicare" calls, 9 of 9 payers — **INTERNAL**).
- *Formula:* PAS · *Format:* skit (PP_036-style "caller vs me"), UGC talking head.
- *VoC:* "Between my cell phone and my house phone I get between 30 to 50+ medicare calls a day!!" (YouTube) · autocomplete "why am i getting so many phone calls about medicare today".
- *Internal test:* PP_036 (Medicare skit) is our top earner; PP_047 static "No more fake 'bank' or 'Medicare' calls…" — $191 / 0 (**INTERNAL**). White space: 0 of 1,144 competitor creatives mention Medicare.
- ⚠️ *Compliance:* never imply a link with Medicare or a government body; no Medicare logo or ID card; no incoming-call screen with a "Medicare" caller (PR13); no on-frame label (Max 05.10). **Do NOT copy from PP_036:** the heroine saying she is "from the FTC", the removal-progress UI ("90% / 499 brokers / Estimated time: 2 min"), the "TRY IT FREE RIGHT NOW" end card.
- *More VoC (Reddit):* "In the last week I have had nearly 250 calls that could only be called 'Medicare Fraud'" (r/ATT).
- *Source:* `raw/market.md` §1a, §3 Theme H, §6; `raw/internal.md` §2.3, §3.2; `raw/ads.md` §2.5; `raw/reddit.md` §2(g).

**A4. Same number for decades**
- *Thought:* The longer you keep a number, the more lists copy it. · *Direction:* SP · *Bundle:* none yet · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39]; spam-a also asks "How long have you had your phone number?" [raw/internal.md:236] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US); PR04 dozens of sites, no count · *Money (dated):* $262 / 1 purchase (CP book, 05.11) [audit/sales.md:56]
- *Type:* Pain / Curiosity · *Persona:* P1 · *Awareness:* Unaware → Problem aware
- *Core message:* If you've had the same number for 10, 20, 30 years, it's been copied to list after list.
- *Emotional trigger:* recognition, mild alarm.
- *Mechanism:* old numbers accumulate listings; that's why the calls got worse over time.
- *Proof:* quiz stat (40.6% of registrants have had their number 10+ years — **INTERNAL**).
- *Formula:* Hook-Story-Offer · *Format:* UGC selfie, text static.
- *VoC:* "I was getting so many spam calls I was thinking of changing my phone number." (Hiya review, 5★) · "I've had my number for about 15 years now but I still get so many fucking spam calls it's honestly harassment." (r/Scams) · "Ive had my number for over 15 years and I don't want to change it." (r/mildlyinfuriating, s=276). Framing only (not VoC): our spam-b toast "The longer a number stays the same, the more lists it ends up on."
- *Market:* Cloaked runs "THE LONGER YOU'VE KEPT YOUR NUMBER, THE WORSE IT IS." (🏆) — execute with a 65+ peer and an identity twist ("For people who've kept one number for decades").
- *Source:* `raw/internal.md` §2.2; `raw/reviews.md` §2.11; `raw/reddit.md` §2(a); `raw/ads.md` §1.2.

**A5. The calls follow a move**
- *Thought:* You moved or bought a house, and the calls followed. · *Direction:* SP · *Bundle:* none yet · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US) · *Money (dated):* $172 / 0 (CP book, 05.11) [audit/sales.md:57]
- *Type:* Pain / Situational · *Persona:* P1, P3 · *Awareness:* Unaware
- *Core message:* You moved, bought a house or changed jobs — and suddenly strangers have your new address and call more.
- *Emotional trigger:* violated privacy.
- *Mechanism:* new records (deeds, utilities, change of address) feed people-search sites.
- *Proof:* public VoC supports the pattern (licence renewal, mortgage, new car, house purchase — Reddit, Nomorobo review); ⚠️ internal Notion note: a recent move/job change applied to 100% of early payers vs ~43% of registrants (n small, not causal).
- *Formula:* PAS · *Format:* chat mock ("heard you just moved"), UGC.
- *VoC:* "After going through the process of buying a house, my robo calls went up to 12-15 PER DAY" (Nomorobo review) · Privacy Bee's 368-day chat mock "Hey, John I heard you just moved into a new home?".
- *More VoC (Reddit):* "I renewed my Driver's License online today, which required providing my phone number. I've received 9 spam calls in the one hour since sharing my number." (r/mildlyinfuriating, s=826) · "The other day I applied for a new morrgage on a vacation/second home. Within minutes I've begun getting spam to the tune of 30+ calls/texts a day." (r/personalfinance, s=130)
- ⚠️ *Hypothesis:* targeting by life event isn't available on Meta; this is a creative angle only.
- *Source:* `raw/internal.md` §1.2; `raw/reviews.md` §2.11; `raw/reddit.md` §2(b); `raw/ads.md` §1.4.

**A6. Get your phone back (as a feeling)**
- *Thought:* Imagine leaving your phone face-up on the table again. · *Direction:* SP · *Bundle:* L6 · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US); PR05 as a feeling, never 'silent' or 'calls stop' · *Money (dated):* $2,108 / 14 / $151; without PP_43-3 $250 / 0 (CP book, 05.11) [audit/sales.md:51]
- *Type:* Aspiration · *Persona:* P1 · *Awareness:* Problem aware
- *Core message:* Imagine leaving your phone face-up on the table again. Fewer lists, fewer strangers, more calm.
- *Emotional trigger:* relief, peace.
- *Mechanism:* removal requests + ongoing checks reduce exposure; we never promise silence.
- *Proof:* 🔒 real member story; category success language.
- *Formula:* BAB · *Format:* cinematic UGC (morning kitchen), testimonial (🔒 real).
- *VoC:* "I could not use my phone. This is my first day in a year of peace." (Robokiller review, 5★) · "Love it, my phone is finally silent." (review)
- ⚠️ *Compliance:* don't say "silent", "zero calls", "calls stop". Say "pick up without bracing yourself".
- *Source:* `raw/reviews.md` §4a; `raw/reddit.md` §2(a).

**A7. Someone finally has your back**
- *Thought:* You handled this alone for years; let someone do the forms. · *Direction:* SP · *Bundle:* L6 · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39] · *Price lever:* "we do it for you" is the lever itself: 60% of payers pick "Do everything for me" [raw/internal.md:168]; no refund (PR09) and no price (PR10) in the ad · *Feature:* PR02 we send removal requests as your authorized agent (US); PR16 assistant · *Money (dated):* $93 / 0 (CP book, 05.11) [audit/sales.md:57]
- *Type:* Aspiration · *Persona:* P1, P2 · *Awareness:* Problem → Solution aware
- *Core message:* You've handled this alone for years. Let us do the forms, the follow-ups and the follow-up checks.
- *Emotional trigger:* relief, dignity.
- *Mechanism:* authorized-agent filing; no opt-out paperwork.
- *Proof:* 🔒 setup walkthrough; FAQ "We act as your authorized agent".
- *Formula:* BAB · *Format:* AI presenter / UGC, explainer.
- *VoC:* "They are doing what I could never do on my own and doing it quickly." (Incogni review) · "As a senior citizen, I don't have the time or knowledge to weed out every cyber threat. Guardio does it for me." (Guardio review) · 60% of payers choose "Do everything for me" (**INTERNAL**) · "I'm able and willing to pay a premium to have someone else do it for me." (r/privacy)
- *Source:* `raw/reviews.md` §4d; `raw/internal.md` §2.2; `raw/reddit.md` §2(e).

**A8. Harder to find, harder to fool**
- *Thought:* Scammers pick the people they can look up. Be harder to find. · *Direction:* DB · *Bundle:* L1 · *Offer:* quiz → free email check as the first look (PR01); the check does not search broker sites [presets/product_truth.json:19] · *Quiz:* data-a → "I want my address & phone off the internet" [code/lib/secure/quiz-data-a.ts:37-42]; data-a direct sold 0 on $1,043 [raw/internal.md:604] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US); PR04 dozens of sites, no count · *Money (dated):* not tested: $0–$100, 0 purchases (CP book, _WEB, to 05.11) [audit/sales.md:58]
- *Type:* Aspiration · *Persona:* P3, P2 · *Awareness:* Solution aware
- *Core message:* Scammers pick the people they can look up. Be the one they can't.
- *Emotional trigger:* safety, quiet confidence.
- *Mechanism:* scams use public details to sound real; removing them makes the pitch weaker.
- *Proof:* FTC: business impersonation is the most often reported phone-scam loss type for 60+ (40% of loss reports).
- *Formula:* FAB · *Format:* explainer static, "harder to look up" metaphor video.
- *VoC:* "I'm so less findable since I signed up for Privacy Bee!" (review) · "I feel less exposed" (Incogni review) · "This website has my home address, date of birth, personal number, relatives, and email address right there for anyone who looks up my first and last name, which isn't just a privacy issue but a safety issue." (r/privacy, s=425)
- *Source:* `raw/reviews.md` §4e; `raw/market.md` §1a; `raw/reddit.md` §2(a).

**A9. Quiet mind, not just a quiet phone**
- *Thought:* The worst part is not knowing which call is the real scam. · *Direction:* SC · *Bundle:* none yet · *Offer:* short answer in the ad → quiz → free email check (PR01): shows what leaked for that email [presets/product_truth.json:17] · *Quiz:* /ab/quiz-i-scam → scam-a → "I almost fell for one" [code/lib/secure/quiz-scam-a.ts:37-42] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR17 alerts on new breaches; PR16 assistant explains what to do · *Money (dated):* not tested: $0–$100, 0 purchases (CP book, _WEB, to 05.11) [audit/sales.md:58]
- *Type:* Aspiration · *Persona:* P2 · *Awareness:* Problem aware
- *Core message:* The worst part isn't the calls; it's wondering which one is the real scam. Knowing what's exposed and that it's being handled lets you breathe.
- *Emotional trigger:* peace of mind ("peace" appears 116 times in 2,208 five-star category reviews).
- *Proof:* free check + dashboard (🔒).
- *Formula:* BAB · *Format:* UGC confession.
- *VoC:* "I no longer get off the wall calls or of threatening to write checks on myself. I was getting those every day, now none & I can breathe again." (Guardio review) · "Best money spent to sleep without worries" (LifeLock review).
- *Source:* `raw/reviews.md` §4b–4c.

**A10. Even the FTC says Do Not Call won't stop scammers**
- *Thought:* Even the FTC says Do Not Call won't stop scammers. · *Direction:* SP · *Bundle:* L6 · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US); proof: FTC Do Not Call FAQ [presets/hot_questions.json:42-43] · *Money (dated):* not tested: about $15, 0 purchases (CP book, 05.11) [audit/sales.md:58]
- *Type:* Contrarian · *Persona:* P1 · *Awareness:* Solution aware (of DNC)
- *Core message:* You did the "right thing" and joined Do Not Call. It only stops companies that obey the law.
- *Emotional trigger:* vindication, surprise.
- *Mechanism:* DNC is a rule for legal telemarketers; scammers buy numbers from listings.
- *Proof:* FTC FAQ quote ✅.
- *Formula:* PAS · *Format:* text-heavy static with the FTC quote, UGC reaction.
- *VoC:* "We are on the national do not call list but that doesn't seem to help." (AARP community) · "That do not call list is total BS" (YouTube).
- *More VoC (Reddit):* "Apparently I've been registered to donotcall for 22 years. It's not doing shit." (r/LifeProTips, s=492)
- *Market:* 0 competitor creatives use the DNC angle (`raw/ads.md` §2.5).
- *Source:* `raw/market.md` §1a, §5; `raw/competitors.md` §2; `raw/reddit.md` §2(c).

**A11. It's not your fault — your details were public**
- *Thought:* You were fooled because your details were public, not because you are foolish. · *Direction:* SC · *Bundle:* L9 · *Offer:* short answer in the ad → quiz → free email check (PR01): shows what leaked for that email [presets/product_truth.json:17] · *Quiz:* /ab/quiz-i-scam → scam-a → "I almost fell for one" [code/lib/secure/quiz-scam-a.ts:37-42] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests for the details scammers use (US); PR08 first person about the pain only · *Money (dated):* not tested: $0–$100, 0 purchases (CP book, _WEB, to 05.11) [audit/sales.md:58]
- *Type:* Contrarian / Validation · *Persona:* P2 · *Awareness:* Problem aware
- *Core message:* Scammers often sound convincing because they bought details like yours. Being fooled doesn't make you foolish.
- *Emotional trigger:* shame → relief.
- *Mechanism:* the script works because of the data; take the data away.
- *Proof:* FTC: 60+ are 36% more likely to report losses to government impersonation; the story format.
- *Formula:* Hook-Story-Offer (Vindication arc) · *Format:* UGC confession / advertorial.
- *VoC:* "$5,000 later… she felt like an idiot." (YouTube) · loud victim-blaming in comments ("Why would you think you could find love online at 80? Ridiculous.") · "My parents are incredibly cautious people and I still can't believe this happened to them. If it can happen to them, it can happen to anyone." (r/Scams, s=332)
- *Source:* `raw/market.md` §1a, §3 Theme I; `raw/reddit.md` §2(g), §2(h).

**A12. Removal isn't one-and-done (honest limits)**
- *Thought:* Removal is not one-and-done; listings come back. · *Direction:* DB · *Bundle:* none yet · *Offer:* quiz → free email check as the first look (PR01); the check does not search broker sites [presets/product_truth.json:19] · *Quiz:* data-a → "I want my address & phone off the internet" [code/lib/secure/quiz-data-a.ts:37-42]; data-a direct sold 0 on $1,043 [raw/internal.md:604] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US); PR03 we keep checking, no number (the old '30 days' text is banned) · *Money (dated):* not tested: $0–$100, 0 purchases (CP book, _WEB, to 05.11) [audit/sales.md:58]
- *Type:* Contrarian / Credibility · *Persona:* P3 · *Awareness:* Solution aware
- *Core message:* Removal isn't one-and-done. Anyone who says otherwise is overselling. Listings come back; that's why we keep checking.
- *Emotional trigger:* trust through honesty.
- *Mechanism:* re-listing is the industry's reality (CR, our FAQ "that's the dirty secret of this industry").
- *Proof:* CR quote on reappearance; cadence table.
- *Formula:* FAB · *Format:* founder / expert talking head, text static.
- *VoC:* "I like the constant removal of data, but I don't like that there has to be constant removal of data." (OneRep review) · "DeleteMe does NOT really erase your online data. It only makes your data temporarily invisible to the public." (YouTube).
- *More VoC (Reddit):* "I don't enjoy paying for a service where I have to constantly double check their work." (r/privacy, about Optery)
- ⚠️ needs re-check proof; cadence unconfirmed (code 3 months, Notion ~30 days — PR03).
- *Source:* `raw/market.md` §1f, §3 Theme C; `raw/reviews.md` §3; `raw/internal.md` §5.2; `raw/reddit.md` §2(d), §2(f).

**A13. See your real result before you pay**
- *Thought:* See your real result before you pay. · *Direction:* LK · *Bundle:* L10 · *Offer:* free email check is the exact answer (PR01) [presets/product_truth.json:18] · *Quiz:* /ab/quiz-i-breach → breach-a → "Got a 'your data leaked' notice" [code/lib/secure/quiz-breach-a.ts:39-43] · *Price lever:* "see your real result before you pay"; SP grid on the paywall, never in the ad (PR10) [RULINGS:40] · *Feature:* PR01 free email check; PR17 alerts · *Money (dated):* $954 / 6 / $159, no file with 5+ purchases (CP book, 05.11) [audit/sales.md:54] · *v2 note:* DECISION §11: A13, A14, A19 move to casting, subtext or the button [audit/DECISION.md:246]. Our reading: A13 becomes the button / paywall lever ('See what leaked', 'Free email check'), not a standalone angle ❓
- *Type:* Social proof / Credibility · *Persona:* P3 · *Awareness:* Solution → Product aware
- *Core message:* No scary fake numbers. We check your actual email against known breaches and show you what we found — then you decide.
- *Emotional trigger:* trust, control.
- *Mechanism:* real breach-database check (vs Control+ "35 websites found" with no input).
- *Proof:* ✅ screen recording possible now.
- *Formula:* 4Ps · *Format:* screen recording / demo.
- *VoC:* "hey, having a payed subscription is fine and all that, but maybe try telling me BEFORE i put all my information in" (Truecaller review) · "This is an eye opener .i would never have dreamed I was so vulnerable" (Control+ review).
- *Internal:* registrants with 1+ breaches pay about twice as often as 0-breach registrants (7.0–10.5% vs 4.1–5.3%, correlation — **INTERNAL**) — the reveal is the sales moment; fix the 0-breach screen. Reddit shows how fake "free scans" feel: "Why not call it for what it is? 'Create 100% Free Account'?" (r/privacy, about Privacy Bee).
- *Source:* `raw/reviews.md` §2.10–2.11; `raw/competitors.md` §1.10; `raw/internal.md` §2.5; `raw/reddit.md` §2(f).

**A14. Someone my age figured it out**
- *Thought:* Someone my age figured it out. · *Direction:* SP · *Bundle:* none yet · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US); PR08 no made-up customer praising us · *Money (dated):* $242 / 1 purchase (CP book, 05.11) [audit/sales.md:56] · *v2 note:* DECISION §11 [audit/DECISION.md:246]. Our reading: A14 moves to casting (a presenter of the buyer's age, never the word 'seniors' [DOSSIER:942]). Sold files often show younger faces (PP_036_v3, a woman about 25) [audit/sales.md:114] ❓
- *Type:* Social proof (peer) · *Persona:* P1 · *Awareness:* Problem aware
- *Core message:* A 65–75-year-old who sounds like your neighbour explains what they found out and what they did.
- *Emotional trigger:* relatability, trust.
- *Mechanism:* peer credibility; 65+ faces are no longer rare (Aura, Control+, Onyx, 03.11).
- *Proof:* 🔒 real member only; actors are not used in new batches without Max's word (RULINGS answer 10; FTC 16 CFR 465).
- *Formula:* Hook-Story-Offer · *Format:* UGC talking head 65+.
- *VoC:* "I am 76 and could follow their directions." (Guardio review) · "Easier for a senior to work with that is not high techie." (LifeLock review).
- ⚠️ *Internal:* videos that *address* seniors failed ($499/payment, #134) — the presenter can be 65+, the words must not say "seniors". Seniors' own voice is about competence: "If you're not in my contact list, I don't pick up and I'm 73" (r/Scams).
- *Source:* `raw/reviews.md` §4g; `raw/ads.md` §2.5; `raw/internal.md` §1.3; `raw/reddit.md` §2(g).

**A15. We will never call you**
- *Thought:* In a world of scam calls, we never call you. · *Direction:* SC · *Bundle:* none yet · *Offer:* short answer in the ad → quiz → free email check (PR01): shows what leaked for that email [presets/product_truth.json:17] · *Quiz:* /ab/quiz-i-scam → scam-a → "I almost fell for one" [code/lib/secure/quiz-scam-a.ts:37-42] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR24 'we never call you' is unknown until a source exists: do not use [parts/s19_promises.md:33] · *Money (dated):* not tested: $0–$100, 0 purchases (CP book, _WEB, to 05.11) [audit/sales.md:58]
- *Type:* Credibility · *Persona:* P2, P3 · *Awareness:* Product aware
- *Core message:* In a world of scam calls, here's our rule: no salesperson, no phone calls, no one asking for a code.
- *Emotional trigger:* safety, trust.
- *Proof:* policy statement ❓verify operations.
- *Formula:* FAB · *Format:* static card, paywall block.
- *Mechanism:* trust grows when the brand behaves unlike a scammer: no calls, no codes, no pressure.
- *VoC:* "I get e-mails from sources posing as Norton.What can you do that will ensure contact from you is not a scam?" (Norton review, 3★) · "I find it ridiculous an app to prevent scams is one itself." (Guardio review, 1★) · "So… who protects you from your identity protection service?" (r/IdentityTheft, s=142)
- *Source:* `raw/reviews.md` §2.8–2.9; `raw/reddit.md` §2(d); `raw/competitors.md` §4.

**A16. How did that caller know your name?**
- *Thought:* The caller used your name because it was listed next to your number. · *Direction:* SC · *Bundle:* L3 · *Offer:* short answer in the ad → quiz → free email check (PR01): shows what leaked for that email [presets/product_truth.json:17] · *Quiz:* /ab/quiz-i-scam → scam-a → "I almost fell for one" [code/lib/secure/quiz-scam-a.ts:37-42] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US): take away what they used · *Money (dated):* $1,932 / 8 / $241; without PP_72-1 $729 / 1; weak as a direct hook (CP book, 05.11) [audit/sales.md:52, :127]
- *Type:* Fear / Curiosity · *Persona:* P2 · *Awareness:* Problem aware
- *Core message:* Callers who use your name may not have guessed. Some sites list phone numbers next to names and addresses.
- *Emotional trigger:* fear, violation.
- *Proof:* screenshot of a people-search listing (blurred, consented team member).
- *Formula:* PAS · *Format:* advertorial / story, not a direct banner.
- *VoC:* "How do they know you live in that area and use those tolls? … How did they know my car and my phone number which I recently changed?" (YouTube)
- *Internal test:* as a direct hook it was weak — PP_30 "Here's why scammers already know your name." $613.71 / 3 / $204.57; PP_031 $199 / 0 (**INTERNAL**). ⚠️ Retest only inside a story/advertorial (where Guardio carries it).
- *Mechanism:* the listing explains the caller's knowledge; removing it weakens the script.
- *More VoC (Reddit):* "Almost immediately after I got home my wife and I started getting phone calls from Florida asking us 'Would you like to sell your property at (grandmas address)' and addressing us by name." (r/Scams)
- *Source:* `raw/market.md` §3 Theme K; `raw/reddit.md` §2(a); `raw/ads.md` §3.

**A17. The breach letter / your SSN is already out there**
- *Thought:* Old breaches plus public listings make a convincing scam. · *Direction:* LK · *Bundle:* L10 · *Offer:* free email check is the exact answer (PR01) [presets/product_truth.json:18] · *Quiz:* /ab/quiz-i-breach → breach-a → "Got a 'your data leaked' notice" [code/lib/secure/quiz-breach-a.ts:39-43] · *Price lever:* "see your real result before you pay"; SP grid on the paywall, never in the ad (PR10) [RULINGS:40] · *Feature:* PR17 alerts; PR18 password check; PR15 no insurance or credit in the base plan; never 'we remove it from the dark web' [DOSSIER:975] · *Money (dated):* not tested: about $98, 0 purchases (CP book, 05.11) [audit/sales.md:58]
- *Type:* Fear / Urgency · *Persona:* P2, P3 · *Awareness:* Problem aware
- *Core message:* Old breaches may have exposed SSNs and passwords; public listings can add an address and phone. Together they make a convincing scam.
- *Emotional trigger:* fear, urgency.
- *Mechanism:* breach + listing = a full profile; check the breach part free, remove the listing part.
- *Proof:* FTC; our live breach check (email only); a breach news story only while it is under 2 weeks old, with its date.
- *Formula:* PAS · *Format:* news-style static (no fake news branding), UGC reaction.
- *VoC:* "What good is it to find out if your SS number was stolen? … Can you steal it back?" (YouTube) · "Why is NPD selling my SSN in the first place?" (YouTube, 636 likes).
- ⚠️ *Compliance:* we don't remove anything from the dark web or breach dumps; CEO note 01.10 asks for SSN / bank / Instagram fears — "not tested yet". Scammers now use "your SSN was exposed / the dark web" as the hook itself ("He says let me check if your name comes up in on the dark web of other leaked data." — r/Scams, s=37) — never sound like that pitch.
- *Source:* `raw/market.md` §1g, §3 Theme J; `raw/reddit.md` §2(h); `raw/internal.md` §3.3.

**A18. Spam is the symptom, scam is the danger, your listing is the cause**
- *Thought:* Spam is the symptom, scam is the danger, your listing is the cause. · *Direction:* SP · *Bundle:* L7 · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US); PR04 dozens of sites, no count · *Money (dated):* $5,756 / 41 / $140, 2 files with 5+; holds winner PP_59-2 ($414 / 7 / $59); without PP_51-1 $2,333 / 13 / $179 (CP book, 05.11) [audit/sales.md:50, :12]
- *Type:* New mechanism · *Persona:* P1, P2 · *Awareness:* Problem → Solution aware
- *Core message:* The spam calls you hate are the same pipeline scammers use. Cut the cause and you're harder to reach for both.
- *Emotional trigger:* clarity ("aha").
- *Mechanism:* bridges the CEO's "scam" framing with the data that says the spam-calls entry pays.
- *Proof:* FTC: phone fraud has the highest median loss for 60+ ($3,000 in 2025 — FTC, report 19.10.2026).
- *Formula:* PAS → FAB · *Format:* explainer (diagram), AI presenter.
- *VoC:* "I was getting so many Spam calls that I needed a service that would remove me from all the list out there of people that sell our information." (Cloaked review, 5★) · "That's when it hit me that all of those questions could be answered with information on data broker websites and LinkedIn or google search." (r/privacy, after a card-account takeover) · our quiz: 65.7% of payers say "someone sold it" (**INTERNAL**). Market evidence (not VoC): Guardio's winning VO "Are you getting spam calls? It means your information was leaked…".
- *Source:* `raw/reviews.md` §2.7; `raw/reddit.md` §2(h); `raw/internal.md` §2.2; `raw/ads.md` §1.1.

**A19. The re-check loop**
- *Thought:* Listings come back, so we keep looking. · *Direction:* DB · *Bundle:* none yet · *Offer:* quiz → free email check as the first look (PR01); the check does not search broker sites [presets/product_truth.json:19] · *Quiz:* data-a → "I want my address & phone off the internet" [code/lib/secure/quiz-data-a.ts:37-42]; data-a direct sold 0 on $1,043 [raw/internal.md:604] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR03 we keep checking: status unknown, no number · *Money (dated):* not tested: $0–$100, 0 purchases (CP book, _WEB, to 05.11) [audit/sales.md:58] · *v2 note:* DECISION §11 [audit/DECISION.md:246]. Our reading: A19 moves to subtext, not an angle; only without a number until the re-check period is answered (PR03: code 3 months, Notion ~30 days) ❓
- *Type:* New mechanism / Comparison · *Persona:* P3 · *Awareness:* Solution aware
- *Core message:* Listings come back, so we keep checking. (Cadence unconfirmed: code 3 months, Notion ~30 days — no number in copy until Max answers, PR03; OneRep and Optery also re-scan monthly — never claim "only we".)
- *Emotional trigger:* reassurance.
- *Proof:* competitor cadences (public) ✅; ours 🔒.
- *Formula:* FAB · *Format:* comparison static / calendar visual.
- *VoC:* "I brought these sites up to them and they then addressed them, but later they popped up again and I had to notify them again." (Bogleheads) · "I currently have 140 scheduled follows. That's 140 data brokers that will just put your data back up on their site, after you told them to take it down." (r/privacy)
- *Mechanism:* re-listing happens; a shorter loop catches it sooner.
- *Source:* `raw/competitors.md` §1, §4; `raw/market.md` §5; `raw/reddit.md` §2(d).

**A20. Blocker apps vs source + protection**
- *Thought:* Blocker apps guess at the phone and sometimes stop your doctor. · *Direction:* SP · *Bundle:* L6 · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US); PR06 the app only as the site says, never 'the app blocks calls' · *Money (dated):* not tested: $0–$100, 0 purchases (CP book, _WEB, to 05.11) [audit/sales.md:58]
- *Type:* Comparison / Switching · *Persona:* P1 · *Awareness:* Solution aware
- *Core message:* Blocker apps only guess at the phone — and sometimes stop your doctor. We start with the sites that list your number. (The app layers on the homepage are not in stores yet — PR06.)
- *Emotional trigger:* relief from a known annoyance.
- *Proof:* review quotes; App Store vs Trustpilot rating gap.
- *Formula:* Before/After · *Format:* split-screen comparison.
- *VoC:* "Robokiller blocked an urgent and important call from a hospital. All the while, it let in a bunch of spam calls from 'debt consolidators.'" (review) · "Signed up for 7 day trial. Forgot to cancel. On day 8 I saw my card was charged for 1 YEAR of service at $137." (review)
- *Mechanism:* removal works upstream, so nothing on your phone decides who gets through.
- *More VoC (Reddit):* "I decided to keep it off after a hospital was getting blocked with a call about my mom." (r/iphone)
- ⚠️ No competitor names or logos in ads.
- *Source:* `raw/reviews.md` §2.11, §3; `raw/reddit.md` §2(c).

**A21. Paid for a removal service and couldn't tell if it worked?**
- *Thought:* Paid for removal and could not tell if it worked? · *Direction:* DB · *Bundle:* none yet · *Offer:* quiz → free email check as the first look (PR01); the check does not search broker sites [presets/product_truth.json:19] · *Quiz:* data-a → "I want my address & phone off the internet" [code/lib/secure/quiz-data-a.ts:37-42]; data-a direct sold 0 on $1,043 [raw/internal.md:604] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR23 the account screen with statuses is not proof (partly simulated): blocked until real proof exists · *Money (dated):* not tested: $0–$100, 0 purchases (CP book, _WEB, to 05.11) [audit/sales.md:58]
- *Type:* Comparison / Switching · *Persona:* P3 · *Awareness:* Product aware (of competitors)
- *Core message:* If you never saw what was found, filed and re-checked, you were paying on faith. See every step.
- *Proof:* 🔒 dashboard recording (statuses are partly demo today — PR23).
- *Formula:* 4Ps · *Format:* screen recording.
- *VoC:* "How do we know incogni actually works? we dont get confirmation from these companies saying info removed." (YouTube) · "Gave me a report saying every site was 'clean'… 95% of them had my info on them." (DeleteMe review) · "But after 3 months I still found my info on FastPeopleSearch and TruthFinder." (r/Optery)
- *Emotional trigger:* relief from paying on faith.
- *Mechanism:* a visible record: found → filed → re-checked.
- *Source:* `raw/market.md` §3 Theme D; `raw/reviews.md` §3; `raw/reddit.md` §2(f).

**A22. The morning call ritual**
- *Thought:* Before your coffee, the first fake call. · *Direction:* SP · *Bundle:* L6 · *Offer:* quiz → free email check against known breaches (PR01); bridge: we ask the sellers to take the number down (PR02), first a free look at what leaked [presets/product_truth.json:16] · *Quiz:* /q/spam-a → "What brings you here today?" → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US) · *Money (dated):* $895 / 7 / $128, no file with 5+ (CP book, 05.11) [audit/sales.md:53]
- *Type:* Situational · *Persona:* P1 · *Awareness:* Problem aware
- *Core message:* Before your coffee, the first fake call. Here's why numbers like yours get dialed.
- *Emotional trigger:* recognition.
- *Formula:* Hook-Story-Offer · *Format:* timestamped UGC / cinematic.
- *VoC:* "They start calling me early in the morning. I wake to scam callers 😡" (YouTube) · "they start as early as 3 or 4am and go all the way til like 11pm at night daily." (r/Scams)
- *Mechanism:* numbers listed for sale get dialed early and often; removal goes after the listing.
- *Proof assets:* FTC phone-loss stat ($3,000 median for 60+, 2025 data).
- *Source:* `raw/market.md` §3 Theme H; `raw/reddit.md` §2(a).

**A23. After the near-miss**
- *Thought:* A grandmother almost wired money to a 'grandson'; they knew the family. · *Direction:* SC · *Bundle:* L9 · *Offer:* short answer in the ad → quiz → free email check (PR01): shows what leaked for that email [presets/product_truth.json:17] · *Quiz:* /ab/quiz-i-scam → scam-a → "I almost fell for one" [code/lib/secure/quiz-scam-a.ts:37-42] · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US): take away what they used, never 'prevents grandparent scams' [DOSSIER:1038] · *Money (dated):* $158 / 0 (CP book, 05.11) [audit/sales.md:57]
- *Type:* Situational / Story · *Persona:* P2, P4 · *Awareness:* Unaware → Problem aware
- *Core message:* A grandmother almost wired money to a "grandson". The scam worked because they knew the family. Here's what she did next.
- *Emotional trigger:* fear → relief (Redemption arc).
- *Formula:* Hero's Journey / Hook-Story-Offer · *Format:* advertorial, UGC story.
- *VoC:* "I am an 82 yr old grandmother had this experience 2 days ago thank God they did not get the money but it has left me and my husband emotionally Traumatized." (YouTube).
- *Mechanism:* the scam worked because family details were findable ("Everyone's information is out there. There are even websites that specifically say who your relatives are." — r/Scams).
- *Proof assets:* FTC: ~17% of reports for people 80+ are filed by someone else (2025 data, report 19.10.2026).
- ⚠️ No promise that removal prevents grandparent scams; show it as "take away what they used".
- *Source:* `raw/market.md` §1a, §3 Theme I; `raw/reddit.md` §2(h).

**A24. The romance scammer knew his street**
- *Thought:* The romance scammer knew his street because it was public. · *Direction:* SC · *Bundle:* none yet · *Offer:* short answer in the ad → quiz → free email check (PR01): shows what leaked for that email [presets/product_truth.json:17] · *Quiz:* unknown: the route of the Guardio-copy advertorial is not in our sources; look in the CP book sheet 'Тестирование концептов (Guardio' and the campaign destination in the ad account · *Price lever:* "we do it for you"; paywall SP grid, -40% on the first payment only, never in the ad (PR10) [RULINGS:40] · *Feature:* PR02 removal requests (US); PR08 first person about the pain only · *Money (dated):* $540 / 3 / $180, advertorial (CP book, 05.11) [audit/sales.md:55]
- *Type:* Curiosity / Story · *Persona:* P2 (men 50–70 living alone; also women 65+ living alone) · *Awareness:* Unaware
- *Core message:* A lonely man meets someone online; she knows things she shouldn't — because they were public.
- *Emotional trigger:* loneliness → betrayal → clarity.
- *Proof:* FTC: nearly 60% of people who reported losing money to a romance scam said it started on social media; AARP: nearly 1 in 10 adults 50+ hit by romance-scam asks.
- *Formula:* Story advertorial · *Format:* "Click to Read" advertorial + long text.
- *VoC:* "I am experiencing feelings of embarrassment and profound sadness. I am seeking to unburden myself by expressing these thoughts. Please be kind. I know it was foolish." (r/Romancescam, s=51) · "She was vulnerable. She's been lonely, and smartphones and social media are still pretty new to her." (r/Scams, about a 73-year-old mother, s=144) · "Remember: A scammer couldve easily obtained her address online too." (r/Scams). Market evidence (not VoC): Guardio network ad "…Men like me - alone, older, grieving - we don't see the trap until it's too late." (🏆).
- *Internal:* all 3 purchases of the Guardio-copy test came from the romance advertorial (PP_073/074/075, "Mark, 51") — tiny sample ⚠️; agreement #5 of the 01.10 meeting: test "Romance 3" with current materials (`meetings/2026-10-01-max-nikita.md`). ⚠️ Moderation: PP_074_GA2_v1 was disapproved for an AI portrait read as a public figure's likeness.
- *Source:* `raw/ads.md` §1.1; `raw/internal.md` §3.2, §6.4; `raw/market.md` §1a, §1d; `raw/reddit.md` §2(h).

---

## 12. Hook bank

Tags: **[UA]** Unaware · **[PA]** Problem aware · **[SA]** Solution aware · **[PrA]** Product aware · **[MA]** Most aware (retargeting only: people who took the check or saw the paywall) · P1–P4 personas. All hooks are first lines only (no CTA), 3–10 words. 🔒 = needs a real proof asset. **Tested:** = a close version already ran (**INTERNAL**, Meta).

**Three rules for every hook below**
1. **Exposure rule.** Any hook about your address, number or "what's out there" must name the free step honestly in the body: "Start with a free check of your email against known data breaches." The free check does not scan phone numbers, names or addresses. (No disclaimer line — cancelled by Max 02.10.)
2. **Viewer rule.** Never state as fact that the viewer was scammed, hacked, found or is a certain age. Keep "may / many / some" in the hook or the first body line ("usually" overstates the cause).
3. **Medicare rule.** "Medicare" only in quotes and as the *fake* caller ("fake 'Medicare' calls"), in one sentence with the word call (PR13). No logos, cards, agency look-alikes or implied affiliation.

### Problem agitation (9)
*Grounding:* "We get 8 to 15 spam phone calls Monday through Friday!" (AARP community); 93.5% of spam-b registrants blocked a number, then got the same call from a new one (**INTERNAL**); "Spam calls and texts have gotten out of control. It's getting harder to contact real people too, because they don't pick up when it's an unknown number." (YouTube, 339 likes); 82% ignored important calls out of fear (Truecaller survey).
1. "Eight calls before lunch. None were real." [PA][P1]
2. "You blocked them. They called from a new number." [PA][P1]
3. "Your phone rings. You're scared to answer." [PA][P1]
4. "Fake 'Medicare' calls before breakfast again?" [PA][P1]
5. "Scared to miss the doctor. Scared to pick up." [PA][P1]
6. "Ten calls a day isn't bad luck." [PA][P1]
7. "Every unknown number could be the real scam." [PA][P2]
8. "Same pitch. New number. Every single day." [PA][P1]
9. "Your address may be one search away." [UA][P3] *(exposure rule)* → body: "Start with a free check of your email against known data breaches."

### Confession / "I used to…" (6)
*Grounding:* "She still answers every phone call she gets…" (AgingCare); "I have blocked 1500+ numbers, but I still receive both." (Truecaller review, 3★); "$5,000 later… she felt like an idiot." (YouTube); "I recently received that exact scammy text, and I don't even drive." (YouTube, 1.4K likes).
10. "I used to answer every call. Not anymore." [UA][P1]
11. "I blocked hundreds of numbers. Nothing changed." [PA][P1] *Tested:* close to PP_31 "3 years blocking spam calls like an idiot" ($1,401 / 16 / $88)
12. "I almost paid a fake toll text." [PA][P2]
13. "I felt stupid. Then I learned how they found me." [PA][P2]
14. "I didn't know my address was online." [UA][P3] *(exposure rule)* → body: "Start with a free check of your email against known data breaches."
15. "I kept my number 25 years. So did the lists." [UA][P1]

### Contrarian / myth-busting (6)
*Grounding:* "Blocking doesn't help, after blocking Im getting 10 times more calls and messages" (YouTube); FTC: "being on the Registry won't stop calls from scammers"; "Simply, I don't answer my phone unless I absolutely know who's calling." (YouTube, 993 likes); "DeleteMe does NOT really erase your online data." (YouTube, 911 likes).
16. "Stop blocking spam calls. Do this first." [SA][P1] *Tested:* PP_055 "Stop blocking spam calls. Read this first." ($259 / 3 / $86)
17. "Blocking hides one caller. Not your number." [SA][P1]
18. "Do Not Call can't stop scammers. Here's why." [SA][P1]
19. "Changing your number usually isn't the fix." [SA][P1]
20. "Ignoring unknown calls isn't protection." [SA][P1]
21. "Nobody can delete you once. Here's what works." [SA][P3]

### Question (6)
*Grounding:* autocomplete "how did scammers get my phone number" and "why am i getting so many phone calls about medicare today"; 40.6% of registrants have had their number 10+ years (**INTERNAL**); "She still answers every phone call she gets" (AgingCare).
22. "How did that caller know your name?" [PA][P2] *Tested:* PP_30 ($613.71 / 3 / $204.57) and PP_031 ($199 / 0) — retest only inside a story/advertorial (A16)
23. "Had the same phone number for 10+ years?" [UA][P1]
24. "Why are fake 'Medicare' calls back this month?" [PA][P1]
25. "Where do scam callers get your number?" [PA]
26. "Do you still pick up unknown numbers?" [UA][P1]
27. "How much can one search reveal about you?" [UA][P3] *(exposure rule)* → body: "Start with a free check of your email against known data breaches."

### Bold statement (5)
*Grounding:* "$5,000 later… she felt like an idiot." (YouTube); the victim-blaming climate we push against: "Why would you think you could find love online at 80? Ridiculous." (YouTube, 42 likes); FTC: phone fraud has the highest median loss for 60+ ($3,000, 2025 data).
28. "Spam calls are how scams find you." [PA]
29. "Smart people get fooled. Usually their details were public." [PA][P2]
30. "Being careful isn't enough anymore." [PA][P2]
31. "Scammers shop for targets online." [PA]
32. "Your address shouldn't be one search away." [UA][P3] *(exposure rule)* → body: "Start with a free check of your email against known data breaches."

### Social proof / credibility (5)
*Grounding:* AARP Research 2025 (95% of 50+ got a scam or illegal robocall in the past year); Pew 2025 (68% get scam calls at least weekly); FTC DNC FAQ; Pew 2025 (20% of adults get scam texts daily; 31% get scam calls at least daily). On-site trust numbers are NOT allowed (PR07).
33. "Nearly everyone over 50 got a scam call last year." [PA]
34. "Two in three adults get scam calls every week." [PA]
35. "Even the FTC says Do Not Call won't stop them." [SA][P1]
36. "1 in 5 adults get a scam text every day." [PA] (Pew 2025: 20% daily by text)
37. "Nearly 1 in 3 adults get a scam call daily." [PA] (Pew 2025: 31% at least daily)

### Data / numbers / specificity (5)
*Grounding:* FTC Protecting Older Consumers (2025 data, report 19.10.2026); FBI IC3 2025; YouMail 2025; Hiya 2026. Attribute the source in the body.
38. "$3,000: the typical phone-scam loss over 60." [PA] (FTC, median, 2025 data)
39. "Americans over 60 reported losing $7.7 billion." [PA] (FBI IC3 2025) ⚠️ Aura already uses this number
40. "52.5 billion robocalls in one year." [UA] (YouMail 2025)
41. "9.9 unwanted calls a week. Sound familiar?" [PA] (Hiya 2026, vendor survey)
42. "Per person, phone scams cost older adults most." [PA][P4] (FTC 2025: highest median loss for 60+; #1 contact method by losses for 80+; in total, social media costs more)

### Before / After framing (5)
*Grounding:* "Blocking doesn't help…" (YouTube); "I've put in a good several dozen hours manually removing myself…" (Bogleheads); "I don't have to analyze every incoming number for my calls." (Control+ review, 5★).
43. "Blocking: one number at a time. Removal: at the source." [SA]
44. "Before: you screened every call. After: you stopped bracing." [PA][P1] (a feeling, not a call-count promise)
45. "DIY: hours of forms. Us: we file them." [SA][P3]
46. "Then: listed for anyone. Now: removal requested." [SA][P3]
47. "Old way: hang up. New way: the source." [SA][P1]

### Fear / warning (5)
*Grounding:* FTC alert (28.09.2026): health-insurance scams pick up during Open Enrollment; FTC: bank impersonation brings the highest losses among business-impersonation scams for 60+; "This recently happened to my 84 year old grandma… She was worried sick." (YouTube).
48. "Fake 'Medicare' calls pick up this season." [PA][P1]
49. "That 'bank fraud' call may know your address." [PA][P2]
50. "A real-sounding grandson. A fake emergency." [PA][P4]
51. "Your SSN may already be in an old breach." [PA][P2] (body: the free check shows which known breaches your *email* appears in — never promise an SSN check)
52. "The caller may already know your street." [PA][P2]

### Identity / status (5)
*Grounding:* "I am 62 years old and I am not a tech savvy person but I feel that you have my back." (McAfee review, 5★); 40.6% had the same number 10+ years (**INTERNAL**); "I have to keep after my elderly mother that if she doesn't recognize a number on the caller ID-- DONT PICK UP." (YouTube).
53. "For people who've kept one number for decades." [UA][P1]
54. "Not tech-savvy? You don't need to be." [PA][P1]
55. "For anyone tired of screening their own phone." [PA][P1]
56. "For the one who protects everyone else." [PA][P4]
57. "For people who'd rather not be easy to find." [SA][P3]

### New mechanism / "here's why" (4)
*Grounding:* "Att literally sold my phone number to data brokers." (YouTube); "I was getting so many Spam calls that I needed a service that would remove me from all the list out there of people that sell our information." (Cloaked review, 5★); 65.7% of payers say "someone sold" their number (**INTERNAL**). Market evidence (not VoC): Guardio's winning VO "Are you getting spam calls? It means your information was leaked…".
58. "The real reason blocking alone never fixes it." [SA]
59. "Why the calls come back after you block." [PA][P1]
60. "Removal is a cycle, not a one-time fix." [SA][P3]
61. "Why your number keeps landing on lists." [PA][P1]

### Time-to-value / instant result (4)
*Grounding:* 110 of 113 payers paid the day they registered (**INTERNAL**); "hey, having a payed subscription is fine and all that, but maybe try telling me BEFORE i put all my information in" (Truecaller review, 1★).
62. "See your results before you pay a cent." [PrA][P3]
63. "Your removal plan is one step away." [MA] (retargeting)
64. "Free check today. No card needed." [PA]
65. "We file the requests. You don't." [PrA]

### Permission / validation (4)
*Grounding:* "If it's important they will leave a message" (YouTube, 993 likes); "$5,000 later… she felt like an idiot." (YouTube); 60% of payers choose "Do everything for me" (**INTERNAL**).
66. "It's okay to let someone else handle the lists." [PA][P1]
67. "If a scammer found you, it's not your fault." [PA][P2]
68. "You're allowed to answer your phone in peace." [PA][P1]
69. "It's okay to stop doing this alone." [PA][P1]

### Command / direct order (4)
*Grounding:* Guardio's #1 ad "Here's why you should never block your spam calls." and our PP_036 "HOW TO GET RID OF SPAM CALLS"; CTA rule "Take the free check".
70. "Don't block the next one by hand. Read this." [SA][P1]
71. "Don't change your number yet." [SA][P1]
72. "Take the free check before you block again." [PA] (body: the check is email-based)
73. "Started your free check? Finish your plan." [MA] (retargeting)

### Situational (7)
*Grounding:* "They start calling me early in the morning. I wake to scam callers 😡" (YouTube); "I had 24 calls on Tuesday." (YouTube); "The problem with adding doctors, hospitals, ect to your contacts is that they all have 100+ different numbers they can be calling from." (YouTube, 94 likes); "After going through the process of buying a house, my robo calls went up to 12-15 PER DAY" (Nomorobo review); "My mother keeps getting calls for pharmacy Medicare." (YouTube).
74. "6:58 a.m. A fake 'Medicare' call again." [PA][P1]
75. "Waiting for the doctor. Phone says 'Unknown.'" [PA][P1]
76. "Three calls during dinner. All 'Potential Spam.'" [PA][P1]
77. "Moved recently? Why do strangers know where?" [UA][P1]
78. "The breach letter came. Now what?" [PA][P3]
79. "Fake 'Medicare' season runs to Dec 7. Finish your plan." [MA][P1] (retargeting; real date, use until Dec 7, 2026)
80. "Mom mentioned another fake 'Medicare' call." [PA][P4]

### 4C check (sample of 20 hooks and 10 messaging strings, 02.10)

Length: all 80 hooks are 3–10 words. ✓ = passes, ⚠️ = passes after the fix shown (already applied above).

| # | Hook | Clear | Concise | Compelling | Credible | Note / fix |
|---|---|---|---|---|---|---|
| 1 | "Eight calls before lunch. None were real." | ✓ | ✓ | ✓ | ✓ | situational, grounded in "8 to 15 spam phone calls" (AARP) |
| 2 | "You blocked them. They called from a new number." | ✓ | ✓ | ✓ | ✓ | 93.5% quiz pattern |
| 6 | "Ten calls a day isn't bad luck." | ✓ | ✓ | ✓ | ✓ | body: "numbers like yours are often listed" |
| 8 | "Same pitch. New number. Every single day." | ✓ | ✓ | ✓ | ✓ | — |
| 9 | "Your address may be one search away." | ✓ | ✓ | ✓ | ⚠️ | exposure rule: body names the email check |
| 13 | "I felt stupid. Then I learned how they found me." | ✓ | ✓ | ✓ | ✓ | confession; story format |
| 16 | "Stop blocking spam calls. Do this first." | ✓ | ✓ | ✓ | ✓ | tested PP_055 |
| 19 | "Changing your number usually isn't the fix." | ✓ | ✓ | ✓ | ⚠️ | was categorical → "usually" added |
| 22 | "How did that caller know your name?" | ✓ | ✓ | ✓ | ✓ | weak as a direct hook (PP_30) — story only |
| 28 | "Spam calls are how scams find you." | ✓ | ✓ | ✓ | ✓ | FTC phone-loss data |
| 29 | "Smart people get fooled. Usually their details were public." | ✓ | ⚠️ | ✓ | ✓ | 8 words; keep |
| 33 | "Nearly everyone over 50 got a scam call last year." | ✓ | ✓ | ✓ | ✓ | AARP 95% (scam or illegal robocall) |
| 36 | "1 in 5 adults get a scam text every day." | ✓ | ✓ | ⚠️ | ✓ | Pew 2025, adults; cite in body without a logo; pair with a pain line |
| 38 | "$3,000: the typical phone-scam loss over 60." | ✓ | ✓ | ✓ | ✓ | FTC median, 2025 data; attribute in body |
| 42 | "Per person, phone scams cost older adults most." | ✓ | ✓ | ✓ | ⚠️ | was "For older adults, the costliest scams start with a call.": in total social media costs more; "per person" is exact |
| 48 | "Fake 'Medicare' calls pick up this season." | ✓ | ✓ | ✓ | ✓ | FTC Open Enrollment alert; quotes on "Medicare" |
| 58 | "The real reason blocking alone never fixes it." | ✓ | ✓ | ✓ | ✓ | — |
| 64 | "Free check today. No card needed." | ✓ | ✓ | ⚠️ | ✓ | body: "a free check of your email against known breaches" |
| 72 | "Take the free check before you block again." | ⚠️ | ✓ | ✓ | ✓ | body must say the check is email-based |
| 74 | "6:58 a.m. A fake 'Medicare' call again." | ✓ | ✓ | ✓ | ✓ | — |

| String | Clear | Concise | Compelling | Credible | Note / fix |
|---|---|---|---|---|---|
| Problem 1 "You've blocked hundreds of numbers. They call from the next one." | ✓ | ✓ | ✓ | ✓ | — |
| Problem 2 "Many scam callers don't have to guess. Some sites list phone numbers…" | ✓ | ✓ | ✓ | ✓ | "many / some" instead of "often" |
| Problem 5 "The longer you've had your number, the more places it may have been shared." | ✓ | ✓ | ✓ | ⚠️ | soft claim; only our quiz copy backs it |
| Solution 1 "We ask the sites that sell your number and address to take them down…" | ✓ | ✓ | ✓ | ✓ | US only; app layer removed from the string (PR06) |
| Solution 3 "Listings come back, so we keep checking…" | ✓ | ✓ | ✓ | ⚠️ | no cadence number until confirmed (PR03) |
| Benefit 1 "Pick up the phone without bracing yourself." | ✓ | ✓ | ✓ | ✓ | feeling, not outcome |
| Benefit 2 "Stop feeling like an easy target." | ✓ | ✓ | ✓ | ✓ | — |
| Mechanism 2 "Some sites list people again from public records, so removal is not a one-time job…" | ✓ | ✓ | ✓ | ⚠️ | quiz layer only; no cadence number (PR03) |
| Urgency 1 "Medicare Open Enrollment runs Oct 15–Dec 7…" | ✓ | ✓ | ✓ | ✓ | FTC source |
| Urgency 2 "Government-imposter reports rose 40% in 2025, partly from fake toll texts." | ✓ | ✓ | ✓ | ✓ | FTC May 2026; replaces the unsourced "30–90 days" line |

None of the hooks quote site counts, promise that calls stop, name brands, state that the viewer was scammed, or ask the viewer's age. AI-voice hooks were dropped: removal does nothing against voice cloning.

---

## 13. Emotional themes for stories (UGC / long-form)

**Rule for all stories:** no on-frame label (Max 05.10, `factory/docs/decisions.md:44`); a format that needs a disclosure goes to production only by Max's decision (RULINGS answer 9). First person about the pain is fine; first person about the product's result is not, and no invented customer praises the product (PR08; FTC 16 CFR 465). Use synthetic or consenting people; no real brand names, no fake news branding, no invented PersProtect reviews; the product appears late and honestly ("then they had removal requests filed, and the checks kept going").

**1. Liberation — "Trapped by the ringing phone → free to pick up again"**
- *Arc:* Trapped → Free · *Core trigger:* the morning call ritual; screening every ring.
- *Scenario:* Ray, 71, keeps his phone face-down at breakfast. He misses the pharmacy twice. His granddaughter shows him his own number and address on a people-search site. He takes the free check, sees two old breaches, and lets PersProtect file removal requests. Weeks later he leaves the phone face-up — he still gets some calls, but he no longer feels hunted.
- *Best persona:* P1 · *Structure:* Hook-Story-Offer.

**2. Vindication — "I felt stupid → it wasn't me, my details were public"**
- *Arc:* Shame → Confidence · *Core trigger:* a near-miss with a caller who knew everything.
- *Scenario:* Linda, 68, almost confirms her bank login to a "fraud department" caller who knew her address and her late husband's name. She's ashamed and tells no one. Then she learns those details were listed on sites anyone can search. "I wasn't careless. I was listed." She has removal requests sent and tells her sister.
- *Best persona:* P2 · *Structure:* PASTOR.

**3. Discovery — "How did he know my street? → the answer was public"**
- *Arc:* Confusion → Clarity · *Core trigger:* romance / personal-detail scam.
- *Scenario:* Mark, 58, divorced, chats with a woman online who mentions his street and his daughter's name. It feels like fate — until she needs money. A friend shows him the people-search listing with all of it. He reports the account, takes the free check and has removal requests filed.
- *Best persona:* P2 (men living alone) · *Structure:* Hero's Journey, long-form advertorial ("Click to Read").
- *Note:* the only Guardio-copy line that produced purchases (3 of 3, tiny sample — **INTERNAL** ⚠️). Moderation risk: an AI portrait in PP_074_GA2_v1 was disapproved as a public figure's likeness — use clearly synthetic, non-celebrity faces.

**4. Redemption / Connection — "I couldn't protect Mom → now I can, without taking over"**
- *Arc:* Guilt → Pride · *Core trigger:* parent's near-miss (grandparent scam).
- *Scenario:* Dana's mother almost wires $5,000 to a "grandson in jail". Dana feels she should have done more. Instead of changing Mom's number or taking her phone, Mom runs her own free check with Dana beside her, and they set up removal requests for both of them on a 2-person plan.
- *Best persona:* P4 ⚠️ (test with a 1–2-person offer; "The whole family" path currently preselects a 5-person plan and pays 0%).
- *Structure:* Hook-Story-Offer.

**5. Achievement / Control — "I tried everything → I finally went to the source"**
- *Arc:* Failure → Success · *Core trigger:* futility of blocking, DNC, apps.
- *Scenario:* Walt, 74, shows his notebook of 300 blocked numbers, his DNC confirmation and two cancelled blocker apps. "None of it went after why they had my number." He explains removal requests and the follow-up checks in plain words, like a neighbour over the fence.
- *Best persona:* P1 · *Structure:* PAS → Hook-Story-Offer (matches our best concept family, PP_036 / PP_31).

**Story structure (poster ads / long-form):**
```
1. SETUP (2-3 sentences) — who, where, the ringing phone
2. PROBLEM/PAIN (3-4 sentences) — the calls, the near-miss, the shame or fear
3. DISCOVERY (1-2 sentences) — "my details were listed for anyone to buy"
4. TRANSFORMATION (3-4 sentences) — free check, removal requests, follow-up checks
5. RESULT/NEW REALITY (2-3 sentences) — feeling of control (no outcome promises)
6. KICKER (1 sentence) — a line that sticks ("I wasn't careless. I was listed.")
LENGTH: 150-250 words | POV: first person about the pain only (PR08) | TONE: emotional, authentic, vulnerable | LABEL: none on the frame (Max 05.10)
```

---

## 14. Creative implications & framework guide

### Testing hierarchy
*Percentages are a planning heuristic from the TASK template, not our measured data.*
1. **HOOK** (60–70%) — first 3 seconds / first 125 characters. Our best videos keep 66–75% of users through quiz Q1 vs 45–48% for other files (**INTERNAL**); the CP note "the text hook works best, not UI or CTA" (Vlad, 24.09).
2. **ANGLE** (20–25%) — pain (A1–A5) vs aspiration (A6–A9) vs story (A23–A24).
3. **FORMAT** (10–15%) — CEO rule (01.10): **80% video / 20% static** in tests; scale/test budget 70/30.
4. **OFFER** (5–10%) — the free check is the constant; don't test price in ads.

**Message match rule:** the last frame of the creative = the first screen of the quiz ("Take the free check" / "Check if your info is exposed"). Today every ad carries the headline "Is Your Info Leaked Online?" while spam-a Q1 is about the phone — a known mismatch (**INTERNAL**). Prefer headlines that name the phone: "Why Your Phone Won't Stop Ringing" / "Find Out What's Exposed". Exposure hooks must name the email check in the body (§12 rules). The quiz itself still carries non-compliant lines (loader, email gate) — see "Live funnel copy" below; fix them before scaling message-matched creatives.

### Recommended formats by angle

| Angle | Best format |
|---|---|
| A1 Blocking alone is a losing game | Phone skit, caller vs hero (PP_036 pattern without its violations — see A3); AI presenter how-to; rude-headline poster static (PP_056 pattern — a poster, not a notification) |
| A2 Afraid to answer | UGC skit (missed pharmacy / doctor call); text-heavy static |
| A3 Fake "Medicare" season | Skit "caller vs me" (no incoming-call screen — PR13); UGC talking head 65+; topical until Dec 7 |
| A4 Same number for decades | UGC selfie 65+; typography static ("You raised a family on that number") |
| A5 Calls follow a move | Chat-mock static; UGC |
| A6 Phone back (feeling) | Cinematic UGC, morning kitchen; real testimonial 🔒 |
| A7 Someone has your back | Explainer / AI presenter; screen recording of setup 🔒 |
| A8 Harder to find | "Harder to look up" metaphor video; infographic |
| A9 Quiet mind | UGC confession |
| A10 FTC says DNC can't stop them | Text-heavy static with the FTC quote; reaction UGC |
| A11 Not your fault | UGC confession / advertorial |
| A12 Honest limits | Founder / expert talking head; text static |
| A13 Real result first | Screen recording of the real free check |
| A14 Peer 65+ | UGC talking head 65+ (real member only; actors only by Max's word) |
| A15 We'll never call you | Static card; paywall block |
| A16 How did they know your name | Advertorial / drama story, not a direct banner |
| A17 Breach letter / SSN | News-style static (our brand, no fake publisher); UGC reaction |
| A18 Symptom / danger / cause | Explainer diagram video; AI presenter |
| A19 Re-check loop | Comparison static; calendar visual (no cadence number until confirmed — PR03) |
| A20 Blockers vs source + protection | Split-screen comparison (no competitor names) |
| A21 Couldn't tell if it worked | Screen recording of dashboard 🔒 |
| A22 Morning ritual | Timestamped UGC / cinematic |
| A23 After the near-miss | Advertorial / UGC story |
| A24 Romance scammer knew his street | "Click to Read" advertorial + long primary text |

Format notes from internal data: podcast (two people) "did quite well" and isn't being tested (CEO, 01.10); notification-style statics work per file, not per series; videos that *address* seniors failed; shock-fact openings failed ($612 per payment, #121); "Google yourself" curiosity failed (PP_2, PP_28 ~ $305 CPA) (**INTERNAL**). Format economics: UGC selfie ≈ $342 per payment vs AI presenter ≈ $192 (admin registry 01.06–22.09); talking head CPA $356 vs typography static $146 (09.08–07.09) (**INTERNAL**) — prefer AI presenter / skit / typography unless a UGC test beats them. Notification-style statics: no OS, brand or SSA look-alikes; they must read clearly as an ad illustration.

### Formula selection guide
**Short-form (Meta ads, hooks):** PAS — pain-driven (A1–A5, A10, A16–A18); BAB — transformation (A6, A7, A9, A20); Hook-Story-Offer — UGC and video (A4, A11, A14, A22–A24).
**Mid-form (LP, email):** AIDA — universal; 4Ps — LP / paywall (A13, A21); FAB — mechanism (A8, A12, A15, A19); QUEST — CRM sequences for registrants who didn't pay.
**Long-form (advertorials, webinars):** PASTOR — Vindication / Redemption stories; StoryBrand SB7 — LP rewrite (the reader is the hero, PersProtect is the guide); Hero's Journey — A23, A24.
**Complex explanation:** SCQA — explainer for "why removal, why keep checking".

### Visual metaphors / scenes
- A phone face-down on a kitchen table at dawn; the same phone face-up weeks later.
- A call log stacked with "Potential Spam" / "Unknown" (generic UI, no carrier branding).
- A paper phone book next to a tablet showing a blurred people-search listing — "the phone book never had your relatives and your age".
- A price tag hanging on a house key or a phone number.
- A pile of opt-out forms and an ID photocopy — "the DIY way".
- A wall calendar with follow-up check dates circled.
- A grandfather and granddaughter at a laptop, both relaxed.
- A front porch with a "No Soliciting" sign, while the phone keeps ringing — "the sign doesn't work on the phone".
- A blurred listing card: name, age, street, relatives — then each line greyed out "removal requested".

### Proof assets to produce
1. Screen recording of the **real free check** on a consenting team member's email (with real breaches, readable at 65+ size).
2. **0-breach result screen** copy that still explains exposure (0-breach users pay ~half as often — **INTERNAL**).
3. **Dashboard recording** of real per-site statuses — only real ones: 88 of 499 catalogue sites run real removal, the rest are demo statuses (PR04, PR23; `data/array-broker-map.json`).
4. **"What we do / what we don't do"** card (honest limits: no dark-web removal, not an off switch — screening catches many calls, not all).
5. **Cadence comparison** graphic — on hold until our cadence is confirmed (PR03). Competitors for reference: Incogni 60/90 (per reviews), DeleteMe quarterly, Norton/LifeLock 90; OneRep and Optery monthly (LP only, with sources; never "typical").
6. **Real member stories 65+** with written consent and typical-results wording (FTC Endorsement Guides).
7. **Ownership & privacy statement:** "We don't run any people-search site." (❓verify first) + "We never sell your data." (already on the site, /about 05.11).
8. **"Nobody will call you" policy** block (❓ no operations source yet).
9. **DIY vs done-for-you** comparison (hours, repeats) — sourced from BADBOOL and our process.
10. A **plain-English explainer** of the authorized-agent right to opt out (from the paywall FAQ).
11. 🔒 **App protection demo** (only after an app is in the App Store / Google Play — PR06): device, OS, setup time, what a screened call and a flagged link look like, how contacts are treated, whether it works with the FB in-app browser.

### Claims & disclaimers

| Risky claim | Why | Safe version |
|---|---|---|
| "Stops spam / scam calls" | Outcome promise; #1 complaint category; FTC | "Fewer listings, fewer ways to reach you." |
| "Removed from 499 / 500+ sites" | Coverage partly simulated (internal 07.09); banned in CP rules | "Sites that sell your number" / "dozens of sites" (true: 88 live of 499 — PR04) |
| "Free" near removal | Removal is paid; no free trial in the SP grid | "Take the free email check" — "free" only next to the email check; no disclaimer line (cancelled by Max 02.10, `factory/docs/decisions.md:24`) |
| "Try it free" end cards | No trial exists (PP_036_v3 had "TRY IT FREE RIGHT NOW") | "Take the free check" |
| "You've been hacked / scammed" | Meta personal-attributes policy; CP rules | "Spam calls can mean your number is listed somewhere." (may / many, not "usually") |
| Age call-outs ("Women 55+") | Meta personal-attributes risk | Use statistics ("Per person, phone scams cost people over 60 the most" — FTC 2025), not "you are 60" |
| Brand marks (Amazon, USPS, banks, Medicare, Facebook) | Impersonation; PP_001 rejected by Meta, PP_042 disapproved | Generic "online store", "delivery company", "your bank" |
| On-site rating and review count, "people protected" count, weekly "started protection" count, member testimonials, "As seen in" list | No source in project files; Trustpilot shows 2 reviews (3.6) on 05.11; 397 payers on 06.10; FTC rule on fake reviews and indicators (16 CFR 465) | NOT allowed in new creatives (PR07); public stats with source only |
| Paywall countdown | Approved by Max 02.10 (flagged internally 21.09) | Keep on the paywall; in ads, urgency only from real reasons (Medicare season, breach news) |
| Weekly price without the charge | ROSCA / auto-renewal disclosure | "$29.99 today, then $49.99 every 3 months" (PAYWALL / LP / CRM ONLY) |
| Government / Medicare affiliation in skits | Impersonation risk (FTC / Medicare) | Heroine is "a neighbour", not "from the FTC"; "Medicare" only in quotes as the fake caller, no incoming-call screen (PR13) |
| Call / text / email / link protection ("Seven layers, one app") | ok since 11.11: app, extension, blocking of bad links and texts as on the site (PR06) | Use only the homepage's words ("Spam call labeled before you pick up"); never "blocks calls", "blocks every scam" or "never get a scam call again" |
| Quiz toasts "$16B" and "69% of victims get targeted again" | "$16B" matches FTC's ~$16B for 2025 if attributed; "69%" has no source | Attribute "$16B" to "reported to the FTC in 2025"; remove "69%" |
| Removal-progress UI ("90% / 499 brokers / Estimated time: 2 min") | Removal timer + site count (PP_036_v3) | Banned — show a real request list only |
| "Month 1, spam calls drop" (PP_056, live) | Outcome promise | Remove |
| "Americans 45+" overlay (PP_056, live) | Age reference | Check against Meta rules or remove |
| OS / brand / SSA look-alike notifications | Impersonation (PP_5-13 mimicked a store alert, PP_15-13 an SSA notice) | Generic alert clearly styled as an ad illustration |
| AI-voice fear hooks | Removal does nothing against voice cloning | Don't use as a reason to buy |
| Re-check "every 30 days" / "monthly" | Code re-checks every 3 months; Notion says ~30 days; the homepage "every day" (truth.md T1) | NOT allowed; say "We keep checking." (PR03) |
| Removal promises in AU, CA, GB | No scan or removal for non-US residents (`lib/array/engine.ts:44`) | NOT allowed outside the US; there: breach alerts, password check, AI assistant (PR11) |
| "No federal law stops it" | Inexact: no single comprehensive federal law, but narrow laws exist (CRS R48667) | NOT allowed in new batches without a lawyer (PR12) |
| "Calls will stop" / "a difference in three to six weeks" | No measurement; payers' #1 complaint is that calls continued (Notion ЛК) | NOT allowed (PR05) |
| Cloaked survey "58% don't know it's legal" | Competitor survey without a method; our quiz says the opposite (PR22) | NOT allowed |

**Live funnel copy that message-matched ads land on (fix before scaling):**
- Quiz loader "Scanning 499 broker & people-search sites" → simulated scan + site count → "Checking your email against known data breaches".
- Email gate "…and 499 broker sites selling your number" → "We'll check this email against known data breaches."
- Paywall "Automatic removal from 499 broker sites" → "Removal requests to the sites that sell your details, and we keep checking" (PR03).
- Paywall "Real-time leak & breach alerts" → "Alerts when your email shows up in a new breach" (verify speed).
- Paywall "Full identity protection in one place" and "SSN, cards, ID & health data watched 24/7" → SSN watch (US) and document watch are live (Notion «Фичи» 05.10); "health data" and "24/7" are unconfirmed → keep "SSN and ID documents watched" for the US only and drop the rest.
- Paywall "Personal AI assistant, available 24/7" → the assistant is real for all payers (Notion onboarding pp. 36, 72; PR16); "24/7" is unverified.
- spam-b (paused since 21.09 — fix before routing traffic): "SHOW ME WHO SELLS IT" (implies a phone scan), "The calls stop being dialed" (outcome promise).
- **Owner decisions, in order:** 02.10 Max approved the homepage and paywall claims as on the site; 04.11 "don't ban the numbers or the app"; RULINGS 06.11 (defaults until Max answers): trust numbers are not used in new creatives (PR07), the app only in the site's wording (PR06), the countdown stays on the paywall. **Fix list for Eugene** (merge request, only by Max's word; these live-site lines are NOT allowed in copy): "Re-checked & re-removed every 30 days", "Erased from 499", the weekly "started protection" count, the "Marcus T." testimonial with different cities, the removal promise in the spam-wwa quiz and on `/paywall-spam-wwa` for non-US traffic, "Continuous removal" on the quizo / Onyx paywall for all countries, the promise that calls will stop.

### Body copy structure (reference)
```
1. PROBLEM AMPLIFICATION (1-2 sentences) — "You've blocked hundreds of numbers. They keep calling from new ones."
2. SOLUTION INTRODUCTION (1-2 sentences) — "PersProtect asks the sites that list your number to take it down."
3. MECHANISM/HOW (1-2 sentences) — "We send the removal requests for you and keep checking." (US only)
4. BENEFIT/RESULT (1-2 sentences) — "Harder to find, harder to fool — and we do the paperwork."
5. PROOF (optional, 1 sentence) — "Even the FTC says Do Not Call won't stop scammers."
CTA: "Take the free email check." (no disclaimer line — Max 02.10)
```

---

## 15. Copy brief (for downstream prompts)

```
PRODUCT: PersProtect.com
CATEGORY: SaaS subscription (consumer privacy / data-broker removal), web funnel: Meta ad → quiz → free email breach check → paywall → Stripe
VALUE PROP: You become harder to find and harder to fool, and someone else does the paperwork. In the US we look for the people-search sites that list your name, phone number and address, send removal requests as your authorized agent and keep checking (❓ cadence unconfirmed, no number — PR03). Start with a free check of your email against known data breaches (every country). App: homepage wording only; not in the App Store or Google Play (❓ PR06).
TRANSFORMATION: "Hunted by my own phone, screening every ring" → "Harder to find, harder to fool, someone handles it"
PRIMARY PAIN: Constant spam/scam calls (fake Medicare, car warranty, bank) that blocking and Do Not Call never stopped
SECONDARY PAINS: fear of losing savings to one convincing call; shame after a near-miss; missing real calls (doctor, family); not knowing what's exposed; DIY opt-outs are endless
KEY BENEFITS: "I'm not an easy target anymore" (safety/control); "someone finally has my back" (relief/dignity); "I can stop thinking about it" (peace of mind); "I'm being shown, not sold to" (trust)
MECHANISM: (quiz / paywall layer, not banner) As your authorized agent we send opt-out requests to people-search / data-broker sites that list you — dozens of sites (88 live of 499 — PR04), US only (PR11); we keep checking and ask again when you reappear (❓ cadence — PR03); free email check against known data breaches (HIBP); breach alerts, password check and the AI assistant everywhere (PR16–PR18)
PROOF: FTC "Do Not Call won't stop scammers"; FTC median phone-scam loss 60+ $3,000 (2025 data, report 19.10.2026); FBI: 60+ reported losses $7.7B (2025); Pew 2025: 1 in 5 adults get a scam text daily, 31% a scam call daily; real HIBP-based result before paying; 30-day money-back on every payment. On-site trust numbers, testimonials and "As seen in" are NOT allowed (PR07). INTERNAL (not for ads): 65.7% of payers say "someone sold" their number, 60% want "do everything for me"
PROOF GAPS: ❓ real re-check cadence (PR03); ❓ app in a store (PR06); ❓ two-click cancel path (PR19); ❓ "we never call you" policy; dashboard statuses partly demo (PR23); ownership statement; sources for on-site trust numbers (PR07)
PRICE/MODEL: subscription per person (1/2/5): 4 weeks $24.99, 3 months $49.99, 6 months $83.32; 40% off first payment ($14.99 / $29.99 / $49.99); 30-day money-back on every payment; no trial for cold traffic; quizo / Onyx funnel: 4 / 12 / 24 weeks, first period half price, refund terms disputed (audit: first payment only; code FAQ: full refund in the first 30 days; check the live page); NO PRICE IN CREATIVES (PR10)
PRICE COPY CHANNEL: PAYWALL / LP / CRM ONLY (with "today / then" disclosure)
PROOF STATUS: only sourced public stats and the refund are allowed proof (RULINGS 06.11; PR07, PR09); owner answers pending: re-check cadence, app, trust-number sources (DECISION questions 1, 3, 4)
NOT FOR (owner, STEP 0, 02.10): curious users without a symptom; people who want an antivirus or a call-blocker app; non-US residents (for removal); a young audience; DIY people. ❓ Conflict: "Just checking how exposed I am" converts best in spam-a (11.6% vs 7.2%, §3 P3) — Max decides
MAIN COMPETITOR (owner, STEP 0, 02.10): Guardio; also Incogni, DeleteMe, Aura, OneRep, Cloaked, Control+. By Meta volume Cloaked leads (2,664 live US ads, 05.11)
STRONGEST PROOF (owner, STEP 0, 02.10): weak — the person's own real breach-check result, the legal opt-out mechanism (authorized agent), the 30-day refund (paywall only since Max 06.11, PR09); internal quiz stats are not for ads
TARGET AUDIENCE: primary US 65+ (P1 Worn-Down Phone Owner, P2 Scam-Shaken); secondary 50–70 researchers (P3 Exposure Checker); test: adult children 40–60 (P4); removal creatives US only, AU / CA / GB get breach alerts, password check, AI assistant (PR11)
TOP OBJECTIONS: "Will it actually stop the calls?"; "It just comes back"; "Is this a scam itself / you'll sell my data"; "Why pay for privacy / it's cheaper elsewhere"; "I'm not tech-savvy"
AWARENESS LEVEL: mostly Problem Aware (~50%), then Solution Aware (~28%) — ❓ estimates, not measured
TONE: calm, plain-spoken peer (65+ friendly), warm, indignant at scammers never at the reader; US English, 6th–8th grade; "scam" for the danger, "spam calls" for the symptom
LANGUAGE: EN-US
FORBIDDEN: insurance or credit monitoring in the base plan or the free check (paid US add-ons only — PR15); "blocks every scam", "never get a scam call again"; "calls will stop", "no more spam calls", "forever", guarantees of outcome, removal timers, site counts (499/500+), "2 million"; a re-check number ("every 30 days", "monthly" — PR03); removal promises outside the US (PR11); "you've been hacked/scammed" as fact; age call-outs; other brands/logos (Amazon, USPS, banks, Facebook, Guardio); Medicare/CMS logos, Medicare cards or IDs, an incoming-call screen, government look-alike visuals or anything implying affiliation with Medicare or any agency (the word "Medicare" only in quotes as the fake caller, with the word call: "fake 'Medicare' calls" — PR13); AI-voice fear as a reason to buy; on-site trust numbers, invented reviews, ratings or counts (PR07); the Cloaked "58%" survey (PR22); "No federal law stops it" (PR12); "about $1" (PR21); view counts; price in video (PR10); "free" removal or "free trial"; checking someone else's number; first-person product results or invented customers (PR08); addressing "seniors"
TOP 3 ANGLES: A1 Blocking alone is a losing game; A3 Fake "Medicare" season (until Dec 7); A11 It's not your fault — your details were public (A18 dropped from the top: an explanation for the team, not a viewer's thought)
TOP 3 TRIGGERS: Loss Aversion; Validation (not your fault); Authority (FTC/FBI)
RECOMMENDED FORMULAS: PAS (problem aware), BAB (transformation), Hook-Story-Offer (UGC/video), FAB / 4Ps (solution aware, LP)
```

---

## 16. Source log

90+ sources. Full lists with dates and per-quote links: `raw/reddit.md` (56 threads), `raw/reviews.md` (Trustpilot / App Store / BBB, 340 verified quotes), `raw/market.md` (stats, 34 YouTube videos, forums), `raw/competitors.md` (12 competitor sites + free substitutes), `raw/ads.md` (Meta Ad Library, 1,144 creatives), `raw/internal.md` (PersProtect data).

### Reddit
- https://www.reddit.com/r/mildlyinfuriating/comments/1tvxijv/ — "different number all the time. I've blocked so many." (13,980 upvotes): blocking futility is the mass pain.
- https://www.reddit.com/r/mildlyinfuriating/comments/1vt05xn/ — DMV licence renewal → "9 spam calls in the one hour": life-event trigger.
- https://www.reddit.com/r/personalfinance/comments/1dhzces/ — mortgage application → 30+ calls/texts a day: life-event trigger.
- https://www.reddit.com/r/LifeProTips/comments/1mqlxgl/ — "registered to donotcall for 22 years. It's not doing shit" (492): DNC distrust.
- https://www.reddit.com/r/LifeProTips/comments/1qnjm0v/ — iOS "Ask Reason for Calling" as a free substitute (6,208); "mental breakdown" language.
- https://www.reddit.com/r/iphone/comments/1w791nv/ — call screening breaks doctor calls; older user can't risk missing them.
- https://www.reddit.com/r/privacy/comments/1vp6ige/ — people-search exposure as "a safety issue" (425); brokers refuse non-CA residents.
- https://www.reddit.com/r/privacy/comments/1vxf63v/ — category debate: "they're the brokers", re-listing, shill accusations.
- https://www.reddit.com/r/privacy/comments/1qo3o8y/ — spam returned after cancelling → "racket?" suspicion.
- https://www.reddit.com/r/privacy/comments/1thznyu/ — DIY opt-outs: "gave up after 2 hours", re-listing.
- https://www.reddit.com/r/privacy/comments/1guwpu0/ — Privacy Bee "100% Free Scan" = account creation: free-scan fatigue.
- https://www.reddit.com/r/privacy/comments/1foj345/ — bank security answers found on data-broker sites: scam-script → data link.
- https://www.reddit.com/r/Scams/comments/1pci9o3/ — "paying the mafia to protect me from the mafia": subscription distrust.
- https://www.reddit.com/r/Scams/comments/1vmq7o3/ — "If it can happen to them, it can happen to anyone" (332): anti-shame.
- https://www.reddit.com/r/Scams/comments/1wllgcb/ — celebrity romance scam on a mother (14,432); "A scammer couldve easily obtained her address online too."
- https://www.reddit.com/r/Romancescam/comments/1w7qwdq/ — first-person romance-scam shame: "Please be kind. I know it was foolish."
- https://www.reddit.com/r/AgingParents/comments/1q969do/ — dad confirms DOB/address to callers; "trust a stranger, not their own children".
- https://www.reddit.com/r/AgingParents/comments/1tit0ni/ — late-80s mother, same number ~60 years, "paid for Incognito, it has not helped at all".
- https://www.reddit.com/r/ATT/comments/1rhctzu/ — "nearly 250 calls… 'Medicare Fraud'" in a week.
- https://www.reddit.com/r/IdentityTheft/comments/1rxc9em/ — Aura breach: "who protects you from your identity protection service?"
- https://www.reddit.com/r/Incogni/comments/1jfx7j1/ — "15 → 50 calls a day" after a family sign-up: backfire fear.

### Reviews (Trustpilot / App Store / BBB)
- https://www.trustpilot.com/review/incogni.com — "still getting calls", refund window shorter than results, annual billing shown monthly.
- https://www.trustpilot.com/review/joindeleteme.com — "can't guarantee a reduction in spam calls"; "clean" report vs reality.
- https://www.trustpilot.com/review/aura.com — renewal hikes, add-on spam-call protection, 81-year-old confusion.
- https://www.bbb.org/us/ma/boston/profile/cyber-security/aura-0021-557119 — Aura BBB 1.14/5, 197 complaints in 3 years.
- https://www.trustpilot.com/review/www.optery.com — captcha barrier for a 78-year-old; praise for proof.
- https://www.trustpilot.com/review/onerep.com — "constant removal" 3★; refund friction.
- https://www.trustpilot.com/review/cloaked.com — Call Guard blocks the husband; spam after entering a number.
- https://www.trustpilot.com/review/guard.io — trial-to-annual for a 72-year-old veteran; "join by phone" ask.
- https://www.trustpilot.com/review/controlplus.app and https://apps.apple.com/us/app/id6739730555 — older buyers misunderstand $99.99; stuck progress counters; "finally quiet".
- https://apps.apple.com/us/app/id1022831885 (Robokiller) and https://www.trustpilot.com/review/www.robokiller.com — blocks hospitals; weekly pricing; richest "success" language.
- https://apps.apple.com/us/app/id448142450 (Truecaller) — "tell me BEFORE I put all my information in".
- https://www.bbb.org/us/az/tempe/profile/identity-theft-protection/gen-digital-inc-1126-83005924 — Gen Digital BBB 1.12/5, 911 complaints.
- https://www.trustpilot.com/review/persprotect.com — our own footprint: 1 unverified review.
- https://www.scamadviser.com/check-website/persprotect.com — 72/100, "very young" domain, hidden owner.

### YouTube / social
- https://www.youtube.com/watch?v=iX3JT6q3AxA — "What DeleteMe and Incogni aren't telling you" (2.52M views): sponsor distrust, "what happens when you cancel".
- https://www.youtube.com/watch?v=Oe9sjdsGVS4 — "Don't Trust Incogni": "They ARE the data broker", "how do you verify".
- https://www.youtube.com/watch?v=32GR2F0y4IY — Medicare scam calls: "30 to 50+ medicare calls a day", "I wake to scam callers".
- https://www.youtube.com/watch?v=U2r1MJk85Zo — 60 Minutes grandparent scams: 82-year-old "emotionally Traumatized", "felt like an idiot".
- https://www.youtube.com/watch?v=6nojRzHj0CE — TODAY spam calls: "tips don't stop it", "blocking doesn't help".
- https://www.youtube.com/watch?v=5e-pZ0f9Jh8 — iPhone spam hacks: "I don't answer unless I know who's calling" (993 likes).
- https://www.youtube.com/watch?v=g-gAepaVU8c — CNBC toll texts: "absolutely fed up", "I don't even drive".
- https://www.youtube.com/watch?v=d2uDWWOp6_w — NBC toll texts: "How did they know my car and my phone number".
- https://www.youtube.com/watch?v=uTMnDlB8sFc — NPD SSN breach: "Why is NPD selling my SSN".
- https://www.youtube.com/watch?v=PpcZ6VIEVVs — DeleteMe 1 year later: "temporarily invisible", value of hiding.
- https://www.youtube.com/watch?v=Db5yytjGAOQ — "they are owned by data brokers"; positive outcome comment.

### Forums
- https://community.aarp.org/t5/General-Help/Spam-Calls-over-and-over-and-over-again/m-p/2614308 — "8 to 15 spam phone calls", DNC useless, air horn.
- https://community.aarp.org/t5/General-Help/SPAM-calls-after-signing-up-with-AARP/m-p/2524500 — calls started after joining a membership.
- https://www.bogleheads.org/forum/viewtopic.php?p=8758414 — 2026 thread: re-listing, "several dozen hours" DIY, OneRep ownership distrust.
- https://ask.metafilter.com/348696/How-do-I-get-rid-of-MyLife-Spokeo-WhitePages-and-the-rest — "protection racket sites", willingness to pay for done-for-you.
- https://www.agingcare.com/questions/my-mother-with-alzheimers-gets-too-many-calls-from-scammers-asking-for-her-credit-card-and-coming-by-457982.htm — adult child: "change her phone number", DNC didn't help.
- https://www.agingcare.com/questions/amp/476470 — adult child worried about PCH scam.

### Competitors (sites)
- https://incogni.com/pricing · https://incogni.com/deal/arp · https://incogni.com/comparisons/incogni-vs-deleteme — $7.99/mo annual, AARP −60%, 60/90-day re-send, attacks on DeleteMe.
- https://joindeleteme.com/privacy-protection-plans/ — annual/2-year only, "blind opt-outs" critique.
- https://onerep.com/pricing — $8.33/mo annual, 5-day trial, monthly re-scan.
- https://www.optery.com/pricing/ — free Basic, "not an 'off' switch" FAQ honesty.
- https://www.aura.com/pricing · https://buy.aura.com/privacy-protection-social — $12/mo, $5 Meta LP, 14-day trial, 60-day annual refund.
- https://www.cloaked.com/plans · https://www.buy.cloaked.com/ — "Put an end to spam.", comparison table, checkout timer.
- https://privacybee.com/pricing/ — free scan + free monitoring.
- https://guard.io/plans — price increase to $18.99 / $143.88; no broker removal.
- https://controlplus.app/pricing — $333 / 6 mo anchor; quiz $99.99.
- https://us.norton.com/products/privacy-monitor-assistant · https://lifelock.norton.com/products — 90-day rescans, email scan → risk level → plan.
- https://persprotect.com/paywall-spam-a — our live paywall (01.10): headline, 30-day money-back, unverified "verified" reviews and badges.

### Articles / SEO / independent tests / statistics
- https://www.ftc.gov/news-events/news/press-releases/2026/03/ftc-testifies-joint-economic-committee-agencys-efforts-combat-fraud — 2025: $15.9B, 3M reports.
- https://www.ftc.gov/news-events/news/press-releases/2026/06/ftc-data-show-people-reported-losing-3-point-5-billion-imposter-scams-2025 — imposter losses $3.5B; ~$16B record.
- https://consumer.ftc.gov/consumer-alerts/2026/05/new-trends-reports-imposter-scams — government-imposter reports +40% (toll texts).
- https://www.ftc.gov/system/files/ftc_gov/pdf/P144400-OlderAdultsReportDec2025.pdf — 60+: $2.4B reported; phone median $2,210; 80+ phone #1; 16% of 80+ reports filed by others.
- https://www.ic3.gov/AnnualReport/Reports/2025_IC3Report.pdf — 60+: 201,266 complaints, $7.748B, avg $38,500.
- https://consumer.ftc.gov/articles/national-do-not-call-registry-faqs — "won't stop calls from scammers".
- https://consumer.ftc.gov/consumer-alerts/2026/09/what-know-ahead-open-enrollment-avoid-health-insurance-scams — scams pick up during Open Enrollment.
- https://www.prnewswire.com/news-releases/us-consumers-received-52-5-billion-robocalls-in-2025--over-4-1-billion-in-december-according-to-youmail-robocall-index-302656174.html — 52.5B robocalls in 2025.
- https://www.hiya.com/newsroom/press-releases/state-of-the-call-2026-ai-deepfake-voice-calls-hit-1-in-4-americans-as-consumers-say-scammers-are-beating-mobile-network-operators-2-to-1 — 9.9 calls/week; deepfake 1 in 4.
- https://www.globenewswire.com/news-release/2026/04/21/3277990/0/en/80-of-Americans-Ignore-Important-Calls-Out-of-Fear-of-Scams-New-Truecaller-Survey-Finds.html — 82% ignored important calls.
- https://www.aarp.org/pri/topics/work-finances-retirement/fraud-consumer-protection/ai-robocalls-congressional-legislation/ — 95% of 50+ got scam robocalls; 84% worry about AI voices.
- https://www.aarp.org/press/releases/2026-02-03-Romance-Scams-2026.html — 1 in 10 adults 50+; 55% never reported.
- https://www.pewresearch.org/internet/2025/07/31/online-scams-and-attacks-in-america-today/ — 73% experienced scams; 31% daily scam calls.
- https://innovation.consumerreports.org/wp-content/uploads/2024/08/Data-Defense_-Evaluating-People-Search-Site-Removal-Services-.pdf — services removed 35%; manual ~70%.
- https://petsymposium.org/popets/2025/popets-2025-0125.pdf — 48.2% average removal in 30 days.
- https://privacy.ca.gov/drop/ · https://privacy.ca.gov/2026/08/half-a-million-californians-have-signed-up-for-drop-to-delete-their-personal-information-from-data-brokers/ — DROP free, CA only, 500K+ users.
- https://krebsonsecurity.com/2025/11/mozilla-says-its-finally-done-with-two-faced-onerep/ — OneRep ownership controversy.
- https://techcrunch.com/2026/09/30/hackers-stole-millions-of-us-military-personnel-records-during-months-long-data-breach/ — Pentagon DMDC breach (~2.8M).
- https://www.pcmag.com/picks/the-best-personal-data-removal-services — editors' criteria and verdicts.
- https://github.com/yaelwrites/Big-Ass-Data-Broker-Opt-Out-List — DIY path and its limits.
- https://support.apple.com/en-us/111106 — iOS call screening as a free substitute.

### Ad libraries
- https://www.facebook.com/ads/library/?id=1040456075347458 — Guardio #1: "Here's why you should never block your spam calls."
- https://www.facebook.com/ads/library/?id=1746329016546210 — Guardio network: "The day my daughter messaged me twice…"
- https://www.facebook.com/ads/library/?id=974939165129298 — Guardio network: "Men like me - alone, older, grieving…"
- https://www.facebook.com/ads/library/?id=1862881711058129 — Cloaked #1 for 150 days: brokers sell to scammers + free scan.
- https://www.facebook.com/ads/library/?id=3511923842321584 — Cloaked: "THE LONGER YOU'VE KEPT YOUR NUMBER, THE WORSE IT IS."
- https://www.facebook.com/ads/library/?id=1535344924554399 — Incogni #1: "Your home address is on 47 websites you've never heard of."
- https://www.facebook.com/ads/library/?id=984942473924203 — Aura #1 (155 days): broker-removal creator video.
- https://www.facebook.com/ads/library/?id=1444893454216953 — Aura: "WHO SCAMMERS ROB MOST? ADULTS 60+".
- https://www.facebook.com/ads/library/?id=1459647692030548 — Privacy Bee chat mock "Hey, John I heard you just moved into a new home?" (368 days).
- https://www.facebook.com/ads/library/?id=832729483244948 — Guardio "WOMEN AGED 55+" card (personal-attribute risk example).

---

## 17. Search query log

*Full logs with results per query: `raw/reddit.md` §4, `raw/reviews.md` §6, `raw/market.md` §7, `raw/competitors.md` §7, `raw/ads.md` §4. The most useful ones for a refresh:*

### Reddit queries (Arctic Shift API: `posts/search?subreddit=<sub>&query=<q>`, comments by `link_id`; reddit.com blocks direct fetch)
- r/mildlyinfuriating, r/iphone, r/tmobile, r/verizon, r/ATT | "spam calls", "different number", "blocked" → mass call-flood pain, 3,585-number block lists, carrier tools failing.
- r/privacy, r/PrivacyGuides | "incogni", "deleteme", "optery", "onerep", "aura", "data broker", "people search", "remove my information" → category debate, re-listing, ownership distrust, free-scan friction.
- r/Scams | "how did they get my number", "my number was sold", "grandparent", "romance", "my mom", "my dad", "toll", "social security number", "bank", "instagram hacked" → scam scripts that used personal data; family losses; SSN-exposure hooks.
- r/AgingParents, r/dementia, r/retirement, r/AskOldPeople | "scam calls", "landline", "Medicare", "spam" → the adult-child cluster (~100 quotes); seniors' own dignity voice.
- r/IdentityTheft, r/personalfinance | "data removal", "lifelock", "dark web", "identity theft protection" → freeze > monitoring; LifeLock / Aura regret; mortgage trigger.
- r/LifeProTips, r/YouShouldKnow | "do not call", "spam calls", "data broker" → DNC ridicule; iOS screening as a free substitute.
- r/Romancescam, r/Incogni, r/Optery, r/onerep | brand and scam names → backfire stories; vendor/shill saturation (r/onerep is almost all vendor posts).
- Full log: 152 queries across 34 subreddits — `raw/reddit.md` §4.

### Review / catalog queries
- Trustpilot `/review/<domain>?stars=1&stars=2&stars=3` and `?stars=5` for 18 domains (via a real browser; curl gets 403) → 1,278 reviews.
- iTunes Search API `term=<brand>` → app IDs; Apple RSS `customerreviews/page=1..10/id=<ID>/sortby=mostrecent/json` → 5,347 reviews.
- BBB profiles `/complaints`, `/customer-reviews` for 10 companies (browser) → ratings and complaint counts.
- "persprotect" reviews / scam / legit; Sitejabber; ScamAdviser; `site:reddit.com persprotect` → our footprint (1 review).

### Competitor queries
- curl homepage / pricing / FAQ / comparison pages of Incogni, DeleteMe, OneRep, Optery, Aura, Cloaked, Privacy Bee, Kanary, Guardio, Control+, Norton PMA, LifeLock → H1s, prices, cadences, guarantees.
- Meta Ad Library (project monitor SQLite, read-only) → 1,144 US creatives, winners = top by impressions + 30+ days.
- MCP `ads_library_search`: "\"data broker\"", "\"spam calls\"", "\"people search sites\"", Control+ / Truecaller / Boundly page IDs → new entrants, paused tests.
- "McAfee Personal Data Cleanup 2026 price" → secondary pricing (site blocked).

### Market / problem queries
- Google autocomplete seeds: "why am i getting so many", "how did scammers get my", "remove my phone number from", "remove my name from", "is incogni", "my mom got scammed" → customer language.
- "FTC Consumer Sentinel Data Book 2025" (not published, 404) → FTC testimony / press releases 2026.
- "FBI IC3 2025 Internet Crime Report elder fraud" → 2025 report PDF.
- "FTC Protecting Older Consumers 2025" → Dec 2025 report.
- "YouMail Robocall Index August 2026", "Hiya State of the Call 2026", "Truecaller 2026 survey" → volume and behaviour stats.
- "California DROP August 1 2026" → CPPA / CalPrivacy pages.
- "Consumer Reports Data Defense", "PETS 2025 PII removal services" → effectiveness studies.
- YouTube `ytsearch` × 20 (Incogni/DeleteMe/Aura reviews, stop spam calls, Medicare scam calls, grandparent scam, toll text, NPD breach) → 34 videos, comments via youtube-comment-downloader.
- AARP community / Bogleheads / MetaFilter / AgingCare searches → forum VoC.
- medicare.gov enrollment dates; FTC Open Enrollment alert; IRS Dirty Dozen 2026 → seasonal triggers.

---

## 18. Evidence register

**The promise table §19 is the source of truth; this register is history.** The full 02.10 register (✅ confirmed / ⚠️ hypotheses / ❓ verify) stays in the old file `outputs/research-dossier-2026-10-02/DOSSIER.md` §18. It is not copied here, so that no model reuses its 02.10 claims.

**What changed after 02.10 (audit 05.11; RULINGS 06.11):**
- ✅ answered: real removal coverage 88 of 499 (PR04); dashboard statuses partly demo (PR23); activation measured (profile 70%, consent 52% on 06.10); the AI assistant is real (PR16); SSN watch and paid US add-ons are live (PR15); no removal outside the US (PR11).
- ✅ updated numbers: FTC phone-scam median for 60+ is $3,000 (2025 data, report 19.10.2026; PR14); about 17% of 80+ reports are filed by someone else; Trustpilot shows 2 reviews, 3.6 (05.11).
- ✅ market: D5–D7 are no longer unique (Aura, Cloaked, Control+, LifeLock, Onyx); OneRep was on Meta US; DeleteMe has a free scan (market.md, 05.11).
- ❓ still open (Max / developers / lawyer): re-check cadence (PR03); the app before it reaches a store (PR06); sources for on-site trust numbers (PR07); the two-click cancel path (PR19); "we never call you"; the ownership statement (D9); the Medicare rule wording (PR13); legality and review lines for a lawyer (PR12).
- History, NOT allowed in new creatives: the on-site trust numbers (4.8/5 from 2,140 reviews, "100,000+ people protected", "1,200+ people started protection this week"), member testimonials and the "As seen in" list were owner-confirmed for the site on 02.10; they have no source in project files (397 payers on 06.10; 2 Trustpilot reviews) — PR07.
- History: the paid-plan disclaimer line (cancelled by Max 02.10) and the on-frame story label (cancelled 05.10) are gone from this file (`factory/docs/decisions.md:24,44`).

---

## 19. Promise table (source of truth for every claim, 06.11.2026)

One row = one promise. **Status:** `ok` — say it as written · `hedge` — only in the wording given here · `unknown` — not as a fact until the owner answers · `no` — not in new creatives · `owner-ok` — allowed by Max's word, not verified (the factory warns).
**Countries:** where the promise holds. Removal is US-only; a card for AU, CA or GB carries `geo` and the factory blocks removal wording.
**Never write:** a case-insensitive pattern; the factory blocks copy that matches it in every meaning card (`factory.py meaning check`). Rows without a pattern are enforced by the older factory lint or by the reader.
Older sections may still carry old wording: this table wins. §18 is history.
**Max's answers, 06.11.2026 evening (approval doc):** allowed by his word, the factory warns — a re-check number (PR03), 499 / 500+ sites (PR04), calls stopping (PR05), trust numbers (PR07), first-person results (PR08), legality (PR12), 'no account' (PR20), 'about $1' (PR21), competitor surveys (PR22), 'we never call you' (PR24); removed from ads — the refund (PR09).

| ID | How we may say it | Status | Countries | Never write (pattern) | How it really is | Source | Decided |
|---|---|---|---|---|---|---|---|
| PR01 | Free: a check of your **email** against known data breaches, in plain English. | ok | all | — | The free check looks at the email only: not a phone number, name or address; it does not show who sold a number. Enforced by the factory lint (free_scope, phone_address_scan). | Notion onboarding p.62–64 (05.11); dossier-audit/truth.md row 1 | dossier 02.10, confirmed 05.11 |
| PR02 | Paid: we send removal **requests** to sites that sell your info, as your authorized agent (we ask them to take it down). | hedge | US only | — | Requests, not a done result: some sites need a last step from the person. Removal as a fact is blocked by the factory lint (removal_fact). | /legal/terms, live 05.11; truth.md row 2 | dossier 02.10 |
| PR03 | We keep checking. A re-check number is allowed by Max; sources differ (code 3 months, Notion ~30 days, homepage 'every day'), so the factory warns. | owner-ok | — | `\b(?:every\|each)\s+(?:30\|thirty)\s+days\b\|\b(?:re-?check\w*\|re-?scan\w*\|check\w*\|scan\w*\|monitor\w*)\b[^.?!]{0,30}?\b(?:monthly\|every\s+month\|each\s+month\|once\s+a\s+month\|every\s+(?:3\|three)\s+months\|quarterly)\b\|\bmonthly\s+(?:re-?checks?\|re-?scans?\|checks?\|scans?)\b` | Code: real re-check every 3 months (RECHECK_MONTHS = 3); monthly runs only in the demo schedule. Notion says ~30 days, the homepage says 'every day, automatically'. Waiting for the developers' answer. | persprotect-week lib/array/lifecycle.ts:36, engine.ts:164; Notion onboarding p.31 | Max 06.11 (approval doc): 'nothing is banned here' |
| PR04 | Dozens of sites, or 499 / 500+ sites (allowed by Max). | owner-ok | US only | `\b(?:499\|500\s*\+?\|hundreds\s+of)\s+(?:people[\s-]search\s+)?(?:sites\|brokers\|websites)\b` | 88 working sites of the 499 in the map (snapshot 16.07, master 29.10). Max allowed 499 / 500 on 06.11: the lint and this row only warn. | data/array-broker-map.json catalogRealLive 88; truth.md T5 | Max 06.11 (approval doc): 'I allow 499, 500' |
| PR05 | Calls stopping or a difference within weeks: allowed by Max; 'fewer ways to reach you' stays the safer line. | owner-ok | — | `\b(?:three\|3)\s*(?:to\|-\|–)\s*(?:six\|6)\s+weeks\b\|\breal\s+difference\s+in\b\|\bcalls?\s+(?:will\s+)?(?:stop\|end\|disappear)\b\|\bno\s+more\s+(?:spam\s+\|scam\s+)?calls\b` | Complaint No. 1 of paying customers is 'the calls did not stop'; Max allowed the wording on 06.11, the factory warns. | Notion LK 06.10 (13 of 22 unhappy comments are about calls); dossier 'Never' | Max 06.11 (approval doc): 'nothing is banned here' |
| PR06 | The app (iOS, Android) and the browser extension (Chrome, Safari, Edge): it blocks bad links and scam sites before they open ('PersProtect blocked this site'), filters phishing texts in real time, and keeps a call blocklist — in the site's own wording. | ok | all | — | Before 11.11 this row said there is no app in the stores (App Store search 05.11: 0 results; the iOS app was rejected in September). On 11.11 Max said the product does what Guardio does, and the live site claims the app, the extension and blocking. Never 'blocks every scam' or 'no scam ever gets through' (an absolute). | persprotect gitlab/master 8f39e93f (11.11.2026): components/secure/homepage2026/content.ts (FAQ 'iOS, Android, and a browser extension for Chrome, Safari and Edge'; 'Bad link blocked before it opens'; 'Blocked link · fake USPS'; 'Blocked text · fake toll notice'), app/(app)/q/quizg ('PersProtect blocked this site', 'SMS filtering — catches phishing in real time', 'Real-time data leak alerts'), lib/mobile/blocklist.ts (call blocklist) | Max 11.11.2026: 'we do the same things as Guardio'; site checked by Claude 11.11 |
| PR07 | Trust numbers exactly as on the site: 4.8/5, 2,140 reviews, 100,000+ protected, more than 1.2 million people (/q/quizg), 1,200+ this week, 'As seen in', customer testimonials (allowed by Max). | owner-ok | — | `\b4\.8\s*(?:/\s*5\|stars?\|out\s+of\s+5)\|\b2,?140\s+reviews\b\|\b100,?000\+?\s*(?:people\s+)?(?:protected\|members\|users\|customers\|americans\|people)\b\|\b1,?200\+?\s+(?:people\|this\s+week\|started)\b\|\bas\s+seen\s+(?:in\|on)\b` | No source in the project: 397 paying customers on 06.10, 2 reviews on Trustpilot (3.6). | truth.md T4; Notion LK p.7 | Max 06.11 (approval doc): 'I allow' |
| PR08 | First person about the pain or about the product's result (allowed by Max). | owner-ok | — | — | FTC rule on fake reviews and testimonials (16 CFR 465): Max allowed result stories on 06.11; not checked by a lawyer. | FTC 16 CFR Part 465; factory/AGENTS.md | Max 06.11 (approval doc): 'nothing is banned here' |
| PR09 | No refund or money-back promise in the ad: the refund lives on the paywall. | no | — | `\bmoney[\s-]?back\b\|\bfull\s+refund\b\|\brefund\s+(?:guarantee\|within\|in\s+the\s+first)\b\|\b(?:30\|thirty)[\s-]day\s+(?:refund\|guarantee)\b\|\b(?:get\|give\s+you)\s+your\s+money\s+back\b` | A 30-day refund exists on every payment in the main funnel; Onyx terms are disputed (first payment only vs a full refund in the first 30 days). Max removed it from ads on 06.11. | /legal/refund live 05.11; DECISION finding (Onyx) | Max 06.11 (approval doc): 'remove' |
| PR10 | No price, discount or plan in the ad: price lives on the paywall. | no | — | `\$\s?\d+(?:\.\d{2})?\s*(?:/\|per\s+\|a\s+)(?:mo\|month\|week\|wk\|year\|yr)\b\|\b\d{1,2}\s?%\s+(?:off\|discount)\b\|\bsave\s+\d{1,2}\s?%\|\bhalf\s+off\b\|\bfirst\s+(?:payment\|month)\s+(?:free\|half)\b` | Main paywall: $24.99 / $49.99 / $83.32, first payment −40 %. Onyx: 4/12/24 weeks, first period half price. | paywall /paywall-spam-a 05.11; truth.md row 14 | dossier 02.10 (paywall / LP / CRM only) |
| PR11 | Outside the US (AU, CA, GB): no removal promise of any kind; talk about leaks, passwords, scams, the assistant. | no | AU, CA, GB | — | Removal does not run for non-US residents: brokers show 'Not Found', Array does not scan. A creative for these countries carries geo: AU/CA/GB in its card, and the factory blocks removal wording (promise_geo). | persprotect lib/array/engine.ts:44, lib/secure/non-us.ts:10-16; Notion 02.11 | Max: open question 2, default 'removal creatives only for the US' |
| PR12 | Whether selling a number is legal, e.g. 'No federal law stops it.' (allowed by Max; no lawyer review on record). | owner-ok | — | `\bno\s+(?:single\s+)?federal\s+law\b\|\b(?:it'?s\|it\s+is)\s+(?:completely\s+\|perfectly\s+\|totally\s+\|still\s+)?legal\s+(?:to\|for)\b\|\blegal(?:ly)?\s+to\s+(?:sell\|buy\|trade)\b\|\blegally\s+(?:sell\|buy\|trade)\b` | 'No federal law stops it' needs a lawyer; no legal review on record. | numbers.md §4; DECISION finding 10 | Max 06.11 (approval doc): 'allowed' |
| PR13 | Medicare only in quotes, as the fake caller, in a sentence about calls; no incoming-call screen in ads. | hedge | US only | — | Enforced by the factory lint (medicare). Medicare Open Enrollment ends Dec 7. | factory/lint.py medicare rule; FTC 30.09.2025 | Max: open question 8; Max 06.11 (approval doc): 'allowed' in this form |
| PR14 | Phone scams cost people 60+ a median $3,000 per loss (FTC, 2025 data) — with the source on the creative. | hedge | US only | `\$\s?2,?210\b` | FTC report 19.10.2026 on 2025: phone $3,000 (was $2,210 for 2024). | numbers.md row 31, §3; evidence/pdfs | audit 05.11; Max 06.11 (approval doc): 'allowed', ok |
| PR15 | Insurance and credit monitoring exist only as paid US add-ons: never as part of the base plan or the free check. | no | — | `\$\s?1\s?M\b\|\b(?:identity\s+theft\s+)?insurance\s+included\b\|\bcredit\s+monitoring\b` | $1M insurance, Experian credit monitoring, Neighborhood Watch: US add-ons. | Notion 'Фичи'; product_truth.json not_true | audit 05.11 |
| PR16 | An AI assistant in your account explains what to do. | ok | all | — | A real model, available to every paying customer. | Notion onboarding p.36, 72 | audit 05.11 |
| PR17 | Alerts when your email shows up in a new breach. | ok | all | — | Breach monitoring with alerts. | product_truth.json; Notion 'Фичи' | dossier 02.10 |
| PR18 | A password check: your password is never sent anywhere. | ok | all | — | Password check against known leaks. | product_language.json functions.notion | dossier 02.10 |
| PR19 | Cancel anytime (no count of clicks). | hedge | — | `\b(?:two\|2)\s+clicks?\b` | 'Cancel in two clicks' is written in the refund terms; the path in the account was not checked. | truth.md row 16 | Max 06.11 (approval doc): 'allowed', ok — 'Cancel anytime'; the two-click path is still unchecked |
| PR20 | No card needed for the free check; 'no account' allowed by Max. | owner-ok | all | `\bno\s+account\b` | An account is created quietly at the email step, so 'no account' is not true. | Notion onboarding p.18; truth.md T6 | Max 06.11 (approval doc): 'I allow' |
| PR21 | What a lookup on a people-search site costs ('about $1', '$0.10'): allowed by Max, never checked. | owner-ok | — | `\b(?:about\|around\|just\|only\|for)\s+(?:a\s+)?\$\s?1(?:\.00)?\b\|\bfor\s+(?:a\|one)\s+dollar\b\|\$\s?0?\.10\b\|\b10\s+cents\b` | 'About $1' was never checked. | HANDOFF 05.11 (not checked) | Max 06.11 (approval doc): 'I allow' |
| PR22 | Competitor surveys, e.g. '58% didn't know it's legal' (allowed by Max; name the survey: Cloaked, July 2026). | owner-ok | — | `\b58\s?%\|\bmore\s+than\s+half\b[^.?!]{0,40}\b(?:didn'?t\|did\s+not\|don'?t\|do\s+not)\s+know\b` | The 58 % comes from a Cloaked survey (a competitor). | numbers.md §5; Cloaked research hub 07.2026 | Max 06.11 (approval doc): 'I allow' |
| PR23 | The account screen with per-site statuses is not proof. | no | — | `\btrack\s+(?:every\|each)\s+removal\b` | Statuses in the account are partly simulated; Notion says not to show demo statuses as proof. | Notion LK 'Статусы брокеров… симулированы'; truth.md row 20 | audit 05.11 |
| PR24 | 'We never call you' (allowed by Max; no written policy found). | owner-ok | — | `\bwe(?:'ll\|\s+will)?\s+never\s+call\b` | No source for the claim on record. | DECISION 05.11, §7 row | Max 06.11 (approval doc): 'I allow' |
| PR25 | Inbox Guard flags emails pretending to be a well-known service it knows (PayPal, Amazon, Apple, Microsoft, Google, eBay, Booking.com, Netflix, Revolut, Wise, the big US banks) in a connected Gmail or Outlook. | ok | all (Gmail, Outlook) | — | Headers only, last 500 emails, re-scanned every 30 minutes; fresh scams (up to 3 days) trigger an email. Paid feature. It knows 39 services: google, microsoft, apple, amazon, facebook, instagram, linkedin, x, paypal, stripe, chase, bankofamerica, wellsfargo, coinbase, binance, netflix, dropbox, github, steam, reddit, telegram, whatsapp, tiktok, discord, yahoo, ebay, booking, uber, revolut, wise, citi, capitalone, amex, kraken, tinkoff, sber, yandex, vk, ozon. A fake of a bank, post or tax office NOT on the list (Barclays, HSBC, Lloyds, RBC, TD, CommBank, Royal Mail, Canada Post, Australia Post, HMRC, CRA, ATO) gets at most 'suspicious' from weak signals (failed sender checks, an odd reply-to, an urgent subject). Outside the US name a listed service ('a PayPal email', 'an Amazon email'), never 'my bank'. | persprotect-c0 6282ef2f (05.11) lib/inbox/classify.ts, scanner.ts, scheduler.ts; 4191fd19 (04.11) lib/inbox/brands.ts (39 services), classify.ts WEIGHTS | audit of the code 06.11 + brand list 09.11 (Claude), not yet seen by Max |
| PR26 | Warns when someone tries your accounts: a password reset you did not ask for, or a wave of sign-in emails. | ok | all (Gmail, Outlook) | — | Burst rule: 5 sign-in emails from 3 services in a day, or 3 from one in an hour; urgent email to the person. Needs a connected mailbox. | persprotect-c0 6282ef2f (05.11) lib/inbox/burst.ts | audit of the code 06.11 (Claude), not yet seen by Max |
| PR27 | Lists your mailing lists; one-tap unsubscribe where the sender supports it. | hedge | all (Gmail, Outlook) | `\bunsubscribe\b[^.?!]{0,25}\b(?:all\|everything\|every\s+(?:list\|newsletter\|sender))\b\|\bstop\s+all\s+(?:spam\s+)?emails\b` | Where the sender has no one-tap unsubscribe we only give a link; spam that is not a mailing list is not unsubscribed. | persprotect-c0 6282ef2f (05.11) lib/inbox/newsletters.ts, unsubscribe.ts | audit of the code 06.11 (Claude) |
| PR28 | Shows services where you have an account, found from sign-in and brand emails. | hedge | all (Gmail, Outlook) | `\b(?:every\|all)\s+(?:your\s+)?accounts?\b[^.?!]{0,30}\b(?:tied\|linked\|connected\|using\|with)\b\|\bfind\s+(?:every\|all)\s+(?:your\s+)?accounts?\b` | Only accounts visible in the last 500 email headers: not every account the person ever made. | persprotect-c0 6282ef2f (05.11) lib/inbox/account-inventory.ts | audit of the code 06.11 (Claude) |
| PR29 | We never read the body of your emails: only sender, subject and date. | ok | all | — | The connect screen says: 'We can't read your messages. Not by choice.' and 'We never read the body of your messages'. | persprotect-c0 6282ef2f (05.11) components/secure/dashboard/InboxGuard.tsx:232, :457 | audit of the code 06.11 (Claude) |
| PR30 | Your family's emails too (one plan can cover more people) — without plan sizes. | hedge | all | `\b(?:up\s+to\s+)?(?:5\|five\|2\|two)\s+(?:family\s+members\|people\|loved\s+ones)\b` | Plans cover 1, 2 or 5 people; plan sizes are plan details and stay on the paywall (PR10). | persprotect-c0 6282ef2f (05.11) lib/support/knowledge.ts:29, lib/secure/dash-tabs.ts | audit of the code 06.11 (Claude) |
| PR31 | We do not show who sold or bought a number: the free check shows the leaks with your email (PR01). | no | all | `\bwho\s+(?:sold\|sells\|is\s+selling\|bought\|buys)\b\|\b(?:which\|what)\s+(?:company\|companies\|site\|sites\|broker\|brokers)\s+(?:sold\|sells\|bought)\b` | Neither the free check nor a paid plan names the seller of a number; say what the check really shows: the leaks your email is in and what each held. | persprotect-c0 6282ef2f (05.11) components/quiz/Reveal.tsx (free result: breaches and data types) | truth exam 07.11 (Claude), f04 |
| PR32 | Never say we read emails: Inbox Guard sees only sender, subject and date (PR29). | no | all | `\b(?:we\|persprotect\|it)\s+(?:read\|reads\|reading)\s+(?:all\s+)?(?:of\s+)?(?:your\s+)?(?:e-?mails?\|messages?\|inbox\|mail)\b` | Say what is true: it checks the sender and the subject line and flags fakes; the body of the email is never read. | persprotect-c0 6282ef2f (05.11) components/secure/dashboard/InboxGuard.tsx:232, :457 | truth exam 07.11 (Claude), f12 |
| PR33 | A paid trial: 3 days (the price lives on the paywall, PR10). Never a free trial: the trial is paid. | hedge | all | `\b(?:7\|seven\|14\|fourteen\|5\|five)[\s-]day\s+(?:free\s+)?trial\b` | $4.99 for 3 days in the main funnel. | persprotect gitlab/master 8f39e93f lib/email/registry.ts (trialPrice '$4.99', trialDays 3) | Max 11.11.2026; code checked by Claude 11.11 |

## 20. Our buyers (paying customers)

**Words after purchase.** Everything in this section is about people who paid us. Their phrases were written after they paid, mostly as complaints and questions. Use them to understand the buyer. Never use them in ads as reviews or testimonials (PR07, PR08).

Snapshots: product base 06.10.2026 (397 payers, 26 of them cancelled; 251 messages to the AI assistant, 77 survey answers, 32 cancellation sessions) [Notion LK 06.10, header]; quiz answers of payers 12–29.09.2026; CP book 05.11.2026.

### 20.1 Who pays

| What | Number | Source |
|---|---|---|
| Median age | 71 (birth year known for 294 of 397) | [Notion LK 06.10 §1] |
| Over 70 / over 60 / under 60 | 57% / 86% / 14% (167, 254 and 40 of 294) | [Notion LK 06.10 §1; shares computed from its age table] |
| 65+ in Meta purchases | 78.9% of purchases on 76.2% of spend (12–29.09) | [outputs/dossier-audit-2026-11-05/audience.md:63] |
| Men vs women | Men 58.8% of purchases on 47.6% of spend; men 65+ $124 per purchase vs women 65+ $188 | [outputs/dossier-audit-2026-11-05/audience.md:65-66; outputs/research-dossier-2026-10-02/raw/internal.md:87-88] |
| Device | 65% open the account from a phone, Android more than iPhone; 48% of first account visits come from the Facebook in-app browser | [Notion LK 06.10 §1] |
| Payment device | Android 50 payers, iOS 38; 36 of the 38 iOS payments went through the Facebook in-app browser (from 17.08 to the 22.09 snapshot) | [outputs/research-dossier-2026-10-02/raw/internal.md:62] |
| Buys for whom | "Just me" 88.6% of payers; 104 of 113 payers (12–29.09) on a one-person plan | [outputs/research-dossier-2026-10-02/raw/internal.md:252, 175] |
| How fast | 110 of 113 paid the day they registered | [outputs/research-dossier-2026-10-02/raw/internal.md:177] |

Which quiz and direction they came from:
- About 70% of payers with a known quiz came through spam quizzes: 191 through the main spam quiz (spam-a), about 36 through other spam quizzes [Notion LK 06.10 §1].
- Money by quiz, 12–29.09: spam quizzes brought $3,774 of $3,879 (97.3%), 113 payers [outputs/dossier-audit-2026-11-05/audience.md:55].
- CP book, 05.11: concepts that send to a Spam calls (SP) quiz brought 237 of 307 purchases (77.2%); Scam calls & texts (SC) 2, Leaks (LK) 5, Data brokers (DB) 2, Fake sites (FS) 3, Identity (ID) 0; 12 from mixed series and 46 from untagged concepts [outputs/dossier-v2-2026-11-06/parts/calc_sold.py]. Untagged files are mostly spam by file name [outputs/dossier-audit-2026-11-05/audience.md:56].
- Direction here means the quiz the ad sends to, not the topic of the ad [outputs/dossier-audit-2026-11-05/audience.md:57].

Copy rule: the ages above describe our buyers. Ad copy never mentions the viewer's age.

### 20.2 What they think they bought vs what it is

| They think | It is |
|---|---|
| A call blocker: "Block all spam calls and unknown numbers", "Only my contact list allows to call me" [Notion LK 06.10 §4.1] | Removal requests to sites that sell their number, sent as their authorized agent, US only (PR02). Calls go down slowly and not to zero [Notion LK 06.10 §4.1] |
| "We'll stop spam calls" (the expectation the spam quizzes set) [Notion LK 06.10 §1] | "Fewer ways to reach you" is the safer line; a result is allowed by Max 06.11, the factory warns (PR05) |
| Someone will be "my contact" and tell them what is happening [Notion LK 06.10 §4.3] | The account shows breaches, data-broker listings and passwords; the calls they care about are not on any screen [Notion LK 06.10 §6] |
| Two people or two numbers are covered | 0 of 36 payers on 2- or 5-person plans added a second person [Notion LK 06.10 §3] |

The research's own summary, translated: people bought it "so the calls would stop", but the account talks about breaches, data brokers and passwords [Notion LK 06.10 Summary].

### 20.3 What they do after paying

- 84% open the account at least once (163 of 194 who paid from 09.09); 151 of those 163 do it within the first hour after payment [Notion LK 06.10 §2].
- 42% come back after day 1, 18% after day 7 [Notion LK 06.10 §2].
- A phone visit lasts about 75 seconds; half of phone visits have no tap at all [Notion LK 06.10 §2].
- Email works better than the account: 202 of 345 recipients opened at least one email [Notion LK 06.10 §2].
- Almost nothing that needs effort gets done: password check 10%, actions on breaches 11%, Gmail connected by 9 of 128 who started [Notion LK 06.10 §3].
- 20 people clicked "Opt-out link" on the brokers page, trying to remove themselves by hand [Notion LK 06.10 §3].
- Coming back is a warning sign: of payers who visited on 2+ different days, 23% cancelled; of those who visited one day, 4% [Notion LK 06.10 §5].

### 20.4 Top complaints

| Complaint | How many | Source |
|---|---|---|
| Spam calls did not stop | 26 of 64 people who wrote to the assistant ask about calls, numbers or the phone; 13 of 22 unhappy survey comments; the same at cancellation | [Notion LK 06.10 §4.1] |
| "Again they want money" | 3 separate complaints; 2 more about a double charge, 1 about a "ruined bank account" | [Notion LK 06.10 §4.4] |
| Can't add a spouse or a second number | 0 of 36 added a second person | [Notion LK 06.10 §3, §4.2] |
| "Is it even working?" | free-text questions in chat and survey (no count given) | [Notion LK 06.10 §4.3] |
| Gmail connection looks like a scam (Google's own sign-in check) | 1 person wrote twice and threatened to go to the FTC; 7% finish connecting | [Notion LK 06.10 §4.4] |

Who is happy: 46 of 77 survey answers said "Yes" (60%). Payers 70+ are happier: 67% "Yes" vs 52% under 70. The research reads it as: the oldest buyers value that "someone is handling it" and expect less of an instant result [Notion LK 06.10 §5]. No words from happy payers are quoted in the sources.

### 20.5 Their words (verbatim, after purchase)

All 16 phrases are from the account research snapshot of 06.10.2026: written by paying customers after purchase, quoted there without names [Notion LK 06.10 §4]. Spelling and typos are kept. We have 16; the target was 15, so none are missing. All of them are complaints or questions: the sources hold no positive phrase from a payer.

| # | Phrase | Who and when | Where they wrote it | Source |
|---|---|---|---|---|
| 1 | "I’m still getting 6-8 spam messages on my phone per day. Can you do something about it?" | paying customer, after purchase, before 06.10.2026 | AI assistant chat | [Notion LK 06.10 §4.1] |
| 2 | "I like to cancel" | the same customer as #1, one week later | AI assistant chat | [Notion LK 06.10 §4.1] |
| 3 | "It doesn’t delete my number automatically I’m having to do it myself." | paying customer, after purchase, before 06.10.2026 | account survey | [Notion LK 06.10 §4.1] |
| 4 | "I miss calls due to your service" | paying customer, after purchase, before 06.10.2026 | account survey | [Notion LK 06.10 §4.1] |
| 5 | "how will I know my spam call are being blocked?" | paying customer, after purchase, before 06.10.2026 | AI assistant chat | [Notion LK 06.10 §4.1] |
| 6 | "Block all spam calls and unknown numbers" | paying customer, after purchase, before 06.10.2026 | not stated | [Notion LK 06.10 §4.1] |
| 7 | "Only my contact list allows to call me" | paying customer, after purchase, before 06.10.2026 | not stated | [Notion LK 06.10 §4.1] |
| 8 | "Howto add my wife’s email and phone?" | paying customer, after purchase, before 06.10.2026 | AI assistant chat | [Notion LK 06.10 §4.2] |
| 9 | "When can i add second number. You said covers 2 numbers" | paying customer, after purchase, before 06.10.2026 | AI assistant chat | [Notion LK 06.10 §4.2] |
| 10 | "i ask becouse ihave 2 telephone numbers … okey ineed setup today and how" | paying customer, after purchase, before 06.10.2026 | AI assistant chat | [Notion LK 06.10 §4.2] |
| 11 | "Is it working. Will the calls and email quit" | paying customer, after purchase, before 06.10.2026 | AI assistant chat | [Notion LK 06.10 §4.3] |
| 12 | "How often should I check this site or will you be emailing me updates? Will you be my contact?" | paying customer, after purchase, before 06.10.2026 | AI assistant chat | [Notion LK 06.10 §4.3] |
| 13 | "It’s not doing anything at all. There is absolutely no difference." | paying customer, after purchase, before 06.10.2026 | account survey | [Notion LK 06.10 §4.3] |
| 14 | "IT SEEMS THAT EVERY REQUEST WANTS MORE MONEY" | paying customer, after purchase, before 06.10.2026 | account survey | [Notion LK 06.10 §4.4] |
| 15 | "I was informed via email that two breaches had been discovered, and I needed to pay nine dollars for you to tell me how I needed to fix them!" | paying customer, after purchase; cancelled 10 days later | account survey | [Notion LK 06.10 §4.4] |
| 16 | "Still getting spam calls. Keeps asking me to spend money" | paying customer, after purchase, before 06.10.2026 | account survey | [Notion LK 06.10 §4.4] |

Not counted above:
- One public review of PersProtect on Trustpilot (5★, 13.09.2026, marked "not verified"): we cannot confirm the writer paid; trust numbers and testimonials are allowed by Max 06.11, the factory warns (PR07) [outputs/research-dossier-2026-10-02/raw/reviews.md:771, 781].
- Quiz answers that payers picked. These are our words, chosen by them, not their own speech:

| Quiz answer (main spam quiz unless noted) | Payers | Registrants | Source |
|---|---|---|---|
| "Someone sold it" (where spammers get your number) | 65.7% | 51.4% | [outputs/research-dossier-2026-10-02/raw/internal.md:244] |
| "Do everything for me" | 60.0% | 51.5% | [outputs/research-dossier-2026-10-02/raw/internal.md:263] |
| "Tried — calls still come" + "Blocked a few numbers" (blocking) | 55.7% + 35.7% | 56.5% + 32.6% | [outputs/research-dossier-2026-10-02/raw/internal.md:250-251] |
| "Medicare" calls reach my phone (short spam quiz) | 9 of 9 | 83.5% | [outputs/research-dossier-2026-10-02/raw/internal.md:293] |

### 20.6 What this means for ads

1. The money is in the spam-call pain. Talk to it first.
2. Do not let the ad sell a blocker. Say what we do: we send removal requests to sites that sell your number (US only, PR02). The gap between "blocker" and "removal requests" is the top reason for complaints.
3. These buyers watch on a phone, often inside Facebook, for a few seconds: one idea, big text.
4. Any extra charge reads as a trick to them. Prices stay out of ads (PR10).
5. Their phrases above are complaints after purchase. Use them to find the pain and the question, never as a review on screen.

### 20.7 What we don't have yet

- The raw export of assistant chats, survey answers and cancellation reasons: only the Notion summary of 06.10 was read [outputs/dossier-audit-2026-11-05/quotes.md:214].
- The "Voice of customer" screen of admin v2 was not opened by anyone [outputs/dossier-audit-2026-11-05/DECISION.md:104].
- Comments under our own Facebook ads: not collected [outputs/dossier-audit-2026-11-05/quotes.md:145].
- One row per person (age, gender, quiz answers, payment, cancellation): without it, persona shares stay an estimate [outputs/dossier-audit-2026-11-05/audience.md:190].
- Quiz answers of payers after 29.09: not pulled since [outputs/dossier-audit-2026-11-05/audience.md:178].

## 21. What sold (money, dated 05.11.2026)

**One line:** almost all money came from spam-call videos; by the price rule there are only 2 winning files out of 282, and both are fresh.

Every number in this section is computed by `parts/calc_sold.py` (`python -X utf8 outputs/dossier-v2-2026-11-06/parts/calc_sold.py` from the project root), unless a line names another source. Data: CP book export of 05.11.2026, sheet "CP · Креативы данные" (one row per file), Meta purchases through 05.11.2026, only campaigns named `<N>_WEB`; the older `pp_2026_…` campaigns are not counted [outputs/factory-brain-2026-11-05/cpbook.json]. Winner rule: 5+ purchases and cost per purchase $80 or less [factory/presets/criteria.json:4-8].

### 21.1 Totals

| Spend | Purchases | Average cost per purchase | Files with spend | Concepts |
|---|---|---|---|---|
| $44,148 | 307 | $144 | 282 | 77 |

- Only 41 of 282 files reached $150 of spend or 5 purchases; the other 241 got $10,656 in total, too little to judge.
- 27 concepts started after 02.10.2026: $15,676 and 111 purchases (36% of all purchases). Both final-price winners are among them.
- Factory files in ads: 0 [outputs/dossier-audit-2026-11-05/sales.md:13].

### 21.2 Winners, counted two ways

Two honest counts, side by side:
- **A. Final price:** 5+ purchases and $80 or less per purchase **today**. → **2 files**, 15 purchases.
- **B. Passed the threshold:** the file reached the winner rule at some point and then got more expensive (Result 2+ in the CP book). → **8 files**, 186 of 307 purchases, $20,517 of spend.

| File | Video or static | Spend | Purchases | Cost per purchase | A. Final price | B. Passed | Opening (first seconds) |
|---|---|---|---|---|---|---|---|
| PP_036_v3 | video | $10,101 | 90 | $112 | no | yes | "HOW TO GET RID OF SPAM CALLS"; a host answers a scam call ("Hello. Hello.") [outputs/factory-brain-2026-11-05/cpbook.json, "Тестирование концептов" X, Y] |
| PP_51-1 | video | $3,423 | 28 | $122 | no | yes | "Your phone number is on 500 websites right now." (a fact about the viewer; the site count itself is allowed by Max 06.11, the factory warns, PR04) |
| PP_036_v4 | video | $2,010 | 20 | $101 | no | yes | same opening as v3 |
| PP_43-3 | video | $1,858 | 14 | $133 | no | yes | Porch skit: "Why is your phone so quiet lately? Mine rings like 20 times a day" — "Because I fixed the actual problem, not the symptoms"; humor (foil hat) [factory/presets/proven_voice.json:8] |
| PP_056_v2 | static | $1,037 | 11 | $94 | no | yes | "F*CK SPAM CALLS. If you want to be the guy whose phone only rings when it matters"; a woman on a porch; path Day 1, Week 1, Month 1 [factory/presets/proven_voice.json:10] |
| PP_38_v1 | video | $1,043 | 8 | $130 | no | yes | "How to get rid of spam calls" plus the start of a scam call |
| PP_73-6 | video | $631 | 8 | $79 | **yes** | yes | A man about 40: "Stop blocking spam calls. It makes it worse" |
| PP_59-2 | video | $414 | 7 | $59 | **yes** | yes | A silhouette with a mic: "Ever wonder how robocallers get your phone number? Let me show you. It takes 10 seconds"; caption "This is where robocallers get your number" |

Read this carefully:
- Both final-price winners are small. With 7 and 8 purchases, the true cost per purchase lies roughly between $29–$147 (PP_59-2) and $40–$183 (PP_73-6) [outputs/dossier-audit-2026-11-05/sales.md:16]. PP_73-6 started 03.11 and is still running; its numbers will change.
- By concept: 1 of 77 concepts meets the final-price rule (PP_59: $447, 7 purchases, $64). 5 concepts have Result 2+ in the CP book: PP_036 (3), PP_51, PP_31, PP_056, PP_41 (2 each).
- Every concept that passed the threshold lost the price fast: PP_51, PP_31 and PP_41 one day after the signal, PP_056 after 5 days, PP_036 after 7 days.

### 21.3 Video vs static

| | Files | Spend | Purchases | Cost per purchase | Final-price winners | Passed the threshold |
|---|---|---|---|---|---|---|
| Video | 210 | $39,292 (89.0%) | 277 (90.2%) | $142 | 2 | 7 |
| Static | 51 | $3,605 (8.2%) | 25 (8.1%) | $144 | 0 | 1 (PP_056_v2) |
| Format unknown | 21 | $1,251 | 5 | $250 | 0 | 0 |

- Of 105 files started after 02.10.2026, 0 are static. Statics get little money now, so their cost per purchase says little.
- Notification-style statics in `_WEB` campaigns: $569 → 2 purchases, $285 each [outputs/dossier-audit-2026-11-05/sales.md:125].

### 21.4 Top concepts by purchases

| Concept | Direction | Files | Spend | Purchases | Cost per purchase | Opening |
|---|---|---|---|---|---|---|
| PP_036 | Spam calls (SP) | 4 | $12,113 | 110 | $110 | How-to: "HOW TO GET RID OF SPAM CALLS" |
| PP_51 | Spam calls (SP) | 4 | $3,467 | 28 | $124 | Fact about the viewer's number: "on 500 websites" |
| PP_73 | Spam calls (SP) | 9 | $1,557 | 17 | $92 | Flip: "Stop blocking spam calls" |
| PP_61 | not tagged | 3 | $2,149 | 17 | $126 | "stop blocking spam calls" (first frame of PP_61-1) [factory/presets/proven_voice.json:13] |
| PP_31 | Spam calls (SP) | 3 | $1,657 | 16 | $104 | Laughing at herself: "3 years blocking spam calls like an idiot" |
| PP_056 | Spam calls (SP) | 9 | $1,450 | 16 | $91 | Crude poster: "F*CK SPAM CALLS" |
| PP_43 | Spam calls (SP) | 4 | $1,935 | 14 | $138 | Porch skit with humor |
| PP_38 | mixed series | 17 | $1,962 | 11 | $178 | How-to: "How to get rid of spam calls" |
| PP_72 | not tagged | 4 | $1,376 | 8 | $172 | Scary cartoon story (angle "how do they know your name") [outputs/dossier-audit-2026-11-05/sales.md:127] |
| PP_59 | Spam calls (SP) | 4 | $447 | 7 | $64 | Reveal: "This is where robocallers get your number" |

### 21.5 By direction

Direction = the quiz the concept sends to (CP book, "Тестирование концептов", column AA), not the topic of the ad.

| Direction | Concepts | Spend | Purchases | Cost per purchase | Concepts with Result 2+ |
|---|---|---|---|---|---|
| Spam calls (SP) | 33 | $29,263 (66.3%) | 237 (77.2%) | $123 | 5 |
| Scam calls & texts (SC) | 4 | $797 | 2 | $398 | 0 |
| Leaks (LK) | 2 | $874 | 5 | $175 | 0 |
| Data brokers (DB) | 8 | $1,437 | 2 | $719 | 0 |
| Fake sites (FS) | 2 | $733 | 3 | $244 | 0 — no data to judge |
| Identity (ID) | 1 | $153 | 0 | — | 0 — no data to judge |
| Mixed series | 4 | $2,552 | 12 | $213 | 0 (one file, PP_38_v1, passed) |
| Not tagged | 23 | $8,337 | 46 | $181 | 0 |

- Outside Spam calls (SP), very little money was spent: most concepts there got too little to judge. Data brokers (DB) has 14 of 21 concepts and Scam calls & texts (SC) 13 of 16 still "too early" [outputs/dossier-audit-2026-11-05/audience.md:57]. Small numbers there mean little money, not only a weak idea.
- Untagged concepts are mostly spam by file name [outputs/dossier-audit-2026-11-05/audience.md:56].
- A data-broker topic that sends to the spam quiz counts as Spam calls (SP): PP_31-3 has "databroker" in its file name [outputs/research-dossier-2026-10-02/raw/internal.md:444-446].

### 21.6 What flopped

- 220 of 282 files have 0 purchases: $9,237, 20.9% of spend. 31 of 77 concepts have 0 purchases: $5,075.
- Only 6 files spent $150+ with 0 purchases ($1,048): PP_26-2 (fake link, $207), PP_30-1 (scam call, $199), PP_38_v4 ($172), PP_032_v4 (data brokers, $159), PP_005_v1.1 ($159), 073-4 ($152). Most failures never got enough money to fail clearly.
- 15 files have purchases but cost more than $150 each: $4,899 for 26 purchases.
- Concepts with 0 purchases and the most spend: PP_16 "I trusted my iPhone. That was the problem." ($291, SC); PP_26 "I opened a link from an ad" ($276, FS); PP_25 "three things that are publicly available about you" ($236, DB); PP_039 "Stop telemarketers from calling you" ($213, SP); PP_047 "No more fake 'bank' or 'Medicare' calls. Starting today." ($191, SP; a promise the product can't keep); PP_3 "I spent a weekend trying to delete my info from the internet" ($187, mixed).
- From the audit (hand-classified, not by `calc_sold.py`): "Google yourself" openings $614 → 1; shock facts without PP_51-1 $1,047 → 4; direct result promises without a path $326 → 0 [outputs/dossier-audit-2026-11-05/sales.md:31, 137-138].

### 21.7 Which openings sold

Hand-classified by the audit, file by file, from the first frame. This is a reading, not a measurement, and is **not** computed by `calc_sold.py` [outputs/dossier-audit-2026-11-05/sales.md:62-80].

| Opening type | Spend | Purchases | Cost per purchase | Concepts | Without its biggest file |
|---|---|---|---|---|---|
| How-to ("how to get rid of spam calls") | $14,439 | 124 | $116 | 8 | without the PP_036 concept: $2,325, 14, $166 |
| Flip: blocking doesn't work | $5,508 | 45 | $122 | 12 | $3,379, 28, $121 |
| Fact about the viewer's number (banned) | $4,470 | 32 | $140 | 8 | $1,047, 4, $262 |
| First-person confession | $3,324 | 24 | $139 | 7 | $1,831, 10, $183 |
| Skit or dialogue | $2,565 | 17 | $151 | 3 | $707, 3, $236 |
| Crude headline | $1,600 | 16 | $100 | 2 | $563, 5, $113 |
| Reveal: where they get your number | $1,486 | 8 | $186 | 7 | $1,072, 1 |

- The only opening that holds without one big file is the **flip "blocking doesn't work"**: $122 with its top file, $121 without, across 12 concepts.
- How-to is the biggest by volume, but almost all of it is one concept (PP_036).

### 21.8 Copy the opening, not the claims

The sellers above also contain claims our promise table forbids. Half of all purchases (154 of 307, $16,877) came from creatives with something the dossier bans; none of them is a final-price winner [outputs/dossier-audit-2026-11-05/sales.md:23].
- PP_036_v3: a removal screen "499 brokers, 90%, 2 min" and "TRY IT FREE RIGHT NOW" (the paid plan has no free trial) [outputs/research-dossier-2026-10-02/raw/internal.md:897]. Breaks PR04.
- PP_51-1: a stated fact about the viewer's number ("500 websites" itself is allowed by Max 06.11, the factory warns, PR04).
- PP_056 v1–v3: "Month 1, spam calls drop" (PR05: allowed by Max 06.11, the factory warns) and "for Americans 45+" (the viewer's age) [outputs/dossier-audit-2026-11-05/sales.md:31-32].
- PP_43-3 and PP_73-6: the CP book's summary of the body says the calls go away on their own (PP_43-3) and that we remove the number every month (PP_73-6) [outputs/factory-brain-2026-11-05/cpbook.json, "Хронология креативов" S]. These are machine summaries; the videos were not checked ❓. PR05 and PR03 are allowed by Max 06.11, the factory warns; "we remove" as a done result still breaks PR02.

What to take: the opening device (how-to, flip, reveal as a statement, humor skit, laughing at oneself), the spam-call pain, a face on screen. What not to take: site counts, "calls drop", trial wording, the viewer's age.

### 21.9 Limits

- Meta splits money inside a concept by itself, so files of one concept are not a fair comparison [outputs/dossier-audit-2026-11-05/sales.md:16].
- Purchases are Meta's (pixel), not Stripe's; the decision to stop an ad follows Meta.
- Result in the CP book is recalculated at every sync by the current rule; the "passed" count can change if the rule changes.
- The concept sheet and the file sheet disagree in places (see NOTES_A): for example, PP_43's file passed the threshold but the concept shows Result 1.

## 22. Directions

One passport per direction: what a creative in this direction must carry from the first frame to the paywall. Order by money: SP, SC, LK first, then DB; FS and ID have no data yet (RULINGS item 11). Money is dated: "purchases" = Meta pixel in `_WEB` campaigns (CP book); "subs" = first payments in the admin (Stripe). Words of the public are not words of our buyers: our buyers' lines are marked "payer, after purchase".
Paths: `DOSSIER` = outputs/research-dossier-2026-10-02/DOSSIER.md · `raw/` = outputs/research-dossier-2026-10-02/raw/ · `audit/` = outputs/dossier-audit-2026-11-05/ · `notion/` = audit/notion/ · `presets/` = factory/presets/ · `code/` = C:/Users/Max/repos/persprotect-week (commit c2e2f927, 04.11; the live site was not re-opened) · `cpbook` = outputs/factory-brain-2026-11-05/cpbook.json, sheet «Тестирование концептов», snapshot 05.11 · `snap` = knowledge/data/snapshot.md (admin, 23.09).

### SP — Spam calls

- **Sells now:** 33 concepts by the quiz they send to (§21, `parts/calc_sold.py`; nikita.md counts 40 with another tagging), $29,263, 237 purchases, CPA $123; best score: one 3 (PP_036), four 2 (CP book, 05.11) [audit/nikita.md:136]. 237 of 249 purchases with a known direction [audit/nikita.md:145]. Both winners by Max's rule (≥5 purchases, CPA ≤ $80) are here: PP_59-2 $414 / 7 / $59, PP_73-6 $631 / 8 / $79 [audit/sales.md:12]. Volume leader PP_036 "HOW TO GET RID OF SPAM CALLS": $12,113 / 110 / $110 [cpbook PP_036].
- **The person thinks:** "I block them and they come back from a new number." 93.5% of spam-b registrants: blocked a number, then got the same call from a new one [raw/internal.md:307].
- **Real cause:** the number sits on lists that sell it with name and address. Spam is the symptom, scam is the danger, the listing is the cause [DOSSIER:11]. 65.7% of spam-a payers answer "Someone sold it" [raw/internal.md:244].
- **Pain in their words (public):** "We get 8 to 15 spam phone calls Monday through Friday!" [DOSSIER:166] · "Blocking doesn't help, after blocking Im getting 10 times more calls and messages" [DOSSIER:171] · "just can't take a chance on missing one of the important calls." [DOSSIER:177]
- **Pain in their words (payer, after purchase):** "I'm still getting 6-8 spam messages on my phone per day. Can you do something about it?" · "Will the calls and email quit" [notion/lk-usage.md:75, :86]. Quiz: "The calls just won't stop" = 61.0% of spam-a registrants, 54.3% of payers [raw/internal.md:227].
- **Wants right after the thought:** to know how they got the number, and to hand the job to someone. "The real question is how they even got my number" (CP brief) [presets/meaning_chains.json:10]; 60% of payers pick "Do everything for me" [raw/internal.md:168].
- **Offer and why:** quiz → free check of the email against known breaches (PR01). The person does not believe the number is sold, so first we show what already leaked about them; registrants with 1+ breaches pay about twice as often (correlation) [raw/internal.md:321-327]. The check does not search the number (PR01). Bridge: say what we do (we ask the sellers to take it down, PR02), then name the free email check as the first step [presets/product_truth.json:16].
- **Quiz route and first screen (US):** `/q/spam-a` direct, campaign 5_WEB [knowledge/03-bundles.md:54]. "What brings you here today?" → **"The calls just won't stop"** (also: "Scam texts are getting worse", "My number leaked somewhere", "Just checking how exposed I am") [code/lib/secure/quiz-spam-a.ts:37-42]. Do not use `/ab/quiz-i-spam`: on 05.11 it sent 3 of 3 visits to g-spam-d / g-spam-e [audit/truth.md:114]. Onyx route `/q/quizo`: "Ever get suspicious calls or texts?" → Yes / No [code/lib/secure/quizo-quiz.ts:60-63].
- **Paywall offer (price lever):** `/paywall-spam-a`, SP grid: 4 weeks / 3 months / 6 months, −40% on the first payment only, a 30-day refund on the paywall [notion/landing-quiz-tariffs-map.md:118; audit/truth.md:14-15]. Press on "we do it for you"; no refund (PR09) and no price (PR10) in the ad. Onyx: first period half price, refund of the first payment only [RULINGS:40].
- **Feature that answers the pain:** removal requests to sites that sell the number, as authorized agent, US only (PR02); we keep checking, no number (PR03); dozens of sites, no count (PR04).
- **Proof allowed:** FTC: being on the Do Not Call Registry won't stop calls from scammers [presets/hot_questions.json:42-43]; Pew: 31% of U.S. adults get scam calls at least daily [presets/hot_questions.json:221-223]; FTC phone-loss median $3,000 for 60+, with the source on the creative (PR14).
- **Scene:** a phone face-down on the kitchen table at dawn; the same phone face-up weeks later [DOSSIER:1324]. Story: Ray, 71, misses the pharmacy twice [DOSSIER:1237]. Neighbours on a porch, "Why is your phone so quiet lately?" (PP_43-3: $1,858 / 14 / $133) [audit/sales.md:109].
- **Strongest angle:** A1 as the overturn "blocking doesn't work": $5,508 / 45 / $122 over 12 concepts, $121 without its best file, holds one winner [audit/sales.md:67, :80]. Second: A18 "this is where they get your number" (PP_59-2 winner) [audit/sales.md:50, :113]. Inside spam, other angles are barely tried: "Medicare" $170, money $163, address $155, family $87 of spend [audit/nikita.md:147].
- **Live topic:** fake "Medicare" calls during Open Enrollment, Oct 15 – **Dec 7, 2026** [presets/hot_questions.json:6-26]; market is nearly empty there [audit/market.md:178]. "Should you silence unknown callers? Only if you don't mind missing the doctor." — evergreen, review 07.12.2026 [presets/hot_questions.json:49-74].
- **Forbidden here:** price (PR10) · the refund (PR09) · Medicare outside quotes or an incoming-call screen (PR13). Allowed by Max 06.11, the factory warns: calls will stop / a difference in weeks (PR05), a re-check number (PR03), 499 / 500+ sites (PR04), trust numbers (PR07), "no federal law" (PR12), "about $1" (PR21).
- **Did not work:** static "No more fake 'bank' or 'Medicare' calls" PP_047 $191 / 0 [cpbook PP_047]; g-spam quizzes 0 payments on 48 registrations [raw/internal.md:607]; the "your number is sold" fact family without PP_51-1: $1,047 / 4 / $262 [audit/sales.md:30]; shock-fact openings $612 per payment [raw/internal.md:612].

### SC — Scam calls & texts

- **Sells now:** 16 concepts, $797, 2 purchases, CPA $398, best score 1 (05.11) [audit/nikita.md:139]. Best file PP_013 (fake shop site question) $337 / 2 [cpbook PP_013]. Quiz scam-a: 50 registrations, 2 paid (25.08–23.09) [snap:203]. Too little money to say "does not sell": no proper test yet [audit/nikita.md:146].
- **The person thinks:** "I almost fell for one" / "how did they know my name?" 58.3% of spam-a registrants say they or someone close was scammed by a call (60.0% of payers) [DOSSIER:203].
- **Real cause:** a scam call works when the caller already knows your name and details, which are often public or leaked [presets/product_truth.json:17].
- **Pain in their words (public):** "I am an 82 yr old grandmother had this experience 2 days ago thank God they did not get the money" [DOSSIER:215] · "How did they know my car and my phone number which I recently changed?" [DOSSIER:217] · "I'm terrified of being scammed because it's happened to us before." [DOSSIER:222]
- **Payers, after purchase:** the main buyer fears losing money, not accounts or reputation [notion/personas.md:12]. In spam-a, "Scam texts are getting worse": 12.4% of registrants, 9 of 70 payers [raw/internal.md:228].
- **Wants right after the thought:** a short answer "is this real?" and "why me?"; then to take away what made the scam convincing [DOSSIER:204].
- **Offer and why:** the ad answers the question in one line; the quiz explains why them; the free email check shows what leaked for that email (PR01) [presets/product_truth.json:17]. The check does not say whether a text or site is real [presets/hot_questions.json:195-198].
- **Quiz route and first screen (US):** `/ab/quiz-i-scam` → 100% scam-a (on 14.08) [notion/landing-quiz-tariffs-map.md:11]. "What brings you here today?" → **"I almost fell for one"** (also: "I lost money to a scam", "Someone close to me was scammed", "I want protection before it happens") [code/lib/secure/quiz-scam-a.ts:37-42]. Default: scam goes where it goes now (RULINGS item 6). Alternative `/q/spam-a` with the answer "Scam texts are getting worse" needs Max's word.
- **Paywall offer (price lever):** `/paywall-scam-a`, same SP grid: −40% first payment, a 30-day refund on the paywall [notion/landing-quiz-tariffs-map.md:118]. Headline is set by quiz answers; exact text unknown, look in `/admin/paywalls`. Press on "we do it for you"; no refund in the ad (PR09).
- **Feature that answers the pain:** removal requests for the details scammers use, US only (PR02) — "take away what they used", never "prevents scams" [DOSSIER:1038]; alerts on new breaches (PR17); the AI assistant explains what to do (PR16).
- **Proof allowed:** FTC: real Medicare reps won't call, text or email out of the blue for your numbers [presets/hot_questions.json:21-22]; USPIS: USPS texts only people who asked for tracking, and those texts have no link [presets/hot_questions.json:111-112]; FTC phone-loss median $3,000 for 60+ with source (PR14).
- **Scene:** Linda, 68, a "fraud department" caller who knew her address and her late husband's name [DOSSIER:1242]. A grandmother who almost wired money to a "grandson" [DOSSIER:1032].
- **Strongest angle:** none proven. A16 as a direct hook is weak: $1,932 / 8 / $241 [audit/sales.md:52]; A24 romance advertorial $540 / 3 [audit/sales.md:55]; A11 and A23 almost untested [audit/sales.md:57-58]. Status: not proven.
- **Live topics:** fake "Medicare" calls until **07.12.2026** [presets/hot_questions.json:6-26]; package texts before the holidays, "late Nov–Dec" ⚠️ [DOSSIER:336], review 31.12.2026; toll texts even where there are no toll roads (NM DOT, Feb 2026), review 07.12.2026 [presets/hot_questions.json:76-95].
- **Forbidden here:** "you were scammed / hacked" as a fact about the viewer [DOSSIER:1059] · Medicare rule (PR13) · the app catches texts (PR06) · $2,210 (PR14) · the refund (PR09). Allowed by Max 06.11, the factory warns: first person about the product's result (PR08), trust numbers (PR07), calls will stop (PR05).
- **Did not work:** scam-a 2 paid of 50 [snap:203]; wave 11–12.09 straight to scam-a and others: $2,498 → 0 [raw/internal.md:610]; generic scam creatives CPA $469.53 [raw/internal.md:539].

### LK — Leaks

- **Sells now:** 6 concepts, $874, 5 purchases, CPA $175, best score 1 (05.11) [audit/nikita.md:137]. Best file PP_057 "My husband laughed when I asked him to try the PersProtect scan. He went quiet after.": $673 / 4 / $168 [cpbook PP_057]. Classic breach quiz: 19 registrations, 3 paid; breach-a 9 / 0 (25.08–23.09) [snap:208-209]. Leaked-passwords banners: registration $35 vs $17 for spam calls, "It's the topic, not the execution" [raw/internal.md:613].
- **The person thinks:** "I got a 'your data leaked' notice. Is it bad?"
- **Real cause:** old breaches put the email and passwords in circulation; listings can add an address and phone [DOSSIER:969].
- **Pain in their words (public):** "I keep changing every password of every account i keep getting hacked" [raw/reddit.md:244] · "What good is it to find out if your SS number was stolen? … Can you steal it back?" [DOSSIER:212] · "Why is NPD selling my SSN in the first place?" [DOSSIER:221]
- **Payers, after purchase:** a warning, not a pain: "I was informed via email that two breaches had been discovered, and I needed to pay nine dollars for you to tell me how I needed to fix them!" (cancelled after 10 days) [notion/lk-usage.md:91]. Registrants who come with "I think my accounts were hacked": 0% of payers in the Notion study of paying users [notion/personas.md:28-29].
- **Wants right after the thought:** which leaks, how bad, what to change first.
- **Offer and why:** direct fit — the free check shows which known breaches the email is in and what kind of data leaked (PR01) [presets/product_truth.json:18]. The reveal is the sales moment: 1+ breaches pay about twice as often (correlation) [raw/internal.md:321-327].
- **Quiz route and first screen:** `/ab/quiz-i-breach` → classic breach vs breach-a 50/50 (on 14.08) [notion/landing-quiz-tariffs-map.md:11]. breach-a: "What brings you here today?" → **"Got a "your data leaked" notice"** [code/lib/secure/quiz-breach-a.ts:39-44]. Creative 1:1 route: breach-2-15 (§23 L2).
- **Paywall offer (price lever):** `/paywall-breach-a`, SP grid, −40% first payment, a 30-day refund on the paywall, never in the ad (PR09) [notion/landing-quiz-tariffs-map.md:118]. Press on "you see your real result before you pay" (A13 as the button, §11). On breach-2-15 the paywall headline carries the real number found [notion/landing-quiz-tariffs-map.md:136].
- **Feature that answers the pain:** alerts when the email shows up in a new breach (PR17); password check, the password is never sent (PR18); an action plan per leak; the AI assistant (PR16). All work in every country [notion/features-promo.md:22-28].
- **Proof allowed:** the real check itself (Have I Been Pwned, email and domain only) [notion/onboarding.md:62, :64]; a named breach with a date, e.g. Navia, 2.7 million, 2026 [presets/hot_questions.json:132-133].
- **Scene:** opening a "your data was exposed" letter [DOSSIER:238]; a husband laughs at the check, then goes quiet (PP_057) [cpbook PP_057].
- **Strongest angle:** A13 "see your real result before you pay": $954 / 6 / $159, no file with 5+ purchases [audit/sales.md:54]. A17 not tested [audit/sales.md:58]. Status: not proven.
- **Live topic:** "Got a data breach letter? It may not be the only one." — only with a named breach and its date; review each use [presets/hot_questions.json:118-137]. Removed: Pentagon "this week" (30.09) [audit/nikita.md:333].
- **Forbidden here:** "you've already been hacked" [audit/nikita.md:182] · a breach count stated as a fact about the viewer [code/lib/secure/quiz-breach-2-15.ts:9-10] · "we remove it from the dark web" [DOSSIER:975] · insurance or credit monitoring in the base plan (PR15) · the refund (PR09). Trust numbers: allowed by Max 06.11, the factory warns (PR07).
- **Did not work:** "Google yourself" / scan-style banners [raw/internal.md:613]; hack themes do not reach the paying persona: "Не через тему взлома" [notion/personas.md:20].

### DB — Data brokers

- **Sells now:** 21 concepts, $1,437, 2 purchases, CPA $719 (05.11) [audit/nikita.md:140]. Quiz data-a direct: $1,043 → 0 [raw/internal.md:604]. The same broker idea sells inside videos that go to spam-a (PP_31, PP_33): "the first screen decides, not the topic" [knowledge/03-bundles.md:58].
- **Pain in their words (public):** "I recently searched my name and was honestly shocked at how many people finder and data broker sites had my full profile" [DOSSIER:265] · "…which isn't just a privacy issue but a safety issue." [DOSSIER:877]
- **Offer:** removal requests (PR02, US only); the free check does not search those sites (PR01) — say what we do, then name the email check as the first look [presets/product_truth.json:19].
- **Quiz route and first screen:** data-a: "What brings you here today?" → "I want my address & phone off the internet" [code/lib/secure/quiz-data-a.ts:37-42]. Creative 1:1: data-2-70 (§23 L1).
- **Paywall:** SP grid, −40% first payment, a 30-day refund on the paywall, never in the ad (PR09) [notion/landing-quiz-tariffs-map.md:118].
- **Scene:** a blurred listing card: name, age, street, relatives [DOSSIER:1332].
- **Angle status:** A8, A12, A19 untested [audit/sales.md:58]. Market: "address is a safety risk" lives long at competitors (52 of 126 for 60+ days) [audit/market.md:151].
- **Live topic:** California delete button since 01.08.2026 — Max chose not to use it in the first round [presets/hot_questions.json:189-192].
- **Forbidden:** removal as done (PR02), outside the US at all (PR11), the refund (PR09). Allowed by Max 06.11, the factory warns: 499 / 500+ sites (PR04), "about $1" (PR21).

### FS — Fake sites

- **No data yet.** 4 concepts, $733, 3 purchases, CPA $244 [audit/nikita.md:138]. Earlier link funnels: $2,945 → 6 subs, "Angle is weak; give no budget" [raw/internal.md:608].
- **Buyer voice:** none collected. Factory lines for FS are our guesses [audit/nikita.md:126].
- **Route:** `/q/g-links-g`: "What has landed in your messages lately?" → "A delivery notice" [code/lib/secure/quiz-g-links-g.ts:58-60]; the same screen shows "100,000+ people have run this check." (PR07: allowed by Max 06.11, the factory warns).
- **Feature:** link checking lives in the app, which is not in the stores (PR06) [notion/features-promo.md:42]; the email check does not answer "is this site real?" [presets/hot_questions.json:195-198].
- **Status:** no new spend without Max's word [audit/nikita.md:237].

### ID — Identity

- **No data yet.** 2 concepts, $153, 0 purchases [audit/nikita.md:141].
- **Route:** `/ab/quiz-i` → identity-d (on 14.08) [notion/landing-quiz-tariffs-map.md:11]; first screen "What brings you here today?" has no identity answer ("Too many spam calls & texts", "I think my accounts were hacked", "My personal info is public online", "Just checking how exposed I am") [code/lib/secure/quiz-identity-d.ts:51-56].
- **Features:** SSN monitoring (US) in production; insurance and credit monitoring only as paid US add-ons (PR15) [notion/features-promo.md:34-36].
- **Pain (public, adult child):** "He was paying for three different identity theft services" [DOSSIER:291].
- **Live question:** "Is a credit freeze enough? It stops new credit. It won't show you what already leaked." [presets/hot_questions.json:160-179]
- **Status:** Nikita on 02.11 asked to move toward scam and identity; the order here follows RULINGS and is to be checked with him [audit/DECISION.md:101].

## 23. Bundles (angle → offer → quiz → price lever → feature)

A bundle is one chain a creative follows from the first frame to the paywall: the same thought in the ad, on the first quiz screen and in the paywall headline. Nikita's test: "Связка — это… Офер… квиз… в прайсинге… фичу" [audit/nikita.md:19]. L1–L5 are real past funnels (what to keep, what to fix); L6–L7 are what sells now; L8–L10 are hypotheses, not tested. A new creative cites one L-id; a bundle with "fix before reuse" is not reused as is.
Paths as in §22. `HANDOFF` = HANDOFF.md at the project root.

### L1 — data-2-70: "I googled myself" (real, 1:1 funnel)

- **Direction:** DB
- **Angle:** none in §11 exactly; closest A8 (be harder to find). Market: "find yourself in Google" is weak in our dossier [audit/market.md:155].
- **Hook (as run):** banner PP_2-70 "I googled myself and found my home address, phone number, and my kids' names. All public. All for sale. 500+ data broker sites had built a profile on me. I took a free quiz and saw exactly where I was exposed" [code/lib/secure/quiz-data-2-70.ts:3-6].
- **Chain:** found myself online → it is for sale → a free quiz shows where → paywall continues the same pain (address, phone, kids' names) [notion/landing-quiz-tariffs-map.md:135].
- **Offer:** quiz, then the free email check (PR01).
- **Route and first screen:** `/q/data-2-70/step/q1-1`, only this creative's campaign [notion/landing-quiz-tariffs-map.md:53]. "Have you ever looked yourself up online?" → "Yes — I googled myself and found things" [code/lib/secure/quiz-data-2-70.ts:47-51].
- **Price lever:** at launch (04.08) the prices of data-a, −50% forever [notion/landing-quiz-tariffs-map.md:134-135]; since 17.08 the SP grid on every paywall, −40% first payment [notion/landing-quiz-tariffs-map.md:118].
- **Feature:** removal requests, US (PR02).
- **Proof allowed:** none on the banner beyond the free check (PR01).
- **Money so far:** data-2-70 + breach-2-15 together, 3 campaigns: $714 → 56 registrations → 2 subs, CPA $357 (admin, 01.01–23.09) [snap:84]. The PP_2 banner series: $2,618 → 5 buyers, "People leave the email but don't see why they should pay further" [raw/internal.md:605].
- **Fix before reuse:** paywall "We erase it — everywhere" is removal as a fact (PR02); "saw exactly where I was exposed" promises a site search the free check does not do (PR01). "500+" is allowed by Max 06.11, the factory warns (PR04).

### L2 — breach-2-15: "DATA LEAK ALERT" (real, 1:1 funnel)

- **Direction:** LK
- **Angle:** A13 (real result before you pay), A17.
- **Hook (as run):** banner PP_2-15 "DATA LEAK ALERT: YOUR EMAIL ADDRESS FOUND IN 8 KNOWN BREACHES" with an email field [code/lib/secure/quiz-breach-2-15.ts:3-4].
- **Chain:** alert → "how many are mine?" → the email gate is the payoff → the real number on the reveal and in the paywall headline [code/lib/secure/quiz-breach-2-15.ts:5-11; notion/landing-quiz-tariffs-map.md:136].
- **Offer:** the free email check is the whole promise (PR01).
- **Route and first screen:** `/q/breach-2-15/step/q1-1`, only this creative [notion/landing-quiz-tariffs-map.md:54]. "How many data breaches do you think your email is in?" → "Probably several" / "At least one — I got a notice" [code/lib/secure/quiz-breach-2-15.ts:49-53].
- **Price lever:** the real count in the paywall headline; SP grid since 17.08 [notion/landing-quiz-tariffs-map.md:118, :136].
- **Feature:** alerts on new breaches (PR17), password check (PR18).
- **Proof allowed:** the check itself (PR01).
- **Money so far:** PP_2-15: $542 for one payment [raw/internal.md:605]; funnel money shared with L1 [snap:84].
- **Fix before reuse:** "found in 8 breaches" states a fact about the viewer [DOSSIER:1059] — ask it as a question; paywall "We lock every one of them down" promises more than alerts and a plan (PR17, PR18).

### L3 — identity-001: two identical "amazon.com" links (real, 1:1 funnel)

- **Direction:** FS, DB
- **Angle:** A16 (how did they know), as a bridge.
- **Hook (as run):** video PP_001_vid_v2, a two-person podcast: two look-alike links, a magnifier finds the fake domain; second half: "Your data is for sale. We take it down." and "Check my exposure — free" [code/lib/secure/quiz-identity-001.ts:2-6].
- **Chain:** fake site → why did the fake know your name and where you shop? → it bought your details from data brokers → cut the supply [code/lib/secure/quiz-identity-001.ts:14-18].
- **Offer:** quiz, then the free email check (PR01).
- **Route and first screen:** `/q/identity-001/step/q1-1` [notion/landing-quiz-tariffs-map.md:55]. "What brings you here today?" → "I can't always tell a real site from a fake" [code/lib/secure/quiz-identity-001.ts:57-61].
- **Price lever:** paywall headline repeats the video line word for word [notion/landing-quiz-tariffs-map.md:137]; pricing then was pre-17.08 ($68 per sub) [raw/internal.md:476].
- **Feature:** removal requests (PR02); fake-site blocking only as the site says (PR06).
- **Proof allowed:** none confirmed; "fakes work because scammers have your real data" is a brief's idea without a source ❓ [audit/nikita.md:169].
- **Money so far:** PP_001_vid_v2 $2,732 → 19 subs, CPA $135 on the identity router, July–August [raw/internal.md:476]; the identity-001 quiz itself: 8 registrations, 0 paid (25.08–23.09) [snap:211]. Rejected by Meta for the Amazon brand [raw/internal.md:477].
- **Fix before reuse:** no brand look-alikes; the voice promised instant fake-site blocking and "more than 2 million users" [raw/internal.md:478] (PR06; not a number from our site); "We take it down" is removal as a fact (PR02).

### L4 — FP: "Check If Your Accounts Are Safe" (real, competitor-mirror funnel)

- **Direction:** SC, LK
- **Angle:** money trigger; no §11 angle (closest A9).
- **Hook idea:** an unknown charge, the bank, the card — then "and the calls" [notion/personas.md:20].
- **Chain:** "your Gmail, Facebook, bank may be at risk" → 18 questions, including "If you spot a charge you don't recognize on your bank statement, what is your first step?" → email → reveal → paywall [code/app/(app)/q/fp/FpQuizClient.tsx:540-543; code/lib/secure/fp-quiz.ts:1-5, :81].
- **Offer:** quiz, then the free email check (PR01).
- **Route and first screen:** `/q/fp/step/q1-1` [notion/landing-quiz-tariffs-map.md:49]. Intro: "Check If Your Accounts Are Safe" / "Your Gmail, Facebook, Bank, and other accounts may be at risk"; Q1 "How familiar are you with digital security tools?" [code/app/(app)/q/fp/FpQuizClient.tsx:540-543; code/lib/secure/fp-quiz.ts:61].
- **Price lever:** a small first charge: 1-Week Intro $12.99 (renews $39.99 every 4 weeks), 4-Week $19.99 then $39.99, 12-Week $39.99 then $79.99; the 50% lasts as long as a 10-minute timer [code/lib/secure/fp-paywall.ts:25-61]. Buyers took the cheapest check, $12.99–19.99, no upsells [notion/personas.md:19].
- **Feature:** alerts (PR17), assistant (PR16), removal requests US (PR02).
- **Proof allowed:** none beyond the check.
- **Money so far:** `/q/fp`, 3 campaigns, July, agency account: $981 → 100 registrations → 7 subs, CPA $140 [snap:77; knowledge/03-bundles.md:62]. 6 of 6 payers live on Facebook; all answer the unknown charge with "call the bank right away" [notion/personas.md:17-18].
- **Fix before reuse:** the discount timer is close to a fake timer [DOSSIER:690]; the paywall is outside the current SP grid. Ask Max before any new traffic.

### L5 — Onyx: `/q/quizo` (real, copy of a competitor's breach-check quiz; first ads 04.11)

- **Direction:** SP, SC, LK
- **Angle:** A13 (real result) on the scan; A1/A18 in the ad.
- **Hook idea:** any SP or SC hook that ends on "suspicious calls or texts".
- **Chain:** "Ever get suspicious calls or texts?" → 12 questions in four blocks → email → a real breach scan (HIBP) → results → paywall [code/lib/secure/quizo-quiz.ts:1-8, :60-63].
- **Offer:** the free email check (PR01).
- **Route and first screen:** `/q/quizo`, all countries of the campaign [HANDOFF:342]. "Ever get suspicious calls or texts?" → Yes / No [code/lib/secure/quizo-quiz.ts:60-63]. The product side is redoing this screen to the meaning of our spam funnel (05.11) [HANDOFF:60].
- **Price lever:** 4 / 12 / 24 weeks; one person $19.99 / $39.99 / $59.99 first charge, then $39.99 / $79.99 / $119.99 [code/lib/secure/quizo-plans.ts:1-27]: the first period half price, refund of the first payment only [RULINGS:40].
- **Feature:** alerts (PR17), password check (PR18), assistant (PR16); removal requests only for the US (PR02, PR11).
- **Proof allowed:** public FTC figures replaced the source's "$12M stopped" screen [code/lib/secure/quizo-quiz.ts:14].
- **Money so far:** not measured. No ads before 02.11 [HANDOFF:396]; 04.11 ads PP_O18_v16_1…4, $150 a day, US/CA/AU/GB, sent to moderation [HANDOFF:181]; spend there not read since [HANDOFF:22].
- **Fix before reuse:** the paywall promises "Continuous removal" in every country [audit/DECISION.md:100] — breaks PR11 for AU, CA, GB.

### L6 — Blocking doesn't work → the lists → free check (sells now)

- **Direction:** SP
- **Angle:** A1 as the overturn; scene A22; feeling A6.
- **Hook (as run):** "3 years blocking spam calls like an idiot" (PP_31) · "Stop blocking spam calls. It makes it worse" (PP_73-6) · "HOW TO GET RID OF SPAM CALLS" (PP_036) [cpbook PP_31, PP_73, PP_036].
- **Chain:** what you keep doing does not help → the same pitch comes back from a new number → your number is on lists → we ask those sites to take it down → first, a free look at what leaked [presets/meaning_chains.json:6-13].
- **Offer:** quiz, then the free email check (PR01).
- **Route and first screen:** `/q/spam-a` → "The calls just won't stop" [code/lib/secure/quiz-spam-a.ts:37-39]. The answer repeats the hook's complaint: a match.
- **Price lever:** "we do it for you" (60% of payers pick "Do everything for me") [raw/internal.md:168]; the refund (PR09) and −40% on the first payment (PR10) show on the paywall only.
- **Feature:** removal requests, US (PR02); we keep checking (PR03; a number is allowed by Max 06.11, the factory warns).
- **Proof allowed:** FTC on Do Not Call (A10) [presets/hot_questions.json:42-43].
- **Money so far:** the overturn type: $5,508 / 45 purchases / $122 over 12 concepts (CP book, 05.11) [audit/sales.md:67]; PP_73-6 is a winner: $631 / 8 / $79 [audit/sales.md:12]; PP_036 $12,113 / 110 / $110 [cpbook PP_036]. Fatigue in 1–2 weeks, plan fresh executions [DOSSIER:800].
- **Fix before reuse:** PP_036_v3 carries the heroine "from the FTC" and "try it free" — do not copy [audit/sales.md:35]; the body of PP_73-6 says we remove the number every month (PR03) [parts/s21_what_sold.md:115].

### L7 — "This is where robocallers get your number" (sells now, one file)

- **Direction:** SP
- **Angle:** A18 (the listing is the cause), told as a statement, not a question.
- **Hook (as run):** "Ever wonder how robocallers get your phone number? Let me show you. It takes 10 seconds" with the plate "This is where robocallers get your number" (PP_59-2) [cpbook PP_59].
- **Chain:** curiosity → the place is shown → "that's why blocking one caller changes nothing" → free check → paywall.
- **Offer:** quiz, then the free email check (PR01). The ad shows the kind of site; the check never claims to find the number there (PR01).
- **Route and first screen:** `/q/spam-a` → "The calls just won't stop" or "My number leaked somewhere" [code/lib/secure/quiz-spam-a.ts:39-41].
- **Price lever:** as L6.
- **Feature:** removal requests, US (PR02); dozens of sites (PR04; 499 / 500+ allowed by Max 06.11, the factory warns).
- **Proof allowed:** a people-search page with a consented, blurred team member [DOSSIER:959].
- **Money so far:** PP_59-2 $414 / 7 / $59, a winner [audit/sales.md:12]; the same group without it $1,072 / 1 [audit/sales.md:113]. One file: not yet a pattern.

### L8 — Fake "Medicare" call: "Why me?" (hypothesis, not tested; expires 07.12.2026)

- **Direction:** SP, SC
- **Angle:** A3.
- **Hook idea:** IS THAT "MEDICARE" CALL FAKE? / Probably. Real reps won't call out of the blue for your numbers. / [Why me?] — draft, only via `hooks draft` and Max [presets/hot_questions.json:11-18].
- **Chain:** live question → short answer in the ad → "why me?" is answered in the quiz (your number and age are on lists) → free check.
- **Offer:** quiz, then the free email check (PR01). No offer of a purchase in the ad.
- **Route and first screen:** `/q/spam-a` → "The calls just won't stop" (partial match: the quiz does not open on Medicare) [code/lib/secure/quiz-spam-a.ts:37-39]. Not g-spam: 0 payments on 48 registrations [raw/internal.md:607].
- **Price lever:** as L6.
- **Feature:** removal requests, US (PR02).
- **Proof allowed:** FTC, 30.09.2025, with the source on the creative [presets/hot_questions.json:21-22]; Medicare only in quotes as the fake caller (PR13).
- **Money so far:** not tested in this form. For: 83.5% of spam-b registrants mark "Medicare" calls (9 of 9 payers) [raw/internal.md:293]; competitors almost absent [audit/market.md:178]. Against: static PP_047 $191 / 0 [cpbook PP_047]; "Medicare" inside spam $170 so far [audit/nikita.md:147].

### L9 — Package or toll text: "Is that text real?" (hypothesis, not tested)

- **Direction:** SC
- **Angle:** A11 (not your fault: they had your details), A23.
- **Hook idea:** IS THAT PACKAGE TEXT REAL? / Maybe not. The post office says its tracking texts have no links. / [Am I exposed?] — draft [presets/hot_questions.json:102-108].
- **Chain:** a text you just got → it is fake → it used your real name because your details are out there → free check of what leaked.
- **Offer:** quiz, then the free email check (PR01).
- **Route and first screen:** `/ab/quiz-i-scam` → scam-a, "I almost fell for one" [code/lib/secure/quiz-scam-a.ts:37-42]. Alternative `/q/spam-a` → "Scam texts are getting worse" only by Max's word.
- **Price lever:** as L6 (SP grid on `/paywall-scam-a`) [notion/landing-quiz-tariffs-map.md:118].
- **Feature:** alerts (PR17), assistant (PR16), removal requests US (PR02); text checking in the app only as the site says (PR06).
- **Proof allowed:** USPIS, 19.05.2025: USPS texts only people who asked for tracking, and those texts have no link [presets/hot_questions.json:111-112].
- **Money so far:** not tested in this form. The scam-a funnel: 2 paid of 50 registrations [snap:203]. Competitor bridge: "That delivery text that used your actual name wasn't a coincidence" (Incogni) [audit/market.md:180].

### L10 — Breach letter: "It may not be the only one" (hypothesis, not tested; works outside the US)

- **Direction:** LK
- **Angle:** A13 (button), A17.
- **Hook idea:** GOT A DATA BREACH LETTER? / It may not be the only one. / [Free email check] — draft [presets/hot_questions.json:123-129].
- **Chain:** the letter on the table → one notice usually means more → see your real list free → alerts and a plan per leak.
- **Offer:** the free email check is the exact answer (PR01).
- **Route and first screen:** `/ab/quiz-i-breach` → breach-a, "Got a "your data leaked" notice" [code/lib/secure/quiz-breach-a.ts:39-43]: an exact match.
- **Price lever:** "see your real result before you pay"; the refund stays on the paywall (PR09).
- **Feature:** alerts (PR17), password check (PR18), action plan per leak, assistant (PR16) — all countries [notion/features-promo.md:22-28].
- **Proof allowed:** a named breach with its date (e.g. Navia 2026) [presets/hot_questions.json:132-133].
- **Money so far:** not tested in this form. Against: the leaks topic registers at $35 vs $17 for spam [raw/internal.md:613]; hack themes do not reach the paying persona [notion/personas.md:20]. Breach-a copy outside the US was not checked ❓.

## 24. Rules for the scroller, outside the US, live topics, concepts and series

Paths as in §22. Rules marked "proposal" are ours and wait for Max's word.

### 24.1 One thought in 2 seconds

- **Who reads:** a tired 65-year-old who has never heard of PersProtect must get it in two seconds: what the problem is, why it concerns them, what to do next and why that step fits [presets/product_truth.json:23]. Check every line with four questions: about what · about me · what next · why that next [audit/nikita.md:315].
- **One thought per screen. The explanation lives in the quiz** [audit/nikita.md:322]. Mechanism, "the source" and lists move from the banner to the quiz [audit/DECISION.md:244].
- **Chain, one link at a time:** the headline takes one link of the chain (§23), the second line the next link, the button leads to the next. Never jump from the symptom straight to "check your email": the person does not see the link [presets/meaning_chains.json:4]. A static holds one or two links; a video can carry the whole chain [presets/meaning_chains.json:3].
- **Good:** "3 years blocking spam calls like an idiot" — one thought, laughing at oneself; PP_31-3 $1,494 / 14 purchases / $107 [audit/sales.md:110].
- **Bad:** a joke and a business sentence in one frame ("…rings again during dinner. We ask the sellers to take it down…") — two thoughts [audit/nikita.md:318-319].
- **Length:** hook up to 8 words is better (banner-copy skill) [audit/nikita.md:23]; button up to 3 words — 76 of 81 static recipes break this today [audit/DECISION.md:133].
- **Video:** the same rule for the first 3 seconds. "The text hook works best, not UI or CTA" (Vlad, CP, 24.09) [raw/internal.md:573].
- **Recipe that scored best (meaning loop 06.11, same judge on 77 + 14 new ads: B3 6.42 → 6.67 after fixes vs 6.08 baseline vs 5.31 B2) [outputs/meaning-loop-2026-11-06/PLAN.md]:** (1) start from a real moment or a verbatim question (§26) and keep the symptom the person has ("calls every day"), not an abstract fact; (2) the click lands on a first screen that names the same moment — outside the US only `/q/spam-wwa` matches calls, texts and a leaked number; (3) the button is the free first step and the line before it names that step (the email check); never show a paid feature (Inbox Guard, alerts) as the promise when the button is the free check; (4) every "this / they / it" has its referent on the screen; (5) use the openings that sold (flip "blocking doesn't work", how-to, first-person confession, a real question with an honest answer); shock numbers and hack themes did not sell (§21.6, §22 LK); (6) outside the US never imply that checking the email stops calls; (7) say "email" on the ad itself: "my number was in a leak" or "see what leaked" without the word email reads as a phone-number lookup (judge, 3 times); the honest result is "see what each leak had, phone numbers too" — the number shows only when that leak had it. Quote fits the answer: a worry the free check cannot answer ("I clicked the link") stays out; "they have my number and name" fits (B3 after fixes 6.67, factory warns `email_unnamed`).
- **Honesty stays:** "free" only on the button and only for the email check (PR01); no fact about the viewer ("you were hacked", "your number is on…") [DOSSIER:1059]; a result promise (PR05) is allowed by Max 06.11, the factory warns.

### 24.2 Outside the US: AU, CA, GB

- **Why it matters:** in 7 days 55% of the money went there: $2,875 of $5,218, 20 of 37 purchases [audit/DECISION.md:56]. Removal does not run for people outside the US: brokers covered by Array show "Not Found" [audit/truth.md:58].
- **Rule (PR11):** no removal promise of any kind. New creatives about removal go to the US only; live ads and the quiz are not touched without Max [RULINGS:37].
- **What stays true there:** free email check (PR01) · alerts on new breaches (PR17) · password check, the password is never sent (PR18) · an action plan per leak · leak monitoring for the family · protection score · the AI assistant (PR16) [notion/features-promo.md:20-28] · 30-day money-back on the main funnel (PR09). Outside the US the message is built on three themes: leaks and passwords, scam protection, the AI assistant [notion/features-promo.md:72].
- **Also true there (code, 05.11):** Inbox Guard for Gmail and Outlook — fake bank or shop emails (PR25), warnings when someone tries the accounts (PR26), mailing lists (PR27), accounts tied to the email (PR28), headers only (PR29); family emails (PR30). See §25.
- **Not there:** removal, SSN monitoring, insurance, credit monitoring, Neighborhood Watch [notion/features-promo.md:69-72]; Medicare and SSN scenarios make sense only to Americans [notion/features-promo.md:17]. Anti-scam app features: the app is not in the stores (PR06) [notion/features-promo.md:42].
- **Routes there today break the rule:** `/q/spam-wwa` and its paywall promise removal from 499 sites [audit/truth.md:59]; the Onyx paywall promises "Continuous removal" in every country [audit/DECISION.md:100]. A bundle that fits the true list: L10 (breach letter → breach-a), but breach-a copy outside the US was not checked ❓.

### 24.3 Live topics with an expiry date

| Topic | Direction | Use until | Source | Status at us |
|---|---|---|---|---|
| Fake "Medicare" calls, Open Enrollment | SP, SC | **07.12.2026** | FTC 30.09.2025 [presets/hot_questions.json:6-26] | PP_047 failed ($191 / 0) [cpbook PP_047]; other forms not tested (L8) |
| Package texts before the holidays | SC | 31.12.2026 (proposal; source says "late Nov–Dec" ⚠️) | [DOSSIER:336]; USPIS [presets/hot_questions.json:97-116] | not tested (L9) |
| Toll texts where there are no toll roads | SC | review 07.12.2026 (source is Feb 2026) | [presets/hot_questions.json:76-95] | not tested |
| Breach letter with a named breach | LK | 30 days after the breach news (proposal) | Navia 2026 [presets/hot_questions.json:118-137] | not tested (L10) |
| Silence unknown callers? | SP | evergreen, review 07.12.2026 | [presets/hot_questions.json:49-74] | not tested |
| Does Do Not Call work? | SP | evergreen | FTC [presets/hot_questions.json:28-47] | proof inside L6 |
| Is a credit freeze enough? | ID | evergreen | FTC [presets/hot_questions.json:160-179] | no data |
| Tax season, fake IRS | SC | Jan – Apr 15, 2027: not yet | [DOSSIER:336] | — |

- **Not for us:** Black Friday — price in ads is banned (PR10) [audit/market.md:179].
- **Removed:** elections 3.11 (passed) and Pentagon "this week" (30.09) [audit/nikita.md:333]; California delete button — Max did not pick it [presets/hot_questions.json:189-192]; "Is it legal to sell your number?" (PR12) [presets/hot_questions.json:213-216].
- **Who updates:** this table is checked once a week (proposal from the audit) [audit/nikita.md:331]. A topic past its date leaves the table and the factory.

### 24.4 How a concept is born

- **Ladder:** direction → a moment from life → what the person thinks → the turn of the thought → concept → versions [audit/nikita.md:264].
- **Example:** waiting for the doctor's call, the screen says "Unknown" [DOSSIER:193] → "I won't pick up, it may be a scammer" → turn: "silence costs too: you miss the doctor" → concept "Silence unknown callers? Only if you don't mind missing the doctor." [audit/nikita.md:267-270; presets/hot_questions.json:55-60].
- **Angle** = why this matters to this person now. Every angle carries a status: tested / not tested / failed, with a number (§11 fields) [audit/nikita.md:282].
- **Fields:** take the CP book «Концепты» columns, no new list: pain, angle, audience or situation, promise and mechanism, proof or what to check, format, hook example, quiz, what we change, what we keep [cpbook «Концепты», header row]. Version 2 adds: one bundle L… (§23) and the promise ids PR… behind every claim; the factory blocks a meaning card without them [factory/docs/dossier.md:44].

### 24.5 How a concept multiplies into a series

- **Series = one message × up to 9 pictures.** The model already gives 9 ideas per direction, but the series field is empty on 30 of 30 creatives, so the ideas get lost [audit/DECISION.md:132].
- **Keep / change:** keep the thought, the offer, the quiz and the body; change one thing at a time: the opening, the hero, the place or the text [audit/nikita.md:271-272; cpbook «Как работать», step 5].
- **Test first, series after a signal:** a concept goes to test in one version of its message. Result 1 (no purchase after $150, or a purchase above the threshold) — close it and try another idea. Result 2–5 (from 5 purchases, CPA ≤ $80) — make 3–5 versions, each changing one thing [cpbook «Как работать», step 10 and the Result table].
- **Not a version:** the same text with one word changed (`one_word_variation`) [factory/docs/meaning.md:73].
- **Fatigue is real:** PP_036 and PP_31 tired within 1–2 weeks [DOSSIER:800]; after 02.10 PP_31 and PP_056 spent $256 and $124 more with no new purchase [audit/sales.md:140]. Plan fresh executions every week.
- **Open dispute:** Nikita wants one creative brought to 2–3 texts first; Max wants many concepts first, then multiply what worked [meetings/2026-11-04-daily-nikita-max.md:13]. CP practice puts 3–4 files into one concept test [HANDOFF:1000]. "One version in test" above is the working rule of this draft ❓ until both confirm.

## 25. Product for copywriters (from the code, 05.11.2026)

Why this section: ad copy kept promising things the product does not do outside the US (Max 06.11: meaning 3.5/10). This is what a paying person actually gets, read from the product code, not from marketing pages. Code = `C:/Users/Max/repos/persprotect-c0` (commit 6282ef2f, 05.11.2026); every row was read in the file named. The CPO on 06.11: "the product works the same in every country except data brokers, which are US only; the Gmail integration is certified by Google" [meetings/2026-11-06-max-nikita-lushpanov.transcript.md:117].

### 25.1 What the person gets

| Feature | In plain words | Free / paid | Outside the US | Evidence |
|---|---|---|---|---|
| Email breach check | Shows how many known breaches the email is in, what leaked (e.g. passwords, phone, address), the year of the latest; 3 breaches in detail, the rest behind "unlock full report". Data from Have I Been Pwned. | Free (before paying) | Yes | `components/secure/quiz/Reveal.tsx`, `lib/secure/breach-lookup.ts` |
| New-breach alert | The email is re-checked weekly; a new breach sends an email and a message in the account chat. No push, no SMS. | Paid | Yes | `lib/crm/engine.ts` (`hibpDiffTick`), `lib/email/registry.ts` (`breach_alert`) |
| Password check | Tells whether a password appeared in leaks; the password itself never leaves the device. | Paid | Yes | `components/secure/dashboard/PasswordCheck.tsx` |
| Fix list per breach | What to do for each breach: change the password, turn on login codes; credit-freeze and SSN steps are hidden outside the US. | Paid | Yes | `lib/secure/breach-advice.ts`, `lib/secure/non-us.ts` |
| Inbox Guard (Gmail, Outlook only) | Reads only the headers of the last 500 emails (sender, subject, date, sender checks), never the body; re-scans every 30 minutes. | Paid | Yes (needs Gmail or Outlook) | `lib/inbox/access.ts`, `scanner.ts`, `components/secure/dashboard/InboxGuard.tsx` |
| — fake emails | Flags emails pretending to be a bank or shop: look-alike domains (g00gle.com), a brand claim that fails sender checks, urgency in the subject. Fresh scams (up to 3 days) trigger an email. | Paid | Yes | `lib/inbox/classify.ts` |
| — someone trying your accounts | A password reset you did not ask for, or a wave of sign-in emails (5 from 3 services in a day, or 3 from one in an hour) → an urgent email. | Paid | Yes | `lib/inbox/burst.ts` |
| — mailing lists | Lists newsletters by category; one-tap unsubscribe where the sender supports it, otherwise a link. | Paid | Yes | `lib/inbox/newsletters.ts`, `unsubscribe.ts` |
| — your accounts | Services where the person surely has an account, found from sign-in and brand emails. | Paid | Yes | `lib/inbox/account-inventory.ts` |
| Protection score 0–100 | Grows as the person adds details and connects the mailbox (+15). | Paid | Yes | `lib/secure/protection-score.ts` |
| AI assistant | Chat about breaches, passwords, login codes, identity theft, spam; outside the US points to local do-not-call registers. | Paid | Yes | `lib/secure/assistant/intents.ts`, `replies.ts` |
| Family | One plan covers 1, 2 or 5 people; each has their own breach summary. | Paid | Yes (no removal) | `lib/support/knowledge.ts:29`, `lib/secure/dash-tabs.ts` |
| Removal requests to data-broker sites | Through Array, US residents only; outside the US every site shows "Not Found". | Paid | **No** | `lib/secure/broker-status.ts` |
| Insurance, credit monitoring | US add-ons; "Every one of these products is US-only". | Paid add-on | **No** | `lib/secure/addons.ts` |
| Call or text protection | None. No blocking, no filter, no app ("There is no mobile app in the App Store yet"). | — | **No** | `lib/support/knowledge.ts`, `app/mobile-app/page.tsx` |

### 25.2 Honest ad lines outside the US

Each is literally true in the code; the promise id is in §19.
- "See which breaches leaked your email" (PR01) · "Find out if your password leaked" (PR01, PR18)
- "Get an email when your address leaks again" (PR17) · "A step-by-step fix for every breach" (§24.2 action plan)
- "Spot fake emails pretending to be your bank" (PR25) · "Get warned when someone tries your accounts" (PR26)
- "Leave mailing lists in one tap" (PR27, hedge) · "See accounts tied to your email" (PR28, hedge)
- "We never read your emails, only who sent them" (PR29) · "Check your family's emails too" (PR30, hedge)

### 25.3 Never imply outside the US

- That calls or texts will stop, or that we block them: the only lever is US broker removal (PR05, PR11).
- Removal of a number, address or name from any site (PR02, PR11).
- An app, insurance, credit monitoring, SSN watch (PR06, PR15).
- Inbox Guard for Yahoo, iCloud or own domains: Gmail and Outlook only.

### 25.4 Funnel facts copy must not lean on (for Max and the product team)

- The free result screen shows "~N broker sites" computed as `12 + (overallPercent % 9)`: an estimate, not a search (`Reveal.tsx:199`). Never cite it in ads.
- The loader says "Cross-checking … dark-web dumps"; the real source is Have I Been Pwned only.
- The worldwide paywall FAQ (`paywall-spam-b-wwa`) reuses US answers: "We take your number off 499 sites", "the app blocks before your phone rings" — both untrue outside the US.
- The assistant may say "I remove broker listings that expose your number" to a non-US customer on the full plan (`replies.ts`).

### 25.5 New situations this opens (outside the US too)

- **Fake bank email in the inbox:** a look-alike sender; the person cannot tell. Bridge: Inbox Guard flags it (PR25).
- **Password reset you did not ask for / sudden flood of sign-up emails:** someone is trying the account, or hiding a bank alert under noise. Bridge: warning on resets and sign-in waves (PR26).
- **"How many sites have my email?":** after a breach letter or a flood of marketing mail. Bridge: accounts tied to your email (PR28) and mailing lists (PR27).
- **A parent's email:** the same checks for up to 5 people on one plan (PR30), said without the plan size.

## 26. Situations and honest bridges (outside the US too, 06.11.2026)

Why: ads scored 0.9–1.1 of 2 on "I recognize myself" and "the product, truthfully" (meaning rubric, outputs/meaning-loop-2026-11-06). A static works when it shows a moment the person lived, then one honest step to what PersProtect really does (§25). Quotes are verbatim posts (exact text, typos kept) from the UK, Canada, Ireland and Australia; the code after each quote is its item in reddit_ww.md, where the URL and date are, read in full through the Arctic Shift Reddit archive or opened directly [outputs/meaning-loop-2026-11-06/reddit_ww.md]; three were re-checked word for word on 06.11. Words of the public, not our buyers: never as reviews (PR07, PR08).

**How to read a row:** moment → what they think (their words) → what they don't see (the turn) → honest bridge (§25 feature, §19 id) → button → where the click lands → formats that fit. "Quiz gap" = no first screen that matches; the click lands on a partial match until the product team builds one.

| ID | Direction | Moment | Their words (source) | The turn | Honest bridge | Button | Lands on | Formats |
|---|---|---|---|---|---|---|---|---|
| S1 | SC | A "Royal Mail £1.99 fee" text arrives first thing in the morning while they wait for a parcel | "I only gave them this information as I thought it was legit and too early in the morning for me!" (r/Scams, UK, 15.06.2025) | It felt normal because it came on time and looked official | The free check shows what already leaked with your email (PR01): what scammers can start from | See what leaked | /q/spam-wwa → "Scam texts are getting worse" | SMS screen (device_ui), Security alert, confession selfie |
| S2 | SC/LK | A text greets them by their legal name a week after their internet provider's breach | "I'm quite concerned they have my phone number and legal name." (r/UKPersonalFinance, UK, 07.12.2025) | The name came from a leak, not from luck | See which leaks your email is in and what was in them (PR01); an email when it leaks again (PR17) | Check my email | /q/spam-wwa → "My number leaked somewhere" | "Was this you?" notification, quote, city + alert card |
| S3 | SP | Waiting for the hospital, a job or a delivery, so every unknown number is a gamble | "I have to answer calls from random numbers because I'm waiting for some hospital treatment info." (UK; reddit_ww.md B1) | Changing the number or blocking does not stop it once the number sits in lists | The free result shows the data types of each leak of your email — phone numbers included when they leaked (PR01, `Reveal.tsx:186`). No promise that calls stop outside the US (PR05, PR11) | See if my number leaked | /q/spam-wwa → "The calls just won't stop" | Flip "blocking doesn't work" (sells, §21.7), struck rule, hollow STOP |
| S4 | LK | "The dreaded email": a breach notice from a company they used (Optus, Qantas), then a scam call the same week | "Just got the dreaded email. Ex-customer, all info leaked." · "I'm probably gonna change my DL number, medicare and Phone no" (AU, Optus; C1–C2) | The company says "be vigilant", not what to do first | A step-by-step fix for every breach (§24.2) and the assistant explains it (PR16) | Get my fix list | quiz gap (/q/quizo → "Ever get suspicious calls or texts?" partial) | Experian questions, breach letter photo, struck rule |
| S5 | ID | From 11 am the inbox fills with ~5,000 sign-up emails | "I'm very overwhelmed and upset at the moment. I've had around 5000 emails." (UK; D1) | The flood hides one real email: a purchase, a bank alert, a reset | Inbox Guard warns about a wave of sign-in emails and resets you did not ask for (PR26), headers only (PR29) | Watch my inbox | quiz gap | Inbox screen (device_ui mail_screen), Security alert, quote |
| S6 | ID | Codes, resets or "new sign-in" emails arrive when they did nothing | "Does this mean that someone has my login details and passwords?" (UK; D5) | Changing the password does not make the attempts stop; they need to know when it happens | A warning when someone tries your accounts (PR26) | Warn me next time | quiz gap | "Was this you?" notification (competitor technique 4), nord "interesting…" |
| S7 | LK | Spam starts right after one ordinary sign-up (restaurant, job site) | "Used an email address that was spam-free to book a table at a Mowgli restaurant, ever since have been getting spam emails" (UK; E2) | The address is already in lists they cannot see | Leaks your email is in (PR01); mailing lists you can leave in one tap (PR27); accounts tied to your email (PR28) | See where it went | quiz gap | Hawke search bar, manual number, quote |
| S8 | SC (P4) | A son finds out on mum's birthday call that "Amazon" scared her about £8,000 | "Called my mom for her birthday yesterday and she casually drops in that her “phone got hacked last night”." (UK; F1) | Scammers knew real details; the parent did not ring the family first | Check your parents' emails too (PR30, hedge); fake emails pretending to be a bank or shop are flagged (PR25) | Check their email | quiz gap; P4 pays 0 % so far (§3) | Experian questions, city + card, quote |
| S9 | FS | The order confirmation from a "shop" arrives with an odd company name | "got a confirmation email saying it’s being shipped from China" (UK; G3) | After paying, the card and email are with scammers too; follow-up phishing comes next | Fake emails pretending to be a shop are flagged (PR25); see what leaked (PR01) | See what leaked | /q/quizo partial | Hollow STOP, chameleon hawke, confirmation email screen |
| S10 | SC/LK | On the day a breach is announced, a "bank" calls about three suspicious payments and already knows them | "He was purporting to be alerting me of three suspected fraudulent transactions," (AU, Qantas breach day; C4) | The call sounds real because of the leaked details | An email when your address shows up in a new breach (PR17); see what leaked (PR01) | See what leaked | /q/spam-wwa → "Scam texts are getting worse" (partial) | Security alert with a named breach (live topic), city + card |
| S11 | LK | A fake "bank" email in the inbox with a look-alike sender | (competitor technique 9; Coveron, 99 days) | They cannot tell the sender is fake | Inbox Guard flags emails pretending to be a bank or shop (PR25) | Spot fake emails | quiz gap | Mail screen with a highlighted sender, hollow STOP |
| S12 | SP | "I only answer contacts now" — and misses the doctor | "If you're not in my contact list, I don't pick up and I'm 73" (r/Scams; research dossier §3 P1) | Not answering costs real calls; the number keeps circulating | See if your number leaked with your email (PR01). Outside the US nothing stops the calls; say so by not promising it | See if my number leaked | /q/spam-wwa → "The calls just won't stop" | Selfie confession, Experian questions |

**Quiz gaps to bring to the product team (Lushpanov, 06.11: "you bring what competitors advertise, product builds the quiz"):** a worldwide breach/inbox quiz whose first screen matches S4–S7 and S11 ("Got a breach email?", "Getting codes you didn't ask for?", "Inbox full of sign-ups?"). Until then those situations land on a partial match (K5 of the meaning rubric stays low).

## 27. Whole stories in 12 words (Max's format, 06.11.2026)

Why: Max scored batch B3 2/10 on meaning while the old judge gave it 6–7: "the situation is poorly unfolded" (three times), "far too much text", "I didn't understand it at all" (s4). He rewrote s4 himself: "I blocked number after number, but all I needed was to take the PersProtect quiz for the calls to stop." That is the shape he wants: what happened → what PersProtect did → what changed for the person. A real quote alone is not a situation: its who and what must be on the ad in big text, not in a small label. Scale: outputs/meaning-loop-2026-11-06/RUBRIC_v2.md (M1 situation unfolded and M2 understood at once cap the score at 3).

### 27.1 The shape (check every ad)
1. **The moment** in big text: who, what happened, why it hurts. Every "they / it / this" has its noun on the ad ("not clear whose phone number and full name", Max on t4).
2. **PersProtect by name** and the one thing it did (§25): showed the leaks with your email · flagged a fake sender · warned about sign-in attempts · emailed about a new breach · told you what to do first.
3. **The result** for the person, true for the country: outside the US never "the calls stopped" or "removed" (PR11); in the US Max allows calls stopping (PR05).
4. **At most 12 words** of big text; the button is the next step. Over 18 words is "far too much text" (n4, 22 words).
5. **The picture shows the moment** with the same feeling (no smiling face over a complaint; no quiet street under a scam text), or the product's screen at beat 2 (the flagged email).

### 27.2 Stories that end well outside the US (the product really does it)
| ID | Story (big text) | Words | Why the end is true | Picture | Button → lands on |
|---|---|---|---|---|---|
| S11 | "My bank" emailed. PersProtect flagged it fake. I didn't click. | 10 | Inbox Guard flags emails pretending to be a bank (PR25), headers only (PR29) | Phone inbox: a bank-looking email with a red "Fake sender" flag | See what leaked → /q/spam-wwa "Scam texts are getting worse" (partial: quiz gap) |
| S6 | Someone tried my accounts at 2 a.m. PersProtect warned me in time. | 12 | Burst of sign-in / reset emails → urgent warning (PR26) | Dark bedroom, phone lit with "Password reset" emails stacked | See what leaked → quiz gap |
| S10 | The "bank" knew my details. PersProtect had warned me. I hung up. | 12 | Email when your address shows up in a new breach (PR17) | Kitchen, person ending a call, PersProtect breach email on the screen | See what leaked → /q/spam-wwa "My number leaked somewhere" (partial) |
| S4 | "Your data leaked," my provider wrote. PersProtect showed me what to do. | 12 | Step-by-step fix for each breach, assistant explains (PR16, §24.2) | The breach letter / email on a table, a checklist beside it | Get my fix list → quiz gap |
| S8 | Mum nearly paid a fake "Amazon" £8,000. Now PersProtect checks her emails. | 12 | Fake shop emails flagged (PR25) in a connected mailbox; family plans (PR30, hedge) | Adult child with mum at her kitchen table, her phone between them | Check her email → quiz gap; P4 has paid 0 % so far (§3) |

### 27.3 Spam calls and texts outside the US: the honest end is "now I know"
Nothing stops calls or texts outside the US (`lib/secure/non-us.ts`). The free check shows the leaks with your email and what each held, phone numbers included when that leak had them (PR01, `Reveal.tsx:186`). So the story ends with knowing where the number went, never with quiet.

| ID | Story (big text) | Words | Note |
|---|---|---|---|
| S3 | Mum's in hospital, so I answer every call. Most are spam. | 11 | Moment only; the button carries the step: "See if my number leaked" |
| S12 | I blocked number after number. PersProtect showed the leaks with my number. | 12 | "with my number" only when that leak had phone numbers; the judge flags the stretch |
| S2 | A scam text used my full name. PersProtect showed the leaks that had it. | 14 | True: the leaks with your email list names and numbers when they held them |
| S1 | A "Royal Mail" text asked me for £1.99. I almost paid. | 11 | Moment only; the bridge is "see what scammers already have" (PR01) |

### 27.4 The same people in the US (Max's own words, allowed by PR05)
"I blocked number after number, but all I needed was the PersProtect quiz for the calls to stop" — US only, removal requests run there (PR02 hedge). Outside the US the default stays "removal and calls-stop stories only for the US" (PR11, Max's open question 2) until Max decides otherwise.

### 27.5 Max's confusing lines, unfolded
| Was (Max's score) | His words | Unfolded |
|---|---|---|
| "I'm quite concerned they have my phone number and legal name." (t4, 2) | whose phone number and full name? | A scam text used my full name. PersProtect showed the leaks that had it. |
| "I have to answer calls from random numbers…" + small label "waiting for hospital news" (t3, 2) | the situation is poorly unfolded | Mum's in hospital, so I answer every call. Most are spam. |
| "How to / Check if your number leaked" (h1) | the situation is poorly unfolded | Spam calls every day? See if your number is in a leak. |
| "I blocked number after number / My number was in a leak / Checking my email showed it" (s4, 2) | didn't understand it at all | I blocked number after number. PersProtect showed the leaks with my number. |
| "Nobody tells you daily spam calls can start with one old leak. / Your number may sit in a leak with your email." (n4, 5) | far too much text | Nobody tells you: spam calls often start with one leak. |

### 27.6 What competitors keep paying for: confessions with the message on the screen
Competitor library (AdRadar, 1,855 labelled statics, days = first to last seen; a long run is not proven profit, but the brand keeps paying) [outputs/meaning-loop-2026-11-06/competitor_statics.json]:

| Story type | Ads | Median days | Ran 60+ days |
|---|---|---|---|
| Victim's confession | 94 | 104 | 55 |
| Hero's confession | 71 | 127 | 45 |
| Heroine's confession | 27 | 129 | 17 |
| Everyday scam story | 12 | 116 | 9 |
| Shock fact | 86 | 15 | 9 |
| Urgent warning | 52 | 15 | 19 |
| Myth busting | 44 | 21 | 14 |

How the long-running confessions are built (189 of them ran 60+ days; 175 are Guardio, US): the picture is **the moment itself** — a phone with the exact message that started it ("Hi Mark — sorry for the late message. I was referred by a mutual contact", "Let's move to a more secure chat ❤️", an email "URGENT: Team Uniform Payment"), 143 of 189 as a message or notification on a screen. The viewer recognises the situation in one look; the first-person story lives in the ad's primary text. Privacy Bee ran a three-bubble chat for 401 days: the scammer uses a personal detail, the person asks "Who is this…? and how do you know this…?", then one big sticker line.

For us: show the WW moment on the screen (the parcel-fee text, the text that uses a full name, the password-reset emails, the "bank" email) and put the story's step and result in one sticker line ("PersProtect flagged it fake. I didn't click."). Phone screens are drawn by the browser on a blank magenta panel (factory/docs/etalon.md, "Экран телефона"); real brand names on the screen are blocked as imitation.

### 27.7 What raised and what killed a story (judged on Max's scale, 06.11.2026)
Scores are the judge calibrated on Max's ratings (outputs/meaning-loop-2026-11-06/ledger.jsonl), 0–10.

| Rule | Worked (score) | Killed it (score) |
|---|---|---|
| Name PersProtect and the one thing it did, in the big text | "A scam text used my full name. / PersProtect showed the leaks that had it." (8.0, written by the factory model itself) | "Sites sell it. We ask them to take it down." — who is "we"? (3.0–5.0) |
| Show the moment, not a rule | "The 'bank' called the day my data leaked. / PersProtect had warned me about the leak. I hung up." (7.5) | "STOP paying for orders you never made." (3.0) |
| Say the pain in words: "spam calls", not "they" | "I blocked every number. / Spam calls came from new ones. / PersProtect showed me where my number leaked." (7.5) | the same with "They called from new ones." (7.0) and the selfie without the word "spam" (3.0 → 6.0 once said) |
| Keep the fear the sample stands on | chat: "Margaret, pay your parcel fee." / "Do I know you?" / "MY NAME WAS IN OLD LEAKS. PERSPROTECT SHOWED ME." (7.5) | the same with "Nice try, scammer." — calm reply, fear gone (6.0) |
| No one-word results | "I changed it in time." | "PERSPROTECT SHOWED ME. DELETED." — reads as "PersProtect deleted my data", false outside the US (5.5) |
| The sticker must not contradict the scene | — | "I DIDN'T REPLY." printed under the person's own reply "Which payment?" (3.0) |
| Outside the US the spam-call story ends in knowing, said plainly | "Now I know how spam callers got it" (6.0) | "Checking my email showed it" (2 from Max: "didn't understand at all") |

For the factory: the meaning model learned the shape only when its answer had to carry it. Dossier text alone, a written rule or Max's cases did not move it (4.92, 4.58, 3.83, 4.33); a `story` field {moment, step starting with PersProtect, result} filled before the lines did (5.21; 7 of 7 lines within 18 words, PersProtect named in 4 of 7).

### 27.8 Real good endings outside the US, in their words (06.11.2026)
Ten posts from the UK, Ireland, Australia, New Zealand and Canada where a warning or a noticed fake ended well; quotes verbatim (checked by script against the source text, typos kept), read in full through the Arctic Shift archive or the forum page [outputs/meaning-loop-2026-11-06/reddit_good_endings.md]. Words of the public, not our customers: material for the moment and the result, never shown as reviews (PR07, PR08).

| Their moment and ending (country, date, source) | Their words | Our honest story in Max's format |
|---|---|---|
| A scam "officer" knew everything; they hung up and traced it to a leak (NZ, 06.10.2026, r/PersonalFinanceNZ) | "this “officer” had my name, email address, phone number and home address. … This is where I hang up. … I am 90% sure these scammers have gained my information from the Drivewealth hack." | "The 'officer' knew my name and address. I hung up. / PersProtect showed which leaks had them." (PR01) |
| A breach email, then a "bank" call that used the leaked details (IE, 24.09.2026, r/irishpersonalfinance) | "I also received a spam call yesterday claiming to be from Revolut and was surprised they started with mentioning my details which is a first." | "My bank emailed: our data leaked. Next day 'the bank' called. / PersProtect had warned me." (PR17; no bank names on the ad) |
| A confirmation of a security change they never made; they locked the account in time (CA, 25.04.2026, r/PersonalFinanceCanada) | "We did not do this. Thankfully we were able to log in and secure the CRA account, change all of our passwords" | "A 'new login code' email. I never asked. / PersProtect warned me. I locked my account." (PR26) |
| "New sign-in to your account" — not them (AU, 29.08.2025, r/AusFinance) | "Woke up this morning to a legit MyGov email saying there was a new sign-in to my account. I immediately changed my password" | "'New sign-in' — not me. / PersProtect flagged it. I changed my password." (PR26) |
| A fake brand email, caught by the sender address (UK, 26.04.2026, MoneySavingExpert forum) | "it was from Virjin Customer Service clearly not Virgin so I double checked the senders email" | "'Virjin Media' emailed me. / PersProtect flagged the fake sender." (PR25; the spelled-wrong brand stays off the ad — imitation) |
| An adult child now watches mum's inbox (UK, 27.05.2026, r/UKPersonalFinance) | "And I have access to her email account now, so will regularly check this for signs of any scams." | "Mum nearly paid a scammer. / Now PersProtect checks her inbox." (PR25, PR30 hedge; P4 has paid 0 % so far, §3) |
| Checked Have I Been Pwned, safe thanks to separate passwords (UK, 03.07.2023, r/UKPersonalFinance) | "I just went on "have I been pwned" like I do every now and then, and this time, it seems like I have unfortunately been done. Luckily, I have different passwords" | "My email was in a new leak. / PersProtect told me. I changed one password." (PR17, PR18) |

What the endings have in common: the person acts on a warning or on one detail they noticed (a sender address, a "new sign-in" they did not make, a caller who knows too much), and the ending is small and concrete — hung up, changed a password, locked the account. That is exactly the result PersProtect can honestly give outside the US: a warning or a flag, then the person's own step.

## 28. What to take next outside the US: situations ranked by evidence (07.11.2026)

Why: Max asked the factory to know which themes, angles and directions to take. One row = one situation from §26–§27, scored on five signals we can check. Use it to choose directions before writing; re-score when Max rates a batch or an ad gets purchases.

**Signals (each 0–2):** **End** — an honest good ending outside the US exists (2: the product changes something — a flag, a warning; 1: the person learns where the data went; 0: nothing). **Quiz** — a worldwide first screen matches (2 exact, 1 partial, 0 none). **Market** — competitors keep paying for this direction (median days of the direction in the AdRadar library: 2 ≥ 60, 1 ≥ 25, 0 below). **Judge** — our best ad on Max's scale (2 ≥ 7, 1 ≥ 5, 0 below or none). **People** — real non-US posts with this moment (2 with a good ending, 1 the moment only).

| ID | Situation (direction) | End | Quiz | Market | Judge | People | Sum | Best line so far (score) |
|---|---|---|---|---|---|---|---|---|
| S2 | A scam text uses your full name (SC/LK) | 1 | 2 | 2 | 2 | 2 | **9** | "A scam text used my full name. / PersProtect showed the leaks that had it." (8.0, factory model) |
| S10 | A "bank" calls the day of a breach (SC/LK) | 2 | 1 | 2 | 2 | 2 | **9** | "The 'bank' called the day my data leaked. / PersProtect had warned me about the leak. I hung up." (7.5) |
| S1 | A parcel-fee text (SC) | 1 | 2 | 2 | 2 | 1 | **8** | experian: "A parcel fee by text? / How did they get my number? / PersProtect showed it was in old leaks." (7.5) |
| S12/S3 | Spam calls from new numbers (SP) | 1 | 2 | 1 | 2 | 1 | **7** | struck: "I blocked every number. / Spam calls came from new ones. / PersProtect showed me where my number leaked." (7.5) |
| S11 | A fake "bank" email asks for card details (FS/SC) | 2 | 1 | 0 | 2 | 2 | **7** | nord: "'My bank' emailed for my card details. Interesting... / PersProtect flagged it fake. I didn't click." (7.0) |
| S6 | Password resets or "new sign-in" you did not ask for (ID) | 2 | 0 | 0 | 1 | 2 | **5** | experian: "Who reset my bank password? / While I slept? / PersProtect warned me. I changed it in time." (5.5) |
| S4 | The breach-notice email from a company (LK) | 2 | 0 | 0 | 0 | 1 | **3** | — |
| S8 | A parent nearly paid a scammer (FS, P4) | 1 | 0 | 2 | 0 | 2 | **5** | — (P4 has paid 0 % so far, §3) |
| S9 | A fake shop's order email (FS) | 1 | 1 | 0 | 0 | 1 | **3** | STOP format failed twice (3.0) |
| S5, S7 | Inbox flood; spam after one sign-up (ID, LK) | 1 | 0 | 0 | 0 | 1 | **2** | — |

Market medians (AdRadar, 1,855 competitor statics, mostly US): scam calls and texts 75 days (223 ran 60+, 59 % confessions); spam calls 33; identity 14; leaks and passwords 13; fake sites 12; data brokers 6 (many short tests).

**How to choose:**
1. Take the top rows first (S2, S10, S1, then S12/S3): an honest ending, a matching worldwide quiz and long-running competitor proof.
2. S11 and S6 have the best real endings outside the US (PersProtect flags the fake, warns about the sign-in), but no worldwide quiz starts there: they are the case for a new quiz ("Got an email that looked like your bank?" / "A password reset you didn't ask for?"), not for volume now.
3. Spam calls outside the US end in knowing, never in quiet (PR11): keep them, but say "spam calls" and the knowing ending plainly (§27.7).
4. Re-score a row when Max rates its ads (his score replaces the judge's) or when an ad on it gets purchases (then Market and Judge give way to our own data, §21).
5. Formats that fail outside the US so far: a stat card without a worldwide number with a source (3.0 in two runs of the factory model: "1 in 5 Americans…" in a worldwide ad) and STOP (3.0 twice): pick a story format instead (confession, chat on the screen, struck-through rule, questions over the head).
6. Inbox Guard knows 39 services (PR25, code 09.11): an S11 story names one of them — "a PayPal email", "an 'Amazon' order email" — never "my bank" outside the US; a fake UK, Canadian or Australian bank, post or tax office is not on its list, so those stories end in the free check (PR01).

## 29. Live topics outside the US: UK, Canada, Australia (checked 09.11.2026)

Why: Max asked the factory to know which themes, angles and directions to take; §24.3 lists live topics for the US only. One row = a scam or breach people in the UK, Canada or Australia are hitting now, with a 2026 source, the exact moment the ad can show, the honest ending (§19 ids) and the date to stop using it. Full sources and Reddit evidence: outputs/factory-loop-2026-11-09/live_topics_t1.md. Moments are illustrative copy for an ad, not quotes; a brand name appears only as what the scam pretends to be (§4 of banner-copy: no logos).

**Rules:** (1) a country row goes only into an ad for that country (GB, CA or AU in `geo`); a worldwide ad (WW) takes the rows marked "all" or the universal shape of a row (a parcel text, a PayPal email, a reset at night) without the local name; (2) "Inbox Guard flags it" only for a fake of a service on its list (PR25: PayPal, Amazon, Apple, eBay, Booking.com …) — for a local bank, post or tax office the ending is the free check (PR01) and alerts (PR17); (3) never promise that the check shows a breach that is not in its list yet (ASOS); (4) re-check a row after its "use until" date.

| # | Topic | Countries | Dir | The moment on the ad | Honest ending | Use until | Source (date) |
|---|---|---|---|---|---|---|---|
| T1 | Airport parking and Wi-Fi leak (Manchester, Stansted, East Midlands): 8.8M accounts, names, phones, car plates | GB | LK | An email: "Airport Parking: your refund is ready — confirm your card" | The free check shows this very breach and what it held (PR01); alerts on the next one (PR17) | 28.02.2027 | HIBP, added 02.09.2026; Help Net Security 28.08.2026 |
| T2 | ASOS customer data stolen | GB (+ ASOS shoppers) | LK | An email: "ASOS: your refund failed after our security incident — confirm your details" | The free check shows the OTHER breaches your email is in (PR01); an alert when it shows up in a new one (PR17). ASOS is not in the check's list yet | 31.01.2027 | NCSC 06.10.2026 |
| T3 | Fake "£100 Household Energy Payment" texts | GB | SC | A text: "GOV.UK: apply for your £100 energy payment before Friday" | Free check: which breaches hold your email and whether they also held your phone number (PR01) | 31.03.2027 | MSE 10.2026; council warning 31.10.2026 |
| T4 | Fake PayPal emails ("account closing", "you bought an iPhone") | all | ID | An email: "PayPal: your account will be closed in 90 days" | Inbox Guard flags emails pretending to be PayPal (PR25) | evergreen | Which? 09.09 and 26.10.2026; Scamwatch 14.07.2026 |
| T5 | Fake delivery texts before Christmas | AU (official), GB, CA | SC | A text: "Australia Post: we couldn't leave your parcel safely — pick a new time" | Free check: breaches with your email and whether they held your phone (PR01); Inbox Guard only if the fake claims Amazon | 10.01.2027 | Australia Post scam alerts, 11.09.2026 |
| T6 | ATO emails: "crypto disclosure", "update your payment details" | AU | ID | An email: "ATO: lodge your crypto asset disclosure or pay penalties" | Free check for the email they arrive at (PR01); the AI assistant explains what to do (PR16) | 31.12.2026 | ATO scam alerts, updated 29.10.2026 |
| T7 | Holiday-park messages that quote your real booking (RMS Cloud breach: BIG4 and others) | AU | LK | A WhatsApp: "Hi Margaret, your 22–26 Dec stay: the card was declined — re-enter it" | Free check and alerts: what the breaches with your email held (PR01, PR17); Inbox Guard only for fakes of Booking.com | 31.01.2027 | Insurance Business 27.10.2026 |
| T8 | Black Friday emails pretending to be Apple, Amazon or eBay | all | FS | An email from a look-alike "Apple Store": "iPhone Black Friday price — 2 hours left" | Inbox Guard flags emails pretending to be a service on its list (PR25) | 05.01.2027 | Scamwatch 03.11.2026; Which? 14.09.2026 |
| T9 | Grocery loyalty breaches: Loblaw (PC Optimum, about 2M) and Save-On-Foods (More Rewards) | CA | LK | An email with your name and address: "PC Optimum: your points are on hold — verify now" | Free check: the breaches your email is in (PR01); alerts when it appears in a new one (PR17) | 31.01.2027 | BNN Bloomberg 23.10.2026; CP24 17.10.2026 |
| T10 | CRA, CPP and OAS scam texts | CA | SC | A text: "CRA: an item on your assessment affects your CPP/OAS — reply Y" | Free check: breaches with your email and whether they held your phone (PR01) | evergreen (peak Feb–Apr) | CRA scam page, updated 29.10.2026 |
| T11 | Fake speeding and toll fines by text | GB, CA | SC | A text: "Speed camera: you were caught speeding — pay within 24 hours" | Free check: breaches with your email and whether they held your phone (PR01) | evergreen | Which? 30.09.2026; 407 ETR 05.03.2026 |
| T12 | Password-reset and sign-in emails you did not ask for | all | ID | Four "your password reset code" emails at night within an hour | Inbox Guard warns about a reset you did not ask for and a wave of sign-in emails (PR26); password check (PR18) | evergreen | Malwarebytes 04.09.2026; PCrisk 08.10.2026 |
| T13 | Fake TV Licence "direct debit failed" email | GB | SC | An email: "TV Licensing: your direct debit failed — renew now" | Free check for the email it arrives at (PR01) | evergreen | Which? 16.09.2026 |

**For a worldwide ad now:** T12 (a reset at night — the strongest honest ending, PR26, but no worldwide quiz for ID: §28 rule 2), T4 and T8 (a PayPal or "Apple" email — Inbox Guard, PR25), and the universal shape of T5 (a parcel text — the free check, §28 S1).
