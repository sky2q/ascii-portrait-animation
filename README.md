# ASCII Portrait Animation

Turn any photo into an animated **close-up ASCII portrait video** using pure Python code — no AI video generator.

Thousands of coloured ASCII characters (`. : - = + * # % @`) fly in from all directions and slowly join together to form the portrait. After landing, the portrait keeps moving with a gentle breathing wave and a soft colour pulse.

## What you need

- Python 3
- `pillow` and `numpy`
- `ffmpeg` installed and on your PATH

```bash
pip install -r requirements.txt
```

## How to run

```bash
python3 ascii_portrait.py photo.jpg
```

That creates `ascii-portrait.mp4` — a 10-second, 720×960 (portrait / reel size) video.

### Options

```bash
# Choose the output file and length
python3 ascii_portrait.py photo.jpg -o my-video.mp4 --duration 12

# Tighter close-up: crop a region of the photo first (x,y,width,height)
python3 ascii_portrait.py photo.jpg --crop 205,325,565,753

# More characters = more detail
python3 ascii_portrait.py photo.jpg --cols 120 --rows 160
```

Run `python3 ascii_portrait.py --help` to see every option.

## Adding a song

The video is created **without audio** on purpose. Add any song you like afterwards — for example, when posting it as an Instagram reel, pick the track from Instagram's audio library so it stays licensed.

## How it works

1. The photo is cropped to a close-up and resized to the video size.
2. It is divided into a grid (96×128 by default). Each cell becomes one ASCII character, chosen by brightness and coloured from the photo.
3. Every character starts at a random point outside the frame and flies to its place with an ease-out curve and its own small delay.
4. A sine wave keeps the finished portrait gently "breathing", and each frame is piped straight into `ffmpeg` to build the MP4.
