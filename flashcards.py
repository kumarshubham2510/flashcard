"""Minimalist animated flashcards from a CSV or JSON file.

Usage:  python flashcards.py              (uses words.csv in the same folder)
        python flashcards.py other.json   (uses another file)
        python flashcards.py --export     (saves index.html for web hosting)
"""
import csv
import json
import sys
import tempfile
import webbrowser
from pathlib import Path

def load_cards(path):
    """Return a list of (word, meaning, example, synonyms) tuples. The last two may be empty."""
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):                  # {"word": "meaning"}
            rows = [(word, meaning, None, None) for word, meaning in data.items()]
        elif isinstance(data, list):                # [{"word":..., "meaning":..., "example":...}]
            rows = []
            for item in data:
                if not isinstance(item, dict):
                    raise ValueError("Each list item must be an object with 'word' and 'meaning'.")
                item = {k.lower(): v for k, v in item.items()}
                rows.append((item.get("word"), item.get("meaning"), item.get("example"), item.get("synonyms")))
        else:
            raise ValueError("JSON must be an object or a list.")
    elif suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as f:
            lines = [r for r in csv.reader(f) if any(c.strip() for c in r)]
        columns = [0, 1, 2, 3]                      # word, meaning, example, synonyms
        if lines:
            header = [c.strip().lower() for c in lines[0]]
            if "word" in header and "meaning" in header:
                columns = [header.index("word"), header.index("meaning"),
                           header.index("example") if "example" in header else None,
                           header.index("synonyms") if "synonyms" in header else None]
                lines = lines[1:]
        rows = [[r[i] if i is not None and i < len(r) else None for i in columns]
                for r in lines]
    else:
        raise ValueError("Please choose a .csv or .json file.")

    rows = [[w, m, e, ", ".join(y) if isinstance(y, list) else y] for w, m, e, y in rows]
    cards = [tuple(str(v or "").strip() for v in row) for row in rows]
    cards = [c for c in cards if c[0] and c[1]]
    if not cards:
        raise ValueError("No word/meaning pairs found in the file.")
    return cards


def load_confusing():
    """Read confusing.csv (optional) into cards of the form 'Word / vs Other'."""
    path = Path(__file__).resolve().with_name("confusing.csv")
    if not path.exists():
        return []
    cards = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            other, sep, difference = (row.get("confusable_words") or "").partition(":")
            if row.get("word") and sep:
                cards.append((f"{row['word'].strip()}\nvs {other.strip()}", difference.strip(), "", ""))
    return cards


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Flashcards</title>
<style>
:root{color-scheme:light;--bg:#f5f5f7;--card:#fff;--ink:#1d1d1f;--mute:#86868b;--line:#e5e5ea;--blue:#0071e3;--green:#34c759;--red:#ff3b30;--soft:rgba(120,120,128,.12)}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Inter","Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink);min-height:100vh;display:grid;place-items:center;padding:24px;-webkit-font-smoothing:antialiased;overflow-x:hidden}
main{width:100%;max-width:520px;text-align:center}
[hidden]{display:none!important}
header{display:flex;justify-content:space-between;color:var(--mute);font-size:14px;font-variant-numeric:tabular-nums}
.bar{height:4px;background:var(--soft);border-radius:4px;margin:12px 0 28px;overflow:hidden}
.bar i{display:block;height:100%;width:0;background:var(--blue);border-radius:4px;transition:width .6s cubic-bezier(.22,1,.36,1)}
.stage{perspective:1400px;height:420px}
.slider{height:100%}
.card{position:relative;height:100%;transform-style:preserve-3d;transition:transform .7s cubic-bezier(.34,1.3,.5,1);cursor:pointer}
.card.flipped{transform:rotateY(180deg)}
.face{position:absolute;inset:0;backface-visibility:hidden;-webkit-backface-visibility:hidden;background:var(--card);border-radius:28px;box-shadow:0 1px 2px rgba(0,0,0,.04),0 20px 50px rgba(0,0,0,.09);display:flex;flex-direction:column;padding:28px 32px}
.back{transform:rotateY(180deg)}
.text{margin:auto;max-height:330px;width:100%;overflow:auto;overflow-wrap:anywhere}
#word{white-space:pre-line;font-size:clamp(32px,9vw,52px);font-weight:600;letter-spacing:-.03em}
#meaning{font-size:clamp(19px,5.2vw,23px);line-height:1.4;letter-spacing:-.01em}
#synonyms{margin-top:12px;color:var(--blue);font-size:16px;font-weight:500;line-height:1.5}
#example{margin-top:18px;padding-top:16px;border-top:1px solid var(--line);color:var(--mute);font-size:16px;font-style:italic;line-height:1.5}
.hint{color:var(--mute);font-size:13px}
.badge{position:absolute;top:20px;right:22px;width:12px;height:12px;border-radius:50%;transform:scale(0);transition:transform .35s cubic-bezier(.34,1.8,.5,1)}
.badge.yes{background:var(--green);transform:scale(1)}
.badge.no{background:var(--red);transform:scale(1)}
button{font:inherit;border:0;cursor:pointer;color:var(--ink);background:var(--soft);transition:transform .2s cubic-bezier(.34,1.8,.5,1),opacity .2s,filter .2s}
button:hover{filter:brightness(1.07)}
button:active{transform:scale(.92)}
button:disabled{opacity:.3;cursor:default;transform:none}
button:focus-visible,.card:focus-visible{outline:3px solid var(--blue);outline-offset:3px}
.controls{display:flex;justify-content:center;align-items:center;gap:18px;margin-top:44px}
.round{border-radius:50%;width:48px;height:48px;font-size:24px}
.judge{width:68px;height:68px;font-size:26px}
#wrong{color:var(--red)}#right{color:var(--green)}
.text-btn{background:none;color:var(--blue);margin-top:22px;font-size:15px}
.pill{border-radius:99px;padding:12px 24px;font-size:15px;font-weight:500}
.primary{background:var(--blue);color:#fff}
.ring{position:relative;width:200px;margin:0 auto 20px}
.ring svg{transform:rotate(-90deg);display:block}
.ring circle{fill:none;stroke-width:12;stroke:var(--soft)}
.ring #arc{stroke:var(--blue);stroke-linecap:round;stroke-dasharray:100;stroke-dashoffset:100;transition:stroke-dashoffset 1.2s cubic-bezier(.22,1,.36,1)}
#percent{position:absolute;inset:0;display:grid;place-items:center;font-size:44px;font-weight:600;letter-spacing:-.03em}
h1{font-size:30px;letter-spacing:-.02em}
#summary{color:var(--mute);margin:8px 0 20px}
ul{list-style:none;text-align:left;background:var(--card);border-radius:18px;max-height:200px;overflow:auto;margin-bottom:20px}
li{padding:12px 18px;border-bottom:1px solid var(--line);overflow-wrap:anywhere;animation:rise .5s both}
li:last-child{border:0}
li span{display:block;color:var(--mute);font-size:14px}
.actions{display:flex;gap:12px;justify-content:center}
#results>*{animation:rise .6s cubic-bezier(.22,1,.36,1) both}
@keyframes rise{from{opacity:0;transform:translateY(16px)}}
@media (prefers-reduced-motion:reduce){*{transition-duration:.01ms!important;animation-duration:.01ms!important}}
body::before{content:"";position:fixed;inset:-20%;z-index:-1;background:radial-gradient(circle at 25% 25%,rgba(10,132,255,.20),transparent 38%),radial-gradient(circle at 78% 35%,rgba(175,82,222,.16),transparent 38%),radial-gradient(circle at 50% 85%,rgba(255,159,10,.14),transparent 40%);animation:drift 14s ease-in-out infinite alternate}
@keyframes drift{to{transform:translate(4%,-3%) scale(1.08)}}
.stage{position:relative}
.stage::before,.stage::after{content:"";position:absolute;inset:0;border-radius:28px;background:#fff;box-shadow:0 10px 30px rgba(0,0,0,.06)}
.stage::before{transform:translateY(22px) scale(.88);opacity:.45}
.stage::after{transform:translateY(11px) scale(.94);opacity:.75}
.slider{position:relative;z-index:1;touch-action:pan-y;user-select:none;-webkit-user-select:none}
.stamp{position:absolute;top:22px;z-index:2;padding:6px 14px;border-radius:99px;color:#fff;font-weight:600;font-size:15px;opacity:0;pointer-events:none}
#knew{left:22px;background:var(--green)}
#missed{right:48px;background:var(--red)}
.round{background:rgba(255,255,255,.7);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);box-shadow:0 6px 18px rgba(0,0,0,.08)}
.judge:hover{transform:translateY(-3px)}
.judge:active{transform:scale(.92)}
.keys{margin-top:10px;color:var(--mute);font-size:12px}
@media (hover:none){.keys{display:none}}
#menu h1{margin-bottom:6px}
#total{color:var(--mute);margin-bottom:24px}
#groups{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.group{background:var(--card);border-radius:20px;padding:20px;text-align:left;font-size:18px;font-weight:600;box-shadow:0 8px 24px rgba(0,0,0,.07);animation:rise .5s both}
.group span{display:block;color:var(--mute);font-size:13px;font-weight:400;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.group.all{grid-column:1/-1;background:var(--blue);color:#fff;text-align:center}
.group.all span{color:#fff;opacity:.8}
.links{display:flex;justify-content:center;gap:24px}
</style>
</head>
<body>
<main>
  <section id="menu">
    <h1>Flashcards</h1>
    <p id="total"></p>
    <div id="groups"></div>
  </section>
  <section id="quiz" hidden>
    <header><span id="counter"></span><span id="tally"></span></header>
    <div class="bar"><i id="fill"></i></div>
    <div class="stage"><div class="slider" id="slider">
      <span class="stamp" id="knew">Got it</span><span class="stamp" id="missed">Missed</span>
      <div class="card" id="card" tabindex="0">
        <div class="face"><b class="badge"></b><div class="text" id="word"></div><p class="hint">Tap to reveal</p></div>
        <div class="face back"><b class="badge"></b><div class="text"><p id="meaning"></p><p id="synonyms"></p><p id="example"></p></div><p class="hint">Tap to go back</p></div>
      </div>
    </div></div>
    <div class="controls">
      <button class="round" id="prev" aria-label="Previous">&#8249;</button>
      <button class="round judge" id="wrong" aria-label="Incorrect">&#10005;</button>
      <button class="round judge" id="right" aria-label="Correct">&#10003;</button>
      <button class="round" id="next" aria-label="Next">&#8250;</button>
    </div>
    <div class="links"><button class="text-btn" id="home">All groups</button><button class="text-btn" id="finish">Finish</button></div>
    <p class="keys">Space to flip · ← → to browse · C correct · X incorrect · or drag the card</p>
  </section>
  <section id="results" hidden>
    <div class="ring">
      <svg viewBox="0 0 120 120" width="200" height="200"><circle cx="60" cy="60" r="52"/><circle id="arc" cx="60" cy="60" r="52" pathLength="100"/></svg>
      <div id="percent"></div>
    </div>
    <h1 id="title"></h1>
    <p id="summary"></p>
    <ul id="review"></ul>
    <div class="actions">
      <button class="pill primary" id="retry">Retry missed</button>
      <button class="pill" id="restart">Restart</button>
      <button class="pill" id="back">Groups</button>
    </div>
  </section>
</main>
<script>
const ALL = __CARDS__;
const CONFUSING = __CONFUSING__;
const $ = id => document.getElementById(id);
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
let cards, marks, i, busy = false;
const SIZE = 30;
let deck = ALL;                             // the group being studied

function start(list) {
  cards = [...list];
  for (let k = cards.length - 1; k > 0; k--) {
    const r = Math.floor(Math.random() * (k + 1));
    [cards[k], cards[r]] = [cards[r], cards[k]];
  }
  marks = cards.map(() => null); i = 0; busy = false;
  $('menu').hidden = true; $('results').hidden = true; $('quiz').hidden = false;
  render();
}

function render() {
  settle();
  const card = $('card');
  card.style.transition = 'none';          // never show the next answer mid-flip
  card.classList.remove('flipped');
  card.offsetWidth;
  card.style.transition = '';
  $('word').textContent = cards[i][0];
  $('meaning').textContent = cards[i][1];
  $('synonyms').textContent = cards[i][3] ? `Synonyms: ${cards[i][3]}` : '';
  $('synonyms').hidden = !cards[i][3];
  $('example').textContent = cards[i][2];
  $('example').hidden = !cards[i][2];
  $('counter').textContent = `${i + 1} of ${cards.length}`;
  const right = marks.filter(m => m === true).length;
  const wrong = marks.filter(m => m === false).length;
  $('tally').textContent = `✓ ${right}   ✕ ${wrong}`;
  $('fill').style.width = `${100 * (right + wrong) / cards.length}%`;
  badge();
  $('prev').disabled = i === 0;
  $('next').disabled = i === cards.length - 1;
}

function badge() {
  const kind = marks[i] === null ? '' : marks[i] ? ' yes' : ' no';
  document.querySelectorAll('.badge').forEach(b => b.className = 'badge' + kind);
}

// Slide the old card out, swap the content, spring the new one in.
async function go(target, dir) {
  const el = $('slider');
  const time = calm ? 1 : 200;
  busy = true;
  const out = el.animate({transform: `translateX(${-70 * dir}px) rotate(${-4 * dir}deg)`, opacity: 0},
                         {duration: time, easing: 'ease-in', fill: 'forwards'});
  await out.finished;
  i = target; render();
  out.cancel();
  await el.animate([{transform: `translateX(${70 * dir}px) scale(.96)`, opacity: 0}, {transform: 'none', opacity: 1}],
                   {duration: calm ? 1 : 420, easing: 'cubic-bezier(.22,1,.36,1)'}).finished;
  busy = false;
}

const active = () => !busy && !$('quiz').hidden;
const flip = () => { if (active()) $('card').classList.toggle('flipped'); };
function move(step) {
  if (active() && cards[i + step]) go(i + step, step);
}

async function mark(ok) {
  if (!active()) return;
  busy = true;
  marks[i] = ok; badge();
  await new Promise(done => setTimeout(done, 280));
  const n = cards.length;
  const order = [...Array(n).keys()].map(k => (i + 1 + k) % n);
  const todo = order.find(k => marks[k] === null);
  if (todo === undefined) { busy = false; results(); }
  else go(todo, ok ? -1 : 1);
}

function results() {
  $('quiz').hidden = true; $('results').hidden = false;
  const n = cards.length;
  const right = marks.filter(m => m === true).length;
  const wrong = marks.filter(m => m === false).length;
  const pct = Math.round(100 * right / n);
  $('title').textContent = pct >= 80 ? 'Excellent' : pct >= 50 ? 'Good going' : 'Keep practising';
  $('summary').textContent = `${right} correct · ${wrong} incorrect · ${n - right - wrong} skipped`;

  const missed = cards.filter((_, k) => marks[k] !== true);
  $('review').replaceChildren(...missed.map(([w, m], k) => {
    const li = document.createElement('li'), meaning = document.createElement('span');
    li.textContent = w.replace('\n', ' '); meaning.textContent = m; li.append(meaning);
    li.style.animationDelay = `${.3 + Math.min(k, 8) * .07}s`;
    return li;
  }));
  $('review').hidden = !missed.length;
  $('retry').hidden = !missed.length;
  $('retry').onclick = () => start(missed);

  // Animate the ring and count the number up.
  const arc = $('arc');
  arc.style.transition = 'none'; arc.style.strokeDashoffset = 100;
  arc.style.visibility = pct ? 'visible' : 'hidden';
  arc.getBoundingClientRect();
  arc.style.transition = ''; arc.style.strokeDashoffset = 100 - pct;
  const t0 = performance.now();
  (function tick(now) {
    const p = calm ? 1 : Math.min(1, Math.max(0, (now - t0) / 1200));
    $('percent').textContent = Math.round(pct * (1 - (1 - p) ** 3)) + '%';
    if (p < 1) requestAnimationFrame(tick);
  })(t0);
}

let from = null, dx = 0, dragged = false;

function stamps(x) {
  $('knew').style.opacity = Math.max(0, Math.min(1, x / 110));
  $('missed').style.opacity = Math.max(0, Math.min(1, -x / 110));
}
// Put the card back in the centre.
function settle() { $('slider').style.transform = ''; stamps(0); }

$('slider').onpointerdown = e => {
  if (!active() || e.button !== 0) return;
  from = e.clientX; dx = 0; dragged = false;
};
addEventListener('pointermove', e => {
  if (from === null) return;
  dx = e.clientX - from;
  if (Math.abs(dx) > 8) dragged = true;
  if (!dragged) return;
  $('slider').style.transform = `translateX(${dx}px) rotate(${dx / 25}deg)`;
  stamps(dx);
});
function release(cancelled) {
  if (from === null) return;
  from = null;
  if (!cancelled && active() && Math.abs(dx) > 110) { stamps(dx); mark(dx > 0); return; }
  if (!dragged) return;
  const el = $('slider'), start_at = el.style.transform;
  settle();
  el.animate([{transform: start_at}, {transform: 'none'}], {duration: 450, easing: 'cubic-bezier(.34,1.5,.5,1)'});
}
addEventListener('pointerup', () => release(false));
addEventListener('pointercancel', () => release(true));

$('card').onclick = () => { if (!dragged) flip(); dragged = false; };
$('prev').onclick = () => move(-1);
$('next').onclick = () => move(1);
$('right').onclick = () => mark(true);
$('wrong').onclick = () => mark(false);
$('finish').onclick = () => { if (active()) results(); };
$('restart').onclick = () => start(deck);

// Groups follow the order of words.csv, so adding words never reshuffles earlier groups.
function tile(name, list, detail) {
  const button = document.createElement('button'), small = document.createElement('span');
  button.className = 'group';
  button.textContent = name;
  small.textContent = `${list.length} ${list === CONFUSING ? 'pairs' : 'words'}${detail}`;
  button.append(small);
  button.onclick = () => { deck = list; start(deck); };
  $('groups').append(button);
  button.style.animationDelay = `${Math.min($('groups').children.length, 10) * .05}s`;
  return button;
}
function menu() {
  if (busy) return;
  $('quiz').hidden = true; $('results').hidden = true; $('menu').hidden = false;
  $('total').textContent = `${ALL.length} words · pick a group`;
  $('groups').replaceChildren();
  for (let k = 0; k < ALL.length; k += SIZE) {
    const list = ALL.slice(k, k + SIZE);
    tile(`Group ${k / SIZE + 1}`, list, ` · ${list[0][0]} …`);
  }
  if (CONFUSING.length) tile('Confusing words', CONFUSING, ' · similar, but different');
  tile('All words', ALL, '').classList.add('all');
}
$('home').onclick = menu;
$('back').onclick = menu;

addEventListener('keydown', e => {
  if (e.ctrlKey || e.metaKey || e.altKey || $('quiz').hidden || from !== null) return;
  const k = e.key.toLowerCase();
  if (k === ' ' || (k === 'enter' && e.target === $('card'))) { e.preventDefault(); flip(); }
  else if (k === 'arrowleft') move(-1);
  else if (k === 'arrowright') move(1);
  else if (k === 'c') mark(true);
  else if (k === 'x') mark(false);
});

menu();
</script>
</body>
</html>
"""


def main():
    export = "--export" in sys.argv
    if export:
        sys.argv.remove("--export")
    # words.csv next to this script, wherever the script is run from.
    path = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().with_name("words.csv")
    try:
        cards = load_cards(path)
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"Could not load file: {error}")

    # Escaping "<" stops a word such as "</script>" from breaking the page.
    data = json.dumps(cards).replace("<", "\\u003c")
    confusing = json.dumps(load_confusing()).replace("<", "\\u003c")
    page = PAGE.replace("__CONFUSING__", confusing).replace("__CARDS__", data)

    if export:                                   # a static page you can host anywhere
        target = Path(__file__).resolve().with_name("index.html")
        target.write_text(page, encoding="utf-8")
        print(f"Saved {target}")
        return

    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(page)
    url = Path(f.name).as_uri()
    webbrowser.open(url)
    print(f"Flashcards ready. If your browser did not open, paste this into it:\n{url}")


if __name__ == "__main__":
    main()