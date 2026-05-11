import requests
from bs4 import BeautifulSoup
import re
import pandas as pd
from collections import Counter
from music21 import stream, chord, harmony, roman, key as mkey
from sklearn.metrics import precision_score, recall_score, f1_score, accuracy_score  

##########################
# Load CSV dataset
##########################
csv_file = r"D:\VIT\4th Year\Sem 7\Recommender System\Project\top10.csv"
df = pd.read_csv(csv_file, encoding='latin1')
df.columns = [col.strip() for col in df.columns]

##########################
# STEP 1: Scrape Kworb Top 3 songs
##########################
KWORB_URL = "https://kworb.net/spotify/country/in_weekly.html"

r = requests.get(KWORB_URL, timeout=15)
r.raise_for_status()
soup = BeautifulSoup(r.text, "lxml")
table = soup.find("table")
rows = table.find_all("tr")[1:]

top_songs = []
for row in rows:
    cols = row.find_all("td")
    if len(cols) >= 3:
        rank = int(cols[0].text.strip())
        title = cols[1].text.strip()
        artist = cols[2].text.strip()
        if rank <= 3:
            top_songs.append({"rank": rank, "title": title, "artist": artist})
    if len(top_songs) == 3:
        break

for song in top_songs:
    print(f"\nTop {song['rank']} song: {song['title']} by {song['artist']}")

##########################
# STEP 2: Normalize text for matching
##########################
def normalize_text(text):
    s = text.lower()
    s = re.sub(r'\(.*?\)', '', s)
    s = re.sub(r'ft\..*|feat\..*', '', s)
    s = re.sub(r'[^a-z0-9\s-]', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s

def find_song_in_csv(title, artist, df):
    norm_title = normalize_text(title)
    norm_artist = normalize_text(artist)
    for idx, row in df.iterrows():
        row_text = normalize_text(row['Artist and Title'])
        if norm_title in row_text and norm_artist in row_text:
            return row
    return None

##########################
# STEP 3: Functions for analysis
##########################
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
    k = s.analyze('key')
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
        return [tuple(seq[i:i+n]) for i in range(len(seq)-n+1)]
    
    ngrams_count = Counter(ngrams(roman_sequence, 4))
    most_common = ngrams_count.most_common(3)
    
    if most_common:
        recommended_pattern = most_common[0][0]
        final_chords = [roman.RomanNumeral(rn, song_key).pitches[0].name for rn in recommended_pattern]
        return recommended_pattern, final_chords
    return None, None

# STEP 3.5: Evaluation Function (With Accuracy)
def evaluate_recommendations(predictions, ground_truths):
    y_true, y_pred = [], []
    total_with_recommendation = 0
    for pred, truth in zip(predictions, ground_truths):
        if pred is not None:
            total_with_recommendation += 1
            unique_chords = set(pred + truth)
            for chord_name in unique_chords:
                y_true.append(1 if chord_name in truth else 0)
                y_pred.append(1 if chord_name in pred else 0)
    if not y_true:
        print("\n⚠️ No valid data for evaluation.")
        return
    accuracy = accuracy_score(y_true, y_pred)
    precision = precision_score(y_true, y_pred)
    recall = recall_score(y_true, y_pred)
    f1 = f1_score(y_true, y_pred)
    coverage = total_with_recommendation / len(predictions)
    print("\n📊 Evaluation Metrics:")
    print(f"Accuracy:  {accuracy:.3f}")
    print(f"Precision: {precision:.3f}")
    print(f"Recall:    {recall:.3f}")
    print(f"F1-Score:  {f1:.3f}")
    print(f"Coverage:  {coverage:.3f}")

##########################
# STEP 4: Process top 3 songs
##########################
predictions = []
ground_truths = []

for song in top_songs:
    print(f"\nProcessing Top {song['rank']}: {song['title']} by {song['artist']}")
    
    row = find_song_in_csv(song['title'], song['artist'], df)
    
    if row is None:
        print("No chords found in dataset. Using default C G Am F.")
        chord_sequence = ["C", "G", "Am", "F"]
        song_scale = 'C'
        genre = 'Unknown'
    else:
        chord_sequence = str(row['Chord Progression']).split()
        song_scale = row['Scale']
        genre = row['Genre']
        print(f"Genre: {genre}, Scale: {song_scale}")
        print("Chord progression from dataset:", chord_sequence)

    song_key = guess_key(chord_sequence)
    if not song_key:
        song_key = mkey.Key(song_scale)
    
    roman_sequence = chords_to_roman(chord_sequence, song_key)
    recommended_pattern, final_chords = recommend_progression(roman_sequence, song_key)
    
    print("Detected key:", song_key.tonic.name, song_key.mode)
    print("Roman numeral sequence:", roman_sequence)
    
    if recommended_pattern:
        print("Recommended Roman progression:", recommended_pattern)
        print("Recommended chords in key:", final_chords)
    else:
        print("Could not find frequent patterns for recommendation.")
    
    # Collect for evaluation
    ground_truths.append(chord_sequence)
    predictions.append(final_chords)

##########################
# ✅ STEP 5: Print Evaluation Metrics in Terminal
##########################
evaluate_recommendations(predictions, ground_truths)
