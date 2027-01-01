#!/usr/bin/env python3
"""Bora Bora Bound — static site generator.

The site has no build step in the browser sense: this script assembles the
committed HTML that GitHub Pages serves. Content lives in pages/*.html as bare
fragments; everything shared — head metadata, nav, footer, analytics, JSON-LD —
is generated here so it cannot drift across fifteen files.

    python3 tools/build.py

Never hand-edit the generated *.html in the repo root. Edit pages/*.html for
content, or the tables in this file for anything shared.

To move between the staging subdomain and production, use tools/set-domain.sh.
"""

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES_DIR = ROOT / "pages"

# =============================================================================
# CONFIG
# =============================================================================

SITE_URL = "https://boraborabound.com"
STAGING = False

BUSINESS_NAME = "Bora Bora Bound"
LEGAL_NAME = "Bora Bora Bound, LLC"
ADVISOR = "Zac Sweet-Wright"

EMAIL = "hello@boraborabound.com"
PHONE_DISPLAY = "(656) 201-5022"
PHONE_E164 = "+16562015022"

FACEBOOK = "https://www.facebook.com/boraborabound.go"
INSTAGRAM = "https://www.instagram.com/boraborabound.go"
LINKEDIN = "https://www.linkedin.com/company/boraboraboundgo"
SOCIAL_PROFILES = [FACEBOOK, INSTAGRAM, LINKEDIN]

# --- Tern ---------------------------------------------------------------
# The trip-request form is the one confirmed Tern URL. The scheduling and
# referral endpoints below fall back to it so no CTA is ever broken; replace
# them with the real Tern URLs when they exist.
TERN_TRIP_FORM = "https://app.tern.travel/public/forms/YSXCa_LTnTtBehDg0Kty1Q/responses/new"
TERN_SCHEDULING = TERN_TRIP_FORM   # TODO: swap for the Tern consultation booking link
TERN_REFERRAL_FORM = TERN_TRIP_FORM  # TODO: swap for a dedicated Tern referral form

# --- Imagery ------------------------------------------------------------
# Every photo the site renders, keyed by the SLOT it fills rather than by what
# the photo happens to show. Fragments reference these as {{IMG_CARD_HONEYMOON}},
# so swapping a placeholder for one of Zac's own shots is a one-line edit here
# instead of a hunt through fifteen files — and a slot name never goes stale
# when the photo behind it changes. See ASSETS.md for the filenames to drop in.
#
# The Unsplash entries are placeholders. They are hotlinks, so they rot without
# warning: IMG_CARD_HONEYMOON pointed at a photo that had been withdrawn, and
# three places on the site rendered its alt text instead. Run tools/audit from
# a network that can reach images.unsplash.com to catch the next one.

def unsplash(photo_id, w=800):
    return f"https://images.unsplash.com/photo-{photo_id}?auto=format&fit=crop&w={w}&q=80"


# Each slot carries its URL and its alt text together. Alt that lives in the
# fragment goes stale the moment the photo behind it changes — swapping the
# withdrawn honeymoon photo for one from the repo left two cards describing
# champagne glasses over a picture of a cove. Keeping the pair here means a
# swap is still one edit, and the description cannot drift from the picture.
# alt=None marks a slot whose words are carried somewhere other than an alt
# attribute: a CSS background, which has no alt at all, or a brand graphic whose
# wording sits beside it as visually-hidden text so the page keeps a real
# heading outline. The testimonial graphics are the opposite case -- a quote is
# a leaf with no structure to preserve, so the alt carries the whole quote.
IMAGES = {
    # Service cards -- home and ways-to-travel
    "IMG_CARD_CRUISES": (
        unsplash("1548574505-5e239809ee19"),
        "A cruise ship at anchor in calm turquoise water beside a green island"),
    "IMG_CARD_ALL_INCLUSIVE": (
        unsplash("1571003123894-1f0594d2b5d9"),
        "Palm-shaded infinity pool at a Caribbean all-inclusive resort at golden hour"),
    "IMG_CARD_SMALL_GROUP": (
        unsplash("1533105079780-92b9be482077"),
        "A small group of travelers walking a narrow cobbled street in a hilltop village"),
    # Was unsplash("1519741497674-611481863552") -- withdrawn upstream, so the
    # card rendered its alt text. Pointed at a photo in the repo, which cannot
    # rot. Swap for a real honeymoon shot when there is one, and rewrite the alt
    # in the same edit.
    "IMG_CARD_HONEYMOON": (
        "/assets/img/bermuda.jpg",
        "A sheltered turquoise cove in Bermuda, photographed by Zac Sweet-Wright"),
    # Was unsplash("1561612217-e5dbc7b4b1ab") -- withdrawn upstream, found by
    # tools/audit running in CI where the host actually resolves. Pointed at a
    # photo in the repo so the card is not blank, but this is the third use of
    # that coastline shot and it says nothing about LGBTQ+ travel. It is a
    # stopgap: replacing it is the most urgent item in ASSETS.md after
    # IMG_CARD_HONEYMOON. The alt text describes the photo that is actually
    # there, not the one that used to be.
    "IMG_CARD_LGBTQ": (
        "/assets/img/stkitts-coastline.jpg",
        "Caribbean coastline seen from a hillside above the water"),

    # Full-bleed page and hero backgrounds -- drawn in CSS, so no alt text
    "IMG_HERO_HOME":          (unsplash("1505228395891-9a51e7e86bf6", 1920), None),
    # A repo asset rather than a hotlink, deliberately. The hero scrim is sized
    # by whichever photo behind it could be worst, and a hotlink can be swapped
    # for anything by someone who has never seen this site -- so one hotlinked
    # hero was holding the scrim over BOTH heroes at its worst case. It is also
    # the page nobody looks at, which is where a rotted photo would sit longest.
    "IMG_HERO_404":           ("/assets/img/bermuda.jpg", None),
    "IMG_PAGEHERO_GENERIC":   (unsplash("1468413253725-0d5181091126", 1920), None),
    "IMG_PAGEHERO_ABOUT":     (unsplash("1488646953014-85cb44e25828", 1920), None),
    "IMG_PAGEHERO_CONTACT":   (unsplash("1507525428034-b723cf961d3e", 1920), None),
    "IMG_PAGEHERO_REVIEWS":   (unsplash("1559599189-fe84dea4eb79", 1920), None),
    "IMG_PAGEHERO_REFER":     (unsplash("1544644181-1484b3fdfc62", 1920), None),
    "IMG_PAGEHERO_HONEYMOON": ("/assets/img/bermuda.jpg", None),  # same withdrawn photo
    # The cruises card photo at hero width, for Seabound News.
    "IMG_PAGEHERO_NEWS":      (unsplash("1548574505-5e239809ee19", 1920), None),

    # --- BOUND promise cards ---------------------------------------------
    # Zac's own Canva artwork, exported 1080x1080. The five spell B-O-U-N-D and
    # only make sense in that order, which is why they are listed in it rather
    # than alphabetically. Each card's heading and body are baked into the
    # artwork, so alt is None here and the real words live in
    # pages/how-i-work.html as visually-hidden text -- the page keeps its h3
    # outline, the copy stays indexable, and nobody reads it twice.
    "IMG_PROMISE_BESPOKE":     ("/assets/img/promise-bespoke.png", None),
    "IMG_PROMISE_OUTSTANDING": ("/assets/img/promise-outstanding.png", None),
    "IMG_PROMISE_UNMATCHED":   ("/assets/img/promise-unmatched.png", None),
    "IMG_PROMISE_NETWORK":     ("/assets/img/promise-network.png", None),
    "IMG_PROMISE_DEDICATED":   ("/assets/img/promise-dedicated.png", None),

    # --- Testimonial cards -------------------------------------------------
    # Also Zac's artwork. The wording lives in REVIEWS below and is rendered
    # as real text over each card by render_review_cards(), so like the
    # promise cards these carry alt=None: the caption is what a screen reader
    # and a crawler get, once.
    "IMG_REVIEW_MICHAEL": ("/assets/img/review-michael-c.png", None),
    "IMG_REVIEW_STEVEN":  ("/assets/img/review-steven.png", None),
    "IMG_REVIEW_BECKY":   ("/assets/img/review-becky-g.png", None),

    # Repo assets
    # Square brand headshot with the BB mark. Delivered as a 1.6MB PNG, which is
    # the wrong container for a photograph; re-encoded to an 89KB progressive
    # JPEG at 1120px, twice the 560px it is drawn at.
    "IMG_ZAC_HEADSHOT": (
        "/assets/img/zac-headshot.jpg",
        f"{ADVISOR}, founder and travel advisor at {BUSINESS_NAME}"),
    "IMG_COASTLINE": (
        "/assets/img/stkitts-coastline.jpg",
        "Caribbean coastline seen from a hillside above the water"),
    "IMG_BERMUDA": (
        "/assets/img/bermuda.jpg",
        "Turquoise water and a sheltered cove in Bermuda"),
}


def image_url(slot):
    """The URL behind an IMAGES slot key."""
    if slot not in IMAGES:
        raise SystemExit(f"unknown image slot {slot}")
    return IMAGES[slot][0]


def absolute_image_url(slot):
    """Same, but absolute — structured data needs a full URL.

    A slot may hold either a repo-relative path or an already-absolute remote
    one, so prefixing SITE_URL unconditionally would emit a malformed URL the
    moment a post pointed at a hotlinked photo.
    """
    url = image_url(slot)
    return url if url.startswith(("http://", "https://")) else f"{SITE_URL}{url}"


def image_tokens():
    """{{IMG_X}} is the URL, {{IMG_X_ALT}} the description that goes with it."""
    out = {}
    for slot, (url, alt) in IMAGES.items():
        out[slot] = url
        if alt is not None:
            out[f"{slot}_ALT"] = attr_esc(alt)
    return out

# --- Analytics ----------------------------------------------------------
# GA4_ID was recovered from the live Travefy site by tools/archive before the
# cutover could destroy it -- see the archive/boraborabound.com-* branch. It is
# the SAME property the old site used, which is the point: a new one would
# restart history at zero and make the launch unmeasurable.
#
# META_PIXEL_ID is still unset. The old site carries a Google Tag Manager
# container, GTM-K9ZZ8MZZ, and no Pixel snippet in its markup -- so if a Pixel
# exists it is configured inside that container and has to be read from there.
# The Meta tag stays inert while this is None, so the site ships safely without
# it.
GA4_ID = "G-9Z8GSNE92E"
META_PIXEL_ID = None   # e.g. "123456789012345"

LICENSES = [
    ("California Seller of Travel", "CST #2063964-50"),
    ("Florida Seller of Travel", "ST17873"),
    ("Washington Seller of Travel", "602232785"),
]

OG_IMAGE_ALT = f"{BUSINESS_NAME} — cruises, all-inclusive resorts, and small group tours planned by {ADVISOR}."

AGENCY_ID = f"{SITE_URL}/#agency"
PERSON_ID = f"{SITE_URL}/#zac"

# =============================================================================
# NAVIGATION
# =============================================================================
# Order follows the audit's recommendation: the conversion action gets the
# pinned right-hand slot, and "Refer" no longer occupies it. "Ways to Travel"
# rather than "Destinations" because the offer is now organised by how you
# travel — cruise, all-inclusive, small group — not by where you go.

NAV = [
    ("Home", "index.html"),
    ("Ways to Travel", "ways-to-travel.html"),
    ("How I Work", "how-i-work.html"),
    ("About", "about.html"),
    ("Reviews", "reviews.html"),
    ("Refer", "refer.html"),
]

SERVICES = [
    ("cruises.html", "Cruises", "Ocean, river, and expedition sailings matched to how you actually like to travel."),
    ("all-inclusive-resorts.html", "All-Inclusive Resorts", "One price, no math, nothing to decide once you land."),
    ("small-group-tours.html", "Small Group Tours", "Guided itineraries capped small, with the logistics handled."),
    ("honeymoons.html", "Honeymoons & Romance", "The trip you will talk about for thirty years, booked without the stress."),
    ("lgbtq-travel.html", "LGBTQ+ Travel", "Ships, resorts, and destinations I can vouch for as genuinely welcoming."),
]

# =============================================================================
# JOURNAL POSTS
# =============================================================================
# Adding a post: drop a fragment in pages/journal/<slug>.html, add a row here,
# rebuild. The index listing, BlogPosting schema, sitemap entry and prev/next
# links are all generated from this table.
#
# `date` is ISO, and drives the index order, the sitemap and the BlogPosting
# schema. Re-dated across launch week for the 1 September cutover: the five were
# written in August and would otherwise have launched three weeks stale. Newest
# first, ending on launch day. If the cutover moves, move these with it.

POSTS = [
    dict(
        slug="virgin-voyages-vs-royal-caribbean",
        title="Virgin Voyages vs. Royal Caribbean for a first cruise",
        description=(
            "Two very different answers to the same question. Which one you'll prefer "
            "comes down almost entirely to whether you want children on the ship."
        ),
        excerpt=(
            "Adults-only and tips-included, or the biggest ships afloat with a waterpark "
            "on the back. The honest comparison, and the one question that decides it."
        ),
        date="2026-09-01",
        minutes=6,
        image="IMG_COASTLINE",
    ),
    dict(
        slug="what-all-inclusive-actually-includes",
        title="What \u201call-inclusive\u201d actually includes",
        description=(
            "A category-by-category walk through what's covered at an all-inclusive resort, "
            "what quietly isn't, and where the gap between the brochure and the bill opens up."
        ),
        excerpt=(
            "Meals and drinks, obviously. But premium spirits, the good restaurants, the spa, "
            "the transfers and the wifi are where it gets interesting."
        ),
        date="2026-08-31",
        minutes=6,
        image="IMG_BERMUDA",
    ),
    dict(
        slug="alaska-may-july-september",
        title="Alaska: May vs. July vs. September",
        description=(
            "Three very different vacations sold under one name, at three very different "
            "prices. What actually changes between the shoulder months and peak season."
        ),
        excerpt=(
            "Drier and cheaper in May, warmest and busiest in July, gold and quiet in "
            "September. Picking the month matters more than picking the ship."
        ),
        date="2026-08-28",
        minutes=5,
        image="IMG_COASTLINE",
    ),
    dict(
        slug="reading-a-small-group-tour-inclusion-list",
        title="How to read a small group tour's inclusion list",
        description=(
            "Where the optional excursions are the actual highlights, the headline price is "
            "fiction. Eight things to check on an itinerary before you book it."
        ),
        excerpt=(
            "\u201cSmall group\u201d is unregulated, \u201cfirst-class hotel\u201d means nothing, and the "
            "single supplement is where the real money hides."
        ),
        date="2026-08-27",
        minutes=6,
        image="IMG_BERMUDA",
    ),
    dict(
        slug="cabin-categories-worth-paying-for",
        title="The cabin categories worth paying for \u2014 and the ones that aren't",
        description=(
            "When a balcony earns its money on a cruise and when it's a waste, why deck "
            "placement beats category, and what suite perks are actually worth having."
        ),
        excerpt=(
            "An honest accounting \u2014 including the times the cheaper cabin was the better "
            "call, and the upgrade that matters more than any of them."
        ),
        date="2026-08-26",
        minutes=6,
        image="IMG_COASTLINE",
    ),
]

MONTHS = ("January","February","March","April","May","June","July","August",
          "September","October","November","December")


def pretty_date(iso):
    y, m, d = iso.split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def post_url(post):
    return f"{SITE_URL}/journal/{post['slug']}.html"


def blogposting_schema(post):
    return {
        "@type": "BlogPosting",
        "@id": post_url(post) + "#post",
        "headline": post["title"],
        "description": post["description"],
        "datePublished": post["date"],
        "dateModified": post["date"],
        "author": {"@id": PERSON_ID},
        "publisher": {"@id": AGENCY_ID},
        "mainEntityOfPage": post_url(post),
        "image": absolute_image_url(post["image"]),
        "isPartOf": {"@id": f"{SITE_URL}/journal.html#blog"},
    }


def blog_schema():
    return {
        "@type": "Blog",
        "@id": f"{SITE_URL}/journal.html#blog",
        "name": "The Bora Bora Bound Journal",
        "url": f"{SITE_URL}/journal.html",
        "publisher": {"@id": AGENCY_ID},
        "blogPost": [blogposting_schema(p) for p in POSTS],
    }


def render_post_list():
    """The card list on journal.html, generated from POSTS."""
    out = []
    for post in POSTS:
        out.append(
            f'        <li class="post-card">\n'
            f'          <a class="post-card__media" href="/journal/{post["slug"]}.html" tabindex="-1" aria-hidden="true">'
            f'<img src="{image_url(post["image"])}" alt="" width="1400" height="788" loading="lazy" /></a>\n'
            f'          <div class="post-card__body">\n'
            f'            <p class="post-card__meta"><time datetime="{post["date"]}">'
            f'{pretty_date(post["date"])}</time> &middot; {post["minutes"]} min read</p>\n'
            f'            <h3><a href="/journal/{post["slug"]}.html">{post["title"]}</a></h3>\n'
            f'            <p>{post["excerpt"]}</p>\n'
            f'            <span class="arrow">Read it</span>\n'
            f'          </div>\n'
            f'        </li>\n'
        )
    return "".join(out)


# =============================================================================
# SEABOUND NEWS
# =============================================================================
# Cruise industry announcements, each linking to the cruise line's or the
# association's own press release. The entries live in data/seabound-news.json
# rather than in this file, so adding one is a four-line edit that never
# touches code. Order in the file does not matter: the list is sorted newest
# first here.
#
# Every entry needs all five fields. `summary` is written in our own words,
# never pasted from the release, and `url` must be the official source page:
# the line's newsroom, or CLIA and the like, not a news site retelling it.

NEWS_FILE = ROOT / "data" / "seabound-news.json"
NEWS_FIELDS = ("date", "source", "title", "summary", "url")
NEWS_LATEST_COUNT = 3   # how many items the cruises page previews
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def load_news():
    """Read and check data/seabound-news.json. A bad entry fails the build."""
    try:
        items = json.loads(NEWS_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise SystemExit(f"{NEWS_FILE.name}: not valid JSON ({err})")
    if not isinstance(items, list) or not items:
        raise SystemExit(f"{NEWS_FILE.name}: expected a non-empty list of entries")
    seen = set()
    for i, item in enumerate(items, start=1):
        where = f"{NEWS_FILE.name} entry {i}"
        missing = [f for f in NEWS_FIELDS if not str(item.get(f, "")).strip()]
        if missing:
            raise SystemExit(f"{where}: missing {', '.join(missing)}")
        extra = set(item) - set(NEWS_FIELDS)
        if extra:
            raise SystemExit(f"{where}: unknown field {', '.join(sorted(extra))}")
        if not DATE_RE.match(item["date"]):
            raise SystemExit(f"{where}: date must be YYYY-MM-DD, got {item['date']!r}")
        if not item["url"].startswith("https://"):
            raise SystemExit(f"{where}: url must start with https://")
        if item["url"] in seen:
            raise SystemExit(f"{where}: the same url appears twice")
        seen.add(item["url"])
    return sorted(items, key=lambda n: n["date"], reverse=True)


NEWS = load_news()


def render_news_list(items):
    """News cards, for seabound-news.html and the preview on cruises.html.

    One link per card, on the line that names the source, so a screen reader
    hears where the link goes rather than the headline twice.
    """
    out = []
    for n in items:
        out.append(
            f'        <li class="news-card">\n'
            f'          <p class="news-card__meta"><time datetime="{n["date"]}">'
            f'{pretty_date(n["date"])}</time> &middot; {esc(n["source"])}</p>\n'
            f'          <h3>{esc(n["title"])}</h3>\n'
            f'          <p>{esc(n["summary"])}</p>\n'
            f'          <a class="news-card__link" href="{attr_esc(n["url"])}" target="_blank" '
            f'rel="noopener">Read the announcement from {esc(n["source"])}'
            f'<span class="visually-hidden"> (opens in a new tab)</span></a>\n'
            f'        </li>\n'
        )
    return "".join(out)


def news_schema():
    return {
        "@type": "ItemList",
        "name": "Seabound News",
        "itemListOrder": "https://schema.org/ItemListOrderDescending",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n["title"], "url": n["url"]}
            for i, n in enumerate(NEWS, start=1)
        ],
    }


# =============================================================================
# PAGE TABLE
# =============================================================================

# The header mark, in both appearances. The colour monogram is drawn in brand
# purple and vanishes into the dark nav pill, so the white mark is served when
# the reader's system is set dark. <picture> does this in markup, with no
# JavaScript and no flash — the browser picks before it fetches either file.
# The stylesheet gives the <picture> display:contents so the <img> stays the
# grid item the brand lockup sizes.
BRAND_MARK = (
    '<span class="mark" aria-hidden="true"><picture>'
    '<source srcset="/assets/img/logo-mark-white.png" media="(prefers-color-scheme: dark)">'
    '<img src="/assets/img/logo-mark.png" alt="" width="27" height="42" /></picture></span>'
)
BRAND_MARK_WHITE = (
    '<span class="mark" aria-hidden="true">'
    '<img src="/assets/img/logo-mark-white.png" alt="" width="27" height="42" /></span>'
)


def esc(text):
    """Escape for HTML text content."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def attr_esc(text):
    """Escape for an HTML attribute value.

    esc() is not enough here: it leaves quotes alone, and alt text goes straight
    into alt="...". One ship name in quotes would close the attribute early and
    silently break the markup.
    """
    return esc(text).replace('"', "&quot;").replace("'", "&#39;")


PAGES = {
    "index.html": dict(
        path="",
        title="Cruise, All-Inclusive & Small Group Travel Advisor | Bora Bora Bound",
        description=(
            "Zac Sweet-Wright plans cruises, all-inclusive resorts, and small group tours — "
            "with perks you cannot book yourself and no planning fee on most trips. "
            "Book a free consultation."
        ),
        sitemap=("1.0", "monthly"),
        hero=True,
        schema=lambda: [agency_schema(), person_schema(), website_schema()],
    ),
    "ways-to-travel.html": dict(
        path="ways-to-travel.html",
        title="Ways to Travel: Cruises, All-Inclusives & Small Group Tours | Bora Bora Bound",
        description=(
            "Three ways I plan travel — cruise, all-inclusive resort, and small group tour — "
            "plus honeymoons and LGBTQ+ travel. Find the one that fits how you like to travel."
        ),
        sitemap=("0.9", "monthly"),
        schema=lambda: [breadcrumb("Ways to Travel", "ways-to-travel.html"), services_list_schema()],
    ),
    "cruises.html": dict(
        path="cruises.html",
        title="Cruise Planning with a Certified Cruise Counsellor | Bora Bora Bound",
        description=(
            "Ocean, river, and expedition cruise planning from a CLIA Certified Cruise "
            "Counsellor certified with Virgin Voyages, Royal Caribbean, and Carnival. "
            "Free consultation."
        ),
        sitemap=("0.9", "monthly"),
        schema=lambda: [breadcrumb("Cruises", "cruises.html"), service_schema("Cruise Planning", "cruises.html")],
    ),
    "all-inclusive-resorts.html": dict(
        path="all-inclusive-resorts.html",
        title="All-Inclusive Resort Planning | Bora Bora Bound",
        description=(
            "All-inclusive resort planning from a certified Sandals and Hyatt Inclusive "
            "Collection specialist. Room categories, resort fit, and perks — handled. "
            "Free consultation."
        ),
        sitemap=("0.9", "monthly"),
        schema=lambda: [breadcrumb("All-Inclusive Resorts", "all-inclusive-resorts.html"),
                        service_schema("All-Inclusive Resort Planning", "all-inclusive-resorts.html")],
    ),
    "small-group-tours.html": dict(
        path="small-group-tours.html",
        title="Small Group Tour Planning | Bora Bora Bound",
        description=(
            "Small group tours with the guides, transfers, and logistics already handled — "
            "matched to your pace and travel style by a Signature Travel Expert. "
            "Free consultation."
        ),
        sitemap=("0.9", "monthly"),
        schema=lambda: [breadcrumb("Small Group Tours", "small-group-tours.html"),
                        service_schema("Small Group Tour Planning", "small-group-tours.html")],
    ),
    "honeymoons.html": dict(
        path="honeymoons.html",
        title="Honeymoon Planning: Cruises & All-Inclusives | Bora Bora Bound",
        description=(
            "Honeymoons built on cruises and all-inclusive resorts, with room upgrades and "
            "romance perks arranged before you arrive. Planned by Zac Sweet-Wright."
        ),
        sitemap=("0.8", "monthly"),
        schema=lambda: [breadcrumb("Honeymoons & Romance", "honeymoons.html"),
                        service_schema("Honeymoon Planning", "honeymoons.html")],
    ),
    "lgbtq-travel.html": dict(
        path="lgbtq-travel.html",
        title="LGBTQ+ Travel Planning, NGLCC Certified | Bora Bora Bound",
        description=(
            "LGBTQ+ travel planned by an NGLCC-certified LGBT Business Enterprise. Ships, "
            "resorts, and destinations I can vouch for as genuinely welcoming — not just tolerant."
        ),
        sitemap=("0.8", "monthly"),
        schema=lambda: [breadcrumb("LGBTQ+ Travel", "lgbtq-travel.html"),
                        service_schema("LGBTQ+ Travel Planning", "lgbtq-travel.html")],
    ),
    "how-i-work.html": dict(
        path="how-i-work.html",
        title="How I Work: Process, Fees & FAQ | Bora Bora Bound",
        description=(
            "What happens after you get in touch, how I am paid, whether there is a planning "
            "fee, and what support looks like while you travel. The BOUND Promise, in plain terms."
        ),
        sitemap=("0.9", "monthly"),
        schema=lambda: [breadcrumb("How I Work", "how-i-work.html"), faq_schema()],
    ),
    "about.html": dict(
        path="about.html",
        title=f"Meet {ADVISOR}, Travel Advisor | Bora Bora Bound",
        description=(
            "Certified Cruise Counsellor, Signature Travel Expert, and full-time RVer. Meet the "
            "advisor behind Bora Bora Bound and what each credential actually gets you."
        ),
        sitemap=("0.8", "monthly"),
        schema=lambda: [person_schema(), breadcrumb("About", "about.html")],
    ),
    "reviews.html": dict(
        path="reviews.html",
        title="Client Reviews &amp; Testimonials | Bora Bora Bound",
        og_title="Client Reviews & Testimonials | Bora Bora Bound",
        description=(
            "Read what travelers say about planning cruises, all-inclusives, and small group "
            f"tours with {ADVISOR} at Bora Bora Bound."
        ),
        sitemap=("0.7", "monthly"),
        schema=lambda: reviews_schema() + [breadcrumb("Reviews", "reviews.html")],
    ),
    "contact.html": dict(
        path="contact.html",
        title="Contact Zac | Bora Bora Bound",
        description=(
            f"Email {EMAIL}, call or text {PHONE_DISPLAY}, book a free consultation, or send "
            "a trip request. However you want to start, here is how to reach me."
        ),
        sitemap=("0.9", "monthly"),
        schema=lambda: [contact_page_schema(), breadcrumb("Contact", "contact.html")],
    ),
    "refer.html": dict(
        path="refer.html",
        title="Refer a Friend, Earn $100 | Bora Bora Bound",
        description=(
            "Earn $100 cash every time a friend books, plus an exclusive experience after three "
            "referrals. Your friends get perks too. Here's how it works."
        ),
        sitemap=("0.6", "yearly"),
        schema=lambda: [breadcrumb("Refer & Earn", "refer.html")],
    ),
    "journal.html": dict(
        path="journal.html",
        title="Journal: Cruise & Resort Notes from the Road | Bora Bora Bound",
        description=(
            "Notes from the road — ship reviews, resort walkthroughs, and honest comparisons "
            "written from places Zac and Chad have actually been."
        ),
        sitemap=("0.6", "weekly"),
        schema=lambda: [breadcrumb("Journal", "journal.html"), blog_schema()],
    ),
    "seabound-news.html": dict(
        path="seabound-news.html",
        title="Seabound News: What's New in Cruising | Bora Bora Bound",
        description=(
            "New ships, new homeports, new itineraries and the sales worth knowing about, "
            "each linked to the cruise line's or CLIA's own announcement."
        ),
        sitemap=("0.6", "weekly"),
        schema=lambda: [breadcrumb("Seabound News", "seabound-news.html"), news_schema()],
    ),
    "terms.html": dict(
        path="terms.html",
        title="Terms &amp; Conditions | Bora Bora Bound",
        og_title="Terms & Conditions | Bora Bora Bound",
        description=(
            "Terms & Conditions for Bora Bora Bound, LLC — our role, client responsibilities, "
            "payments, cancellations, liability, and Seller of Travel disclosures."
        ),
        robots="noindex, follow",
        sitemap=None,
        schema=lambda: [],
    ),
    "404.html": dict(
        path="404.html",
        title="Page Not Found | Bora Bora Bound",
        description="This page has drifted off course. Head back to Bora Bora Bound to keep planning your trip.",
        robots="noindex, follow",
        sitemap=None,
        no_canonical=True,
        hero=True,
        schema=lambda: [],
    ),
}

# The journal is HIDDEN. The posts and the index still live in pages/, and the
# POSTS table below still describes them, but nothing is generated, linked or
# listed: no journal.html, no journal/*.html, no footer link, no sitemap entry,
# and no URL that resolves. Flip this to False and rebuild to bring the whole
# section back exactly as it was -- that is the entire switch.
#
# Not a deletion, and not a noindex either. An unlinked page that still answers
# 200 is still a page anyone can land on and every crawler can find; this way
# there is nothing to land on.
JOURNAL_HIDDEN = True

if JOURNAL_HIDDEN:
    PAGES.pop("journal.html", None)

# Post pages are registered from POSTS so a new row is the only edit needed.
for _post in POSTS if not JOURNAL_HIDDEN else []:
    PAGES[f"journal/{_post['slug']}.html"] = dict(
        path=f"journal/{_post['slug']}.html",
        title=f"{_post['title']} | Bora Bora Bound",
        description=_post["description"],
        sitemap=("0.5", "yearly"),
        post=_post,
        schema=(lambda pst: (lambda: [blogposting_schema(pst),
                                      breadcrumb(pst["title"], f"journal/{pst['slug']}.html")]))(_post),
    )

# =============================================================================
# STRUCTURED DATA
# =============================================================================


def agency_schema():
    return {
        "@type": "TravelAgency",
        "@id": AGENCY_ID,
        "name": BUSINESS_NAME,
        "legalName": LEGAL_NAME,
        "url": f"{SITE_URL}/",
        "logo": f"{SITE_URL}/icon-512.png",
        "image": f"{SITE_URL}/og-image.png",
        "email": EMAIL,
        "telephone": PHONE_E164,
        "description": (
            f"{BUSINESS_NAME} is a travel advisory led by {ADVISOR}, specialising in cruises, "
            "all-inclusive resorts, and small group tours for travelers across the United States."
        ),
        "founder": {"@id": PERSON_ID},
        "areaServed": {"@type": "Country", "name": "United States"},
        "priceRange": "$$-$$$$",
        "sameAs": SOCIAL_PROFILES,
        "knowsAbout": [
            "Cruise planning", "All-inclusive resorts", "Small group tours",
            "Honeymoon planning", "LGBTQ+ travel",
        ],
        "identifier": [
            {"@type": "PropertyValue", "name": name, "value": value} for name, value in LICENSES
        ],
        "contactPoint": {
            "@type": "ContactPoint",
            "contactType": "Customer Service",
            "email": EMAIL,
            "telephone": PHONE_E164,
            "areaServed": "US",
            "availableLanguage": "English",
        },
    }


def person_schema():
    return {
        "@type": "Person",
        "@id": PERSON_ID,
        "name": ADVISOR,
        "jobTitle": "Travel Advisor",
        "worksFor": {"@id": AGENCY_ID},
        "url": f"{SITE_URL}/about.html",
        "email": EMAIL,
        "telephone": PHONE_E164,
        "description": (
            "Certified Cruise Counsellor, Signature Travel Expert, and full-time RVer "
            "specialising in cruises, all-inclusive resorts, and small group tours."
        ),
        "knowsAbout": [
            "Cruise planning", "All-inclusive resorts", "Small group tours",
            "Honeymoon planning", "LGBTQ+ travel", "Disney destinations",
        ],
        "memberOf": [
            {"@type": "Organization", "name": "National LGBT Chamber of Commerce (NGLCC)"},
            {"@type": "Organization", "name": "Cruise Lines International Association (CLIA)"},
            {"@type": "Organization", "name": "American Society of Travel Advisors (ASTA)"},
            {"@type": "Organization", "name": "Signature Travel Network"},
        ],
        "sameAs": SOCIAL_PROFILES,
    }


def website_schema():
    return {"@type": "WebSite", "@id": f"{SITE_URL}/#website",
            "url": f"{SITE_URL}/", "name": BUSINESS_NAME, "publisher": {"@id": AGENCY_ID}}


def contact_page_schema():
    return {"@type": "ContactPage", "@id": f"{SITE_URL}/contact.html#page",
            "url": f"{SITE_URL}/contact.html", "name": "Contact Bora Bora Bound",
            "about": {"@id": AGENCY_ID}}


def service_schema(name, path):
    return {
        "@type": "Service", "name": name, "serviceType": name,
        "provider": {"@id": AGENCY_ID},
        "areaServed": {"@type": "Country", "name": "United States"},
        "url": f"{SITE_URL}/{path}",
    }


def services_list_schema():
    return {
        "@type": "ItemList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "url": f"{SITE_URL}/{path}"}
            for i, (path, name, _) in enumerate(SERVICES, start=1)
        ],
    }


# FAQ content is parsed straight out of pages/how-i-work.html rather than kept
# in a parallel list here. Google requires FAQPage markup to match the text a
# visitor actually sees, and a hand-synced copy had already drifted — six
# entries in the schema against eight on the page, with reworded answers.


def _faqs_from_page():
    src = (PAGES_DIR / "how-i-work.html").read_text(encoding="utf-8")
    out = []
    for q, body in re.findall(
        r"<summary>(.*?)</summary>\s*<div class=\"faq__body\">(.*?)</div>", src, re.S
    ):
        answer = " ".join(
            re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", para)).strip()
            for para in re.findall(r"<p>(.*?)</p>", body, re.S)
        )
        answer = substitute(re.sub(r"\s+", " ", answer).strip(), "how-i-work FAQ")
        out.append((re.sub(r"<[^>]+>", "", q).strip(), answer))
    if not out:
        raise SystemExit("no FAQs parsed from pages/how-i-work.html")
    return out


def faq_schema():
    return {
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in _faqs_from_page()
        ],
    }


# The three review cards. Each is Zac's artwork with the words baked in; the
# same words are rendered as real text over the card and lift into view as the
# card scrolls into focus, so they are readable at any size, selectable, and
# indexable, without a second copy living in an alt attribute. This one table
# feeds the cards on both pages that carry them and the Review schema, so the
# wording cannot drift between the three.
#
# A change of copy still means re-exporting the card from Canva, because the
# artwork carries the words too; edit the row here in the same commit.
REVIEWS = [
    dict(slug="michael", name="Michael C.", image="IMG_REVIEW_MICHAEL",
         kicker="Effortless amazing travel",
         quote="I’ve had Zac plan over three incredible trips for me, and each one "
               "has been nothing short of spectacular. Zac excels at transforming my "
               "ideas into reality, creating seamless and unforgettable experiences. "
               "Booking with him is incredibly easy and stress-free; he handles all "
               "the planning, allowing me to truly relax and enjoy my vacation."),
    dict(slug="steven", name="Steven", image="IMG_REVIEW_STEVEN", kicker=None,
         quote="Zachary helped personalize our trip by listening to our wants and "
               "needs and that reflected in the options he provided for the trip. "
               "I’m a very type A personality and let him know this, so he was able "
               "to work with someone who can be a bit on the more detailed side and "
               "also likes to actively find the best deals. I’d highly recommend "
               "working with Zachary for your travel needs as he can help find the "
               "best locations, the best excursions, and the best deals for your "
               "trip!"),
    dict(slug="becky", name="Becky G.", image="IMG_REVIEW_BECKY", kicker=None,
         quote="Zachary helped to turn a dream, into reality, into life long "
               "memories for my family. Zachary planned our entire trip, to another "
               "country, 3 cities, 5 flights, an all inclusive resort, 3 different "
               "hotel stays, hotel transports, bus transportation, even a hot air "
               "balloon ride! Zachary will be my go to for all of our future "
               "vacations. He listened to my ideas to personalize our vacation "
               "experiences, had patience during the process, communicated trip "
               "details, and had a positive attitude from start to finish!"),
]


def render_review_cards():
    """The three review cards, on the homepage and on reviews.html.

    Generated once so the two pages cannot drift -- a fix applied to one has
    been forgotten on the other before. The link is a real link to the image
    file, which is the whole no-JavaScript story; main.js layers the lightbox
    on top. The alt is empty on purpose: the figcaption carries the words, so a
    screen reader hears the review once, as text, rather than once as an image
    description and again as a caption.
    """
    out = []
    for i, r in enumerate(REVIEWS):
        delay = f" d{i}" if i else ""
        kicker = (f'            <p class="media-card__kicker">{esc(r["kicker"])}</p>\n'
                  if r.get("kicker") else "")
        out.append(
            f'        <figure class="media-card reveal{delay}">\n'
            f'          <a class="zoom media-card__art" href="{image_url(r["image"])}" data-zoom '
            f'aria-label="Enlarge the review from {attr_esc(r["name"])}">\n'
            f'            <img src="{image_url(r["image"])}" alt="" width="1080" height="1080" loading="lazy" />\n'
            f'          </a>\n'
            f'          <figcaption class="media-card__text">\n'
            f'{kicker}'
            f'            <blockquote><p>{esc(r["quote"])}</p></blockquote>\n'
            f'            <cite>{esc(r["name"])}</cite>\n'
            f'          </figcaption>\n'
            f'        </figure>\n'
        )
    return "".join(out)


def reviews_schema():
    # TODO (blocked on Zac): add datePublished, the destination, and the ship or
    # resort to each review once attributed reviews are collected.
    return [
        {"@type": "Review", "itemReviewed": {"@id": AGENCY_ID},
         "author": {"@type": "Person", "name": r["name"]},
         "reviewRating": {"@type": "Rating", "ratingValue": 5, "bestRating": 5},
         "reviewBody": r["quote"]}
        for r in REVIEWS
    ]


def breadcrumb(name, path):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": name, "item": f"{SITE_URL}/{path}"},
        ],
    }


# =============================================================================
# SHELL
# =============================================================================


def json_ld(objects):
    if not objects:
        return ""
    graph = {"@context": "https://schema.org", "@graph": objects}
    body = json.dumps(graph, indent=2, ensure_ascii=False)
    body = "\n".join("  " + line for line in body.splitlines())
    return '  <script type="application/ld+json">\n' + body + "\n  </script>\n"


def analytics_head():
    """GA4 + Meta Pixel loaders. Inert until the IDs are filled in.

    Suppressed entirely on staging. GA4_ID is the property the old Travefy site
    has been feeding for as long as it has existed, and test.boraborabound.com
    is a real, publicly reachable host: every QA pass on it would land in that
    property as ordinary traffic. Pageviews could be filtered out afterwards by
    hostname, but `generate_lead` cannot -- a tester tapping the CTAs to check
    they work would book permanent fake conversions into the history the whole
    migration exists to preserve. GA4 does not delete events.

    The cost is that the tag is never exercised before it is live. PLAN.md's
    verification already covers it: 'GA4 realtime shows a pageview, and a CTA
    click produces generate_lead', minutes after cutover, when the property is
    quiet enough for that check to actually mean something.
    """
    if STAGING:
        # Deliberately does not name the IDs. verify_analytics() proves this
        # build carries no tag by searching the written HTML for them, and a
        # comment quoting an ID defeats that -- as it did on the first run of
        # this check, which reported all 20 pages as carrying the live GA4 tag
        # when what they carried was this comment.
        return (
            "  <!-- Analytics suppressed: this is the staging build. Staging traffic\n"
            "       would record fake conversions into the live property that the\n"
            "       migration exists to preserve. See CONFIG in tools/build.py. -->\n"
        )
    if not GA4_ID and not META_PIXEL_ID:
        return (
            "  <!-- Analytics: set GA4_ID and META_PIXEL_ID in tools/build.py and rebuild.\n"
            "       Copy both from the live Travefy site so historical data stays continuous. -->\n"
        )
    out = []
    if GA4_ID:
        out.append(
            f'  <script async src="https://www.googletagmanager.com/gtag/js?id={GA4_ID}"></script>\n'
            "  <script>\n"
            "    window.dataLayer = window.dataLayer || [];\n"
            "    function gtag(){dataLayer.push(arguments);}\n"
            "    gtag('js', new Date());\n"
            f"    gtag('config', '{GA4_ID}');\n"
            "  </script>\n"
        )
    if META_PIXEL_ID:
        out.append(
            "  <script>\n"
            "    !function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?\n"
            "    n.callMethod.apply(n,arguments):n.queue.push(arguments)};if(!f._fbq)f._fbq=n;\n"
            "    n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;\n"
            "    t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,\n"
            "    document,'script','https://connect.facebook.net/en_US/fbevents.js');\n"
            f"    fbq('init', '{META_PIXEL_ID}');\n"
            "    fbq('track', 'PageView');\n"
            "  </script>\n"
            f'  <noscript><img height="1" width="1" style="display:none" alt=""\n'
            f'    src="https://www.facebook.com/tr?id={META_PIXEL_ID}&ev=PageView&noscript=1"/></noscript>\n'
        )
    return "".join(out)


def head_block(cfg):
    url = f"{SITE_URL}/{cfg['path']}"
    og_title = cfg.get("og_title", cfg["title"])
    robots = "noindex, nofollow" if STAGING else cfg.get("robots", "index, follow")

    o = [f"  <title>{cfg['title']}</title>\n",
         f"  <meta name=\"description\" content=\"{cfg['description']}\" />\n",
         f'  <meta name="robots" content="{robots}" />\n']
    if not cfg.get("no_canonical"):
        o.append(f'  <link rel="canonical" href="{url}" />\n')
    # Two theme-colors, so the browser chrome follows the appearance the
    # reader is in. Light keeps the brand purple it has always used.
    o += ['  <meta name="theme-color" content="#4622a2" media="(prefers-color-scheme: light)">\n',
          '  <meta name="theme-color" content="#1e0e46" media="(prefers-color-scheme: dark)">\n',
          '  <link rel="icon" href="/favicon.ico" sizes="any">\n',
          '  <link rel="icon" type="image/png" sizes="32x32" href="/favicon-32x32.png">\n',
          '  <link rel="icon" type="image/png" sizes="16x16" href="/favicon-16x16.png">\n',
          '  <link rel="apple-touch-icon" href="/apple-touch-icon.png">\n',
          '  <link rel="manifest" href="/site.webmanifest">\n',
          '  <meta property="og:type" content="website">\n',
          f'  <meta property="og:site_name" content="{BUSINESS_NAME}">\n',
          '  <meta property="og:locale" content="en_US">\n',
          f'  <meta property="og:url" content="{url}">\n',
          f'  <meta property="og:title" content="{og_title}">\n',
          f"  <meta property=\"og:description\" content=\"{cfg['description']}\">\n",
          f'  <meta property="og:image" content="{SITE_URL}/og-image.png">\n',
          '  <meta property="og:image:width" content="1200">\n',
          '  <meta property="og:image:height" content="630">\n',
          f'  <meta property="og:image:alt" content="{OG_IMAGE_ALT}">\n',
          '  <meta name="twitter:card" content="summary_large_image">\n',
          f'  <meta name="twitter:title" content="{og_title}">\n',
          f"  <meta name=\"twitter:description\" content=\"{cfg['description']}\">\n",
          f'  <meta name="twitter:image" content="{SITE_URL}/og-image.png">\n',
          f'  <meta name="twitter:image:alt" content="{OG_IMAGE_ALT}">\n',
          '  <link rel="preconnect" href="https://fonts.googleapis.com" />\n',
          '  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n',
          '  <link href="https://fonts.googleapis.com/css2?family=Bebas+Neue'
          '&family=Poppins:wght@400;500;600&family=Sacramento&display=swap" rel="stylesheet" />\n',
          '  <link rel="stylesheet" href="/assets/css/styles.css" />\n',
          json_ld(cfg["schema"]()),
          analytics_head()]
    return "".join(o)


def nav_block(current, hero=False):
    def link(label, href):
        active = ' class="active"' if href == current else ""
        return f'          <li><a href="/{href}"{active}>{label}</a></li>\n'

    links = "".join(link(label, href) for label, href in NAV)
    return (
        '  <a class="skip-link" href="#main">Skip to content</a>\n'
        f'  <header class="site-header{"" if hero else " is-scrolled"}">\n'
        '    <nav class="nav shell" aria-label="Primary">\n'
        '      <a class="brand" href="/index.html">\n'
        f"        {BRAND_MARK}\n"
        # No sub-line in the nav. It drew at 9.3px — the smallest text on the
        # site and well under Apple's 10pt desktop minimum — and the nav has no
        # room to grow it. The footer lockup below keeps it, larger.
        f"        <span>{BUSINESS_NAME}</span>\n"
        "      </a>\n"
        # The toggle names the panel it controls, so a screen reader can say
        # what just expanded. main.js also moves focus into it on open.
        '      <ul class="nav-links" id="primary-menu">\n'
        f"{links}"
        # The pinned header CTA is hidden below 720px, so the same action is
        # repeated inside the slide-in menu rather than lost on mobile.
        '        <li class="nav-cta-mobile">'
        f'<a href="{TERN_TRIP_FORM}" target="_blank" rel="noopener" class="btn btn--primary" '
        'data-cta="mobile-plan-your-trip">Plan Your Trip</a></li>\n'
        "      </ul>\n"
        '      <div class="nav-cta">\n'
        f'        <a href="{TERN_TRIP_FORM}" target="_blank" rel="noopener" class="btn btn--primary" '
        'data-cta="nav-plan-your-trip">Plan Your Trip</a>\n'
        '        <button class="nav-toggle" type="button" aria-label="Toggle menu" '
        'aria-controls="primary-menu" aria-expanded="false">'
        "<span></span><span></span><span></span></button>\n"
        "      </div>\n"
        "    </nav>\n"
        "  </header>\n"
    )


def footer_block():
    # The two link columns are <details> so they can fold shut on a phone, where
    # four stacked lists ran to two screens. They ship `open`: without JS the
    # lists simply show everywhere, and main.js folds them under --bp-mobile.
    explore = "".join(
        f'              <li><a href="/{href}">{label}</a></li>\n' for label, href in NAV
    )
    plan = "".join(
        f'              <li><a href="/{path}">{name}</a></li>\n' for path, name, _ in SERVICES
    )
    # One row, present only while the journal is published.
    journal_link = ("" if JOURNAL_HIDDEN
                    else '              <li><a href="/journal.html">Journal</a></li>\n')
    # Seabound News sits here rather than in the top bar: six links, the
    # wordmark and the pinned CTA already fill the pill at its narrowest, and a
    # seventh would overflow it between the tight band and --bp-nav-menu.
    news_link = '              <li><a href="/seabound-news.html">Seabound News</a></li>\n'
    licenses = " &nbsp;|&nbsp; ".join(
        f"{name.split()[0]}: {value}" for name, value in LICENSES
    )
    return f"""  <footer class="site-footer">
    <div class="shell">
      <div class="footer-grid">
        <div>
          <a class="brand" href="/index.html">
            {BRAND_MARK_WHITE}
            <span>{BUSINESS_NAME}<small>Cruises · All-Inclusives · Small Groups</small></span>
          </a>
          <p class="muted" style="max-width:34ch">{ADVISOR} (he/him) — cruises, all-inclusive resorts, and small group tours, planned properly.</p>
          <div class="socials">
            <a href="{FACEBOOK}" aria-label="Facebook" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M22 12a10 10 0 10-11.5 9.9v-7H8v-2.9h2.5V9.8c0-2.5 1.5-3.9 3.8-3.9 1.1 0 2.2.2 2.2.2v2.5h-1.3c-1.2 0-1.6.8-1.6 1.6v1.8H16l-.4 2.9h-2.1v7A10 10 0 0022 12z"/></svg></a>
            <a href="{INSTAGRAM}" aria-label="Instagram" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none"/></svg></a>
            <a href="{LINKEDIN}" aria-label="LinkedIn" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M4.98 3.5a2.5 2.5 0 11-.02 5 2.5 2.5 0 01.02-5zM3 9h4v12H3zM10 9h3.8v1.7h.05c.53-.95 1.83-1.95 3.77-1.95 4.03 0 4.78 2.5 4.78 5.76V21h-4v-5.6c0-1.34-.03-3.06-1.9-3.06-1.9 0-2.2 1.46-2.2 2.96V21h-4z"/></svg></a>
          </div>
        </div>
        <div>
          <details class="footer-col__fold" open>
            <summary><h2 class="footer-col__title" id="footer-plan">What I plan</h2></summary>
            <nav aria-labelledby="footer-plan">
            <ul class="footer-links">
{plan}            </ul>
            </nav>
          </details>
        </div>
        <div>
          <details class="footer-col__fold" open>
            <summary><h2 class="footer-col__title" id="footer-explore">Explore</h2></summary>
            <nav aria-labelledby="footer-explore">
            <ul class="footer-links">
{explore}{news_link}{journal_link}            </ul>
            </nav>
          </details>
        </div>
        <div>
          <h2 class="footer-col__title" id="footer-touch">Get in touch</h2>
          <nav aria-labelledby="footer-touch">
          <ul class="footer-links">
            <li><a href="mailto:{EMAIL}">{EMAIL}</a></li>
            <li><a href="tel:{PHONE_E164}">{PHONE_DISPLAY}</a></li>
            <li><a href="{TERN_SCHEDULING}" target="_blank" rel="noopener" data-cta="footer-consult">Book a free consultation</a></li>
            <li><a href="/contact.html">All the ways to reach me</a></li>
          </ul>
          </nav>
        </div>
      </div>
      <div class="footer-bottom">
        <span>© <span id="year">2026</span> {BUSINESS_NAME}. All rights reserved. &nbsp;·&nbsp; <a href="/terms.html">Terms &amp; Conditions</a></span>
        <span class="licenses">{licenses}</span>
      </div>
    </div>
  </footer>
"""


DOC = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <script>document.documentElement.classList.add("js");if(!(window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches))document.documentElement.classList.add("motion");</script>
{head}</head>
<body{body_class}>
{nav}
{content}
{footer}
{vendor}  <script src="/assets/js/main.js"></script>
</body>
</html>
"""

# Self-hosted motion libraries, served from assets/js/vendor/ like everything
# else the browser downloads. Lenis smooths wheel scrolling on every page. GSAP
# and its SplitText plugin only animate the full-screen hero, so only pages with
# one pay for them. main.js checks for each before using it, so a page without
# them runs exactly as it did before they were added. Versions and licences are
# in assets/js/vendor/README.md.
VENDOR_EVERYWHERE = ["lenis.min.js"]
VENDOR_HERO = ["gsap.min.js", "SplitText.min.js"]


def vendor_scripts(hero):
    names = VENDOR_EVERYWHERE + (VENDOR_HERO if hero else [])
    return "".join(f'  <script src="/assets/js/vendor/{n}"></script>\n' for n in names)


GENERATED_NOTE = "<!-- GENERATED by tools/build.py — edit pages/{src} or tools/build.py, not this file. -->\n"


def tokens():
    """Values that content fragments may reference as {{TOKEN}}.

    Keeps contact details and third-party URLs out of fifteen content files so
    a changed phone number or Tern endpoint is a one-line edit in CONFIG.
    """
    return {
        "TERN_TRIP_FORM": TERN_TRIP_FORM,
        "TERN_SCHEDULING": TERN_SCHEDULING,
        "TERN_REFERRAL_FORM": TERN_REFERRAL_FORM,
        "EMAIL": EMAIL,
        "PHONE_DISPLAY": PHONE_DISPLAY,
        "PHONE_E164": PHONE_E164,
        "ADVISOR": ADVISOR,
        "BUSINESS_NAME": BUSINESS_NAME,
        "FACEBOOK": FACEBOOK,
        "INSTAGRAM": INSTAGRAM,
        "LINKEDIN": LINKEDIN,
        "POST_LIST": render_post_list(),
        "REVIEW_CARDS": render_review_cards(),
        "NEWS_LIST": render_news_list(NEWS),
        "NEWS_LATEST": render_news_list(NEWS[:NEWS_LATEST_COUNT]),
        **image_tokens(),
    }


TOKEN_RE = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def substitute(text, where):
    table = tokens()

    def repl(m):
        key = m.group(1)
        if key not in table:
            raise SystemExit(f"{where}: unknown token {{{{{key}}}}}")
        return table[key]

    return TOKEN_RE.sub(repl, text)


def strip_comments(html):
    """Drop HTML comments from a page fragment.

    The fragments are commented heavily -- what a section is for, and what was
    removed from it and why. That is worth keeping where the next person edits,
    and worth nothing to a browser: 12KB of it was being served across the site,
    most of it explaining content the visitor cannot see because it was deleted.

    Only fragment bodies go through here. The GENERATED banner that render()
    puts at the top of every file survives, because it is added after this runs
    and it is the one comment with a job in the output: it tells anyone who
    opens the built file not to edit it.
    """
    return re.sub(r"\n?[ \t]*<!--.*?-->[ \t]*", "", html, flags=re.S)


def render(filename, cfg):
    src = PAGES_DIR / filename
    content = substitute(src.read_text(encoding="utf-8").rstrip("\n"), src)
    content = strip_comments(content)

    hero = cfg.get("hero", False)
    nav = nav_block(filename, hero=hero)
    footer = footer_block()
    body_class = "" if hero else ' class="inner-page"'

    doc = DOC.format(head=head_block(cfg), body_class=body_class,
                     nav=nav, content=content, footer=footer,
                     vendor=vendor_scripts(hero))
    return GENERATED_NOTE.format(src=filename) + doc


# =============================================================================
# OUTPUT
# =============================================================================

LEGACY_REDIRECTS = {
    # Old Travefy extensionless URLs.
    "about": "about.html",
    "promise": "how-i-work.html",
    "ourpromise": "how-i-work.html",
    "testimonials": "reviews.html",
    "refer": "refer.html",
    # Pages renamed during this rebuild — these .html paths were live on the
    # staging domain and are linked from the earlier draft.
    "promise.html": "how-i-work.html",
    "testimonials.html": "reviews.html",
    # Travefy served every page at a second, internal address as well as its
    # readable one. tools/archive found ten URLs serving five pages, paired by
    # content checksum. These are the twins: without them, half of what the old
    # site published 404s the moment DNS moves, and a flat list of URLs would
    # never have shown the duplication.
    "get-page/ywtar32qeeycrq2": "index.html",       # twin of /
    "get-page/ywtar32qdq4kzq2": "about.html",       # twin of /about
    "get-page/ywtar32qdq4q2q2": "how-i-work.html",  # twin of /promise
    "get-page/ywtar32qdq4w2q2": "reviews.html",     # twin of /testimonials
    "get-page/ywtar32qdq4x2q2": "refer.html",       # twin of /refer
}

REDIRECT_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Redirecting to {title} — Bora Bora Bound</title>
  <link rel="canonical" href="{site}/{target}" />
  <meta http-equiv="refresh" content="0; url=/{target}" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
</head>
<body>
  <p>This page has moved. <a href="/{target}">Continue to {title}</a>.</p>
  <script>window.location.replace("/{target}");</script>
</body>
</html>
"""


def write_redirects():
    for old, target in LEGACY_REDIRECTS.items():
        # PAGES titles are already HTML-escaped where needed, but the ones built
        # from f-strings are not — escape defensively so a "&" in a page title
        # cannot emit invalid markup in the stub.
        raw = PAGES[target]["title"].split(" | ")[0]
        title = esc(raw.replace("&amp;", "&"))
        # Send homepage redirects to "/" rather than "/index.html": the real
        # homepage declares "/" as its canonical, so redirecting to the longer
        # form lands visitors on a URL that immediately points elsewhere.
        dest = "" if target == "index.html" else target
        html = REDIRECT_TEMPLATE.format(site=SITE_URL, target=dest, title=title)
        if old.endswith(".html"):
            (ROOT / old).write_text(html, encoding="utf-8")
            print(f"  redirect {old} -> /{dest}")
        else:
            d = ROOT / old
            # parents=True: the /get-page/<id> aliases are nested, and the
            # parent directory does not exist until the first one creates it.
            d.mkdir(parents=True, exist_ok=True)
            (d / "index.html").write_text(html, encoding="utf-8")
            print(f"  redirect {old}/ -> /{dest}")


def write_sitemap():
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for cfg in PAGES.values():
        if not cfg.get("sitemap"):
            continue
        priority, freq = cfg["sitemap"]
        lines += ["  <url>", f"    <loc>{SITE_URL}/{cfg['path']}</loc>",
                  f"    <changefreq>{freq}</changefreq>",
                  f"    <priority>{priority}</priority>", "  </url>"]
    lines.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("  sitemap.xml")


def write_robots():
    body = (
        "# Staging site — must not be indexed.\n"
        "# tools/set-domain.sh replaces this with the production robots.txt at cutover.\n"
        "User-agent: *\nDisallow: /\n"
    ) if STAGING else (
        # /pages/ holds the source fragments the build reads, plus the fuller
        # versions parked in pages/_full/. The repo carries a .nojekyll, so
        # Pages publishes every file in it verbatim -- /pages/index.html has
        # always been reachable, and it is a bare fragment: no <head>, so no
        # canonical and no robots meta of its own to say what it is.
        f"User-agent: *\nAllow: /\nDisallow: /pages/\n\n"
        f"Sitemap: {SITE_URL}/sitemap.xml\n"
    )
    (ROOT / "robots.txt").write_text(body, encoding="utf-8")
    print("  robots.txt")


# Pages that carry noindex on purpose, in staging and in production alike.
DELIBERATE_NOINDEX = {"terms.html", "404.html"}


def verify_indexability():
    """Fail the build if the robots meta disagrees with STAGING.

    The staging posture is three locks — CNAME, robots.txt, and a per-page
    noindex — and set-domain.sh flips all three together. The failure that
    matters is asymmetric: shipping staging's `noindex, nofollow` to
    boraborabound.com would drop the site out of search entirely, and nothing
    would surface it until traffic vanished. A cutover checklist is a reminder;
    this is a stop. It reads back what was actually written rather than
    trusting the flag, so an edit to head_block() cannot quietly defeat it.
    """
    wrong = []
    for filename in PAGES:
        html = (ROOT / filename).read_text(encoding="utf-8")
        noindex = 'content="noindex' in html
        if STAGING:
            if not noindex:
                wrong.append(f"{filename}: staging build is missing noindex")
        elif noindex and filename not in DELIBERATE_NOINDEX:
            wrong.append(f"{filename}: PRODUCTION build still carries noindex")
        elif not noindex and filename in DELIBERATE_NOINDEX:
            wrong.append(f"{filename}: expected a deliberate noindex")
    if wrong:
        raise SystemExit(
            "\nrobots meta does not match STAGING=%s:\n  %s\n"
            % (STAGING, "\n  ".join(wrong))
        )
    where = "staging (every page noindex)" if STAGING else \
        "production (only %s noindex)" % ", ".join(sorted(DELIBERATE_NOINDEX))
    print(f"  indexability OK - {where}")


def verify_analytics():
    """Fail the build if the analytics tags disagree with STAGING.

    The same asymmetry as verify_indexability, and the same lack of a visible
    symptom in either direction. A production build with GA4_ID set but no tag
    on the page looks perfect and measures nothing -- the launch it exists to
    measure passes unrecorded. A staging build that does carry the tag quietly
    writes test traffic into the live property.

    Reads back what was written rather than trusting the flag, so an edit to
    analytics_head() cannot defeat it.
    """
    # Match the tag that does the sending, not the bare ID. An ID can appear in
    # a comment or a data attribute without a byte being transmitted, and a
    # production page could then satisfy this check while measuring nothing.
    tags = (
        ("GA4", GA4_ID, f"gtag('config', '{GA4_ID}')"),
        ("Meta Pixel", META_PIXEL_ID, f"fbq('init', '{META_PIXEL_ID}')"),
    )
    wrong = []
    for filename in PAGES:
        html = (ROOT / filename).read_text(encoding="utf-8")
        for label, want, marker in tags:
            if not want:
                continue
            present = marker in html
            if STAGING and present:
                wrong.append(f"{filename}: staging build carries the live {label} ID")
            elif not STAGING and not present:
                wrong.append(f"{filename}: PRODUCTION build is missing the {label} tag")
    if wrong:
        raise SystemExit(
            "\nanalytics tags do not match STAGING=%s:\n  %s\n"
            % (STAGING, "\n  ".join(wrong))
        )
    if STAGING:
        print("  analytics OK - staging (no tags; production would send to "
              + (", ".join(x for x in (GA4_ID, META_PIXEL_ID) if x) or "nothing") + ")")
    else:
        live = ", ".join(x for x in (GA4_ID, META_PIXEL_ID) if x)
        print(f"  analytics OK - production ({live or 'no IDs set'})")


def main():
    print("pages:")
    for filename, cfg in PAGES.items():
        target = ROOT / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(filename, cfg), encoding="utf-8")
        print(f"  {filename}")
    print("redirects:")
    write_redirects()
    print("other:")
    write_sitemap()
    write_robots()
    verify_indexability()
    verify_analytics()
    print(f"\nStaging={STAGING}  Site={SITE_URL}")
    # Name only what is actually missing. The old form fired whenever EITHER ID
    # was unset and claimed both tags were inert, so the run that set GA4_ID
    # still printed "analytics IDs not set" over a working GA4 tag.
    missing = [n for n, v in (("GA4_ID", GA4_ID), ("META_PIXEL_ID", META_PIXEL_ID)) if not v]
    if missing:
        print(f"WARNING: {' and '.join(missing)} not set — that tag is absent. "
              "See CONFIG in this file.")


if __name__ == "__main__":
    main()
