"""Tests for the whosampled library.

Tests use both saved HTML fixtures and live requests (marked with @pytest.mark.live).
Run live tests with: pytest -m live
"""

import os
import pytest
from unittest.mock import patch, MagicMock

from whosampled import WhoSampledClient
from whosampled.models import Track, Sample, TrackDetail, SearchResult, ArtistDetail
from whosampled.exceptions import (
    TrackNotFoundError,
    ArtistNotFoundError,
    RateLimitError,
    WhoSampledError,
)
from whosampled.parser import (
    parse_search_results,
    parse_track_detail,
    parse_sample_list_page,
    parse_artist_page,
)


# ============================================================
# Fixtures: saved HTML snippets matching real WhoSampled pages
# ============================================================

SEARCH_HTML = """<!DOCTYPE html>
<html><head><title>Search Results</title></head><body>
<div class="search">
    <div class="sectionHeader"><h1>Search Results for "Kanye West Bound 2"</h1></div>
    <div class="sectionHeader"><h2>Top hit</h2></div>
    <div class="topHit">
        <a href="/Kanye-West/Bound-2/"><img alt="Kanye West feat. Charlie Wilson's Bound 2"></a>
        <a href="/Kanye-West/Bound-2/">Bound 2</a>
        by <a href="/Kanye-West/">Kanye West</a>
        feat. <a href="/Charlie-Wilson/">Charlie Wilson</a>
    </div>
    <div class="sectionHeader"><h2>Tracks</h2></div>
    <ul class="list bordered-list">
        <li>
            <a href="/Kanye-West/Bound-2-Unreleased-Version/"><img></a>
            <a href="/Kanye-West/Bound-2-Unreleased-Version/">Bound 2 (Unreleased Version)</a>
            by <a href="/Kanye-West/">Kanye West</a>
            feat. <a href="/John-Legend/">John Legend</a>
            and <a href="/Charlie-Wilson/">Charlie Wilson</a>
            (2022)
        </li>
    </ul>
    <div class="sectionHeader"><h2>Connections</h2></div>
    <ul class="list bordered-list">
        <li>
            <a href="/sample/211335/"><img></a>
            <a href="/sample/211335/">Kanye West feat. Charlie Wilson's Bound 2 sample of Ponderosa Twins Plus One's Bound</a>
        </li>
        <li>
            <a href="/sample/211336/"><img></a>
            <a href="/sample/211336/">Kanye West feat. Charlie Wilson's Bound 2 sample of Brenda Lee's Sweet Nothin's</a>
        </li>
    </ul>
</div>
</body></html>"""


TRACK_DETAIL_HTML = """<!DOCTYPE html>
<html><head><title>Bound 2 by Kanye West</title></head><body>
<article>
    <nav class="trackBreadcrumb"><ul>
        <li><a href="/Kanye-West/">Kanye West</a> &gt;</li>
        <li>Bound 2</li>
    </ul></nav>
    <div class="trackImage">
        <img src="/static/images/media/track_images_100/mr60124.jpg" alt="Bound 2">
    </div>
    <div class="trackInfo">
        <h1>Bound 2
            <meta itemprop="name" content="Bound 2">
            <div class="trackArtistNames" itemprop="byArtist">
                by <a href="/Kanye-West/">Kanye West</a> feat. <a href="/Charlie-Wilson/">Charlie Wilson</a>
            </div>
        </h1>
        <div>
            <a href="/album/Yeezus/">Yeezus</a>
            <div>Def Jam <a href="/year/2013/">2013</a></div>
            <div>Producers:
                <a href="/Kanye-West/">Kanye West</a>,
                <a href="/Che-Pope/">Ché Pope</a>,
                <a href="/No-I.D./">No I.D.</a>,
                <a href="/Mike-Dean/">Mike Dean</a>
            </div>
        </div>
    </div>
    <div class="track-meta">
        <div class="track-meta__el1">
            <span>Main genre</span>: <a href="/genre/Hip-Hop/"><span itemprop="genre">Hip-Hop / Rap / R&amp;B</span></a>
        </div>
        <div class="track-meta__el1">
            <span>Tags</span>: <span itemprop="keywords">
                <a href="/song-tag/Hip-Hop/">Hip-Hop</a>,
                <a href="/song-tag/Single/">Single</a>
            </span>
        </div>
    </div>
    <h2>Song Connections</h2>
    <div class="subsection">
        <div class="sectionHeader"><h3>Contains samples of 4 songs</h3></div>
        <table class="table tdata"><tbody>
            <tr>
                <td class="tdata__td1"><a href="/sample/211335/"><img src="/img1.jpg" alt="Ponderosa Twins Plus One's Bound"></a></td>
                <td class="tdata__td2"><a class="trackName" href="/sample/211335/">Bound</a></td>
                <td class="tdata__td3"><a href="/Ponderosa-Twins-Plus-One/">Ponderosa Twins Plus One</a></td>
                <td class="tdata__td3">1971</td>
                <td class="tdata__td3"><span class="tdata__badge">Multiple Elements</span></td>
            </tr>
            <tr>
                <td class="tdata__td1"><a href="/sample/211336/"><img src="/img2.jpg" alt="Brenda Lee's Sweet Nothin's"></a></td>
                <td class="tdata__td2"><a class="trackName" href="/sample/211336/">Sweet Nothin's</a></td>
                <td class="tdata__td3"><a href="/Brenda-Lee/">Brenda Lee</a></td>
                <td class="tdata__td3">1959</td>
                <td class="tdata__td3"><span class="tdata__badge">Vocals / Lyrics</span></td>
            </tr>
            <tr>
                <td class="tdata__td1"><a href="/sample/211337/"><img src="/img3.jpg" alt="Wee's Aeroplane (Reprise)"></a></td>
                <td class="tdata__td2"><a class="trackName" href="/sample/211337/">Aeroplane (Reprise)</a></td>
                <td class="tdata__td3"><a href="/Wee/">Wee</a></td>
                <td class="tdata__td3">1977</td>
                <td class="tdata__td3"><span class="tdata__badge">Multiple Elements</span></td>
            </tr>
        </tbody></table>
    </div>
    <div class="subsection">
        <div class="sectionHeader"><h3>Sampled in 33 songs</h3></div>
        <table class="table tdata"><tbody>
            <tr>
                <td class="tdata__td1"><a href="/sample/211400/"><img src="/img4.jpg" alt="Sigma's Nobody to Love"></a></td>
                <td class="tdata__td2"><a class="trackName" href="/sample/211400/">Nobody to Love</a></td>
                <td class="tdata__td3"><a href="/Sigma/">Sigma</a></td>
                <td class="tdata__td3">2014</td>
                <td class="tdata__td3"><span class="tdata__badge">Multiple Elements</span></td>
            </tr>
            <tr>
                <td class="tdata__td1"><a href="/sample/211401/"><img src="/img5.jpg" alt="Lee Bannon's Bound 3"></a></td>
                <td class="tdata__td2"><a class="trackName" href="/sample/211401/">Bound 3</a></td>
                <td class="tdata__td3"><a href="/Lee-Bannon/">Lee Bannon</a></td>
                <td class="tdata__td3">2013</td>
                <td class="tdata__td3"><span class="tdata__badge">Multiple Elements</span></td>
            </tr>
        </tbody></table>
    </div>
    <div class="subsection">
        <div class="sectionHeader"><h3>Covered in 1 song</h3></div>
        <table class="table tdata"><tbody>
            <tr>
                <td class="tdata__td1"><a href="/sample/211500/"><img src="/img6.jpg" alt="Justice Der's Bound 2"></a></td>
                <td class="tdata__td2"><a class="trackName" href="/sample/211500/">Bound 2</a></td>
                <td class="tdata__td3"><a href="/Justice-Der/">Justice Der</a></td>
                <td class="tdata__td3">2022</td>
                <td class="tdata__td3"><span class="tdata__badge">Hip-Hop / Rap / R&amp;B</span></td>
            </tr>
        </tbody></table>
    </div>
</article>
</body></html>"""


SAMPLES_PAGE_HTML = """<!DOCTYPE html>
<html><head><title>Songs Sampled in Bound 2</title></head><body>
<article>
    <h1>Songs Sampled in Bound 2 by Kanye West feat. Charlie Wilson</h1>
    <div class="subsection">
        <div class="sectionHeader"><h2>Contains samples of 4 songs</h2></div>
        <table class="table tdata">
            <thead><tr>
                <th></th><th>Song</th><th>Artist</th><th>Year</th><th>Part Sampled</th>
            </tr></thead>
            <tbody>
                <tr>
                    <td class="tdata__td1"><a href="/sample/211335/"><img src="/img1.jpg" alt="Ponderosa Twins Plus One's Bound"></a></td>
                    <td class="tdata__td2"><a class="trackName" href="/sample/211335/">Bound</a></td>
                    <td class="tdata__td3"><a href="/Ponderosa-Twins-Plus-One/">Ponderosa Twins Plus One</a></td>
                    <td class="tdata__td3">1971</td>
                    <td class="tdata__td3"><span class="tdata__badge">Multiple Elements</span></td>
                </tr>
                <tr>
                    <td class="tdata__td1"><a href="/sample/211336/"><img src="/img2.jpg" alt="Brenda Lee's Sweet Nothin's"></a></td>
                    <td class="tdata__td2"><a class="trackName" href="/sample/211336/">Sweet Nothin's</a></td>
                    <td class="tdata__td3"><a href="/Brenda-Lee/">Brenda Lee</a></td>
                    <td class="tdata__td3">1959</td>
                    <td class="tdata__td3"><span class="tdata__badge">Vocals / Lyrics</span></td>
                </tr>
                <tr>
                    <td class="tdata__td1"><a href="/sample/211337/"><img src="/img3.jpg" alt="Wee's Aeroplane (Reprise)"></a></td>
                    <td class="tdata__td2"><a class="trackName" href="/sample/211337/">Aeroplane (Reprise)</a></td>
                    <td class="tdata__td3"><a href="/Wee/">Wee</a></td>
                    <td class="tdata__td3">1977</td>
                    <td class="tdata__td3"><span class="tdata__badge">Multiple Elements</span></td>
                </tr>
                <tr>
                    <td class="tdata__td1"><a href="/sample/211338/"><img src="/img4.jpg" alt="Martin - Jerome's in the House"></a></td>
                    <td class="tdata__td2"><a class="trackName" href="/sample/211338/">Jerome's in the House, Watch Your Mouth</a></td>
                    <td class="tdata__td3"><a href="/Martin-TV-show/">Martin (TV show)</a></td>
                    <td class="tdata__td3">1994</td>
                    <td class="tdata__td3"><span class="tdata__badge">Dialogue</span></td>
                </tr>
            </tbody>
        </table>
    </div>
</article>
</body></html>"""


ARTIST_HTML = """<!DOCTYPE html>
<html><head><title>Kanye West - WhoSampled</title></head><body>
<article>
    <div>
        <img alt="Kanye West" src="/static/images/artist/kanye.jpg">
    </div>
    <h1>Kanye West</h1>
    <div>
        <div>Real Name: <h2>Ye</h2></div>
        <div>Aliases: <h2>Yeezy, Yeezus</h2></div>
        <div>In Groups: <h2>¥$, Sunday Service Choir, Kids See Ghosts</h2></div>
        <div>Past Groups: <h2>Child Rebel Soldier</h2></div>
    </div>
    <div class="sectionHeader">3941 samples, 406 covers, 244 remixes</div>
    <div>
        <section>
            <a href="/Kanye-West/Bound-2/"><img alt="Bound 2"></a>
            <h3><a href="/Kanye-West/Bound-2/">Bound 2</a> (2013) by <strong>Kanye West</strong> feat. <a href="/Charlie-Wilson/">Charlie Wilson</a></h3>
        </section>
        <section>
            <a href="/Jay-Z/Kanye-West/Ni-as-in-Paris/"><img alt="Ni**as in Paris"></a>
            <h3><a href="/Jay-Z/Kanye-West/Ni-as-in-Paris/">Ni**as in Paris</a> (2011) by <a href="/Jay-Z/">Jay-Z</a> and <strong>Kanye West</strong></h3>
        </section>
    </div>
</article>
</body></html>"""


# ============================================================
# Parser Tests
# ============================================================

class TestSearchParsing:
    def test_top_hit_parsed(self):
        result = parse_search_results(SEARCH_HTML)
        assert result.top_hit is not None
        assert result.top_hit.title == "Bound 2"
        assert result.top_hit.artist == "Kanye West"
        assert "Charlie Wilson" in result.top_hit.featured_artists

    def test_tracks_parsed(self):
        result = parse_search_results(SEARCH_HTML)
        assert len(result.tracks) >= 1
        track = result.tracks[0]
        assert "Bound 2" in track.title
        assert track.year == "2022"

    def test_connections_parsed(self):
        result = parse_search_results(SEARCH_HTML)
        assert len(result.connections) >= 2
        assert "Bound 2" in result.connections[0]

    def test_empty_html(self):
        result = parse_search_results("<html><body></body></html>")
        assert result.top_hit is None
        assert len(result.tracks) == 0
        assert len(result.connections) == 0


class TestTrackDetailParsing:
    def test_title_and_artist(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML, track_url="/Kanye-West/Bound-2/")
        assert detail.track.title == "Bound 2"
        assert detail.track.artist == "Kanye West"
        assert "Charlie Wilson" in detail.track.featured_artists

    def test_year(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML)
        assert detail.track.year == "2013"

    def test_album(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML)
        assert detail.track.album == "Yeezus"

    def test_genre(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML)
        assert "Hip-Hop" in detail.track.genre

    def test_tags(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML)
        assert "Hip-Hop" in detail.track.tags
        assert "Single" in detail.track.tags

    def test_producers(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML)
        assert "Kanye West" in detail.track.producers
        assert "Mike Dean" in detail.track.producers

    def test_samples_parsed(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML)
        assert len(detail.samples) == 3
        assert detail.samples[0].track_title == "Bound"
        assert detail.samples[0].artist == "Ponderosa Twins Plus One"
        assert detail.samples[0].year == "1971"
        assert detail.samples[0].sample_type == "Multiple Elements"

    def test_sampled_in_parsed(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML)
        assert len(detail.sampled_in) == 2
        assert detail.sampled_in[0].track_title == "Nobody to Love"
        assert detail.sampled_in[0].artist == "Sigma"

    def test_covers_parsed(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML)
        assert len(detail.covers) == 1
        assert detail.covers[0].track_title == "Bound 2"
        assert detail.covers[0].artist == "Justice Der"

    def test_sample_count_from_header(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML)
        assert detail.track.contains_samples_count == 4
        assert detail.track.sampled_in_count == 33
        assert detail.track.covered_in_count == 1

    def test_track_url_and_full_url(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML, track_url="/Kanye-West/Bound-2/")
        assert detail.track.track_url == "/Kanye-West/Bound-2/"
        assert detail.track.url == "https://www.whosampled.com/Kanye-West/Bound-2/"

    def test_sample_urls_are_absolute(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML)
        assert detail.samples[0].url.startswith("https://www.whosampled.com/sample/")

    def test_image_url(self):
        detail = parse_track_detail(TRACK_DETAIL_HTML)
        assert detail.track.image_url is not None
        assert "track_images" in detail.track.image_url


class TestSampleListPageParsing:
    def test_full_sample_list(self):
        samples = parse_sample_list_page(SAMPLES_PAGE_HTML)
        assert len(samples) == 4
        assert samples[0].track_title == "Bound"
        assert samples[3].track_title == "Jerome's in the House, Watch Your Mouth"
        assert samples[3].sample_type == "Dialogue"

    def test_empty_page(self):
        samples = parse_sample_list_page("<html><body></body></html>")
        assert len(samples) == 0


class TestArtistParsing:
    def test_name(self):
        artist = parse_artist_page(ARTIST_HTML, artist_url="/Kanye-West/")
        assert artist.name == "Kanye West"

    def test_real_name(self):
        artist = parse_artist_page(ARTIST_HTML)
        assert artist.real_name == "Ye"

    def test_aliases(self):
        artist = parse_artist_page(ARTIST_HTML)
        assert "Yeezy" in artist.aliases
        assert "Yeezus" in artist.aliases

    def test_groups(self):
        artist = parse_artist_page(ARTIST_HTML)
        assert any("Sunday Service" in g for g in artist.groups)

    def test_total_counts(self):
        artist = parse_artist_page(ARTIST_HTML)
        assert artist.total_samples == 3941
        assert artist.total_covers == 406
        assert artist.total_remixes == 244

    def test_tracks(self):
        artist = parse_artist_page(ARTIST_HTML)
        assert len(artist.tracks) >= 2
        assert any(t.title == "Bound 2" for t in artist.tracks)


# ============================================================
# Client Tests (mocked)
# ============================================================

class TestSlugify:
    def test_basic(self):
        assert WhoSampledClient._slugify("Kanye West") == "Kanye-West"

    def test_apostrophe(self):
        assert WhoSampledClient._slugify("Ol' Dirty Bastard") == "Ol-Dirty-Bastard"

    def test_special_chars(self):
        assert WhoSampledClient._slugify("Wu-Tang Clan") == "Wu-Tang-Clan"

    def test_multiple_spaces(self):
        assert WhoSampledClient._slugify("A  Tribe  Called  Quest") == "A-Tribe-Called-Quest"

    def test_quotes(self):
        assert WhoSampledClient._slugify('"Doo" Wop') == "Doo-Wop"


class TestClientWithMock:
    @patch("whosampled.client.cloudscraper")
    def test_search(self, mock_cloudscraper):
        mock_session = MagicMock()
        mock_cloudscraper.create_scraper.return_value = mock_session
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = SEARCH_HTML
        mock_session.get.return_value = mock_response
        mock_session.headers = {}

        client = WhoSampledClient(delay=0)
        result = client.search("Kanye West Bound 2")
        assert result.top_hit is not None
        assert result.top_hit.title == "Bound 2"
        client.close()

    @patch("whosampled.client.cloudscraper")
    def test_get_track_detail(self, mock_cloudscraper):
        mock_session = MagicMock()
        mock_cloudscraper.create_scraper.return_value = mock_session
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = TRACK_DETAIL_HTML
        mock_session.get.return_value = mock_response
        mock_session.headers = {}

        client = WhoSampledClient(delay=0)
        detail = client.get_track_detail("Kanye West", "Bound 2")
        assert detail.track.title == "Bound 2"
        assert len(detail.samples) == 3
        client.close()

    @patch("whosampled.client.cloudscraper")
    def test_track_not_found(self, mock_cloudscraper):
        mock_session = MagicMock()
        mock_cloudscraper.create_scraper.return_value = mock_session
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_session.get.return_value = mock_response
        mock_session.headers = {}

        client = WhoSampledClient(delay=0)
        with pytest.raises(TrackNotFoundError):
            client.get_track_detail("Unknown", "Nonexistent")
        client.close()

    @patch("whosampled.client.cloudscraper")
    def test_get_all_samples(self, mock_cloudscraper):
        mock_session = MagicMock()
        mock_cloudscraper.create_scraper.return_value = mock_session
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = SAMPLES_PAGE_HTML
        mock_session.get.return_value = mock_response
        mock_session.headers = {}

        client = WhoSampledClient(delay=0)
        samples = client.get_all_samples("Kanye West", "Bound 2")
        assert len(samples) == 4
        client.close()

    @patch("whosampled.client.cloudscraper")
    def test_get_all_covers(self, mock_cloudscraper):
        """get_all_covers now uses get_track_detail internally."""
        mock_session = MagicMock()
        mock_cloudscraper.create_scraper.return_value = mock_session
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = TRACK_DETAIL_HTML
        mock_session.get.return_value = mock_response
        mock_session.headers = {}

        client = WhoSampledClient(delay=0)
        covers = client.get_all_covers("Kanye West", "Bound 2")
        assert len(covers) == 1
        assert covers[0].track_title == "Bound 2"
        assert covers[0].artist == "Justice Der"
        client.close()

    @patch("whosampled.client.cloudscraper")
    def test_rate_limit_handling(self, mock_cloudscraper):
        """429 should be retried; after max_retries it raises."""
        mock_session = MagicMock()
        mock_cloudscraper.create_scraper.return_value = mock_session
        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_response.headers = {"Retry-After": "0"}
        mock_session.get.return_value = mock_response
        mock_session.headers = {}

        client = WhoSampledClient(delay=0, max_retries=2)
        with pytest.raises((RateLimitError, WhoSampledError)):
            client.search("test")
        client.close()

    @patch("whosampled.client.cloudscraper")
    def test_403_retry(self, mock_cloudscraper):
        """403 should trigger scraper session refresh and retry."""
        mock_session = MagicMock()
        mock_cloudscraper.create_scraper.return_value = mock_session
        # First call returns 403, second returns 200
        resp_403 = MagicMock()
        resp_403.status_code = 403
        resp_200 = MagicMock()
        resp_200.status_code = 200
        resp_200.text = SEARCH_HTML
        mock_session.get.side_effect = [resp_403, resp_200]
        mock_session.headers = {}

        client = WhoSampledClient(delay=0, max_retries=3)
        result = client.search("Kanye West Bound 2")
        assert result.top_hit is not None
        client.close()

    @patch("whosampled.client.cloudscraper")
    def test_context_manager(self, mock_cloudscraper):
        mock_session = MagicMock()
        mock_cloudscraper.create_scraper.return_value = mock_session
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = TRACK_DETAIL_HTML
        mock_session.get.return_value = mock_response
        mock_session.headers = {}

        with WhoSampledClient(delay=0) as client:
            detail = client.get_track_detail("Kanye West", "Bound 2")
            assert detail.track.title == "Bound 2"


# ============================================================
# Model Tests
# ============================================================

class TestModels:
    def test_track_full_title(self):
        track = Track(title="Bound 2", artist="Kanye West", featured_artists=["Charlie Wilson"])
        assert track.full_title == "Bound 2 by Kanye West feat. Charlie Wilson"

    def test_track_full_title_no_featured(self):
        track = Track(title="C.R.E.A.M.", artist="Wu-Tang Clan")
        assert track.full_title == "C.R.E.A.M. by Wu-Tang Clan"

    def test_sample_str(self):
        sample = Sample(track_title="Bound", artist="Ponderosa Twins Plus One", year="1971", sample_type="Multiple Elements")
        s = str(sample)
        assert "Bound" in s
        assert "1971" in s
        assert "Multiple Elements" in s

    def test_make_absolute_url(self):
        from whosampled.models import make_absolute_url
        assert make_absolute_url("/Kanye-West/") == "https://www.whosampled.com/Kanye-West/"
        assert make_absolute_url("https://www.whosampled.com/test/") == "https://www.whosampled.com/test/"
        assert make_absolute_url("") == ""


# ============================================================
# Live Tests (require network access — skip by default)
# ============================================================

@pytest.mark.live
class TestLiveAPI:
    """Live tests that actually hit WhoSampled.

    Run with: pytest -m live
    """

    def test_live_search(self):
        client = WhoSampledClient(delay=2)
        result = client.search("Kanye West Bound 2")
        assert result.top_hit is not None
        assert "Bound 2" in result.top_hit.title
        client.close()

    def test_live_track_detail(self):
        client = WhoSampledClient(delay=2)
        detail = client.get_track_detail("Kanye West", "Bound 2")
        assert detail.track.title == "Bound 2"
        assert detail.track.artist == "Kanye West"
        assert len(detail.samples) >= 3
        client.close()

    def test_live_all_samples(self):
        client = WhoSampledClient(delay=2)
        samples = client.get_all_samples("Kanye West", "Bound 2")
        assert len(samples) >= 4
        client.close()

    def test_live_artist(self):
        client = WhoSampledClient(delay=2)
        artist = client.get_artist("Kanye West")
        assert artist.name == "Kanye West"
        assert artist.total_samples is not None
        assert artist.total_samples > 1000
        client.close()