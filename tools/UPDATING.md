# Every-other-day update (run by a scheduled Claude task)

Scope: halal desi (Pakistani, Indian, Bangladeshi, Afghan) and Middle Eastern restaurants, sweet shops and cafes
in the Dallas–Fort Worth and Greater Houston areas (about 60 miles). No grocery chains.

1. Search the web for places that opened or got press in the last few weeks: "new halal restaurant Dallas/Houston",
   "grand opening halal", "new Pakistani/Indian/Bangladeshi/Yemeni/Lebanese/Afghan restaurant", plus local
   food press (D Magazine, Dallas Observer, CultureMap, Houston Chronicle, Eater, HoustonEatz) and halal directories
   (Zabihah, HMS USA certified lists).
2. Keep only places with a halal signal you can cite: certification, the restaurant's own site or menu says halal
   or zabiha, or a reputable halal directory. Record halal = cert | full | partial | unv and a one-line halal_note
   naming the source. Skip anything permanently closed.
3. Write the finds to a CSV with the columns in tools/add_places.py, then run
   `pip install zipcodes && python3 tools/add_places.py new.csv`. It skips duplicates.
4. Check data.json still parses and index.html loads it, then commit to main with a message like
   "Add N new places (YYYY-MM-DD)". GitHub Pages republishes on its own.
5. If nothing new qualifies, still bump nothing and commit nothing.

## New restaurants (important)

When you add a place that opened in the last 24 months, record its opening month in
tools/ranking/opened.json (by id, with a note naming the source: grand-opening post, news article,
Zabihah openings blog, or the earliest dated photo or review). Then run
`python3 tools/ranking/rising.py data.json tools/ranking/opened.json`.
rising.py judges new places by how fast they earn good Google reviews instead of their total,
so a strong newcomer can enter a top 3 (shown with a "New" chip). It also keeps one branch per
brand in each list and tops up short lists from Google data.

## How the best-of lists are built

1. Muse research CSV (dish-specific reviews, community votes, press) sets the order: muse_merge.py.
2. Every place is checked on Google Maps (rating, review count, exact pin, open/closed):
   apply_verify.py. Permanently closed places are removed; temporarily closed ones are flagged and
   dropped from top 3s. alias.json lists duplicate or closed ids so they are not re-added.
3. rising.py applies the new-restaurant rule.
Halal evidence is required except for sweets and drinks.

## Photos

Each place can have `img` (a Google Maps photo URL, owner-tagged dish photo preferred, else the cover
photo) and `imgc` (credit). The app falls back to the illustration if a photo fails to load.
For a new place, open it on Google Maps, pick a clear food photo, and copy its
lh3.googleusercontent.com address without the "=w..." size part, adding "=w800-h500-k-no".
