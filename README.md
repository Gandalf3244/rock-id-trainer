# Rock & Mineral ID Trainer

A photo-ID practice site for the **2027 Science Olympiad (Division C) Rocks and Minerals list**.
Each specimen has 10+ real photos; you type the most specific name on the list and the site schedules
what to review using spaced repetition.

## Features

- **Every specimen on the list**, down to the most specific name (Selenite, not Gypsum; Anthracite, not Coal).
  A setting turns the State/Nationals-only (*) specimens on or off.
- **Typo-tolerant grading**: small misspellings count, alternate names on the list count
  (Celestite/Celestine, Chert/Flint, Potassium feldspar…), but a different specimen's name never does.
  A general name ("Gypsum", "Coal", "Feldspar") gets one more try at the exact name and counts as a miss.
- **Hints** that reveal one clue at a time: rock or mineral and its class, key properties, then the first letter.
- **New photo** shows a different specimen photo; every review uses a different photo, so you learn the mineral, not the picture.
- **Spaced repetition**: missed specimens come back a few cards later until you get them 3 times in a row,
  then after 1 day and growing gaps. Specimens are interleaved so you learn to tell look-alikes apart.
- When you answer wrong, it shows what the specimen you named looks like, for comparison.
- **Progress** saves in your browser, with a mastery map and a "most mixed up" list.

## Photos

All photos come from [Wikimedia Commons](https://commons.wikimedia.org/) under free licenses
(CC BY, CC BY-SA, CC0, public domain), resized for the web. Each photo's author and license is shown after you answer,
and all of them are listed on [credits.html](credits.html).

## Rebuilding the photo set

```
python tools/crawl.py            # collect candidates + contact sheets (tools/sheets/)
python tools/build.py            # download the picks in tools/picks.txt, write js/data.js and credits.html
```

`tools/specimens.json` holds the specimen list, accepted answers and hint text.
