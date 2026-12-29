# People + email sources: what works best, from one job link

Status: research and comparison. Written 2026-12-19. Nothing implemented. This is a companion to `docs/people-finder-system.md`, which covers *who* to contact. This doc covers *which sources find people and deliverable work emails*, and in what order.

> **How to read the evidence.** Almost every "accuracy benchmark" for email finders is published by a vendor that sells one of the tools tested. I label each one **[vendor]**, **[competitor-run]** (run by vendor X but about tool Y), or **[independent]**. I found **no fully independent, published, send-tested benchmark**. The most useful signal is where **two competing vendors' benchmarks agree about a third tool**.

---

## 1. Short answer

1. **Free public sources first.** They give the best-quality addresses where they exist: papers, lab pages, directories, company-published aliases.
   - Hospitals, research labs and universities: often work.
   - Startups and big tech: almost never give a person-level address.
   - In the 5-contact test (§5), they gave 1 bound address, 1 probable address and 1 founders' alias.
2. **People:** keep the free people-finding of the earlier design. Add **Apollo People Search** (0 credits) as the only data-provider step for names at companies over 200 people.
3. **Emails:**
   - Academic and health employers: **Hunter**, because it indexes the public web, which is where those addresses live.
   - Everyone else: **one waterfall or a high-precision finder**, chosen by a bake-off (§8). On current evidence the shortlist is **Findymail** (precision), **FullEnrich** (coverage, waterfall) and **Apollo** (cheap, already set up). **Hunter** is the weakest for non-academic B2B in both competitor-run tests.
4. **Verify everything with an independent verifier** before it goes in To. ZeroBounce's free tier (100 per month) or MillionVerifier are enough for this volume.
5. **Budget reality:** about 10–20 roles a day × 3–4 contacts is **650–1,750 email lookups a month**. All the recurring free tiers together give about **300–330 a month**. Free tiers can cover a pilot and the bake-off, **not** steady state. Expect one paid plan of about **$30–100 a month** after the bake-off.

---

## 2. Provider comparison

Checked on the vendors' own pricing pages on 2026-12-19 unless marked *(3rd-party)*. "Accuracy evidence" refers to §3.

Legend: P = finds people by company + title/department. E = finds an email for a known person. V = verifier.

| Provider | P | E | V | API | Free tier (as published) | Paid entry → cost per email | Data source / compliance notes | Accuracy evidence (quality) | Best for |
|---|---|---|---|---|---|---|---|---|---|
| **Hunter** | ✓ (Domain Search, dept filter) | ✓ | ✓ | ✓ (all plans) | **50 credits/mo**, one pool. Finder/Domain Search: 1 credit per email found (not charged if none found). Verifier: 0.5 credit. | Starter $49/mo list (shown discounted to $34) for 2,000 credits → about 1.7–2.5¢ | Indexes **public web pages** and shows the source URLs. Cleanest compliance story. | Anymail test: 57.6% coverage, 86.1% accuracy, 9.3% FP [competitor-run]. Dropcontact send test: 32.5% valid, **11.2% bounce** [competitor-run]. Weak for general B2B in both. | Universities, hospitals, research orgs, small companies with published addresses |
| **Apollo** | ✓ (**People API Search, 0 credits, no emails**) | ✓ (enrichment, credits) | – | ✓ (People Search is open to free accounts "registered with a work email address"; full API on Custom plans per the pricing page) | **Unclear.** Apollo's own pages say 75 credits/mo in one place and 50/mo in another. | Paid tiers not stated on the pricing page | Own database plus a contributor network. One unconfirmed report says LinkedIn removed Apollo's company page in 2025. | Anymail test: 68.1% coverage, 91.3% accuracy, 6.5% FP [competitor-run]. Reddit-sourced claims of 32–38% bounce [anecdotal, repeated by a competitor]. | Names and titles at mid-to-large companies; a cheap first email attempt |
| **Wiza** | (via LinkedIn / Sales Nav lists) | ✓ | – | Team plan only | **20 valid emails + 5 phones** (reset not stated) | Starter $49/mo for 100 emails; extra emails $0.15 | Built around LinkedIn / Sales Navigator. A profile-URL API lookup avoids **us** scraping, but the vendor's data depends on LinkedIn. | Tested in Clay's provider test, numbers not readable [vendor of a waterfall]. No usable numbers found. | Only when a LinkedIn URL is the only identifier, and only if the user keeps the existing key |
| **Snov.io** | ✓ | ✓ | ✓ | Starter and up (not trial) | **50 credits** trial (finder and verifier share them) | $49/mo list for 1,500 credits → 3.9¢ per credit (vendor FAQ) | DB plus finder | Anymail test: 46.1% coverage, 75.3% accuracy, **15.2% FP** [competitor-run] | Not recommended |
| **RocketReach** | ✓ | ✓ | – | ✓ ("MCP & API access" on all listed plans) | None listed on the pricing page | Essentials $69/mo for 100 lookups → about $0.69 per lookup | Own DB | Only Reddit-sourced coverage claims [anecdotal] | Too expensive per lookup here |
| **ContactOut** | ✓ | ✓ | – | API by sales quote | *(3rd-party)* 5 emails/day (reports conflict) | Not published | **Chrome extension over LinkedIn profiles.** Conflicts with the no-LinkedIn rule in practice. | none independent | Skip |
| **Prospeo** | ✓ | ✓ | ✓ | Paid; free-plan API **disputed** *(3rd-party)* | *(3rd-party)* **75 email credits/mo** | *(3rd-party)* about $39–49/mo for about 1,000 credits → about 4–5¢ | DB plus finder. Its site carries many "tested & ranked" pages that are **vendor content**. | Anymail test: 45.2% coverage, 92.5% accuracy, 3.7% FP [competitor-run] | Possible precision option |
| **Findymail** | ✓ (prospecting) | ✓ | ✓ | ✓ (all plans) | **10 credits** one-off | Starter $99/mo: 5,000 finder + 5,000 verifier credits → about 2¢. **Charged only for verified results.** Claims under 5% bounce with credit refund. | Finder with **catch-all verification** | Anymail test: 70.9% coverage, 95.6% accuracy, 3.3% FP [competitor-run]. Dropcontact send test: 39.9% valid, **1.1% bounce** [competitor-run]. **Two competitors agree it's high-precision.** | Precision-first emails at startups and companies |
| **Lusha** | ✓ | ✓ | – | ✓ (Free: strict rate limits) | **40 credits/mo** (email 1, phone 5) | Starter $49.90/mo for 400 credits → about 12¢ | Public sources **plus community-contributed data** (address books, signatures per a 3rd party). Extension over LinkedIn. | none independent | Low priority |
| **Kaspr** | ✓ | ✓ | – | On request (paid) / none (free) | **15 B2B email credits/mo** (page inconsistent: 15 vs 25) | €45–79 / $49–79 per user per month | **LinkedIn extension**, EU-focused | none | Skip |
| **Dropcontact** | – | ✓ (name + company → email) | ✓ | ✓ (Starter) | **50 credits** one-off; re-credited if not found | Starter €79/mo (tiers from 500 credits) → about €0.16 at 500 | Says "exclusively algorithms, no contact databases", GDPR, EU servers (vendor claims) | Own send test: 54.9% valid, 0.9% bounce [**vendor, self-run**]. Anymail test: 69.4% coverage, 5.1% FP [competitor-run]. | EU-heavy lists. OK as a waterfall step. |
| **Anymail Finder** | (decision-maker search) | ✓ | ✓ | ✓ | **100 credits / 7-day trial** (card checked) | $29/mo for 400 → 7.3¢; $49 for 1k → 4.9¢. **Charged only for verified emails.** Verify costs 0.2 credit. | Finder with catch-all verification | Own test: **86.4% coverage, 0.9% FP** [**vendor, self-run**]. Dropcontact send test: 41.3% valid, **15.8% bounce** [competitor-run]. **The two contradict each other sharply.** | Bake-off candidate, not a default |
| **Voila Norbert** | – | ✓ | ✓ | Prospecting plans | **50 credits** one-off; charged only on success | $49/mo for 1,000; pay-as-you-go 4¢ per email | Finder | Anymail test: 41.3% coverage, 13.5% FP. Dropcontact: 13.7% bounce. [both competitor-run] | Skip |
| **Skrapp** | ✓ | ✓ | – | Enterprise only | **50 credits** (reset not stated) | $29–39/mo for 2,000 | LinkedIn-extension origin | Anymail test: 49.4% coverage, **17.5% FP** [competitor-run] | Skip |
| **GetProspect** | ✓ | ✓ | ✓ | ✓ (**all plans incl. free**) | **50 valid emails/mo** + $1 wallet | $49/mo for 3,000 → about 1.6¢ | DB plus finder | Anymail test: 71.2% coverage, 3.0% FP. Dropcontact: 26.1% valid, 8.3% bounce. [both competitor-run, **disagree**] | Free recurring quota with API: useful in the bake-off |
| **People Data Labs** | ✓ (strong person search) | **Free: emails obfuscated** | – | ✓ | **100 records/mo** (no contact data on free) | Pro from $98/mo (≥350 credits) | Aggregated person data. Free tier is useful only for people and titles. | Clay test, numbers unreadable | People search fallback (free) when Apollo is unavailable |
| **Coresignal** | ✓ | ✓ (contact enrichment, 10 credits/email) | – | ✓ | **2,000 credits / 7-day trial** | Mini $49/mo for 2,500 credits (about 250 emails if only emails) → about 20¢ per email | "Public web sources", says it doesn't scrape behind logins (vendor claim). Profile data is LinkedIn-like. | none | Not needed at this scale |
| **Clearbit** | – | – | – | – | **Free tools sunset 2025-04-30** (Clearbit/HubSpot official) | Now HubSpot Breeze Intelligence; needs a paid HubSpot plan | – | – | **Dead for this use** |
| **Seamless.ai** | ✓ | ✓ | – | Paid | *(3rd-party)* **50 credits total** (cut from 1,000/yr in May 2026 per a change-log site) | Not published | Real-time search engine; aggressive sales model; contested page removal (unconfirmed) | Reddit-derived only | Skip |
| **Clay** (waterfall platform) | ✓ | ✓ (via 100+ providers) | ✓ | HTTP API on Growth+; **bring your own keys on all plans** | **100 data credits + 500 actions/mo** | Flex $50/mo for 500 data credits | Orchestrator; risk depends on the provider | Clay ran a 12-provider test (numbers not machine-readable) [vendor] | Overkill. Claude Code already plays this orchestration role. |
| **FullEnrich** (waterfall) | – | ✓ (20+ sources) | ✓ | ✓ (incl. trial) | **50 credits** one-off | Pro $29/mo for 500 → 5.8¢. Charged only when found **and** verified. | Waterfall of other vendors | Anymail test: **87.1% coverage**, 4.0% FP. Dropcontact send test: 48.3% valid, 3.6% bounce. [both competitor-run, **both put it near the top on coverage**] | Best coverage per $ for startups and companies |
| **BetterContact** (waterfall) | – | ✓ (20+ sources) | ✓ | ✓ | **50 credits** one-off | $15/mo for 200; $49 for 1,000 → about 5–7.5¢. Only charged when valid. Catch-all verification on Pro. | Waterfall | Dropcontact send test: 37.2% valid, 4.7% bounce [competitor-run] | Cheap alternative to FullEnrich |
| **ZeroBounce** (verifier) | – | – | ✓ | ✓ | **100 verifications/mo, refills monthly**; "unknown" results free | Pay-as-you-go from 2,000 credits; page shows $39 and $69 (conflicting); 1.38¢ per credit listed | Verifier | Used as one of three judges in Anymail's test | **Free independent verifier for this volume** |
| **MillionVerifier** | – | – | ✓ | ✓ | **100 credits** one-off | $39 per 10,000 → 0.39¢ | Verifier; "advanced catch-all verification" | Judge in Anymail's test | Cheapest paid verifier |
| **NeverBounce** | – | – | ✓ | ✓ | **10 free** *(official help page)* | $8 per 1,000 *(3rd-party / snippet)* → 0.8¢ | Verifier (ZoomInfo-owned per G2) | – | Fine, nothing special |
| **Hunter Verifier** | – | – | ✓ | ✓ | inside the 50 Hunter credits (0.5 each) | as Hunter | – | – | Convenient but spends the same scarce credits |

Removed from consideration: Proxycurl (shut down July 2025 after a LinkedIn lawsuit), which shows the legal risk for LinkedIn-derived data vendors.

---

## 3. Accuracy and coverage evidence

### 3.1 The benchmarks that exist

| Benchmark | Who ran it | Method | Sample | Main numbers | Weight |
|---|---|---|---|---|---|
| Anymail Finder "Email Finder Benchmark 2026" (data 2026-06-19) | Anymail Finder (a tested tool) | Each returned address judged by 3 verifiers (BounceBan, ZeroBounce, MillionVerifier; 2-of-3 rule). Catch-alls (about 36%) judged by BounceBan alone. **No live sends.** | 5,000 decision-makers from Sales Navigator; US/UK/FR/DE | Coverage / FP: FullEnrich 87.1/4.0, **Anymail 86.4/0.9**, GetProspect 71.2/3.0, Findymail 70.9/3.3, Dropcontact 69.4/5.1, Apollo 68.1/6.5, Hunter 57.6/9.3, Prospeo 45.2/3.7, Snov 46.1/15.2 | Vendor; self-result **discounted**. Others are competitor-run. |
| Dropcontact "Which Email Finder Actually Delivers?" (updated Feb 2026) | Dropcontact CEO, self-funded | **Live sends, hard bounces counted.** Dataset not published. Some denominators inconsistent. | 20,000 contacts (49% US) | Valid / bounce: **Dropcontact 54.9/0.9**, FullEnrich 48.3/3.6, Findymail 39.9/1.1, BetterContact 37.2/4.7, Hunter 32.5/11.2, GetProspect 26.1/8.3, Anymail 41.3/15.8, VoilaNorbert 24.2/13.7 | Vendor; self-result **discounted**. Only send-tested benchmark found. |
| Clay "Data test: work email providers" | Clay (resells all of them) | Replies, prefix/domain checks, Instantly deliverability; wrong emails penalised | 1,075 SMB + about 3,700 enterprise contacts | Charts not machine-readable. Notes that **enterprise is harder**: multiple domains, subsidiaries. | Semi-neutral; numbers not extractable |
| Lobstr, Reddit 2,500-contact test, b2b-email-finder.com 500-contact test | Various | Unclear; mostly reported **via Prospeo pages** | – | e.g. Findymail 492/1000 found, Hunter 281, Snov 180 (yield only) | Unverified second-hand |

**What the evidence supports, despite its quality:**
- **Self-reported results are inflated, sometimes badly.** Anymail Finder reports 0.9% FP for itself; Dropcontact measured 15.8% bounce for it. Dropcontact reports 0.9% bounce for itself; Anymail measured 5.1% FP for it.
- **Where two competitors agree about a third tool:**
  - **Findymail:** high precision (3.3% FP; 1.1% bounce).
  - **FullEnrich:** top coverage with acceptable precision (87.1% coverage, 4.0% FP; 3.6% bounce).
  - **Hunter:** low precision for general B2B (9.3% FP; 11.2% bounce).
  - **Voila Norbert, Snov, Skrapp:** weak.
- **Apollo:** mid-pack precision in the one test that included it.
- **Coverage numbers are not comparable across tests.** The definitions differ: Anymail counts verified-valid out of all contacts, while Dropcontact uses a "valid rate" with a shared denominator.

### 3.2 Coverage by employer type
No benchmark breaks results out by employer type. What we know:
- **Big tech:** enterprise is harder (Clay): multiple domains, subsidiaries (e.g. aws vs amazon), common names.
  - Several big tech firms use **login aliases rather than name patterns** (general knowledge, not verified in this pass). That defeats pattern-based finders.
  - Expect lower find rates and more "catch-all/unknown" results.
- **Startups:** small domains, few published addresses. Finders fall back on patterns. Founder addresses are the most findable.
  - Company-published aliases (e.g. founders@) exist and are legitimate.
- **Hospitals, universities, research institutes:** the highest share of **published** addresses (papers, directories, lab pages).
  - That is exactly what Hunter indexes, and Hunter's strength there is plausible but **not benchmarked**.
  - Institutions often have several domains (department, hospital, parent university).
- **Government contractors:** no data found.

### 3.3 Catch-all domains
- Share of B2B domains that are catch-all:
  - About **36%** of Anymail's 5,000-contact sample [vendor].
  - **66.8%** of 211 SMB/mid-market domains in Kustiq's pipeline [vendor; sample skews small].
  - "Up to 50%" in a Clay tip [vendor, no method].
- On a catch-all domain an ordinary SMTP check **cannot tell a real mailbox from a made-up one**, so a "valid" there is meaningless. Ordinary verifiers return "catch-all" or "risky".
- Findymail, Anymail Finder, BetterContact (Pro) and MillionVerifier **claim** catch-all verification using proprietary signals. No independent validation was found.
- The only way to know is **real sends and bounces**, which is why the bake-off tracks them.

---

## 4. Free, non-tool email sources

| Source | Works for | How (allowed methods) | Reliability |
|---|---|---|---|
| **Papers' corresponding-author email** | Academic labs, hospitals, pharma R&D, big-tech research | **NCBI E-utilities** (`esearch`/`efetch`, public API) returns "Electronic address" in author affiliations. arXiv PDFs; journal pages (often bot-blocked: PubMed/PMC/medRxiv blocked WebFetch in the test, but E-utilities worked). | High when recent (≤ 2 yrs). Only corresponding authors carry one. |
| **Lab / project GitHub READMEs** | Labs, open-source teams | "Contact x@…" lines | Medium: often **no name attached**, so a second source is needed to bind it |
| **Faculty / staff / department directories** | Universities, hospitals, government | Public directory pages | High where published (many hospital profile pages do **not** show email; the two checked didn't) |
| **Company-published aliases** | Startups (founders@, careers@, jobs@), agencies | Company site, YC page, posting | Delivers, but reaches a shared inbox. Fine for the founder slot at small startups. |
| **Conference / speaker pages, press releases** | Managers, executives | Pages and PDFs | Low frequency; press contacts are usually PR firms |
| **Posting itself** | Hospitals, universities, agencies, government | "Questions? contact…" | High when present |

**How often free sources give the address directly.** There is no published measurement. In this project's 5-contact test (§5):
- Hospital lab: 1 of 2 bound, 1 of 2 probable.
- Startup: 0 of 3 person-level, but a founders' alias for the founder slot.
- Expect roughly: **academic/medical often, startups rarely (aliases only), big tech almost never.**

**Pattern inference (learn the format from 2–3 published addresses, then build the address):**
- Formats vary a lot:
  - One vendor study found first.last@ at only about **15.7%** of 211 domains, with the top three formats covering about **40%** [Kustiq, vendor].
  - A founder dataset found **first@** at 66% at startups, shifting to first.last at larger firms [VCbacked, small publisher].
  - Other vendor estimates for first.last range up to 33–38%.
- So **never guess blind**. Learning from 2–3 *verified* colleagues at the same domain and subdomain is much better, but there is **no published accuracy figure** for it.
- Known failure cases: name collisions (numbers or middle initials), nicknames, older staff on legacy formats, subsidiaries and alternate domains, alias-based systems.
- **At catch-all domains a guess cannot be checked** and may silently fail. This is the biggest risk, and the main reason the existing rule ("never put a guessed email in To without my OK") should stay.

---

## 5. Small free test (dry-run contacts)

Person-level details are in `data/research/email-source-test.md` (gitignored). Counts only here:

| Measure | Result |
|---|---|
| Contacts tested | 5 (2 hospital lab, 3 small startup) |
| Person-level work email, **name bound**, from a free source | **1 / 5** (hospital PI, via PubMed E-utilities corresponding-author record, 2025) |
| Person-level work email, **probable** (address published, name not explicitly bound) | **1 / 5** (hospital lab member, via the lab GitHub README) |
| Startup person-level addresses | **0 / 3**; a company-published **founders' alias** covers 1 / 3 slots |
| Company format learned from first-party sources | **1 / 2** organisations (hospital: first initial + last name, 2 examples) |
| Sources that failed | PubMed/PMC/medRxiv HTML (bot pages), doctor/profile pages (no emails shown), startup site and docs (only support/founders aliases) |

Takeaways:
- E-utilities should be a named step for academic and medical roles.
- Expect paid tools to be **necessary** for startups and big tech.

---

## 6. Recommended waterfall per employer type

Stop rule for every row: stop at the first address that passes the §7 acceptance rule. Never run a paid step for a contact that isn't a **pick**. Paid steps also obey the existing per-company caps.

| Employer type | People (after the free design) | Email order | Skip / notes |
|---|---|---|---|
| **Hospital lab / university / research institute** | Free only (posting, profiles, PubMed, lab GitHub) | 1. Posting / directory / lab page. 2. **PubMed E-utilities** corresponding-author address (≤ 2 yrs). 3. Lab README (bind the name with a 2nd source). 4. **Hunter Email Finder** (public-web sources shown). 5. **Verify** (ZeroBounce free). | Skip Apollo and Wiza. Pattern from ≥ 2 published colleagues **only as a "guess" for user approval**. |
| **Hospital enterprise / pharma / gov contractor** | Free + **Apollo People Search** (0 credits) | 1. Posting / public pages. 2. **Hunter** (domain size permitting). 3. **Bake-off winner** (provisional: FullEnrich). 4. Verify. | Gov: many roles screened out first. |
| **Small startup (≤ 200)** | Free (YC, team page, HF/GitHub org) | 1. Company-published alias for the **founder** slot (founders@). 2. **Bake-off winner** for named people (provisional: **Findymail** for precision, or FullEnrich). 3. Verify. | Skip Hunter Domain Search (few published addresses). Skip Apollo People Search (free sources suffice). |
| **Large startup / mid-size** | Free + **Apollo People Search** | 1. **Apollo** email reveal (cheap; already set up). 2. If it's missing or not verified-valid → **bake-off winner**. 3. Verify. | |
| **Big tech** | Free + **Apollo People Search** (filter by team keyword) | 1. **Bake-off winner** (waterfall preferred: highest coverage). 2. Accept a catch-all/unknown result only with **two-tool agreement**. 3. Verify. | Pattern guessing is unreliable (alias systems). Expect gaps; recruiter emails are easier than manager emails. |
| **Agency** | Posting | Posting / agency site → Hunter → verify | |

**Where Wiza fits:** only when a LinkedIn URL from a search result is the *only* identifier and the other steps failed. The user already has the key and script. It's charged only for valid emails, but its data is LinkedIn-derived, which is a vendor-side compliance risk.

---

## 7. Judging an email before it goes in To

| Status | Definition | Accept? |
|---|---|---|
| **Published** | Appears on a first-party page or a paper (≤ 2 yrs) **bound to this person's name** | **Yes**, even at a catch-all domain. Run a verifier anyway: an "invalid" result overrides. |
| **Verified** | A finder returns it **and** an independent verifier says `valid` (not catch-all) | **Yes** |
| **Catch-all, corroborated** | Verifier says catch-all/accept-all, **and** (two independent tools return the same address **or** it matches a format seen in ≥ 2 published colleague addresses) | **Yes, tagged `risky`.** At most 1 risky address per role. Watch bounces. |
| **Catch-all, single source** | One tool only | **No.** Leave To empty or ask the user. |
| **Unknown** | Verifier timed out or can't tell | No. Retry once later. |
| **Guessed** | Built from a pattern | Only with explicit user OK (existing rule). Label it `unverified`. |
| **Invalid / role mismatch** (tool's matched name or company differs) | – | Never. |

Guardrail: if the weekly hard-bounce rate goes over **3%**, drop "catch-all, corroborated" until the cause is found. Cold-email practice treats about 2% as the safe ceiling (vendor-cited).

---

## 8. Free tiers to sign up for first, and the budget math

**Demand.** 10–20 roles/day × 3–4 picks × about 22 working days is about **660–1,760 picks a month**. Minus what free public sources cover (high for academic/medical, near zero for startups and big tech; assume 10–25% overall), that leaves about **500–1,600 paid email lookups a month**.

**Recurring free email quotas (monthly):**

| Tier | Recurring/mo | Notes |
|---|---|---|
| Hunter | 50 (shared with verify) | Already scripted |
| Apollo | 50–75 (Apollo's own pages conflict); People Search 0 credits | Needs a **work-email** registration for the free API. A student/.edu address may or may not qualify: **check**. |
| Prospeo | 75 *(3rd-party)* | API on free disputed |
| GetProspect | 50 valid, API included | |
| Lusha | 40 | Extension-centric |
| Kaspr | 15 | No API |
| ZeroBounce | 100 **verifications** | Verifier only |
| **Total email finds** | **about 280–305/mo** | about 20–45% of the low-end need |

One-off trial credits for the bake-off: Findymail 10, FullEnrich 50, BetterContact 50, Dropcontact 50, Anymail Finder 100 (7 days, card checked), Voila Norbert 50, Snov 50, MillionVerifier 100.

**Sign up first (in order):**
1. **ZeroBounce free:** 100 independent verifications/mo. Every address needs a second opinion, and this is the only recurring free verifier.
2. **Apollo free:** 0-credit People Search for names at companies over 200 people, plus about 50–75 email credits. The script already exists. Confirm the work-email requirement.
3. **Hunter free:** already scripted; the best fit for academic and medical domains; gives source URLs.

Then use **one-off trials** (FullEnrich 50, Findymail 10, BetterContact 50) only inside the bake-off. Don't open multiple free accounts with one vendor to stretch quotas: that is a terms-of-service violation.

**Expected paid step after the bake-off:** one plan around $29–99/mo. Candidates: FullEnrich Pro $29 for 500, BetterContact $49 for 1,000, Findymail $99 for 5,000, Anymail $49 for 1,000. Pick by **cost per verified, non-bouncing email** measured in the bake-off, not by vendor claims.

---

## 9. Bake-off plan (run once keys and trials exist)

**Goal:** choose the email step for each employer-type group using this user's own contacts.

**Set (40–50 contacts), all already picked by the people-finder:**
- 10 big tech, 10 startups (5 small, 5 large), 10 hospital/university, 10 other (pharma, gov contractor, mid-size).
- **A ground-truth subset of about 10–15** whose work email is **published and name-bound** (PubMed corresponding authors, directories, posting contacts). Accuracy on this subset needs **no sending**.

**Tools (same contacts, same day, paired):**
- Hunter Email Finder
- Apollo (enrichment)
- One waterfall (FullEnrich trial, 50)
- One precision finder (Findymail trial is only 10, so use **Anymail Finder** 7-day 100, or Prospeo free 75, as the second single-source tool)
- Every returned address goes through **ZeroBounce** (free 100), plus MillionVerifier free 100 as a second verifier on disagreements.

**Rules:**
- No test sends.
- Bounce data comes only from the **real outreach** that would have gone out anyway, using the address chosen by the §7 rule. Record which tool(s) produced it.

**Metrics per tool, overall and per employer group:**
1. **Find rate:** returned any address / contacts.
2. **Accuracy on ground truth:** returned == published / ground-truth contacts where the tool returned something.
3. **Verifier status mix:** valid / catch-all / invalid / unknown.
4. **Agreement:** share of contacts where ≥ 2 tools return the same address. Also check whether agreement predicts ground-truth correctness.
5. **Real hard-bounce rate** on sent addresses, by producing tool (over the following 2–4 weeks).
6. **Cost per verified-valid address** and **per delivered (non-bounced) address**.
7. **Name/company mismatch rate:** the tool matched the wrong person.
8. **Latency / tool calls** (minor).

**How much data gives a usable answer:**
- With 40–50 paired contacts, a 95% interval on a find rate is about **±14 points**. That is enough to separate tools that differ by about 25+ points (e.g. 45% vs 75%), which the benchmarks suggest is realistic, but not 5–10 point differences. Use a **paired** comparison (McNemar) on the same contacts.
- Ground-truth accuracy with 10–15 contacts only catches gross failures (e.g. 50% vs 95%).
- **Bounce rates need 150–300 sent emails per tool** to tell 2% from 6%, which takes the first month of normal outreach. Keep logging `email_source` in `experiments.csv`.

**Decision rule:**
- Per group, choose the tool with the lowest **cost per delivered address**, subject to a bounce rate ≤ 3% and a ground-truth accuracy ≥ 90%.
- If no single tool wins everywhere, keep the group-specific waterfall in §6.

---

## 10. Could not verify

- **Apollo free-tier credits** (its own pages say 75/mo and 50/mo). Whether a student or .edu address qualifies for free API access (people search).
- **Prospeo, ContactOut, Seamless free tiers.** The vendor pages didn't render pricing to the fetcher, so these figures are third-party.
- **NeverBounce pricing.** Its page returned 403; figures are from the help page and snippets.
- **ZeroBounce smallest pack price.** The page conflicts ($39 vs $69 for 2,000).
- **Whether Wiza, Skrapp and Hunter free credits reset monthly** (Hunter's do; the others are unclear).
- **Any independent (non-vendor) send-tested benchmark.** None found. Reddit and Lobstr figures were seen only via a competitor's pages.
- **Coverage by employer type** (hospitals, universities, government contractors). No data; Clay's enterprise numbers were images.
- **Catch-all prevalence for big tech, universities and hospitals specifically.**
- **Accuracy of "learn the format from colleagues" inference.** No study found.
- **The report that LinkedIn removed Apollo's and Seamless's company pages** (single unsourced post).
- **That big tech uses alias-based addresses.** General knowledge, not checked here.

---

## 11. Sources (all checked 2026-12-19)

Vendor pricing pages (primary for quotas):
- Hunter https://hunter.io/pricing
- Apollo https://www.apollo.io/pricing ; Apollo People API Search docs https://docs.apollo.io/reference/people-api-search ; Apollo credit notes (vendor blog) https://www.apollo.io/insights/how-do-i-build-a-prospect-list-on-apollos-free-plan-without-burning-credits , https://www.apollo.io/email-finder
- Wiza https://wiza.co/pricing
- Snov.io https://snov.io/pricing
- RocketReach https://rocketreach.co/pricing
- ContactOut https://contactout.com/pricing (prices not rendered) ; 3rd-party https://www.saleshandy.com/blog/contactout-pricing/
- Prospeo https://prospeo.io/pricing (not rendered) ; 3rd-party https://genesysgrowth.com/tools/prospeo , https://derrick-app.com/tools/prospeo-pricing
- Findymail https://www.findymail.com/pricing/
- Lusha https://www.lusha.com/pricing/ ; data sources https://www.lusha.com/our-data/
- Kaspr https://www.kaspr.io/pricing
- Dropcontact https://www.dropcontact.com/pricing
- Anymail Finder https://anymailfinder.com/pricing
- Voila Norbert https://www.voilanorbert.com/pricing
- Skrapp https://skrapp.io/pricing
- GetProspect https://getprospect.com/pricing
- People Data Labs https://www.peopledatalabs.com/pricing
- Coresignal https://coresignal.com/pricing/
- Clay https://www.clay.com/pricing
- FullEnrich https://fullenrich.com/pricing
- BetterContact https://bettercontact.rocks/pricing/
- ZeroBounce https://www.zerobounce.net/email-validation-pricing
- MillionVerifier https://www.millionverifier.com/
- NeverBounce help https://www.neverbounce.com/help/pricing-and-billing/how-does-pricing-and-billing-work
- Seamless (3rd-party) https://pricingsaas.com/companies/seamless/diffs/2026W21 , https://www.landbase.com/blog/seamless-ai-pricing

Status and compliance:
- Clearbit free tools sunset https://help.clearbit.com/hc/en-us/articles/31990018203031-Clearbit-Free-Tools-Sunset-April-30th-2025
- LinkedIn vs Proxycurl https://news.linkedin.com/2025/LinkedInWinsLegalBattleToProtectMemberData , https://www.socialmediatoday.com/news/linkedin-wins-legal-case-data-scrapers-proxycurl/756101/
- Apollo/Seamless page removal claim (unverified) https://dev.to/zackrag/linkedin-scraping-is-dead-5-legal-tos-safe-alternatives-that-actually-work-in-2026-3f36

Benchmarks and research:
- Anymail Finder benchmark [vendor] https://anymailfinder.com/email-finder-benchmark
- Dropcontact benchmark [vendor] https://www.dropcontact.com/email-finder-benchmark
- Clay provider test [aggregator] https://university.clay.com/docs/data-test-work-email-providers
- Kustiq catch-all and format study [vendor] https://kustiq.com/blog/b2b-catch-all-email-benchmark
- VCbacked founder email formats https://www.vcbacked.co/blog/how-startup-founders-format-email-addresses
- Tomba format estimates [vendor] https://tomba.io/blog/email-address-pattern
- Second-hand test reports (Lobstr, Reddit) via competitor pages https://prospeo.io/s/email-finder-api , https://www.findymail.com/blog/best-email-finder-tools/

Free sources used in §5:
- NCBI E-utilities https://eutils.ncbi.nlm.nih.gov/entrez/eutils/
- Company and YC pages (see the data file).
