# Playlist Sequencer CLI

Intelligent song ordering based on audio features. Takes a list of songs, extracts BPM/energy/key data, and outputs an optimally sequenced tracklist that minimizes transition friction and enforces a configurable energy arc.

## Setup

```bash
conda create -n playlist-seq python=3.11 -y
conda activate playlist-seq
pip install -r requirements.txt
pip install -e .
```

For local audio analysis (optional):
```bash
pip install essentia
```

## Usage

```bash
playlist-seq input.json --title "My Playlist" --arc wind-down --viz
```

### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--title` | (required) | Playlist name |
| `--arc` | `none` | Energy arc: `none`, `wind-down`, `build-up`, `peak-valley` |
| `--arc-target` | — | Custom arc: comma-separated target energies (e.g., `0.8,0.6,0.4`) |
| `--weights` | `0.25,0.50,0.25` | BPM, Energy, Key weights |
| `--optimizer` | `greedy` | Algorithm: `greedy`, `greedy+2opt` |
| `--audio-dir` | — | Path to local audio files for Essentia |
| `--spotify` | — | Spotify playlist URL |
| `--output` | stdout | Output file (.json or .txt) |
| `--viz` | off | Print ASCII energy curve |

### Input Format

JSON array of track objects:
```json
[
  {
    "artist": "Radiohead",
    "title": "Weird Fishes / Arpeggi",
    "bpm": 153,
    "energy": 0.72,
    "key": "8B"
  }
]
```

Any field set to a non-null value acts as a manual override and skips lookup for that feature.

### Spotify Import

Set your credentials and pass a playlist URL:
```bash
export SPOTIPY_CLIENT_ID=your_id
export SPOTIPY_CLIENT_SECRET=your_secret
playlist-seq input.json --title "My Playlist" --spotify "https://open.spotify.com/playlist/..."
```

## Example

```bash
playlist-seq examples/sample_playlist.json \
  --title "laying on the couch after the longest day" \
  --arc wind-down --optimizer greedy+2opt --viz
```

## Development

```bash
conda activate playlist-seq
pip install -e ".[dev]"
pytest
```
