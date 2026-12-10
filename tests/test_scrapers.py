from monitor.rbi_scraper import RBIScraper
from monitor.sebi_scraper import SEBIScraper

# Minimal copies of the live page structure (checked 10 Dec 2026).
RBI_INDEX = """<table class="tablebg">
<tr><th>Circular Number</th><th>Date Of Issue</th><th>Department</th><th>Subject</th><th>Meant For</th></tr>
<tr><td><a href="BS_CircularIndexDisplay.aspx?Id=13777">RBI/2026-2027/324</a></td><td>04.12.2026</td>
<td>Department of Regulation</td><td>Penal Interest on shortfall</td><td>All banks</td></tr>
</table>"""

RBI_TEXT = """<tr class="tablecontent2"><td><table class="td"><tr><td>
<p>RBI/2026-27/324</p><p>2. The Bank Rate is revised<br>from 5.75 per cent to 6.25 per cent.</p>
</td></tr></table></td></tr>"""

SEBI_INDEX = """<table><tr><th>Date</th><th>Title</th></tr>
<tr><td>Dec 03, 2026</td><td><a href="https://www.sebi.gov.in/legal/circulars/dec-2026/x_1.html" title="Review of X">Review of X</a></td></tr>
<tr><td>Dec 09, 2026</td><td><a href="https://www.sebi.gov.in/sebi_data/commondocs/dec-2026/y.pdf">Y</a></td></tr>
<tr><td></td><td><a href="javascript: showCircularArchive();">Archive</a></td></tr>
</table>"""


def test_rbi_index_columns():
    items = RBIScraper().parse_index(RBI_INDEX)
    assert len(items) == 1
    it = items[0]
    assert it["circular_number"] == "RBI/2026-2027/324"
    assert it["release_date"] == "04.12.2026"
    assert it["title"] == "Penal Interest on shortfall"
    assert it["detail_url"] == "https://rbi.org.in/Scripts/BS_CircularIndexDisplay.aspx?Id=13777"


def test_rbi_text_url_and_parse():
    s = RBIScraper()
    item = s.parse_index(RBI_INDEX)[0]
    assert s.text_url(item) == "https://rbi.org.in/Scripts/NotificationUser.aspx?Id=13777&Mode=0"
    text = s.parse_text(RBI_TEXT)
    assert text.splitlines() == ["RBI/2026-27/324", "2. The Bank Rate is revised",
                                 "from 5.75 per cent to 6.25 per cent."]


def test_rbi_pdf_link_ignores_banner_pdfs():
    html = ('<a href="https://rbidocs.rbi.org.in/rdocs/content/pdfs/Banner.pdf">x</a>'
            '<a href="https://rbidocs.rbi.org.in/rdocs/Notification/PDFs/NT324ABC.PDF">y</a>')
    assert RBIScraper().find_pdf_link(html).endswith("NT324ABC.PDF")


def test_sebi_index_two_columns():
    items = SEBIScraper().parse_index(SEBI_INDEX)
    assert [i["title"] for i in items] == ["Review of X", "Y"]
    assert items[0]["pdf_url"] is None and items[1]["pdf_url"].endswith("y.pdf")


def test_sebi_pdf_link():
    html = "<iframe src='../../../web/?file=https://www.sebi.gov.in/sebi_data/attachdocs/nov-2026/123.pdf'>"
    assert SEBIScraper().find_pdf_link(html) == "https://www.sebi.gov.in/sebi_data/attachdocs/nov-2026/123.pdf"
