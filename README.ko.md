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

- [시작하기](#시작하기)
- [검색하기](#검색하기)
- [트랙 상세 정보 확인하기](#트랙-상세-정보-확인하기)
- [아티스트 정보 확인하기](#아티스트-정보-확인하기)
- [API 레퍼런스](#api-레퍼런스)
- [데이터 모델](#데이터-모델)
- [예외 처리](#예외-처리)
- [요청 제한 관리하기](#요청-제한-관리하기)
- [면책](#면책)
- [라이선스](#라이선스)

## 시작하기

이 라이브러리를 사용하면 WhoSampled의 샘플, 커버, 리믹스 데이터를 파이썬 코드로 가져올 수 있어요. 검색, 트랙 상세 조회, 아티스트 정보 조회까지 지원해요.

### 설치하기

```bash
pip install pywhosampled
```

소스에서 설치하려면:

```bash
git clone https://github.com/amanhasfallenintoriverincity/pywhosampled.git
cd pywhosampled
pip install .
```

Python 3.8 이상이 필요해요. 의존 패키지는 `cloudscraper`(WhoSampled의 Cloudflare 안티봇 검증 우회)와 `beautifulsoup4`(HTML 파싱) 두 가지예요.

### 첫 코드 실행하기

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

## 검색하기

키워드로 트랙, 아티스트, 샘플 관계를 검색할 수 있어요.

```python
results = client.search("Eminem My Name Is")
results.top_hit       # 최상위 매치
results.tracks        # 그 외 트랙 매치
results.connections   # 샘플 관계 설명
```

검색 결과에서 트랙만 받으려면 `search_tracks`를 사용하세요. 최상위 매치가 먼저 오고, URL 기준으로 중복을 제거해요.

```python
tracks = client.search_tracks("Madonna Vogue")
for track in tracks:
    print(track.full_title)
```

## 트랙 상세 정보 확인하기

샘플, 커버, 리믹스를 포함한 트랙 상세 정보를 가져올 수 있어요. 메인 트랙 페이지에는 카테고리당 3~5개가 표시돼요.

```python
detail = client.get_track_detail("Kanye West", "Bound 2")
detail.track        # 메타데이터
detail.samples      # 이 곡이 샘플한 곡
detail.sampled_in   # 이 곡을 샘플한 곡
detail.covers       # 커버 버전
detail.remixes      # 리믹스
```

전체 URL이나 상대 경로로도 조회할 수 있어요.

```python
detail = client.get_track_detail_by_url("/Kanye-West/Bound-2/")
# 또는: client.get_track_detail_by_url("https://www.whosampled.com/Kanye-West/Bound-2/")
```

### 전체 목록 가져오기

메인 페이지의 3~5개가 아니라 전체 목록이 필요하면 "See All" 페이지를 조회하는 메서드를 사용하세요.

```python
client.get_all_samples("Kanye West", "Bound 2")      # 이 곡이 샘플한 전체 곡
client.get_all_sampled_in("Kanye West", "Bound 2")   # 이 곡을 샘플한 전체 곡
```

커버와 리믹스는 WhoSampled에 "See All" 페이지가 없어서, 메인 트랙 페이지에 표시되는 목록을 반환해요.

```python
client.get_all_covers("Kanye West", "Bound 2")    # 커버 버전
client.get_all_remixes("Kanye West", "Bound 2")   # 리믹스
```

## 아티스트 정보 확인하기

아티스트 페이지에서 통계, 별명, 소속 그룹, 인기 트랙을 가져올 수 있어요.

```python
artist = client.get_artist("Kanye West")
artist.name           # "Kanye West"
artist.real_name      # "Ye"
artist.aliases        # ["Yeezy", "Yeezus"]
artist.groups         # ["¥$", "Sunday Service Choir", ...]
artist.total_samples  # 3941
artist.total_covers   # 406
artist.total_remixes  # 244
artist.tracks         # 인기 트랙
```

URL로도 조회할 수 있어요.

```python
artist = client.get_artist_by_url("/Kanye-West/")
```

### 컨텍스트 매니저로 세션 관리하기

`with` 블록을 사용하면 블록이 끝날 때 세션이 자동으로 닫혀요.

```python
with WhoSampledClient(delay=2.0) as client:
    samples = client.get_all_samples("Wu-Tang Clan", "C.R.E.A.M.")
```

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

WhoSampled에서 트랙, 아티스트, 샘플 관계를 검색해요.

```python
results = client.search("Eminem My Name Is")
results.top_hit       # Track — 최상위 매치
results.tracks        # List[Track] — 그 외 트랙 매치
results.connections   # List[str] — 샘플 관계 설명
```
</details>

<details>
<summary><b>search_tracks(query: str) → List[Track]</b></summary>

검색 결과에서 트랙만 반환해요. 최상위 매치가 먼저 오고, URL 기준으로 중복을 제거해요.

```python
tracks = client.search_tracks("Madonna Vogue")
for track in tracks:
    print(track.full_title)
```
</details>

<details>
<summary><b>get_track_detail(artist: str, track: str) → TrackDetail</b></summary>

샘플, 커버, 리믹스를 포함한 트랙 상세 정보를 가져와요. 메인 트랙 페이지에는 카테고리당 3~5개가 표시돼요. 전체 목록이 필요하면 `get_all_samples` / `get_all_sampled_in` / `get_all_covers` / `get_all_remixes`를 사용하세요.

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

전체 URL 또는 상대 경로로 트랙 상세 정보를 가져와요.

```python
detail = client.get_track_detail_by_url("/Kanye-West/Bound-2/")
# 또는: client.get_track_detail_by_url("https://www.whosampled.com/Kanye-West/Bound-2/")
```
</details>

<details>
<summary><b>get_all_samples(artist: str, track: str) → List[Sample]</b></summary>

"See All" 페이지에서 이 곡이 샘플한 전체 곡 목록을 가져와요.
</details>

<details>
<summary><b>get_all_sampled_in(artist: str, track: str) → List[Sample]</b></summary>

이 곡을 샘플한 전체 곡 목록을 가져와요.
</details>

<details>
<summary><b>get_all_covers(artist: str, track: str) → List[Sample]</b></summary>

커버 버전을 가져와요. WhoSampled에 커버 전용 "See All" 페이지가 없기 때문에, 메인 트랙 페이지에 표시되는 커버 목록을 반환해요.
</details>

<details>
<summary><b>get_all_remixes(artist: str, track: str) → List[Sample]</b></summary>

리믹스를 가져와요. 커버와 마찬가지로 "See All" 페이지가 없어서 메인 트랙 페이지의 리믹스 목록을 반환해요.
</details>

<details>
<summary><b>get_artist(artist: str) → ArtistDetail</b></summary>

아티스트 페이지에서 통계, 별명, 소속 그룹, 인기 트랙을 가져와요.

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

전체 URL 또는 상대 경로로 아티스트 정보를 가져와요.

```python
artist = client.get_artist_by_url("/Kanye-West/")
```
</details>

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

상세 페이지에서 채워지는 연결 카운트 필드(`contains_samples_count`, `sampled_in_count`, `covered_in_count`, `remixed_in_count`)도 있어요.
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

## 예외 처리

| 예외 | 설명 |
|---|---|
| `WhoSampledError` | 모든 오류의 기본 예외 |
| `TrackNotFoundError` | 트랙 페이지가 404를 반환함 |
| `ArtistNotFoundError` | 아티스트 페이지가 404를 반환함 |
| `PageNotFoundError` | 일반 404 |
| `RateLimitError` | 재시도 후에도 429로 요청이 제한됨 |
| `ParseError` | HTML 구조가 예상과 달라 파싱 실패 |

모든 예외는 `WhoSampledError`를 상속해요.

### 예제: 곡의 전체 샘플 찾기

```python
from whosampled import WhoSampledClient

with WhoSampledClient(delay=2.0) as client:
    samples = client.get_all_samples("Wu-Tang Clan", "C.R.E.A.M.")
    for s in samples:
        print(f"{s.track_title} by {s.artist} ({s.year}) — {s.sample_type}")
```

### 예제: 검색 후 상세 정보까지 한 번에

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

### 예제: 아티스트 통계 가져오기

```python
from whosampled import WhoSampledClient

client = WhoSampledClient()
artist = client.get_artist("J Dilla")
print(f"{artist.name}: 샘플 {artist.total_samples}개, 커버 {artist.total_covers}개, 리믹스 {artist.total_remixes}개")
```

## 요청 제한 관리하기

WhoSampled는 요청이 잦은 IP를 제한하거나 차단할 수 있어요. 이 라이브러리는 요청 사이에 대기 시간을 두며, 기본값은 1초예요. 대량으로 요청해야 한다면 대기 시간을 늘려주세요.

```python
client = WhoSampledClient(delay=2.0)  # 요청 간 2초 대기
```

## 면책

이 라이브러리는 WhoSampled의 공개 웹 페이지를 스크랩해요. WhoSampled와 어떠한 제휴나 공식 관계도 없어요. 서버에 무리가 가지 않도록 요청 간 적절한 간격을 유지해 주세요. WhoSampled 사이트를 직접 방문하고 커뮤니티에 기여하는 것도 좋아요.

## 라이선스

MIT