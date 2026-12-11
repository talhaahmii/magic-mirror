#!/usr/bin/env python3
import argparse
import json
import subprocess

import requests


FORMAT_SELECTOR = (
    "18"
    "/best[height<=480][ext=mp4][vcodec^=avc1][acodec!=none]"
)


def main():
    parser = argparse.ArgumentParser(
        description="Test YouTube Data API search and yt-dlp stream resolution"
    )
    parser.add_argument("--config", default="/etc/magic-mirror/config.json")
    parser.add_argument("--query", default="Me at the zoo")
    args = parser.parse_args()

    with open(args.config, encoding="utf-8") as config_file:
        api_key = str(json.load(config_file).get("youtubeApiKey", "")).strip()
    if not api_key:
        raise RuntimeError(f"No youtubeApiKey in {args.config}")

    response = requests.get(
        "https://www.googleapis.com/youtube/v3/search",
        params={
            "part": "snippet",
            "type": "video",
            "maxResults": 5,
            "q": args.query,
            "key": api_key,
        },
        timeout=20,
    )
    response.raise_for_status()
    video_ids = [
        item["id"]["videoId"]
        for item in response.json().get("items", [])
        if item.get("id", {}).get("videoId")
    ]
    if not video_ids:
        raise RuntimeError(f"YouTube search returned no videos for {args.query!r}")
    video_id = video_ids[0]
    print(f"YouTube search passed: {video_id}", flush=True)

    result = subprocess.run(
        [
            "yt-dlp",
            "--no-playlist",
            "--no-warnings",
            "--js-runtimes",
            "quickjs:/usr/bin/qjs",
            "--extractor-args",
            "youtube:player_client=tv",
            "--socket-timeout",
            "15",
            "--format",
            FORMAT_SELECTOR,
            "--get-url",
            "--",
            f"https://www.youtube.com/watch?v={video_id}",
        ],
        capture_output=True,
        text=True,
        timeout=90,
    )
    if result.stderr:
        print(result.stderr, flush=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"yt-dlp resolution failed with exit code {result.returncode}"
        )
    stream_url = result.stdout.splitlines()[0].strip() if result.stdout else ""
    if not stream_url.startswith(("https://", "http://")):
        raise RuntimeError("yt-dlp did not return a playable stream URL")
    print("yt-dlp live stream resolution passed", flush=True)


if __name__ == "__main__":
    main()
