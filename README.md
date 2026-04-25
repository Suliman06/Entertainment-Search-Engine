
# Entertainment Search Engine - visual dataset update

This version uses:
- movies dataset with TMDB posters
- TV dataset with TMDB posters
- games dataset from `games_metadata_5k.csv` with direct online `cover_image` URLs
- music dataset from `playlist.csv`

## Important note for music images
Your playlist dataset includes `images_path` values like `./images/song_name.jpg`.
Those are local file paths, not public web URLs.

This project is prepared to use them through `/music-images/<filename>`, but for them to display you must copy the actual image files into:

`music_images/`

If you do not add those files, the app falls back to live artwork lookup or generated covers.

## Run
```bash
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

Open:
- http://127.0.0.1:8000
- http://127.0.0.1:8000/docs
