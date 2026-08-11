"""HTML parsing logic for WhoSampled pages.

This module contains functions to parse WhoSampled HTML into the data models.
Separated from the client to keep concerns clean and make testing easier.
"""

from __future__ import annotations

import re
from typing import List, Optional
from bs4 import BeautifulSoup, Tag

from .models import (
    ArtistDetail,
    Sample,
    SearchResult,
    Track,
    TrackDetail,
    make_absolute_url,
)


def _clean(text: Optional[str]) -> str:
    """Normalize whitespace in extracted text."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def _parse_artists_from_text(text: str) -> tuple:
    """Parse 'Artist feat. X and Y' into (primary_artist, [featured]).

    Returns (primary_artist_name, list_of_featured_artists)
    """
    text = _clean(text)
    # Split on " feat. " or " featuring "
    parts = re.split(r"\s+(?:feat\.?|featuring)\s+", text, maxsplit=1, flags=re.IGNORECASE)
    primary = parts[0].strip()
    featured: List[str] = []
    if len(parts) > 1:
        # Split featured artists on ", " and " and "
        featured_raw = parts[1]
        # Replace " and " with comma for uniform splitting
        featured_raw = re.sub(r"\s+and\s+", ", ", featured_raw)
        featured = [f.strip() for f in featured_raw.split(",") if f.strip()]
    return primary, featured


def _extract_artists_with_feat_context(element: Tag) -> tuple:
    """Extract (primary_artist, featured_artists) from an HTML element,
    preserving 'feat.'/'and' context from the raw text.

    Works with elements like:
        by <a>Kanye West</a> feat. <a>Charlie Wilson</a>
        by <a>Kanye West</a> feat. <a>John Legend</a> and <a>Charlie Wilson</a> (2022)

    Trailing year in parentheses is stripped before artist parsing so it
    does not leak into the last featured artist name.
    """
    text = _clean(element.get_text())
    # Remove leading "by "
    text = re.sub(r"^by\s+", "", text, flags=re.IGNORECASE)
    # Remove trailing year in parentheses, e.g. "Charlie Wilson (2022)" -> "Charlie Wilson"
    text = re.sub(r"\s*\(\d{4}\)\s*$", "", text)
    return _parse_artists_from_text(text)


def parse_search_results(html: str) -> SearchResult:
    """Parse a WhoSampled search results page.

    Expected URL: https://www.whosampled.com/search/?q=...

    Real HTML structure:
    - div.sectionHeader > h2 ("Top hit" / "Tracks" / "Connections")
    - div.topHit (sibling of sectionHeader) — top hit content
    - ul.list.bordered-list (sibling of sectionHeader) — track/connection list
    - Each li has: <a href="/Artist/Track/"><img></a> (empty text) + <a>Track Title</a> + artist links
    """
    soup = BeautifulSoup(html, "html.parser")
    result = SearchResult()

    # Top hit — look for div.topHit directly, or find h2 "Top hit" and get next sibling
    top_hit_div = soup.find("div", class_="topHit")
    if top_hit_div:
        track = _parse_track_from_top_hit_div(top_hit_div)
        if track:
            result.top_hit = track
    else:
        # Fallback: find h2 "Top hit" and get next sibling div
        top_hit_heading = soup.find("h2", string=re.compile(r"Top hit", re.IGNORECASE))
        if top_hit_heading:
            parent = top_hit_heading.parent
            next_div = parent.find_next_sibling("div") if parent else None
            if next_div:
                track = _parse_track_from_top_hit_div(next_div)
                if track:
                    result.top_hit = track

    # Tracks section — find h2 "Tracks" and get next sibling ul
    tracks_heading = soup.find("h2", string=re.compile(r"^Tracks$", re.IGNORECASE))
    if tracks_heading:
        parent = tracks_heading.parent
        track_list = parent.find_next_sibling("ul") if parent else None
        if not track_list:
            track_list = tracks_heading.find_next("ul")
        if track_list:
            for li in track_list.find_all("li", recursive=False):
                track = _parse_track_from_search_li(li)
                if track:
                    result.tracks.append(track)

    # Connections section
    conn_heading = soup.find("h2", string=re.compile(r"^Connections$", re.IGNORECASE))
    if conn_heading:
        parent = conn_heading.parent
        conn_list = parent.find_next_sibling("ul") if parent else None
        if not conn_list:
            conn_list = conn_heading.find_next("ul")
        if conn_list:
            for li in conn_list.find_all("li", recursive=False):
                # Each li has: <a href="/sample/..."><img></a> (empty text)
                #              <a>Connection description</a>
                links = li.find_all("a")
                conn_link = None
                for link in links:
                    text = _clean(link.get_text())
                    if text:
                        conn_link = link
                        break
                if conn_link:
                    text = _clean(conn_link.get_text())
                    if text:
                        result.connections.append(text)

    # Fallback: if no top hit from heading, try any track-like links
    if not result.top_hit and not result.tracks:
        for a in soup.find_all("a", href=re.compile(r"^/[A-Za-z0-9].*/[A-Za-z0-9].*/$")):
            href = a.get("href", "")
            if "/sample/" not in href and "/genre/" not in href and "/song-tag/" not in href:
                track = _parse_track_from_link(a)
                if track:
                    result.tracks.append(track)
        # Deduplicate by URL
        seen = set()
        deduped = []
        for t in result.tracks:
            if t.track_url not in seen:
                seen.add(t.track_url)
                deduped.append(t)
        result.tracks = deduped
        if deduped and not result.top_hit:
            result.top_hit = deduped[0]

    return result


def _parse_track_from_top_hit_div(div: Tag) -> Optional[Track]:
    """Parse a track from a div.topHit element.

    Structure:
    <div class="topHit">
      <a href="/Kanye-West/Bound-2/"><img></a>   ← image link (empty text)
      <a href="/Kanye-West/Bound-2/">Bound 2</a>  ← track title link
      by <a href="/Kanye-West/">Kanye West</a>
      feat. <a href="/Charlie-Wilson/">Charlie Wilson</a>
    </div>
    """
    # Get all links with track-like href (two path segments ending in /)
    track_links = [a for a in div.find_all("a", href=True)
                   if re.match(r"^/[A-Za-z0-9].*/[A-Za-z0-9].*/$", a.get("href", ""))
                   and "/sample/" not in a.get("href", "")
                   and "/genre/" not in a.get("href", "")
                   and "/song-tag/" not in a.get("href", "")]

    if not track_links:
        return None

    # The track title link is the one with non-empty text
    track_link = None
    for a in track_links:
        text = _clean(a.get_text())
        if text:
            track_link = a
            break

    if not track_link:
        return None

    href = track_link.get("href", "")
    title = _clean(track_link.get_text())

    # Collect artist links (href pattern /Artist/ with one segment)
    artist_links = [a for a in div.find_all("a", href=re.compile(r"^/[A-Za-z0-9].*/$"))
                    if a.get("href", "") != href
                    and "/genre/" not in a.get("href", "")
                    and "/song-tag/" not in a.get("href", "")
                    and _clean(a.get_text())]  # exclude empty-text image links

    primary_artist, featured = ("", [])
    if artist_links:
        # Use the parent element to get feat. context
        parent = artist_links[0].parent
        if parent:
            from copy import copy
            parent_copy = copy(parent)
            # Remove track links from the copy
            for a in parent_copy.find_all("a", href=True):
                href_val = a.get("href", "")
                if re.match(r"^/[A-Za-z0-9].*/[A-Za-z0-9].*/$", href_val):
                    a.extract()
            primary_artist, featured = _extract_artists_with_feat_context(parent_copy)
        else:
            artists = [a.get_text(strip=True) for a in artist_links]
            all_artists = " ".join(artists)
            primary_artist, featured = _parse_artists_from_text(all_artists)

    # Year in parentheses
    year = None
    year_match = re.search(r"\((\d{4})\)", div.get_text())
    if year_match:
        year = year_match.group(1)

    return Track(
        title=title,
        artist=primary_artist,
        featured_artists=featured,
        year=year,
        track_url=href,
        url=make_absolute_url(href),
    )


def _parse_track_from_search_li(li: Tag) -> Optional[Track]:
    """Parse a track from a <li> in the Tracks section.

    Structure:
    <li>
      <a href="/Artist/Track/"><img></a>  ← image link (empty text)
      <a href="/Artist/Track/">Track Title</a>  ← title link
      by <a href="/Artist/">Artist</a>
      feat. <a href="/Featured/">Featured</a>
      (Year)
    </li>
    """
    links = li.find_all("a")
    if not links:
        return None

    # Find the title link — first link with non-empty text
    track_link = None
    for a in links:
        text = _clean(a.get_text())
        if text and re.match(r"^/[A-Za-z0-9].*/[A-Za-z0-9].*/$", a.get("href", "")):
            track_link = a
            break

    if not track_link:
        return None

    href = track_link.get("href", "")
    title = _clean(track_link.get_text())

    # Artist links: single-segment hrefs with non-empty text
    artist_links = [a for a in links
                    if a != track_link
                    and re.match(r"^/[A-Za-z0-9].*/$", a.get("href", ""))
                    and "/genre/" not in a.get("href", "")
                    and "/song-tag/" not in a.get("href", "")
                    and _clean(a.get_text())]

    primary_artist, featured = ("", [])
    if artist_links:
        parent = artist_links[0].parent
        if parent:
            from copy import copy
            parent_copy = copy(parent)
            for a in parent_copy.find_all("a", href=True):
                href_val = a.get("href", "")
                if re.match(r"^/[A-Za-z0-9].*/[A-Za-z0-9].*/$", href_val):
                    a.extract()
            primary_artist, featured = _extract_artists_with_feat_context(parent_copy)
        else:
            artists = [a.get_text(strip=True) for a in artist_links]
            all_artists = " ".join(artists)
            primary_artist, featured = _parse_artists_from_text(all_artists)

    # Year
    text = li.get_text()
    year = None
    year_match = re.search(r"\((\d{4})\)", text)
    if year_match:
        year = year_match.group(1)

    return Track(
        title=title,
        artist=primary_artist,
        featured_artists=featured,
        year=year,
        track_url=href,
        url=make_absolute_url(href),
    )


def _parse_track_from_link(a: Tag) -> Optional[Track]:
    """Parse a track from a single <a> tag (fallback)."""
    href = a.get("href", "")
    if not href or not re.match(r"^/[A-Za-z0-9].*/[A-Za-z0-9].*/$", href):
        return None
    if "/sample/" in href or "/genre/" in href or "/song-tag/" in href:
        return None
    title = _clean(a.get_text())
    if not title:
        return None
    return Track(
        title=title,
        track_url=href,
        url=make_absolute_url(href),
    )


def parse_track_detail(html: str, track_url: str = "") -> TrackDetail:
    """Parse a WhoSampled track detail page.

    Expected URL: https://www.whosampled.com/{Artist}/{Track}/

    Real HTML structure (from WhoSampled):
    - div.trackInfo > h1 (title + artist div), div.metainfo-wrapper (album/label/year/producers)
    - span[itemprop="genre"] for genre
    - span[itemprop="keywords"] for tags
    - header.sectionHeader > h3.section-header-title for each connection section
    - table.table.tdata is the next sibling of header.sectionHeader
    """
    soup = BeautifulSoup(html, "html.parser")

    # --- Track metadata ---
    track = Track(title="", track_url=track_url, url=make_absolute_url(track_url) if track_url else None)

    # Title and artist from h1
    h1 = soup.find("h1")
    if h1:
        # Title is the first text node; artist is in a child div or text after "by"
        artist_div = h1.find("div", class_="trackArtistNames")
        if artist_div:
            # Get title text (everything before artist_div)
            artist_div.extract()  # temporarily remove to get clean title
            track.title = _clean(h1.get_text())
            # Parse artists from artist_div using feat. context
            primary, featured = _extract_artists_with_feat_context(artist_div)
            track.artist = primary
            track.featured_artists = featured
        else:
            # In real HTML, the h1 contains both title and "by Artist" text
            full_text = _clean(h1.get_text())
            # Split on " by " to separate title from artist
            parts = re.split(r"\s+by\s+", full_text, maxsplit=1, flags=re.IGNORECASE)
            track.title = parts[0].strip()
            if len(parts) > 1:
                primary, featured = _parse_artists_from_text(parts[1])
                track.artist = primary
                track.featured_artists = featured

    # Track image
    track_image = soup.find("div", class_="trackImage")
    if track_image:
        img = track_image.find("img")
        if img:
            track.image_url = make_absolute_url(img.get("src", ""))

    # Genre — look for itemprop="genre" anywhere in the page
    genre_span = soup.find("span", attrs={"itemprop": "genre"})
    if genre_span:
        track.genre = _clean(genre_span.get_text())

    # Tags — look for itemprop="keywords"
    keywords_span = soup.find("span", attrs={"itemprop": "keywords"})
    if keywords_span:
        tag_links = keywords_span.find_all("a")
        track.tags = [_clean(a.get_text()) for a in tag_links]

    # Album, label, year, producers — from metainfo-wrapper or trackInfo
    track_info = soup.find("div", class_="trackInfo")
    if track_info:
        # Album — link with /album/ in href
        album_link = track_info.find("a", href=re.compile(r"/album/"))
        if album_link:
            track.album = _clean(album_link.get_text())

        # Year — link with /browse/year/ or /year/ in href
        year_link = track_info.find("a", href=re.compile(r"/(browse/)?year/"))
        if year_link:
            track.year = _clean(year_link.get_text())
        else:
            # Try text matching
            text = track_info.get_text()
            year_match = re.search(r"\b(19\d{2}|20\d{2})\b", text)
            if year_match:
                track.year = year_match.group(1)

        # Label — text between album and year
        # The structure is: "Album\nLabel Year\nProducers: ..."
        # We can extract label from the text
        metainfo = track_info.find("div", class_="metainfo-wrapper")
        if metainfo:
            metainfo_text = _clean(metainfo.get_text())
            # Try to extract label: it's between album name and year
            if track.album:
                # Remove album from text, then look for label before year
                remaining = metainfo_text.replace(track.album, "", 1).strip()
                if track.year:
                    # Label is text before year
                    year_idx = remaining.find(track.year)
                    if year_idx > 0:
                        track.label = _clean(remaining[:year_idx])

        # Producers — look for "Producers:" text and find links after it
        producers_text = track_info.find(string=re.compile(r"Producers?:", re.IGNORECASE))
        if producers_text:
            # Find the parent containing the "Producers:" text
            parent = producers_text.parent
            if parent:
                # Find all <a> tags within the parent that are after the "Producers:" text
                producer_links = parent.find_all("a")
                # Filter out album/artist links
                track.producers = [_clean(a.get_text()) for a in producer_links
                                   if a.get_text().strip()
                                   and "/album/" not in a.get("href", "")
                                   and not re.match(r"^/[A-Za-z0-9].*/[A-Za-z0-9].*/$", a.get("href", ""))]

    # --- Parse connection sections ---
    # Real structure: header.sectionHeader > h3.section-header-title
    # Table is the next sibling of the header
    detail = TrackDetail(track=track)

    # Find all section headers with sample/cover/remix titles
    for header in soup.find_all("header", class_="sectionHeader"):
        h3 = header.find("h3", class_="section-header-title")
        if not h3:
            # Try any heading inside the header
            h3 = header.find(["h2", "h3", "h4"])
        if not h3:
            continue

        header_text = _clean(h3.get_text()).lower()

        # Find the table — it's the next sibling of the header, or inside the same section
        # Check next siblings
        table = None
        next_sib = header.find_next_sibling()
        if next_sib and next_sib.name == "table":
            table = next_sib
        elif next_sib:
            table = next_sib.find("table")

        if not table:
            # Fallback: look for table within the parent
            parent = header.parent
            if parent:
                table = parent.find("table", class_="tdata")

        if not table:
            continue

        # Parse the table
        samples = _parse_sample_table_from_tag(table)

        if "contains samples of" in header_text:
            detail.samples = samples
            count_match = re.search(r"(\d+)\s+songs?", header_text)
            if count_match:
                track.contains_samples_count = int(count_match.group(1))
        elif "sampled in" in header_text:
            detail.sampled_in = samples
            count_match = re.search(r"(\d+)\s+songs?", header_text)
            if count_match:
                track.sampled_in_count = int(count_match.group(1))
        elif "covered" in header_text:
            detail.covers = samples
            count_match = re.search(r"(\d+)\s+songs?", header_text)
            if count_match:
                track.covered_in_count = int(count_match.group(1))
        elif "remix" in header_text:
            detail.remixes = samples
            count_match = re.search(r"(\d+)\s+songs?", header_text)
            if count_match:
                track.remixed_in_count = int(count_match.group(1))

    # Fallback: also check for .subsection class (used in test fixtures / older pages)
    if not (detail.samples or detail.sampled_in or detail.covers or detail.remixes):
        subsections = soup.find_all("div", class_="subsection")
        for subsection in subsections:
            header = subsection.find(["h2", "h3", "h4"])
            if not header:
                continue
            header_text = _clean(header.get_text()).lower()
            samples = _parse_sample_table(subsection)

            if "contains samples of" in header_text:
                detail.samples = samples
                count_match = re.search(r"(\d+)\s+songs?", header_text)
                if count_match:
                    track.contains_samples_count = int(count_match.group(1))
            elif "sampled in" in header_text:
                detail.sampled_in = samples
                count_match = re.search(r"(\d+)\s+songs?", header_text)
                if count_match:
                    track.sampled_in_count = int(count_match.group(1))
            elif "covered" in header_text:
                detail.covers = samples
                count_match = re.search(r"(\d+)\s+songs?", header_text)
                if count_match:
                    track.covered_in_count = int(count_match.group(1))
            elif "remix" in header_text:
                detail.remixes = samples
                count_match = re.search(r"(\d+)\s+songs?", header_text)
                if count_match:
                    track.remixed_in_count = int(count_match.group(1))

    return detail


def _parse_sample_table_from_tag(table: Tag) -> List[Sample]:
    """Parse a sample table directly from a <table> tag."""
    samples: List[Sample] = []
    if not table or table.name != "table":
        return samples

    tbody = table.find("tbody") or table
    rows = tbody.find_all("tr")

    for row in rows:
        cells = row.find_all("td")
        if len(cells) < 2:
            continue

        sample = Sample()

        # Cell 0: image link
        img_cell = cells[0]
        img_link = img_cell.find("a")
        if img_link:
            sample.url = make_absolute_url(img_link.get("href", ""))
            img = img_link.find("img")
            if img:
                sample.image_url = make_absolute_url(img.get("src", ""))

        # Cell 1: track title
        if len(cells) > 1:
            title_cell = cells[1]
            title_link = title_cell.find("a")
            if title_link:
                sample.track_title = _clean(title_link.get_text())
                if not sample.url:
                    sample.url = make_absolute_url(title_link.get("href", ""))
            else:
                sample.track_title = _clean(title_cell.get_text())

        # Cell 2: artist
        if len(cells) > 2:
            artist_cell = cells[2]
            artist_link = artist_cell.find("a")
            if artist_link:
                sample.artist = _clean(artist_link.get_text())
            else:
                sample.artist = _clean(artist_cell.get_text())

        # Cell 3: year
        if len(cells) > 3:
            year_text = _clean(cells[3].get_text())
            if year_text and re.match(r"^\d{4}$", year_text):
                sample.year = year_text

        # Cell 4: sample type (badge)
        if len(cells) > 4:
            badge = cells[4].find("span", class_="tdata__badge")
            if badge:
                sample.sample_type = _clean(badge.get_text())
            else:
                type_text = _clean(cells[4].get_text())
                if type_text:
                    sample.sample_type = type_text

        if sample.track_title or sample.artist:
            samples.append(sample)

    return samples


def _parse_sample_table(section: Tag) -> List[Sample]:
    """Parse a sample/cover/remix table within a section.

    Table structure:
    <table class="table tdata">
      <tbody>
        <tr>
          <td class="tdata__td1"><a href="/sample/..."><img ...></a></td>
          <td class="tdata__td2"><a class="trackName" href="...">Track Title</a></td>
          <td class="tdata__td3"><a href="/Artist/">Artist Name</a></td>
          <td class="tdata__td3">1971</td>
          <td class="tdata__td3"><span class="tdata__badge">Multiple Elements</span></td>
        </tr>
      </tbody>
    </table>
    """
    samples: List[Sample] = []
    table = section.find("table")
    if not table:
        return samples

    tbody = table.find("tbody") or table
    rows = tbody.find_all("tr")

    for row in rows:
        cells = row.find_all("td")
        if len(cells) < 2:
            continue

        sample = Sample()

        # Cell 0: image link
        img_cell = cells[0]
        img_link = img_cell.find("a")
        if img_link:
            sample.url = make_absolute_url(img_link.get("href", ""))
            img = img_link.find("img")
            if img:
                sample.image_url = make_absolute_url(img.get("src", ""))

        # Cell 1: track title
        if len(cells) > 1:
            title_cell = cells[1]
            title_link = title_cell.find("a")
            if title_link:
                sample.track_title = _clean(title_link.get_text())
                if not sample.url:
                    sample.url = make_absolute_url(title_link.get("href", ""))
            else:
                sample.track_title = _clean(title_cell.get_text())

        # Cell 2: artist
        if len(cells) > 2:
            artist_cell = cells[2]
            artist_link = artist_cell.find("a")
            if artist_link:
                sample.artist = _clean(artist_link.get_text())
            else:
                sample.artist = _clean(artist_cell.get_text())

        # Cell 3: year
        if len(cells) > 3:
            year_text = _clean(cells[3].get_text())
            if year_text and re.match(r"^\d{4}$", year_text):
                sample.year = year_text

        # Cell 4: sample type (badge)
        if len(cells) > 4:
            badge = cells[4].find("span", class_="tdata__badge")
            if badge:
                sample.sample_type = _clean(badge.get_text())
            else:
                type_text = _clean(cells[4].get_text())
                if type_text:
                    sample.sample_type = type_text

        if sample.track_title or sample.artist:
            samples.append(sample)

    return samples


def parse_sample_list_page(html: str) -> List[Sample]:
    """Parse a 'See All' samples/covers/remixes page.

    Expected URL: https://www.whosampled.com/{Artist}/{Track}/samples/
    These pages have a full table with headers.
    """
    soup = BeautifulSoup(html, "html.parser")

    # Find the main table
    table = soup.find("table", class_="tdata")
    if not table:
        # Fallback: any table in the article
        article = soup.find("article")
        if article:
            table = article.find("table")
    if not table:
        return []

    # Reuse the row parser
    section = soup.new_tag("div")
    section.append(table)
    return _parse_sample_table(section)


def parse_artist_page(html: str, artist_url: str = "") -> ArtistDetail:
    """Parse a WhoSampled artist page.

    Expected URL: https://www.whosampled.com/{Artist}/
    """
    soup = BeautifulSoup(html, "html.parser")

    artist = ArtistDetail(name="", url=make_absolute_url(artist_url) if artist_url else None)

    # Name from h1
    h1 = soup.find("h1")
    if h1:
        artist.name = _clean(h1.get_text())

    # Image
    artist_image = soup.find("img", alt=re.compile(re.escape(artist.name), re.IGNORECASE)) if artist.name else None
    if artist_image:
        artist.image_url = make_absolute_url(artist_image.get("src", ""))

    # Real name, aliases, groups
    for h2 in soup.find_all("h2"):
        text = _clean(h2.get_text())
        prev_text = ""
        # Look at preceding sibling text
        prev = h2.find_previous_sibling()
        if prev:
            prev_text = _clean(prev.get_text()).lower() if prev.name != "h2" else ""

        # Also check parent context
        parent = h2.parent
        if parent:
            parent_text = _clean(parent.get_text()).lower()
            if "real name" in parent_text and not artist.real_name:
                artist.real_name = text
            elif "aliases" in parent_text and text not in artist.aliases:
                artist.aliases = [a.strip() for a in text.split(",") if a.strip()]
            elif "in groups" in parent_text and text not in artist.groups:
                artist.groups = [a.strip() for a in text.split(",") if a.strip()]
            elif "past groups" in parent_text and text not in artist.past_groups:
                artist.past_groups = [a.strip() for a in text.split(",") if a.strip()]

    # Total counts from the section header text like "3941 samples, 406 covers, 244 remixes"
    section_header = soup.find(string=re.compile(r"\d+\s+samples?,\s*\d+\s+covers?,\s*\d+\s+remixes?", re.IGNORECASE))
    if section_header:
        text = _clean(str(section_header))
        samples_match = re.search(r"(\d[\d,]*)\s+samples?", text, re.IGNORECASE)
        covers_match = re.search(r"(\d[\d,]*)\s+covers?", text, re.IGNORECASE)
        remixes_match = re.search(r"(\d[\d,]*)\s+remixes?", text, re.IGNORECASE)
        if samples_match:
            artist.total_samples = int(samples_match.group(1).replace(",", ""))
        if covers_match:
            artist.total_covers = int(covers_match.group(1).replace(",", ""))
        if remixes_match:
            artist.total_remixes = int(remixes_match.group(1).replace(",", ""))

    # Parse tracks shown on the artist page
    # Each track is in a section with a heading like "Bound 2 (2013) by Kanye West feat. Charlie Wilson"
    for heading in soup.find_all("h3"):
        track = _parse_track_from_artist_heading(heading)
        if track:
            artist.tracks.append(track)

    return artist


def _parse_track_from_artist_heading(heading: Tag) -> Optional[Track]:
    """Parse a Track from an artist page h3 heading."""
    text = _clean(heading.get_text())
    if not text:
        return None

    # Pattern: "Title (Year) by Artist feat. X"
    # Extract year
    year = None
    year_match = re.search(r"\((\d{4})\)", text)
    if year_match:
        year = year_match.group(1)

    # Extract title (first link)
    title_link = heading.find("a")
    if not title_link:
        return None

    title = _clean(title_link.get_text())
    href = title_link.get("href", "")

    # Extract artist (bold or links after title)
    # The primary artist is usually in <strong>
    strong = heading.find("strong")
    artist_name = _clean(strong.get_text()) if strong else ""

    # Featured artists from other links
    all_links = heading.find_all("a")
    featured = []
    for link in all_links:
        if link == title_link or link == strong:
            continue
        link_text = _clean(link.get_text())
        if link_text and link_text != artist_name:
            featured.append(link_text)

    return Track(
        title=title,
        artist=artist_name,
        featured_artists=featured,
        year=year,
        track_url=href,
        url=make_absolute_url(href),
    )