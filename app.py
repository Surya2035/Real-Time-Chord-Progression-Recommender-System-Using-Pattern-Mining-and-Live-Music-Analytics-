# -------------------------------------------------------------------
# Chord Recommendation Dashboard
# -------------------------------------------------------------------

import requests
from bs4 import BeautifulSoup
import re
import pandas as pd
from collections import Counter
from music21 import stream, chord, harmony, roman, key as mkey
from flask import Flask, render_template, request

app = Flask(__name__)

# ----------------------------- #
# Load CSV dataset
# ----------------------------- #
csv_file = r"D:\VIT\4th Year\Sem 7\Real-Time Analysis\Project\top10.csv"
df = pd.read_csv(csv_file, encoding="latin1")
df.columns = [col.strip() for col in df.columns]


# ----------------------------- #
# Scrape Kworb Top 10 songs
# ----------------------------- #
def get_kworb_top_songs(limit=10):
    KWORB_URL = "https://kworb.net/spotify/country/in_weekly.html"
    r = requests.get(KWORB_URL, timeout=15)
    soup = BeautifulSoup(r.text, "lxml")
    rows = soup.find("table").find_all("tr")[1:]

    top_songs = []
    for row in rows[:limit]:
        cols = row.find_all("td")
        if len(cols) >= 3:
            rank = int(cols[0].text.strip())
            title = cols[1].text.strip()
            artist = cols[2].text.strip()
            top_songs.append({"rank": rank, "title": title, "artist": artist})
    return top_songs


# ----------------------------- #
# Utility functions
# ----------------------------- #
def normalize_text(text):
    s = text.lower()
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(r"ft\..*|feat\..*", "", s)
    s = re.sub(r"[^a-z0-9\s-]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def find_song_in_csv(title, artist):
    norm_title = normalize_text(title)
    norm_artist = normalize_text(artist)
    for _, row in df.iterrows():
        row_text = normalize_text(row["Artist and Title"])
        if norm_title in row_text and norm_artist in row_text:
            return row
    return None


# ----------------------------- #
# Music analysis functions
# ----------------------------- #
def guess_key(chord_names):
    s = stream.Stream()
    for ch in chord_names:
        try:
            cs = harmony.ChordSymbol(ch)
            if cs.pitches:
                s.append(chord.Chord(cs.pitches))
        except:
            pass
    if len(s) == 0:
        return None
    k = s.analyze("key")
    return k


def chords_to_roman(chords, key_obj):
    roman_seq = []
    for ch in chords:
        try:
            cs = harmony.ChordSymbol(ch)
            c = chord.Chord(cs.pitches)
            rn = roman.romanNumeralFromChord(c, key_obj)
            roman_seq.append(rn.figure)
        except:
            pass
    return roman_seq


def recommend_progression(roman_sequence, song_key):
    def ngrams(seq, n):
        return [tuple(seq[i : i + n]) for i in range(len(seq) - n + 1)]

    ngrams_count = Counter(ngrams(roman_sequence, 4))
    most_common = ngrams_count.most_common(3)

    if most_common:
        recommended_pattern = most_common[0][0]
        final_chords = [
            roman.RomanNumeral(rn, song_key).pitches[0].name
            for rn in recommended_pattern
        ]
        return recommended_pattern, final_chords
    return None, None


# ----------------------------- #
# Flask Routes
# ----------------------------- #
@app.route("/")
def index():
    top_songs = get_kworb_top_songs()
    return render_template("index.html", top_songs=top_songs)


@app.route("/analyze")
def analyze():
    top_songs = get_kworb_top_songs(3)
    results = []

    for song in top_songs:
        row = find_song_in_csv(song["title"], song["artist"])
        if row is not None:
            chord_sequence = str(row["Chord Progression"]).split()
            song_scale = row["Scale"]
            genre = row["Genre"]
        else:
            chord_sequence = ["C", "G", "Am", "F"]
            song_scale = "C"
            genre = "Unknown"

        song_key = guess_key(chord_sequence)
        if not song_key:
            song_key = mkey.Key(song_scale)

        roman_seq = chords_to_roman(chord_sequence, song_key)
        pattern, final_chords = recommend_progression(roman_seq, song_key)

        results.append(
            {
                "title": song["title"],
                "artist": song["artist"],
                "genre": genre,
                "scale": song_scale,
                "chords": chord_sequence,
                "roman": roman_seq,
                "pattern": pattern,
                "recommended": final_chords,
            }
        )

    return render_template("analyze.html", results=results)


# ----------------------------- #
# Run the app
# ----------------------------- #
if __name__ == "__main__":
    app.run(debug=True)
