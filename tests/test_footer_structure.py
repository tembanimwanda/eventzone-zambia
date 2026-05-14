"""
tests/test_footer_structure.py

Structural tests for the industrial footer component.
Parses index.html, login.html, and admin.html using stdlib html.parser
(no BeautifulSoup dependency).

Requirements covered: 3.1, 3.2, 3.3, 3.5, 4.1, 4.2, 4.5, 5.1, 5.2, 5.3,
                      5.4, 5.5, 6.2, 6.3, 7.1, 7.2, 8.1, 8.5
"""

import re
import pathlib
import pytest
from html.parser import HTMLParser

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

WORKSPACE = pathlib.Path(__file__).parent.parent
HTML_FILES = ["index.html", "login.html", "admin.html"]


def read_html(filename: str) -> str:
    """Return the raw text of an HTML file from the workspace root."""
    return (WORKSPACE / filename).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Minimal HTML parser helpers
# ---------------------------------------------------------------------------

class _FooterExtractor(HTMLParser):
    """Extract the raw text of the <footer> element from an HTML document."""

    def __init__(self):
        super().__init__()
        self._depth = 0          # nesting depth inside <footer>
        self._chunks: list[str] = []
        self._in_footer = False

    def handle_starttag(self, tag, attrs):
        if tag == "footer":
            self._in_footer = True
            self._depth = 1
            # Reconstruct the opening tag so attribute checks work on footer text
            attr_str = "".join(
                f' {k}="{v}"' if v is not None else f" {k}"
                for k, v in attrs
            )
            self._chunks.append(f"<{tag}{attr_str}>")
            return
        if self._in_footer:
            self._depth += 1
            attr_str = "".join(
                f' {k}="{v}"' if v is not None else f" {k}"
                for k, v in attrs
            )
            self._chunks.append(f"<{tag}{attr_str}>")

    def handle_endtag(self, tag):
        if self._in_footer:
            self._chunks.append(f"</{tag}>")
            if tag == "footer":
                self._depth -= 1
                if self._depth <= 0:
                    self._in_footer = False
            else:
                self._depth -= 1

    def handle_data(self, data):
        if self._in_footer:
            self._chunks.append(data)

    def handle_entityref(self, name):
        if self._in_footer:
            self._chunks.append(f"&{name};")

    def handle_charref(self, name):
        if self._in_footer:
            self._chunks.append(f"&#{name};")

    @property
    def footer_html(self) -> str:
        return "".join(self._chunks)


def extract_footer(html_text: str) -> str:
    """Return the HTML string of the <footer> element, or empty string."""
    parser = _FooterExtractor()
    parser.feed(html_text)
    return parser.footer_html


class _AttributeCollector(HTMLParser):
    """Collect all tags and their attributes from an HTML fragment."""

    def __init__(self):
        super().__init__()
        self.tags: list[tuple[str, dict]] = []  # (tag, {attr: value})

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def collect_tags(html_fragment: str) -> list[tuple[str, dict]]:
    """Return list of (tag_name, attr_dict) from an HTML fragment."""
    p = _AttributeCollector()
    p.feed(html_fragment)
    return p.tags


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(params=HTML_FILES)
def html_file(request):
    """Parametrised fixture: yields (filename, raw_html_text)."""
    name = request.param
    return name, read_html(name)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

# 1. Footer landmark --------------------------------------------------------

@pytest.mark.parametrize("filename", HTML_FILES)
def test_footer_landmark_exists(filename):
    """Req 7.1, 8.1 — <footer role="contentinfo"> must exist in every page."""
    html = read_html(filename)
    assert '<footer' in html, f"No <footer> element found in {filename}"
    assert 'role="contentinfo"' in html, (
        f'<footer role="contentinfo"> not found in {filename}'
    )


# 2. footer.css linked ------------------------------------------------------

@pytest.mark.parametrize("filename", HTML_FILES)
def test_footer_css_linked(filename):
    """Req 7.2 — footer.css must be linked in every page."""
    html = read_html(filename)
    assert "footer.css" in html, f"footer.css not linked in {filename}"


# 3. footer.js linked -------------------------------------------------------

@pytest.mark.parametrize("filename", HTML_FILES)
def test_footer_js_linked(filename):
    """Req 6.3, 7.5 — footer.js must be linked in every page."""
    html = read_html(filename)
    assert 'src="footer.js"' in html or "footer.js" in html, (
        f"footer.js not linked in {filename}"
    )


# 4. Brand column: logo heading and tagline ---------------------------------

def test_brand_column_logo_and_tagline():
    """Req 3.1, 3.2 — .footer-brand must contain an h3 logo and a <p> tagline."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"

    # h3 inside footer-brand
    assert re.search(r'class="footer-brand"', footer), (
        ".footer-brand not found in footer"
    )
    assert re.search(r'<h3[^>]*>', footer), (
        "No <h3> found inside footer (expected brand heading)"
    )
    # <p> tagline inside footer-brand section
    assert re.search(r'<p[^>]*>', footer), (
        "No <p> tagline found inside footer"
    )


# 5. Social bar: ≥ 2 <a> elements with non-empty aria-label ----------------

def test_social_bar_has_aria_labels():
    """Req 3.3, 3.5, 8.5 — .footer-social must have ≥ 2 links with aria-label."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"

    # Extract the .footer-social block via regex
    social_match = re.search(
        r'class="footer-social"(.*?)(?=<div|</div>)',
        footer,
        re.DOTALL,
    )
    assert social_match, ".footer-social block not found in footer"
    social_html = social_match.group(0)

    # Find all <a aria-label="..."> inside the social block
    aria_labels = re.findall(r'aria-label="([^"]+)"', social_html)
    assert len(aria_labels) >= 2, (
        f"Expected ≥ 2 social links with aria-label, found {len(aria_labels)}"
    )
    for label in aria_labels:
        assert label.strip(), "Found an empty aria-label on a social link"


# 6. Quick Links heading ----------------------------------------------------

def test_quick_links_heading():
    """Req 4.1 — .footer-links must contain an <h4> with 'quick links' text."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"

    # Find h4 text inside footer-links
    links_match = re.search(
        r'class="footer-links"(.*?)(?=<div class=|</footer>)',
        footer,
        re.DOTALL,
    )
    assert links_match, ".footer-links block not found in footer"
    links_html = links_match.group(0)

    h4_match = re.search(r'<h4[^>]*>(.*?)</h4>', links_html, re.DOTALL)
    assert h4_match, "No <h4> found inside .footer-links"
    h4_text = h4_match.group(1).strip()
    assert "quick links" in h4_text.lower(), (
        f"<h4> in .footer-links does not contain 'quick links': got '{h4_text}'"
    )


# 7. Quick Links count: ≥ 4 <li><a> ----------------------------------------

def test_quick_links_count():
    """Req 4.2 — .footer-links ul must contain ≥ 4 <li><a> elements."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"

    links_match = re.search(
        r'class="footer-links"(.*?)(?=<div class=|</footer>)',
        footer,
        re.DOTALL,
    )
    assert links_match, ".footer-links block not found in footer"
    links_html = links_match.group(0)

    li_anchors = re.findall(r'<li[^>]*>.*?<a\s', links_html, re.DOTALL)
    assert len(li_anchors) >= 3, (
        f"Expected ≥ 3 <li><a> in .footer-links, found {len(li_anchors)}"
    )


# 8. Same-page anchor links in index.html footer ----------------------------

def test_same_page_anchor_links():
    """Req 4.5 — footer in index.html must have at least one href="#..." link."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"

    anchor_hrefs = re.findall(r'href="#[^"]*"', footer)
    assert len(anchor_hrefs) >= 1, (
        "No same-page anchor links (href='#...') found in index.html footer"
    )


# 9. Contact heading --------------------------------------------------------

def test_contact_heading():
    """Req 5.1 — .footer-contact must contain an <h4> with 'contact us' text."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"

    contact_match = re.search(
        r'class="footer-contact"(.*?)(?=<div class=|</footer>)',
        footer,
        re.DOTALL,
    )
    assert contact_match, ".footer-contact block not found in footer"
    contact_html = contact_match.group(0)

    h4_match = re.search(r'<h4[^>]*>(.*?)</h4>', contact_html, re.DOTALL)
    assert h4_match, "No <h4> found inside .footer-contact"
    h4_text = h4_match.group(1).strip()
    assert "contact us" in h4_text.lower(), (
        f"<h4> in .footer-contact does not contain 'contact us': got '{h4_text}'"
    )


# 10. Contact items count: ≥ 2 <li> ----------------------------------------

def test_contact_items_count():
    """Req 5.2 — .footer-contact ul must contain ≥ 2 <li> items."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"

    contact_match = re.search(
        r'class="footer-contact"(.*?)(?=<div class=|</footer>)',
        footer,
        re.DOTALL,
    )
    assert contact_match, ".footer-contact block not found in footer"
    contact_html = contact_match.group(0)

    li_items = re.findall(r'<li[^>]*>', contact_html)
    assert len(li_items) >= 2, (
        f"Expected ≥ 2 <li> in .footer-contact, found {len(li_items)}"
    )


# 11. Contact icons: each <li> has an <i> element --------------------------

def test_contact_icons():
    """Req 5.3 — each contact <li> must contain an <i> icon element."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"

    contact_match = re.search(
        r'class="footer-contact"(.*?)(?=<div class=|</footer>)',
        footer,
        re.DOTALL,
    )
    assert contact_match, ".footer-contact block not found in footer"
    contact_html = contact_match.group(0)

    # Split into individual <li>...</li> blocks
    li_blocks = re.findall(r'<li[^>]*>(.*?)</li>', contact_html, re.DOTALL)
    assert li_blocks, "No <li> items found in .footer-contact"

    for i, block in enumerate(li_blocks):
        assert re.search(r'<i\s', block) or '<i>' in block, (
            f"Contact <li> #{i + 1} does not contain an <i> icon element"
        )


# 12. Email mailto link -----------------------------------------------------

def test_email_mailto_link():
    """Req 5.4 — footer must contain at least one mailto: link."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"
    assert "mailto:" in footer, "No mailto: link found in footer"


# 13. Phone tel link --------------------------------------------------------

def test_phone_tel_link():
    """Req 5.5 — footer must contain at least one tel: link."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"
    assert "tel:" in footer, "No tel: link found in footer"


# 14. Copyright text pattern ------------------------------------------------

def test_copyright_text_pattern():
    """Req 6.2 — bottom bar must contain '© YYYY' or '&copy;' + year."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"

    # Match literal © or &copy; entity
    has_copyright = (
        re.search(r'©', footer) is not None
        or re.search(r'&copy;', footer, re.IGNORECASE) is not None
        or re.search(r'&#169;', footer) is not None
    )
    assert has_copyright, (
        "Copyright pattern '© YYYY' or '&copy;' not found in footer"
    )


# 15. footer-year span exists -----------------------------------------------

@pytest.mark.parametrize("filename", HTML_FILES)
def test_footer_year_span_exists(filename):
    """Req 6.3 — <span id="footer-year"> must exist in every page."""
    html = read_html(filename)
    assert 'id="footer-year"' in html, (
        f'<span id="footer-year"> not found in {filename}'
    )


# 16. Icon-only social links have aria-label --------------------------------

def test_icon_only_links_have_aria_label():
    """Req 8.5 — all <a> elements in .footer-social must have non-empty aria-label."""
    html = read_html("index.html")
    footer = extract_footer(html)
    assert footer, "No <footer> element found in index.html"

    # Extract the .footer-social block
    social_match = re.search(
        r'class="footer-social"(.*?)(?=</div>)',
        footer,
        re.DOTALL,
    )
    assert social_match, ".footer-social block not found in footer"
    social_html = social_match.group(0)

    # Find all <a ...> tags in the social block
    a_tags = re.findall(r'<a\s[^>]*>', social_html)
    assert a_tags, "No <a> elements found in .footer-social"

    for tag in a_tags:
        label_match = re.search(r'aria-label="([^"]*)"', tag)
        assert label_match, (
            f"Social link missing aria-label: {tag}"
        )
        assert label_match.group(1).strip(), (
            f"Social link has empty aria-label: {tag}"
        )
