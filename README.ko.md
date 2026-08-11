<div align="center">

# whosampled

[![PyPI version](https://img.shields.io/pypi/v/pywhosampled?color=blue)](https://pypi.org/project/pywhosampled/)
[![Python](https://img.shields.io/pypi/pyversions/pywhosampled?color=blue)](https://pypi.org/project/pywhosampled/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)
[![Status](https://img.shields.io/pypi/status/pywhosampled)](https://pypi.org/project/pywhosampled/)
[![Downloads](https://img.shields.io/pypi/dm/pywhosampled?color=blue)](https://pypi.org/project/pywhosampled/)

[WhoSampled.com](https://www.whosampled.com/)에서 샘플, 커버, 리믹스 정보를 가져오는 파이썬 라이브러리.

[English](README.md) · **[한국어](README.ko.md)**

</div>

---

## 목차

- [설치](#설치)
- [빠른 시작](#빠른-시작)
- [기능](#기능)
- [API 레퍼런스](#api-레퍼런스)
- [데이터 모델](#데이터-모델)
- [예외](#예외)
- [예제](#예제)
- [요청 제한](#요청-제한)
- [면책](#면책)
- [라이선스](#라이선스)

## 설치

```bash
pip install pywhosampled
```

소스에서 설치하려면:

```bash
git clone https://github.com/amanhasfallenintoriverincity/pywhosampled.git
cd pywhosampled
pip install .
```

Python 3.8 이상이 필요합니다. 의존 패키지는 `cloudscraper`(WhoSampled의 Cloudflare 안티봇 검증 우회)와 `beautifulsoup4`(HTML 파싱) 두 가지입니다.

## 빠른 시작

```python
from whosampled import WhoSampledClient

client = WhoSampledClient()

# 트랙 검색
results = client.search("Kanye West Bound 2")
print(results.top_hit)  # Track: Bound 2 by Kanye West feat. Charlie Wilson

# 트랙 상세 정보 (샘플/커버/리믹스 각 3~5개)
detail = client.get_track_detail("Kanye West", "Bound 2")

print(detail.track.full_title)    # Bound 2 by Kanye West feat. Charlie Wilson
print(detail.track.year)          # 2013
print(detail.track.album)         # Yeezus
print(detail.track.genre)         # Hip-Hop / Rap / R&B
print(detail.track.producers)     # ['Kanye West', "Ché Pope", 'Eric Danchick', ...]

# 이 곡이 샘플한 원곡
for s in detail.samples:
    print(f"  {s.track_title} by {s.artist} ({s.year}) [{s.sample_type}]")
#   Bound by Ponderosa Twins Plus One (1971) [Multiple Elements]
#   Sweet Nothin's by Brenda Lee (1959) [Vocals / Lyrics]
#   Aeroplane (Reprise) by Wee (1977) [Multiple Elements]

# 이 곡을 샘플한 곡
for s in detail.sampled_in:
    print(f"  {s.track_title} by {s.artist} ({s.year})")

# 커버 버전
for s in detail.covers:
    print(f"  {s.track_title} by {s.artist} ({s.year})")
```

## 기능

- 키워드로 트랙, 아티스트, 샘플 관계 검색
- 트랙 메타데이터 조회 (앨범, 연도, 장르, 레이블, 프로듀서, 태그)
- 샘플 / 리믹스 / 커버 양방향 관계 조회 (어떤 곡을 샘플했는지, 어떤 곡이 이 곡을 샘플했는지)
- "See All" 페이지에서 전체 샘플/커버/리믹스 목록 가져오기
- 아티스트 정보: 통계, 별명, 소속 그룹, 인기 트랙
- 요청 간격 조절로 속도 제한 (delay 설정 가능)
- 일시적 오류 자동 재시도 (Cloudflare 403, 429, 5xx, 네트워크 오류)
- 컨텍스트 매니저(`with`) 지원으로 세션 자동 종료

## API 레퍼런스

### `WhoSampledClient`

```python
client = WhoSampledClient(
    delay=1.0,        # 요청 사이 최소 대기 시간(초)
    timeout=30,       # 요청 타임아웃(초)
    user_agent=None,  # 커스텀 User-Agent
    max_retries=3,    # 실패 시 재시도 횟수
)
```

<details>
<summary><b>search(query: str) → SearchResult</b></summary>

WhoSampled에서 트랙, 아티스트, 샘플 관계를 검색합니다.

```python
results = client.search("Eminem My Name Is")
results.top_hit       # Track — 최상위 매치
results.tracks        # List[Track] — 그 외 트랙 매치
results.connections   # List[str] — 샘플 관계 설명
```
</details>

<details>
<summary><b>search_tracks(query: str) → List[Track]</b></summary>

검색 결과에서 트랙만 반환합니다. 최상위 매치가 먼저 오고, URL 기준으로 중복을 제거합니다.

```python
tracks = client.search_tracks("Madonna Vogue")
for track in tracks:
    print(track.full_title)
```
</details>

<details>
<summary><b>get_track_detail(artist: str, track: str) → TrackDetail</b></summary>

샘플, 커버, 리믹스를 포함한 트랙 상세 정보를 가져옵니다. 메인 트랙 페이지에는 카테고리당 3~5개가 표시됩니다. 전체 목록이 필요하면 `get_all_samples` / `get_all_sampled_in` / `get_all_covers` / `get_all_remixes`를 사용하세요.

```python
detail = client.get_track_detail("Kanye West", "Bound 2")
detail.track        # Track — 메타데이터
detail.samples      # List[Sample] — 이 곡이 샘플한 곡
detail.sampled_in   # List[Sample] — 이 곡을 샘플한 곡
detail.covers       # List[Sample] — 커버 버전
detail.remixes      # List[Sample] — 리믹스
```
</details>

<details>
<summary><b>get_track_detail_by_url(url: str) → TrackDetail</b></summary>

전체 URL 또는 상대 경로로 트랙 상세 정보를 가져옵니다.

```python
detail = client.get_track_detail_by_url("/Kanye-West/Bound-2/")
# 또는: client.get_track_detail_by_url("https://www.whosampled.com/Kanye-West/Bound-2/")
```
</details>

<details>
<summary><b>get_all_samples(artist: str, track: str) → List[Sample]</b></summary>

"See All" 페이지에서 이 곡이 샘플한 전체 곡 목록을 가져옵니다.
</details>

<details>
<summary><b>get_all_sampled_in(artist: str, track: str) → List[Sample]</b></summary>

이 곡을 샘플한 전체 곡 목록을 가져옵니다.
</details>

<details>
<summary><b>get_all_covers(artist: str, track: str) → List[Sample]</b></summary>

커버 버전을 가져옵니다. WhoSampled에 커버 전용 "See All" 페이지가 없기 때문에, 메인 트랙 페이지에 표시되는 커버 목록을 반환합니다.
</details>

<details>
<summary><b>get_all_remixes(artist: str, track: str) → List[Sample]</b></summary>

리믹스를 가져옵니다. 커버와 마찬가지로 "See All" 페이지가 없어서 메인 트랙 페이지의 리믹스 목록을 반환합니다.
</details>

<details>
<summary><b>get_artist(artist: str) → ArtistDetail</b></summary>

아티스트 페이지에서 통계, 별명, 소속 그룹, 인기 트랙을 가져옵니다.

```python
artist = client.get_artist("Kanye West")
artist.name           # "Kanye West"
artist.real_name      # "Ye"
artist.aliases        # ["Yeezy", "Yeezus"]
artist.groups         # ["¥$", "Sunday Service Choir", ...]
artist.total_samples  # 3941
artist.total_covers   # 406
artist.total_remixes  # 244
artist.tracks         # List[Track] — 인기 트랙
```
</details>

<details>
<summary><b>get_artist_by_url(url: str) → ArtistDetail</b></summary>

전체 URL 또는 상대 경로로 아티스트 정보를 가져옵니다.

```python
artist = client.get_artist_by_url("/Kanye-West/")
```
</details>

### 컨텍스트 매니저

```python
with WhoSampledClient(delay=2.0) as client:
    samples = client.get_all_samples("Wu-Tang Clan", "C.R.E.A.M.")
```

`with` 블록이 끝나면 세션이 자동으로 닫힙니다.

## 데이터 모델

<details>
<summary><b>Track</b></summary>

```python
track.title             # str
track.artist            # str
track.featured_artists  # List[str]
track.year              # Optional[str]
track.album             # Optional[str]
track.label             # Optional[str]
track.genre             # Optional[str]
track.tags              # List[str]
track.producers         # List[str]
track.url               # str — 전체 WhoSampled URL
track.track_url         # str — 상대 경로 (예: "/Kanye-West/Bound-2/")
track.image_url         # Optional[str] — 앨범 아트 URL
track.full_title        # str — "Bound 2 by Kanye West feat. Charlie Wilson" (프로퍼티)
```

상세 페이지에서 채워지는 연결 카운트 필드(`contains_samples_count`, `sampled_in_count`, `covered_in_count`, `remixed_in_count`)도 있습니다.
</details>

<details>
<summary><b>Sample</b></summary>

```python
sample.track_title   # str
sample.artist        # str
sample.year          # Optional[str]
sample.sample_type   # Optional[str] — 예: "Multiple Elements", "Vocals / Lyrics"
sample.url           # Optional[str] — 연결 상세 페이지 링크
sample.image_url     # Optional[str] — 썸네일 URL
```
</details>

<details>
<summary><b>ArtistDetail</b></summary>

```python
artist.name            # str
artist.real_name       # Optional[str]
artist.aliases         # List[str]
artist.groups          # List[str]
artist.past_groups     # List[str]
artist.url             # Optional[str]
artist.image_url       # Optional[str]
artist.tracks          # List[Track]
artist.total_samples   # Optional[int]
artist.total_covers    # Optional[int]
artist.total_remixes   # Optional[int]
```
</details>

## 예외

| 예외 | 설명 |
|---|---|
| `WhoSampledError` | 모든 오류의 기본 예외 |
| `TrackNotFoundError` | 트랙 페이지가 404를 반환함 |
| `ArtistNotFoundError` | 아티스트 페이지가 404를 반환함 |
| `PageNotFoundError` | 일반 404 |
| `RateLimitError` | 재시도 후에도 429로 요청이 제한됨 |
| `ParseError` | HTML 구조가 예상과 달라 파싱 실패 |

모든 예외는 `WhoSampledError`를 상속합니다.

## 예제

### 곡의 전체 샘플 찾기

```python
from whosampled import WhoSampledClient

with WhoSampledClient(delay=2.0) as client:
    samples = client.get_all_samples("Wu-Tang Clan", "C.R.E.A.M.")
    for s in samples:
        print(f"{s.track_title} by {s.artist} ({s.year}) — {s.sample_type}")
```

### 검색 후 상세 정보까지 한 번에

```python
from whosampled import WhoSampledClient

client = WhoSampledClient()
tracks = client.search_tracks("Madonna Vogue")

for track in tracks:
    print(f"\n{track.full_title}")
    detail = client.get_track_detail_by_url(track.url)
    for s in detail.samples:
        print(f"  샘플: {s.track_title} by {s.artist}")
```

### 아티스트 통계 가져오기

```python
from whosampled import WhoSampledClient

client = WhoSampledClient()
artist = client.get_artist("J Dilla")
print(f"{artist.name}: 샘플 {artist.total_samples}개, 커버 {artist.total_covers}개, 리믹스 {artist.total_remixes}개")
```

## 요청 제한

WhoSampled는 요청이 잦은 IP를 제한하거나 차단할 수 있습니다. 이 라이브러리는 요청 사이에 대기 시간을 두며, 기본값은 1초입니다. 대량으로 요청해야 한다면 대기 시간을 늘려주세요.

```python
client = WhoSampledClient(delay=2.0)  # 요청 간 2초 대기
```

## 면책

이 라이브러리는 WhoSampled의 공개 웹 페이지를 스크랩합니다. WhoSampled와 어떠한 제휴나 공식 관계도 없습니다. 서버에 무리가 가지 않도록 요청 간 적절한 간격을 유지해 주세요. WhoSampled 사이트를 직접 방문하고 커뮤니티에 기여하는 것도 좋습니다.

## 라이선스

MIT