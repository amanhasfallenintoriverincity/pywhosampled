"""Example usage of the whosampled library."""

from whosampled import WhoSampledClient


def main():
    client = WhoSampledClient(delay=1.5)

    print("=" * 60)
    print("1. Search for a track")
    print("=" * 60)
    results = client.search("Kanye West Bound 2")
    print(f"\nTop hit: {results.top_hit}")
    print(f"\nTracks found: {len(results.tracks)}")
    for t in results.tracks:
        print(f"  - {t.full_title} ({t.year}) [URL: {t.url}]")

    print("\n" + "=" * 60)
    print("2. Get track details (samples, covers, remixes)")
    print("=" * 60)
    detail = client.get_track_detail("Kanye West", "Bound 2")
    print(f"\nTrack: {detail.track.full_title}")
    print(f"  Year: {detail.track.year}")
    print(f"  Album: {detail.track.album}")
    print(f"  Genre: {detail.track.genre}")
    print(f"  Producers: {', '.join(detail.track.producers)}")
    print(f"  Tags: {', '.join(detail.track.tags)}")

    print(f"\nContains samples of ({len(detail.samples)}):")
    for s in detail.samples:
        print(f"  - {s.track_title} by {s.artist} ({s.year}) [{s.sample_type}]")

    print(f"\nSampled in ({len(detail.sampled_in)}):")
    for s in detail.sampled_in:
        print(f"  - {s.track_title} by {s.artist} ({s.year}) [{s.sample_type}]")

    print(f"\nCovered in ({len(detail.covers)}):")
    for s in detail.covers:
        print(f"  - {s.track_title} by {s.artist} ({s.year}) [{s.sample_type}]")

    print("\n" + "=" * 60)
    print("3. Get ALL samples (full list via See All page)")
    print("=" * 60)
    all_samples = client.get_all_samples("Kanye West", "Bound 2")
    print(f"\nTotal samples found: {len(all_samples)}")
    for s in all_samples:
        print(f"  - {s.track_title} by {s.artist} ({s.year}) [{s.sample_type}]")

    print("\n" + "=" * 60)
    print("4. Get artist info")
    print("=" * 60)
    artist = client.get_artist("Kanye West")
    print(f"\nName: {artist.name}")
    print(f"Real Name: {artist.real_name}")
    print(f"Aliases: {', '.join(artist.aliases)}")
    print(f"Groups: {', '.join(artist.groups)}")
    print(f"Total samples: {artist.total_samples}")
    print(f"Total covers: {artist.total_covers}")
    print(f"Total remixes: {artist.total_remixes}")
    print(f"\nTop tracks:")
    for t in artist.tracks[:5]:
        print(f"  - {t.title} ({t.year}) by {t.artist}")

    print("\n" + "=" * 60)
    print("5. Using context manager")
    print("=" * 60)
    with WhoSampledClient() as c:
        detail = c.get_track_detail("Eminem", "My Name Is")
        print(f"\n{detail.track.full_title}")
        print(f"  Samples: {len(detail.samples)}")
        for s in detail.samples:
            print(f"    - {s}")

    client.close()
    print("\nDone!")


if __name__ == "__main__":
    main()