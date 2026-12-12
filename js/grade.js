// Answer grading: typo-tolerant, but never accepts a different specimen's name,
// and recognises "right family, not specific enough" answers.
(function () {
  "use strict";

  // General names that cover several specimens. Typing one of these for one of
  // its members earns "be more specific" instead of "wrong".
  const GENERIC = {
    "quartz": ["aventurine", "agate", "amethyst", "citrine", "jasper", "milkyquartz", "opal", "rockcrystal", "rosequartz", "smokyquartz", "tigerseye"],
    "chalcedony": ["jasper"],
    "gypsum": ["alabaster", "satinspar", "selenite"],
    "coal": ["anthracite", "bituminous", "lignite"],
    "limestone": ["chalk", "coquina", "fossillimestone", "ooliticlimestone", "travertine"],
    "sandstone": ["arkose", "greywacke", "quartzsandstone"],
    "schist": ["garnetschist", "micaschist", "talcschist"],
    "talc": ["talcschist"],
    "feldspar": ["albite", "labradorite", "amazonite", "orthoclase"],
    "plagioclase": ["albite", "labradorite"],
    "plagioclase feldspar": ["albite", "labradorite"],
    "potassium feldspar": ["amazonite"],
    "k feldspar": ["amazonite"],
    "microcline": ["amazonite"],
    "garnet": ["almandine", "grossular"],
    "mica": ["biotite", "lepidolite", "muscovite"],
    "amphibole": ["actinolite", "hornblende", "tremolite"],
    "pyroxene": ["augite", "rhodonite", "spodumene"],
    "apatite": ["pyromorphite", "vanadinite"],
    "iron oxide": ["hematite", "magnetite", "goethite"],
  };

  // Words people tack on that shouldn't affect the grade.
  const FILLER = new Set(["the", "a", "an", "rock", "mineral", "variety", "stone", "specimen", "crystal", "crystals", "of"]);

  function norm(s) {
    return s.toLowerCase()
      .normalize("NFD").replace(/[̀-ͯ]/g, "")
      .replace(/[’'`]/g, "")
      .replace(/&/g, " and ")
      .replace(/[^a-z0-9]+/g, " ")
      .trim().replace(/\s+/g, " ");
  }
  function stripFiller(s) {
    const w = s.split(" ").filter(x => !FILLER.has(x));
    return w.length ? w.join(" ") : s;
  }

  // Damerau-Levenshtein (optimal string alignment) distance.
  function dist(a, b) {
    const m = a.length, n = b.length;
    if (Math.abs(m - n) > 4) return 99;
    const d = [];
    for (let i = 0; i <= m; i++) { d[i] = [i]; }
    for (let j = 0; j <= n; j++) d[0][j] = j;
    for (let i = 1; i <= m; i++) {
      for (let j = 1; j <= n; j++) {
        const c = a[i - 1] === b[j - 1] ? 0 : 1;
        d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + c);
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1])
          d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
      }
    }
    return d[m][n];
  }
  function tolerance(len) {
    if (len <= 4) return 0;
    if (len <= 6) return 1;
    if (len <= 10) return 2;
    return 3;
  }

  // Build the answer table: normalized answer -> specimen id.
  function answersFor(sp, stripped) {
    const out = new Set();
    const add = s => { const n = norm(s); if (n) out.add(stripped ? stripFiller(n) : n); };
    add(sp.name);
    const noParen = sp.name.replace(/\(.*?\)/g, "");
    add(noParen);
    (sp.name.match(/\((.*?)\)/g) || []).forEach(p => add(p.slice(1, -1)));
    noParen.split("/").forEach(add);
    (sp.accept || []).forEach(add);
    return [...out].filter(Boolean);
  }

  let TABLE = null; // [{ans, id}]
  function table(specimens) {
    if (TABLE) return TABLE;
    TABLE = [];
    const claimed = new Map();
    specimens.forEach(sp => answersFor(sp, false).forEach(ans => { TABLE.push({ ans, id: sp.id }); claimed.set(ans, sp.id); }));
    // Filler-stripped variants ("dolomite rock" -> "dolomite") only if no other specimen owns that name.
    specimens.forEach(sp => answersFor(sp, true).forEach(ans => {
      const owner = claimed.get(ans);
      if (owner === undefined) { TABLE.push({ ans, id: sp.id }); claimed.set(ans, sp.id); }
    }));
    return TABLE;
  }

  function closest(forms, entries) {
    // Returns entries sorted by best distance (ignoring spaces too).
    const res = [];
    for (const e of entries) {
      let best = 99;
      for (const f of forms) {
        best = Math.min(best, dist(f, e.ans), dist(f.replace(/ /g, ""), e.ans.replace(/ /g, "")));
      }
      res.push({ ...e, d: best });
    }
    return res.sort((a, b) => a.d - b.d);
  }

  /**
   * grade(input, target, specimens) ->
   *   {result: "correct"|"partial"|"wrong", typo: bool, guessId: id|null, note: string}
   */
  function grade(input, target, specimens) {
    const raw = norm(input);
    if (!raw) return { result: "wrong", guessId: null, note: "" };
    const forms = [...new Set([raw, stripFiller(raw)])];
    const T = table(specimens);
    const mine = T.filter(e => e.id === target.id);

    // 1. Exact match for this specimen.
    if (mine.some(e => forms.includes(e.ans))) return { result: "correct", typo: false, guessId: target.id };

    // 2. A general name that covers this specimen.
    for (const f of forms) {
      if (GENERIC[f] && GENERIC[f].includes(target.id))
        return { result: "partial", guessId: null, note: `"${input.trim()}" is the right family. Which one exactly?` };
    }

    // 3. Exact match for a different specimen.
    const other = T.find(e => e.id !== target.id && forms.includes(e.ans));
    if (other) return { result: "wrong", guessId: other.id };

    // 4. Typo tolerance. Accept only if this specimen is the unique closest match.
    const ranked = closest(forms, T);
    const bestMine = ranked.find(e => e.id === target.id);
    const bestOther = ranked.find(e => e.id !== target.id);
    if (bestMine && bestMine.d <= tolerance(bestMine.ans.length) && (!bestOther || bestMine.d < bestOther.d)) {
      return { result: "correct", typo: true, guessId: target.id };
    }

    // 5. Misspelled general name.
    for (const [g, ids] of Object.entries(GENERIC)) {
      if (!ids.includes(target.id)) continue;
      if (forms.some(f => dist(f, g) <= tolerance(g.length)))
        return { result: "partial", guessId: null, note: `"${input.trim()}" is the right family. Which one exactly?` };
    }

    // 6. Wrong. Report what they probably meant, if it's close to a real name.
    const guess = bestOther && bestOther.d <= tolerance(bestOther.ans.length) ? bestOther.id : null;
    return { result: "wrong", guessId: guess };
  }

  window.Grader = { grade, norm, dist, answersFor };
})();
