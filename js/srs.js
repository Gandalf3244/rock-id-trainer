// Spaced-repetition scheduler.
//
// The approach combines the study techniques with the strongest evidence:
//  * Retrieval practice: you always try to name the specimen before seeing it.
//  * Successive relearning: a new or missed specimen comes back a few cards
//    later, then a bit later again, until you name it 3 times in a row.
//  * Expanding spacing: once learned, it returns after 1 day, then increasingly
//    longer gaps (about x2.5 each time), shrinking again whenever you miss.
//  * Interleaving: specimens are mixed, so you learn to tell look-alikes apart.
//  * Varied examples: every time a specimen returns it uses a different photo.
(function () {
  "use strict";

  const DAY = 86400000;
  const LEARN_STEPS = [3, 8, 18];  // cards until it reappears, per learning step
  const MAX_LEARNING = 7;          // new cards in rotation at once
  const MAX_INTERVAL = 30;         // days

  function blankCard() {
    return { state: "new", step: 0, dueTurn: 0, due: 0, ivl: 0, ease: 2.5, reps: 0,
             lapses: 0, seen: 0, right: 0, last: 0, photo: -1, confused: {} };
  }

  class Scheduler {
    constructor(store, pool) {
      this.s = store;        // persistent object: {turn, cards:{}, order:[]}
      this.pool = pool;      // array of specimen ids currently enabled
      this.lastId = null;
    }
    card(id) {
      return this.s.cards[id] || (this.s.cards[id] = blankCard());
    }
    counts() {
      const now = Date.now();
      let nw = 0, learning = 0, due = 0, known = 0;
      for (const id of this.pool) {
        const c = this.s.cards[id];
        if (!c || c.state === "new") nw++;
        else if (c.state === "learning") learning++;
        else { known++; if (c.due <= now) due++; }
      }
      return { new: nw, learning, due, known, total: this.pool.length };
    }
    newOrder() {
      // Stable shuffled order for introducing new specimens.
      const have = new Set(this.s.order);
      const missing = this.pool.filter(id => !have.has(id));
      for (let i = missing.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [missing[i], missing[j]] = [missing[j], missing[i]];
      }
      this.s.order.push(...missing);
      const inPool = new Set(this.pool);
      return this.s.order.filter(id => inPool.has(id));
    }
    next() {
      const now = Date.now(), turn = this.s.turn;
      const notLast = id => id !== this.lastId || this.pool.length < 2;
      const learning = [], reviewDue = [];
      for (const id of this.pool) {
        const c = this.s.cards[id];
        if (!c || !notLast(id)) continue;
        if (c.state === "learning") learning.push(id);
        else if (c.state === "review" && c.due <= now) reviewDue.push(id);
      }
      learning.sort((a, b) => this.card(a).dueTurn - this.card(b).dueTurn);
      // 1. A learning card whose gap has passed.
      if (learning.length && this.card(learning[0]).dueTurn <= turn) return { id: learning[0], why: "relearn" };
      // 2. A review card that is due (most overdue first, relative to interval).
      if (reviewDue.length) {
        reviewDue.sort((a, b) => {
          const A = this.card(a), B = this.card(b);
          return (A.due - now) / (A.ivl || 1) - (B.due - now) / (B.ivl || 1);
        });
        return { id: reviewDue[0], why: "review" };
      }
      // 3. Introduce a new specimen if there's room in the rotation.
      const learningCount = this.pool.filter(id => this.s.cards[id] && this.s.cards[id].state === "learning").length;
      if (learningCount < MAX_LEARNING) {
        const nw = this.newOrder().find(id => (!this.s.cards[id] || this.s.cards[id].state === "new") && notLast(id));
        if (nw) return { id: nw, why: "new" };
      }
      // 4. Otherwise the learning card that is closest to due.
      if (learning.length) return { id: learning[0], why: "relearn" };
      // 5. All caught up: extra practice, weighted toward weak specimens.
      const known = this.pool.filter(id => this.s.cards[id] && notLast(id));
      if (!known.length) return null;
      const weight = id => {
        const c = this.card(id);
        const acc = c.seen ? c.right / c.seen : 0;
        return 1 + (1 - acc) * 4 + c.lapses + Math.max(0, (2.5 - c.ease) * 3) + (now - c.last) / (7 * DAY);
      };
      let total = known.reduce((t, id) => t + weight(id), 0), r = Math.random() * total;
      for (const id of known) { r -= weight(id); if (r <= 0) return { id, why: "extra" }; }
      return { id: known[known.length - 1], why: "extra" };
    }
    // quality: "good" (right, no help), "hard" (right with hints / after a retry), "again" (wrong)
    answer(id, quality, guessId) {
      const c = this.card(id), now = Date.now();
      this.s.turn++;
      this.lastId = id;
      c.seen++; c.last = now;
      if (quality !== "again") c.right++;
      if (quality === "again" && guessId && guessId !== id) c.confused[guessId] = (c.confused[guessId] || 0) + 1;

      if (c.state === "new" || c.state === "learning") {
        if (c.state === "new") { c.state = "learning"; c.step = 0; }
        if (quality === "again") c.step = 0;
        else if (quality === "good" || c.seen > 1) c.step++;
        if (c.step >= LEARN_STEPS.length) {
          c.state = "review";
          c.ivl = c.lapses ? 1 : (quality === "good" ? 1 : 0.5);
          c.due = now + c.ivl * DAY;
          c.reps++;
        } else {
          c.dueTurn = this.s.turn + LEARN_STEPS[c.step];
        }
        return;
      }
      // Review card.
      if (quality === "again") {
        c.lapses++;
        c.ease = Math.max(1.3, c.ease - 0.2);
        c.state = "learning"; c.step = 0;
        c.dueTurn = this.s.turn + LEARN_STEPS[0];
        c.ivl = Math.max(1, c.ivl * 0.3);
        return;
      }
      const early = c.due > now; // extra practice before it was due
      if (quality === "hard") {
        c.ease = Math.max(1.3, c.ease - 0.15);
        if (!early) c.ivl = Math.min(MAX_INTERVAL, Math.max(1, c.ivl * 1.2));
      } else {
        if (!early) c.ivl = Math.min(MAX_INTERVAL, Math.max(1, c.ivl * c.ease));
        else c.ease = Math.min(3, c.ease + 0.02);
      }
      c.reps++;
      c.due = now + c.ivl * DAY;
    }
    // Pick a photo index different from the one shown last time.
    photoFor(id, n) {
      const c = this.card(id);
      if (n <= 1) return 0;
      let p;
      do { p = Math.floor(Math.random() * n); } while (p === c.photo);
      return p;
    }
    mastery(id) {
      const c = this.s.cards[id];
      if (!c || c.state === "new") return "new";
      if (c.state === "learning") return "learning";
      return c.ivl >= 7 ? "mastered" : "known";
    }
  }

  window.SRS = { Scheduler, blankCard, LEARN_STEPS };
})();
