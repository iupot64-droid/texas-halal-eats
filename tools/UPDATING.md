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

Best-of rankings use Google rating weighted by review count: score = (rating*reviews + 4.3*150)/(reviews+150),
minimum 40 reviews, halal evidence required (except sweets and drinks). Each pick has a "why" line.
