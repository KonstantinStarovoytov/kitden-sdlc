// The desk page's words: desk.json turned into what docs/desk/index.html shows. No DOM here,
// so tests/test_desk_page.py runs it in Node. No model wrote any of it.
//
// Besides, releaseNow (at the end) reads the Kitden release in flight from GitHub's API.
//
// The page reads desk.json's `bench` (scripts/desk_bench.py): main's checks, the nightly rows,
// the start-up times by release, the stores, the bugs and the upstream changes; and of desk.py's
// facts the lights, what waits and the agents' week; and desk_tests.py's last night's failed
// tests and the test cases of each tab. MEANS is what desk_post.py's ci-failure issues say a red
// part means; the test checks they are the same. Text is never HTML: a piece is a string, {code},
// {b} or {text, href}, and the page puts each in with textContent. A link goes only to the hosts
// in LINKS: every title and `why` was written by a person or a model.
//
// Some texts come from Kitden itself, as text: a failed test's name, from the job's log, and a
// case's tab, title, why and steps, from Kitden's docs/test-cases.md. They are only ever
// returned as text or as `marks` pieces; no link, HTML or attribute is made from them.

export const DATA = 'https://raw.githubusercontent.com/KonstantinStarovoytov/kitden-sdlc/numbers/desk.json';
export const DATA_PAGE = 'https://github.com/KonstantinStarovoytov/kitden-sdlc/blob/numbers/desk.json';
export const HOW_TO = 'https://github.com/KonstantinStarovoytov/kitden-sdlc/blob/main/docs/owner.md';
export const RUNS = 'https://github.com/KonstantinStarovoytov/kitden-sdlc/actions/workflows/desk.yml';
export const REPO = 'KonstantinStarovoytov/kitden';
export const OLD_HOURS = 30; // the desk runs every day at 06:41 UTC; later than this, a run was missed
export const NIGHTS = 14; // desk_bench.NIGHTS
export const NOT_MEASURED_YET = 'not measured yet';
// A release is slower on a system than the one before it when both of these hold: the times
// are printed to a tenth of a second and one run differs from the next by about that much.
export const SLOWER_SECONDS = 0.2;
export const SLOWER_SHARE = 0.2;

export const STATES = ['green', 'amber', 'red', 'grey'];
export const WORDS = { green: 'OK', amber: 'Needs a look', red: 'Wrong', grey: 'No data' };
export const HEAD = {
  green: 'All good.',
  amber: 'Something needs a look.',
  red: 'Something is wrong.',
  grey: 'Some parts were not read.',
};
export const KINDS = {
  pull: 'Pull request', verdict: 'Verdict', release: 'Release',
  paused: 'Paused agent', 'spot-check': 'Spot check',
};
export const MEANS = {
  systems: 'Kitden may not work on that system or Python.',
  clients: 'The newest Claude Code or Codex writes or answers something Kitden\'s tests do not expect.',
  browser: 'A main flow of the page is broken in a real browser.',
  engines: 'A main flow of the page is broken in one browser engine: Chrome, Firefox or WebKit.',
  use: 'Main uses clearly more CPU or memory than allowed, or the measuring failed.',
};
export const MEANS_ELSE = 'A scheduled test run failed.';
export const SUMMARIES = ["The watcher's weekly summaries", 'issues', 'is:issue label:client-change label:summary'];
export const MEASURES = [
  { id: 'first', label: 'First usable', dash: '',
    tip: 'How long until you can use the page after it starts. Measured with one client slow on purpose (Codex takes 10 s to list its plugins), so the page has to show what it has without waiting for it.' },
  { id: 'complete', label: 'Complete', dash: '6 4',
    tip: 'How long until the first scan has read everything: every client, project, plugin and server, with every client answering at once.' },
];
// The CPU and memory charts (desk_bench.use_trend): one per measure, by release, then main.
export const USE_CHARTS = [
  { id: 'cpu_ready_s', title: 'CPU to ready by release', label: 'CPU to ready', unit: 's',
    tip: 'CPU time Kitden uses from its start until the first scan of the large demo sample is done.' },
  { id: 'peak_mb', title: 'Peak memory by release', label: 'Peak memory', unit: 'MB',
    tip: 'The most memory Kitden held during a run: start, 30 s idle, then 1,000 reads of its items.' },
];
export const SUPPORTED = 'Supported: macOS and Linux, Python 3.13 and 3.14.';
export const NOT_SUPPORTED = 'Not supported: Windows.';

// The hosts a link may go to: GitHub, and the stores Kitden is published in.
const LINKS = [
  /^https:\/\/github\.com\/[\w.~/#?=&%+-]*$/,
  /^https:\/\/pypi\.org\/project\/kitden\/[\w.]*\/?$/,
  /^https:\/\/registry\.modelcontextprotocol\.io\/v0\/servers\?search=[\w./-]+$/,
  /^https:\/\/glama\.ai\/mcp\/servers\/[\w./-]+$/,
  /^https:\/\/mcprush\.com\/konstantinstarovoytov\/kitden-mcp$/,
];
const SLUG = /^[\w-]+\/[\w.-]+$/;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
// A row's part, by its name, for MEANS; a row not named here is a `clients` row in
// Compatibility and a `systems` row elsewhere.
const PLATFORM_PARTS = {
  'End-to-end in Chromium': 'browser',
  'End-to-end in three browsers': 'engines',
  'CPU and memory': 'use',
};

// --- Small pieces ---

export const isNumber = v => typeof v === 'number' && Number.isFinite(v);
const isText = v => typeof v === 'string';
const isObject = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const list = v => (Array.isArray(v) ? v.filter(isObject) : []);
const own = (table, key) => (typeof key === 'string' && Object.hasOwn(table, key) ? table[key] : undefined);
const capital = s => (s ? s[0].toUpperCase() + s.slice(1) : s);

/** Text on one line: runs of white space become one space. */
export const line = v => (isText(v) ? v.split(/\s+/).filter(Boolean).join(' ') : '');

/** The address when it may be a link (LINKS); null otherwise. */
export const href = url => (isText(url) && LINKS.some(re => re.test(url)) ? url : null);

export const figure = v => (Number.isInteger(v) ? v.toLocaleString('en-US') : String(Math.round(v * 10) / 10));
export const count = (v, one, many) => `${figure(v)} ${v === 1 ? one : many}`;
export function days(v) {
  if (v >= 1) return count(Math.round(v * 10) / 10, 'day', 'days');
  const hours = Math.round(v * 24);
  return hours < 1 ? 'under an hour' : count(hours, 'hour', 'hours');
}

/** "`a` b" as pieces: the backticked parts become {code}. */
export function ticks(text) {
  return String(text).split('`').map((part, i) => (i % 2 ? { code: part } : part)).filter(p => p !== '');
}

/** A piece that is a link when the address may be one, else the text alone. */
export const linked = (text, url) => (href(url) ? { text, href: href(url) } : text);

/** The year, month and day of "2026-11-16" or a full time; null when it is no date. */
const dateOf = text => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(line(text));
  return m && MONTHS[+m[2] - 1] ? m : null;
};

/** "16 Nov" for "2026-11-16" or a full time; the text as it is when it is no date. */
export function day(text) {
  const m = dateOf(text);
  return m ? `${+m[3]} ${MONTHS[+m[2] - 1]}` : line(text);
}

/** "16 Nov 2026, 16:26 UTC". */
export function when(ms) {
  const d = new Date(ms);
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}, ${d.toISOString().slice(11, 16)} UTC`;
}

/** "just now", "12 minutes ago", "3 hours ago", "2 days ago". */
export function ago(ms, now) {
  const minutes = Math.max(0, Math.round((now - ms) / 60e3));
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${count(minutes, 'minute', 'minutes')} ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `${count(hours, 'hour', 'hours')} ago`;
  return `${count(Math.round(hours / 24), 'day', 'days')} ago`;
}

export const state = v => (STATES.includes(v) ? v : 'grey');
export const repoOf = desk => (isText(desk.repo) && SLUG.test(desk.repo) ? desk.repo : REPO);
const known = ['green', 'amber', 'red', 'grey', 'none', 'planned'];
const cellState = v => (known.includes(v) ? v : 'grey');
/** Seconds as the page shows them: "450 ms", "1.8 s". */
export const seconds = v => (v < 1 ? `${Math.round(v * 1000)} ms` : `${Math.round(v * 100) / 100} s`);

// --- The parts ---

function waiting(desk) {
  const items = desk.waiting;
  if (items === null || items === undefined) return null;
  return list(items).map(i => ({
    kind: own(KINDS, i.kind) || line(i.kind) || 'Item',
    title: [linked(line(i.title) || '(no title)', i.url)],
    do: i.do ? ticks(line(i.do)) : [],
    days: isNumber(i.days) ? `Waiting ${days(i.days)}.` : '',
  }));
}

function lightOf(desk, id) {
  const l = list(desk.lights).find(x => x.id === id);
  if (!l) return null;
  const s = state(l.state);
  let why = line(l.why);
  if (s === 'green') why = '';
  else if (s === 'grey') why = why.replace(new RegExp(`^${NOT_MEASURED_YET}:?\\s*`, 'i'), '');
  return { state: s, word: WORDS[s], why: capital(why), open: s === 'grey' ? null : href(l.url) };
}

function gate(bench, now) {
  const g = bench.gate;
  if (!isObject(g)) return null;
  const at = isText(g.at) ? Date.parse(g.at) : NaN;
  return {
    state: cellState(g.state),
    sha: isText(g.sha) ? g.sha.slice(0, 7) : '',
    url: href(g.url),
    at: Number.isNaN(at) ? '' : ago(at, now),
    steps: list(g.steps).map(s => ({ name: line(s.name) || '?', state: cellState(s.state), url: href(s.url) })),
  };
}

function nightOf(n) {
  return {
    night: isText(n.night) ? day(n.night) : '',
    state: cellState(n.state),
    url: href(n.url),
  };
}

/** A row's strip: its nights, padded at the start to NIGHTS so every strip lines up. */
function strip(nights) {
  const shown = list(nights).slice(-NIGHTS).map(nightOf);
  return [...Array.from({ length: NIGHTS - shown.length }, () => ({ night: '', state: 'empty', url: null })), ...shown];
}

function bench(benchData) {
  if (!Array.isArray(benchData.rows)) return null;
  const rows = list(benchData.rows).map(r => {
    const s = cellState(r.state);
    const part = own(PLATFORM_PARTS, r.name) || (r.group === 'compatibility' ? 'clients' : 'systems');
    return {
      group: r.group === 'compatibility' ? 'compatibility' : 'platforms',
      name: line(r.name) || '?',
      state: s,
      word: own(WORDS, s) || WORDS.grey,
      startup: r.name === 'Start-up time',
      cells: list(r.cells).map(c => ({ label: line(c.label) || '?', state: cellState(c.state), url: href(c.url) })),
      since: isText(r.since) ? `Red since ${day(r.since)}` : '',
      means: s === 'red' ? (r.name === 'Start-up time' ? 'A start-up budget is missed on that system.'
        : r.name === 'Newest dependencies' ? MEANS_ELSE : own(MEANS, part) || MEANS_ELSE) : '',
      run: href(r.url),
      nights: strip(r.nights),
    };
  });
  const nights = rows.map(r => r.nights.at(-1)?.night).filter(Boolean);
  return {
    night: nights.length ? nights[0] : '',
    platforms: rows.filter(r => r.group === 'platforms'),
    compatibility: rows.filter(r => r.group === 'compatibility'),
  };
}

function stores(benchData) {
  const s = benchData.stores;
  if (!isObject(s)) return null;
  const newest = isObject(s.newest) && isText(s.newest.version) ? s.newest.version : null;
  const tiles = list(s.stores).map(t => {
    const st = cellState(t.state);
    let note = line(t.note);
    if (!note && isText(t.at)) note = `Since ${day(t.at)}, ${line(t.at).slice(11, 16)} UTC`;
    if (!note && st === 'amber' && newest) note = `Behind: the newest is ${newest}`;
    return {
      name: line(t.name) || '?',
      state: st,
      version: isText(t.version) ? t.version : (st === 'planned' ? 'Planned' : t.listed === true && st === 'green' ? 'Listed' : '—'),
      note,
      url: href(t.url),
    };
  });
  const behind = tiles.filter(t => t.state === 'amber');
  const unread = tiles.filter(t => t.state === 'grey');
  let says = '';
  if (newest) {
    if (behind.length) says = `Kitden ${newest} is the newest release; ${behind.map(t => `${t.name} is on ${t.version}`).join(', ')}.`;
    else if (unread.length) says = `Kitden ${newest} is the newest release; ${unread.map(t => t.name).join(' and ')} could not be read.`;
    else says = `Kitden ${newest} is the newest release, and every store has it.`;
  }
  return { newest, tiles, says, behind: behind.length > 0, newestAt: isObject(s.newest) && isText(s.newest.at) ? day(s.newest.at) : '' };
}

/** The start-up chart's data: one line per system and measure, by version. */
function startup(benchData) {
  const s = benchData.startup;
  if (!isObject(s) || !Array.isArray(s.versions) || !s.versions.length) return null;
  const versions = s.versions.filter(isText);
  const n = versions.length;
  const num = v => (isNumber(v) ? v : null);
  const systems = list(s.systems).map(x => ({
    id: line(x.id), label: `${line(x.os)} · ${line(x.arch)}`,
    first: (Array.isArray(x.first) ? x.first : []).slice(0, n).map(num),
    complete: (Array.isArray(x.complete) ? x.complete : []).slice(0, n).map(num),
    measured: (Array.isArray(x.runs) ? x.runs : []).slice(0, n).map(v => (Number.isInteger(v) ? v : 0)),
  }));
  const budgets = isObject(s.budgets) ? { first: num(s.budgets.first), complete: num(s.budgets.complete) } : {};
  // The newest version each system was measured on, and the one before it there.
  const lastTwo = vals => {
    const idx = vals.map((v, i) => (v === null ? -1 : i)).filter(i => i >= 0);
    return idx.slice(-2);
  };
  const newest = versions[n - 1];
  const fastest = Math.min(...systems.map(x => x.first[n - 1]).filter(v => v !== null));
  const rows = systems.map(x => {
    const [a, b] = lastTwo(x.first);
    const firstNow = x.first[n - 1];
    let change = '';
    let slower = false;
    for (const key of ['first', 'complete']) {
      const [i, j] = lastTwo(x[key]);
      if (j === n - 1 && i !== undefined) {
        const was = x[key][i], now = x[key][j];
        const grew = now - was;
        if (grew >= SLOWER_SECONDS - 1e-9 && grew / was >= SLOWER_SHARE - 1e-9) slower = true; // tenths: 0.7 - 0.5 is 0.19999…
      }
    }
    if (b === n - 1 && a !== undefined) {
      const pct = Math.round(((x.first[b] - x.first[a]) / x.first[a]) * 100);
      change = `${pct > 0 ? '+' : ''}${pct}% vs ${versions[a]}`;
    }
    return {
      label: x.label, id: x.id,
      first: firstNow === null ? '—' : seconds(firstNow),
      complete: x.complete[n - 1] === null ? '—' : seconds(x.complete[n - 1]),
      fastest: firstNow === null || !isFinite(fastest) ? '—'
        : firstNow / fastest < 1.05 ? 'fastest' : `${(firstNow / fastest).toFixed(1)}× slower`,
      change: change || '—',
      slower,
    };
  });
  const mainNight = isText(s.main_night) ? day(s.main_night) : '';
  return { versions, newest, systems, budgets, rows, mainNight };
}

/** The CPU and memory charts' data: each point a median, its text and its lowest–highest run. */
function use(benchData) {
  const u = benchData.use;
  const pts = isObject(u) ? list(u.points).filter(p => isText(p.label)) : [];
  if (!pts.length) return null;
  const versions = pts.map(p => line(p.label));
  const charts = USE_CHARTS.map(c => {
    const fmt = v => (c.unit === 's' ? seconds(v) : `${figure(v)} ${c.unit}`);
    const points = pts.map(p => {
      const v = isObject(p[c.id]) ? p[c.id] : {};
      return [v.median, v.low, v.high].every(isNumber)
        ? { median: v.median, text: fmt(v.median), range: `${fmt(v.low)}–${fmt(v.high)}` } : null;
    });
    const shown = points.map((p, i) => [p, i]).filter(([p]) => p);
    const [was, now] = shown.slice(-2);
    const pct = was && now && now[1] === pts.length - 1
      ? Math.round(((now[0].median - was[0].median) / was[0].median) * 100) : null;
    const change = pct === null ? '—' : `${pct > 0 ? '+' : ''}${pct}% vs ${versions[was[1]]}`;
    return { ...c, points, change };
  });
  // One backfill run measured every point, on one machine (B0 rule 8): say which.
  const main = pts.find(p => p.label === 'main' && isText(p.commit));
  const said = [`Measured ${isText(u.date) ? day(u.date) : 'on an unknown day'} on ${line(u.cpu) || 'an unknown CPU'}${main ? `; main = ${line(main.commit)}` : ''}.`];
  said.push(`Each dot is the median of ${Number.isInteger(u.runs) ? count(u.runs, 'run', 'runs') : 'its runs'}; point at a dot for its lowest and highest run.`);
  return { versions, newest: versions.at(-1), charts, note: said.join(' ') };
}

function cards(desk, benchData) {
  const bugs = isObject(benchData.bugs) ? benchData.bugs : null;
  const up = isObject(benchData.upstream) ? benchData.upstream : null;
  const repo = repoOf(desk);
  const [what, page, query] = SUMMARIES;
  const agents = list(desk.week).map(w => ({
    name: line(w.name) || line(w.agent) || '?',
    runs: isNumber(w.runs) ? count(w.runs, 'run', 'runs') : 'runs not read',
    failed: isNumber(w.failed) ? `${figure(w.failed)} failed` : '',
  }));
  const watched = up && isNumber(up.watcher_days)
    ? (up.watcher_days < 1 ? 'The watcher read the release notes today.'
      : `The watcher read the release notes ${days(up.watcher_days)} ago.`) : '';
  return {
    bugs: { light: lightOf(desk, 'bugs'), open: bugs && isNumber(bugs.open) ? bugs.open : null, url: bugs ? href(bugs.url) : null },
    upstream: {
      light: lightOf(desk, 'clients'),
      confirmed: up && isNumber(up.confirmed) ? up.confirmed : null,
      unconfirmed: up && isNumber(up.unconfirmed) ? up.unconfirmed : null,
      watched,
      url: up ? href(up.url) : null,
      summaries: { text: what, href: `https://github.com/${repo}/${page}?q=${encodeURIComponent(query).replace(/%20/g, '+')}` },
    },
    agents: { light: lightOf(desk, 'agents'), list: agents },
  };
}

// --- What failed last night, and the test cases of each tab (desk_tests.py) ---
//
// desk.json says each label, count and state; here they only get their words. desk.json is a
// file on a branch: tests or cases of another shape are not shown (What failed is absent, the
// cases are "not read"), and the rest of the page is as it would be without them.

const LABELS = ['everywhere', 'some', 'comes-and-goes'];
const TONES = { everywhere: 'bad', some: 'plain', 'comes-and-goes': 'warn' };
const MAX_CASES = 10000; // more dots than this is no document of Kitden's: not read
const isCount = v => Number.isInteger(v) && v >= 0;
const textOrNull = v => v === null || isText(v);
const every = (v, ok) => Array.isArray(v) && v.every(x => isObject(x) && ok(x));
const nameOf = v => line(v) || '?';

/** "Click **Apply** in `tray`" as pieces: the bold part becomes {b}, the backticked one {code}.
 * Any other mark, and a ** or a backtick left open, stays as typed. */
export function marks(text) {
  const s = line(text);
  const out = [];
  let at = 0;
  for (const m of s.matchAll(/\*\*([^*]+)\*\*|`([^`]+)`/g)) {
    if (m.index > at) out.push(s.slice(at, m.index));
    out.push(m[1] !== undefined ? { b: m[1] } : { code: m[2] });
    at = m.index + m[0].length;
  }
  if (at < s.length) out.push(s.slice(at));
  return out;
}

const okSteps = v => Array.isArray(v) && v.every(p => Array.isArray(p) && p.length === 2 && p.every(isText));
const okCase = c => c === null || (isObject(c) && [c.tab, c.title, c.why].every(isText) && okSteps(c.steps));
// Where a test stopped in a leg: a step of its case and a line of its file, each a number from
// 1 or null; desk.json written before they were kept has neither.
const okPlace = v => v === undefined || v === null || (Number.isInteger(v) && v > 0);
const okTest = e => isText(e.test) && isText(e.kind) && LABELS.includes(e.label) && okCase(e.case)
  && every(e.legs, l => isText(l.label) && isText(l.state) && textOrNull(l.url) && okPlace(l.step) && okPlace(l.line))
  && every(e.nights, n => textOrNull(n.night) && isText(n.state))
  && e.legs.some(l => l.state === 'red') && isCount(e.red_nights) && e.red_nights <= e.nights.length
  && (e.since === null || (isText(e.since) && dateOf(e.since) !== null));
const okStep = s => textOrNull(s.leg) && textOrNull(s.step) && [true, false, null].includes(s.ran)
  && textOrNull(s.url);
const okTests = t => isObject(t) && textOrNull(t.run) && isCount(t.more)
  && isObject(t.count) && isCount(t.count.tests) && isCount(t.count.cases)
  && [undefined, true, false].includes(t.count.least)
  && every(t.failed, okTest) && every(t.steps, okStep)
  && every(t.unread, u => textOrNull(u.leg) && textOrNull(u.url));

const redLegs = e => e.legs.filter(l => l.state === 'red');
// A leg that is neither red nor green was not read: "Only" and "every" are then not said.
const greyLeg = e => e.legs.some(l => l.state !== 'red' && l.state !== 'green');
/** "Only WebKit", "Only Chrome and WebKit", "In 3 of 4 browsers", "On 3 of 8 systems"; with a
 * leg not read, "In WebKit" or "In Chrome and WebKit". */
function someWords(e) {
  const red = redLegs(e).map(l => nameOf(l.label));
  if (red.length === 1 || red.length === 2) return `${greyLeg(e) ? 'In' : 'Only'} ${red.join(' and ')}`;
  return ofLegs(e);
}
/** "In 3 of 4 browsers" for a page test, "On 3 of 8 systems" for the rest. */
const ofLegs = e => (e.kind === 'page' ? `In ${redLegs(e).length} of ${e.legs.length} browsers`
  : `On ${redLegs(e).length} of ${e.legs.length} systems`);

const stepsOf = steps => steps.map(([step, expect]) => ({ step: marks(step), expect: marks(expect), here: '' }));

/** "Chromium", "Chromium and WebKit", "Chromium, Chrome and WebKit". */
const and = names => (names.length < 3 ? names.join(' and ') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`);

/** Where the test stopped, from its red legs: "Failed at step 3 of 3." when every red leg says
 * that step; "Failed at line 99 of test_one_state.py." when no step is known; per place with
 * its browsers when they differ or some are not known. '' when no red leg says where. Each
 * step it names gets `here`: "Failed here", or with the browsers when not every red leg. */
function stopped(e, steps) {
  const red = redLegs(e);
  const file = line(e.test).split('::')[0].split('/').at(-1) || '?';
  const places = new Map();
  red.forEach(l => {
    const step = Number.isInteger(l.step) && l.step <= steps.length ? l.step : null;
    const key = step ? `step ${step} of ${steps.length}` : Number.isInteger(l.line) ? `line ${figure(l.line)} of ${file}` : null;
    if (!key) return;
    if (!places.has(key)) places.set(key, { step, legs: [] });
    places.get(key).legs.push(nameOf(l.label));
  });
  const all = place => place.legs.length === red.length;
  places.forEach(place => {
    if (place.step) steps[place.step - 1].here = all(place) ? 'Failed here' : `Failed here in ${and(place.legs)}`;
  });
  if (!places.size) return '';
  const [only] = places.values();
  if (places.size === 1 && all(only)) return `Failed at ${[...places.keys()][0]}.`;
  return `Failed at ${[...places].map(([key, place]) => `${key} in ${and(place.legs)}`).join(', at ')}.`;
}

/** A test's name in words: "tests/x.py::test_a_scan_works" is "A scan works". */
const words = test => capital(line(line(test).split('::').at(-1).replace(/^test_/, '').replaceAll('_', ' '))) || '?';

function testEntry(e) {
  const page = e.kind === 'page';
  const c = e.case;
  const grey = greyLeg(e);
  const read = grey ? ' that was read' : '';
  const said = e.label === 'everywhere' ? `${page ? 'Fails in every browser' : 'Fails on every system'}${read}`
    : e.label === 'comes-and-goes' ? `${someWords(e)}, ${e.red_nights} of the last ${Math.min(e.nights.length, NIGHTS)} nights` : '';
  const steps = c ? stepsOf(c.steps) : [];
  const at = stopped(e, steps);
  return {
    tone: TONES[e.label],
    label: e.label === 'everywhere' ? (page ? 'A bug in the page' : grey ? ofLegs(e) : 'Fails everywhere')
      : e.label === 'comes-and-goes' ? 'Comes and goes' : someWords(e),
    where: c ? line(c.tab) : line(e.test).split('::')[0],
    title: c ? line(c.title) : words(e.test),
    why: c ? marks(c.why) : [],
    legs: e.legs.map(l => ({ label: nameOf(l.label), state: l.state === 'red' || l.state === 'green' ? l.state : 'grey', url: href(l.url) })),
    note: [said, e.since === null ? '' : `red since ${day(e.since)}`].filter(Boolean).join(' · '),
    nights: e.label === 'comes-and-goes' ? strip(e.nights) : null,
    stopped: at,
    steps,
    show: steps.length ? `Show the ${count(steps.length, 'step', 'steps')}` : '',
    open: steps.some(s => s.here),
  };
}

const plainEntry = { label: '', where: '', why: [], note: '', nights: null, stopped: '', steps: [], show: '', open: false };
/** A red job whose failed step names no test; its leg links to the job. */
const stepEntry = s => ({
  ...plainEntry, tone: 'plain', label: 'Step failed', title: nameOf(s.leg),
  why: [`${line(s.step) ? `"${line(s.step)}" failed.` : 'No failed step is named.'}${s.ran === false ? ' The tests did not run there.' : ''}`],
  legs: [{ label: nameOf(s.leg), state: 'red', url: href(s.url) }],
});
/** A red job whose tests could not be read: grey, never "none failed". */
const unreadEntry = u => ({
  ...plainEntry, tone: 'grey', title: `Could not read which tests failed in ${nameOf(u.leg)}.`,
  legs: [{ label: nameOf(u.leg), state: 'grey', url: href(u.url) }],
});

/** The line under the headline: one sentence per label, in the order of the entries. */
function sentences(failed) {
  const of = (label, ok = () => true) => failed.filter(e => e.label === label && ok(e));
  const some = of('some');
  const red = some.length === 1 ? redLegs(some[0]) : [];
  const said = [];
  const say = (n, one, many) => { if (n) said.push(n === 1 ? one : `${figure(n)} ${many}`); };
  say(of('everywhere', e => e.kind === 'page').length, 'One is a bug in the page.', 'are bugs in the page.');
  say(of('everywhere', e => e.kind !== 'page' && !greyLeg(e)).length, 'One fails everywhere.', 'fail everywhere.');
  say(of('everywhere', e => e.kind !== 'page' && greyLeg(e)).length, 'One fails on every system that was read.',
    'fail on every system that was read.');
  // "only" when every leg of the entries counted was read.
  const only = some.some(greyLeg) ? '' : 'only ';
  say(some.length, red.length === 1 ? `One fails ${only}in ${nameOf(red[0].label)}.` : `One fails ${only}in some places.`,
    `fail ${only}in some places.`);
  say(of('comes-and-goes').length, 'One comes and goes.', 'come and go.');
  return said;
}

/** What failed: null when there is nothing to show or the tests are of another shape. `head` and
 * `said` count every failed test of the night (`count`); with tests left out of the list
 * (`more`), the labels of the list would say too few, so then there is no sentence per label.
 * When a job's tests were not read or its list was cut (`count.least`; absent in a desk.json
 * written before it was kept), the numbers are only the least: "At least 3 tests failed last
 * night.", "and at least 41 more". */
function whatFailed(t) {
  if (!okTests(t) || !(t.failed.length + t.steps.length + t.unread.length)) return null;
  const n = t.count.tests;
  const cases = t.count.cases === n;
  const least = t.count.least === true;
  const counted = count(n, cases ? 'test case' : 'test', cases ? 'test cases' : 'tests');
  return {
    run: href(t.run),
    entries: [...t.failed.map(testEntry), ...t.steps.map(stepEntry), ...t.unread.map(unreadEntry)],
    more: t.more ? `and ${least ? 'at least ' : ''}${figure(t.more)} more` : '',
    head: n ? `${least ? 'At least ' : ''}${counted} failed last night.` : '',
    said: t.more ? [] : sentences(t.failed),
  };
}

// A tab's `dots`: one letter per case with a test, in the document's order, "r" when it failed
// last night. A desk.json written before they were kept has none.
const okDots = t => isText(t.dots) && t.dots.length === t.tested && /^[gr]*$/.test(t.dots)
  && t.dots.replaceAll('g', '').length === t.failed;

/** The test cases of each tab: one dot per case with a test, in the document's order with the
 * failed red in their place, then those with none. When a tab has no `dots` of that shape, the
 * failed come first and `sha` is null: no case can be joined to a dot. */
function testCases(c) {
  const okTab = t => isText(t.name) && [t.tested, t.none, t.failed].every(isCount) && t.failed <= t.tested;
  const sum = key => c.tabs.reduce((n, t) => n + t[key], 0);
  if (!isObject(c) || c.read !== true || !textOrNull(c.url) || !every(c.tabs, okTab)
    || sum('tested') + sum('none') > MAX_CASES) return { read: false, url: null, sha: null, totals: null, tabs: [] };
  const ordered = c.tabs.every(okDots);
  const tabs = c.tabs.map(t => {
    const of = `${figure(t.tested)} of ${figure(t.tested + t.none)}`;
    const tested = ordered ? [...t.dots].map(d => (d === 'r' ? 'red' : 'green'))
      : [...Array(t.failed).fill('red'), ...Array(t.tested - t.failed).fill('green')];
    return {
      name: nameOf(t.name),
      url: href(t.url),
      dots: [...tested, ...Array(t.none).fill('none')],
      count: of,
      says: `${of} cases have a test${t.failed ? `, ${figure(t.failed)} failed last night` : ''}`,
    };
  });
  return {
    read: true, url: href(c.url), sha: ordered && isText(c.sha) ? c.sha : null,
    totals: { tested: sum('tested'), none: sum('none'), failed: sum('failed') }, tabs,
  };
}

// cases.json (desk_tests.book): each tab's cases in the document's order with their texts, and its
// "No test yet" lines. Its texts come from Kitden's docs/test-cases.md: only text and `marks` pieces.
const DOT_LABELS = { green: 'Has a test', red: 'Failed last night', none: 'No test yet' };
const okBookCase = c => [c.test, c.feature, c.title, c.why].every(isText) && okSteps(c.steps) && textOrNull(c.url);
const okBookTab = t => isText(t.name) && every(t.cases, okBookCase) && Array.isArray(t.none) && t.none.every(isText);
const plain = pieces => pieces.map(p => (isText(p) ? p : p.b ?? p.code)).join('');

/** What each dot's case shows: per tab, one entry per dot in the dots' order. `cases` is
 * view(...).cases, `file` the parsed cases.json. Null when the file cannot be used: not of this
 * shape, of another night (`sha`), or not the same tabs and cases as the dots. Then the dots are
 * not buttons. A dot's state comes from the dots, never from the file. */
export function caseBook(cases, file) {
  if (!isObject(cases) || !isText(cases.sha) || !Array.isArray(cases.tabs) || !isObject(file)
    || file.sha !== cases.sha || !every(file.tabs, okBookTab) || file.tabs.length !== cases.tabs.length) return null;
  const fits = (t, f) => nameOf(f.name) === t.name && f.none.length === t.dots.filter(d => d === 'none').length
    && f.cases.length === t.dots.length - f.none.length;
  if (!cases.tabs.every((t, i) => fits(t, file.tabs[i]))) return null;
  return cases.tabs.map((t, i) => {
    const f = file.tabs[i];
    let tested = 0;
    let none = 0;
    return t.dots.map((state, n) => {
      const c = state === 'none' ? null : f.cases[tested++];
      const title = marks(c ? c.title : f.none[none++]);
      const name = plain(title) || '?';
      return {
        state,
        label: DOT_LABELS[state],
        where: c && line(c.feature) ? `${t.name} · ${line(c.feature)}` : t.name,
        title,
        name,
        why: c ? marks(c.why) : [],
        steps: c ? stepsOf(c.steps) : [],
        test: c ? { name: line(c.test).split('::')[0].split('/').at(-1) || '?', url: href(c.url) } : null,
        place: `${figure(n + 1)} of ${figure(t.dots.length)}`,
        says: `${name}, ${DOT_LABELS[state]}`,
      };
    });
  });
}

/** The headline. Red only for what blocks: a supported platform (with how many tests failed last
 * night, when that is known), or a check on main (the gate,
 * or the Works light, which also reads the checks main requires). Amber for anything else that
 * needs a look: a light that is amber or red (a red Clients, Bugs, Agents or Queue light needs a
 * look, it does not block), compatibility, a store behind. Grey when a part that blocks was not
 * read; green otherwise. */
function headline(g, b, st, desk, failedTests) {
  const red = b ? b.platforms.find(r => r.state === 'red') : null;
  if (red) return { state: 'red', text: failedTests || `Blocked: ${red.name} is red.` };
  const works = lightOf(desk, 'works');
  if ((g && g.state === 'red') || (works && works.state === 'red')) return { state: 'red', text: 'A check on main failed.' };
  const lights = ['works', 'bugs', 'clients', 'agents', 'queue'].map(id => lightOf(desk, id)).filter(Boolean);
  const amber = lights.some(l => l.state === 'amber' || l.state === 'red')
    || (b && b.compatibility.some(r => r.state === 'red'))
    || (st && st.behind);
  if (amber) return { state: 'amber', text: HEAD.amber };
  // Only what blocks a release can make the page grey; compatibility only informs.
  const unread = !g || g.state !== 'green' || !b || b.platforms.some(r => r.state !== 'green');
  return unread ? { state: 'grey', text: HEAD.grey } : { state: 'green', text: HEAD.green };
}

/** Everything the page shows. `now` is a Date. */
export function view(desk, now = new Date()) {
  if (!isObject(desk)) throw new Error('desk.json is not an object');
  const benchData = isObject(desk.bench) ? desk.bench : {};
  const updated = isText(desk.updated) ? Date.parse(desk.updated) : NaN;
  const known_ = !Number.isNaN(updated);
  const map = isObject(desk.map) && Array.isArray(desk.map.stale) ? desk.map.stale.length : 0;
  const g = gate(benchData, now);
  const b = bench(benchData);
  const st = stores(benchData);
  const f = whatFailed(benchData.tests);
  return {
    head: headline(g, b, st, desk, f ? f.head : ''),
    says: [...(f ? f.said : []), st ? st.says : ''].filter(Boolean).join(' '),
    failed: f && { run: f.run, entries: f.entries, more: f.more },
    cases: testCases(benchData.cases),
    updated: known_ ? `Updated ${ago(updated, now)}` : 'Updated at an unknown time',
    updatedAt: known_ ? when(updated) : '',
    old: !known_ || now - updated > OLD_HOURS * 3600e3,
    map: map ? `The workflow map is out of date in ${count(map, 'place', 'places')}. Run \`scripts/map_text.py --write\`.` : '',
    waiting: waiting(desk),
    stores: st,
    gate: g,
    bench: b,
    startup: startup(benchData),
    use: use(benchData),
    cards: cards(desk, benchData),
    supported: SUPPORTED,
    notSupported: NOT_SUPPORTED,
  };
}

// --- The release in flight: read from GitHub's API by the page itself, not from desk.json ---
//
// docs/superpowers/specs/2026-11-17-desk-release-strip-design.md. `get(url)` gives a body as
// text, null for a missing file, and throws when GitHub does not answer; the strip is then
// not shown. Release prep opens a pull request from `prepare-v<version>`, whose checks are
// release.yml's run on it. Kitden's release.yml: a push to main runs the checks and, for a new
// version with notes, tags it; the tag's run builds, publishes to PyPI, makes the GitHub release and has
// kitden-sdlc's publish.yml update the stores.

const API = `https://api.github.com/repos/${REPO}`;
const RAW = `https://raw.githubusercontent.com/${REPO}/`;
export const RELEASE_RUNS = `${API}/actions/workflows/release.yml/runs?per_page=30`;
export const RELEASE_STEPS = [
  { name: 'Pull request', pr: true },
  { name: 'Checks on main', jobs: j => /^build \(/.test(j), main: true },
  { name: 'Tag', jobs: j => j === 'autotag', main: true },
  { name: 'Build', jobs: j => /^build \(/.test(j) },
  { name: 'PyPI', jobs: j => j === 'publish' },
  { name: 'GitHub release', jobs: j => j === 'release' },
  { name: 'Stores', jobs: j => j === 'stores' || j.startsWith('stores / ') },
];
const TAG = /^v\d+\.\d+\.\d+/;
const PREP = /^prepare-v(\d+\.\d+\.\d+)$/;
const WAITS = ['queued', 'waiting', 'pending', 'requested'];
const FAILS = ['failure', 'cancelled', 'timed_out', 'startup_failure', 'action_required'];
const SHA = /^[0-9a-f]{40}$/;
const VERSION = /^\d+\.\d+\.\d+[\w.+-]*$/;
export const RELEASE_POLL = { live: 60e3, idle: 300e3 };
const releaseOf = new Map(); // a main commit → whether it carries a new release; read once
const closed = new Set(); // release pull requests found closed: not asked again

/** Is version a ("1.2.3") newer than b? */
function newer(a, b) {
  const [x, y] = [a, b].map(v => (isText(v) ? v.split(/[^\d]+/).filter(Boolean).slice(0, 3).map(Number) : []));
  for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  return false;
}

const minutes = (from, to) => `${Math.max(1, Math.round((to - Date.parse(from)) / 60e3))} min`;
/** "macOS", "Ubuntu" or '' from a job's runner labels. */
function machine(job) {
  const labels = Array.isArray(job.labels) ? job.labels.filter(isText).join(' ') : '';
  return /macos/i.test(labels) ? 'macOS' : /ubuntu/i.test(labels) ? 'Ubuntu' : '';
}
const an = word => (/^[aeiou]/i.test(word) ? `an ${word}` : `a ${word}`);

/** Does the commit `sha` of main carry a version with notes and no tag yet? */
async function carriesRelease(get, sha) {
  if (releaseOf.has(sha)) return releaseOf.get(sha);
  const toml = await get(`${RAW}${sha}/pyproject.toml`);
  const m = isText(toml) ? /^version\s*=\s*"([^"]+)"/m.exec(toml) : null;
  let found = null;
  if (m && VERSION.test(m[1])) {
    const refs = JSON.parse(await get(`${API}/git/matching-refs/tags/v${m[1]}`) ?? '[]');
    const tagged = list(refs).some(r => r.ref === `refs/tags/v${m[1]}`);
    if (!tagged && isText(await get(`${RAW}${sha}/docs/releases/v${m[1]}.md`))) found = m[1];
  }
  releaseOf.set(sha, found);
  return found;
}

/** One step from its jobs: done, now (with what happens), failed (with why), or ahead. */
function stepOf(step, jobs, run, now) {
  const mine = jobs.filter(j => isText(j.name) && step.jobs(j.name));
  const failed = mine.find(j => j.status === 'completed' && FAILS.includes(j.conclusion));
  if (failed) {
    const who = /^build \(/.test(failed.name) && machine(failed) ? `the ${machine(failed)} build` : line(failed.name);
    const at = list(failed.steps).find(s => FAILS.includes(s.conclusion));
    let why = `${who} ${failed.conclusion === 'timed_out' ? 'timed out' : failed.conclusion === 'cancelled' ? 'was cancelled' : 'failed'}`;
    if (at) why += ` at "${line(at.name)}"`;
    else if (failed.conclusion === 'cancelled' && !failed.runner_name && isText(failed.completed_at)) {
      why += `: no machine came in ${minutes(failed.created_at, Date.parse(failed.completed_at))}`;
    }
    return { name: step.name, state: 'failed', note: [`${why} · `, linked('Open the run', run.html_url)] };
  }
  const waiting = mine.find(j => WAITS.includes(j.status));
  const running = mine.find(j => j.status === 'in_progress');
  if (waiting) {
    const m = machine(waiting);
    return { name: step.name, state: 'now', running: true, note: [`waiting for ${m ? an(`${m} machine`) : 'a machine'} · ${minutes(waiting.created_at, now)}`] };
  }
  if (running) {
    const m = machine(running);
    return { name: step.name, state: 'now', running: true, note: [`running${m ? ` on ${m}` : ''} · ${minutes(running.started_at, now)}`] };
  }
  const done = mine.length && mine.every(j => j.status === 'completed' && j.conclusion === 'success');
  return { name: step.name, state: done ? 'done' : 'ahead', note: [] };
}

/** The release pull request's step, from its run of the checks and from the pull request. */
function prStep(run, pr, now) {
  const open = ['Open the pull request', pr.html_url];
  if (pr.draft === true) return { name: 'Pull request', state: 'now', note: ['a draft: finish what its body lists · ', linked(...open)] };
  if (run.status !== 'completed') {
    const since = isText(run.run_started_at) ? run.run_started_at : run.created_at;
    return { name: 'Pull request', state: 'now', running: true, note: [`checks running · ${minutes(since, now)}`] };
  }
  if (run.conclusion !== 'success') return { name: 'Pull request', state: 'failed', note: ['a check failed · ', linked('Open the run', run.html_url)] };
  return { name: 'Pull request', state: 'now', note: ['waiting for your merge · ', linked(...open)] };
}

/** The release in flight, or the last one when it failed; null when there is none to show.
 * `live` is true while a step runs or waits for a machine: the page then asks every minute,
 * else every five minutes (RELEASE_POLL), so an open page stays within GitHub's 60 an hour. */
export async function releaseNow(get, now = new Date()) {
  const runs = list(JSON.parse(await get(RELEASE_RUNS))?.workflow_runs);
  const newest = test => runs.filter(r => isText(r.head_branch) && test(r.head_branch))
    .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))[0];
  const tag = newest(b => TAG.test(b));
  const main = newest(b => b === 'main');
  let run = null, version = null, onMain = false;
  if (main && SHA.test(main.head_sha) && (!tag || Date.parse(main.created_at) > Date.parse(tag.created_at))) {
    version = await carriesRelease(get, main.head_sha);
    if (version) { run = main; onMain = true; }
  }
  // An open release pull request for a version newer than the newest tag.
  const prep = !run && newest(b => PREP.test(b));
  const number = prep && list(prep.pull_requests)[0]?.number;
  if (Number.isInteger(number) && !closed.has(number) && newer(PREP.exec(prep.head_branch)[1], tag?.head_branch)) {
    const pr = JSON.parse(await get(`${API}/pulls/${number}`));
    if (isObject(pr) && pr.state === 'open') {
      const strip = {
        version: PREP.exec(prep.head_branch)[1], url: href(pr.html_url),
        steps: RELEASE_STEPS.map(s => (s.pr ? prStep(prep, pr, now) : { name: s.name, state: 'ahead', note: [] })),
      };
      strip.live = strip.steps.some(s => s.running === true);
      return strip;
    }
    closed.add(number);
  }
  if (!run && tag && !(tag.status === 'completed' && tag.conclusion === 'success')) {
    run = tag; version = tag.head_branch.slice(1);
  }
  if (!run || !Number.isInteger(run.id)) return null;
  const jobs = list(JSON.parse(await get(`${API}/actions/runs/${run.id}/jobs?per_page=30`))?.jobs);
  // A main run reads Checks on main and Tag, the rest is ahead; a tag run is past those two.
  // Both are past the pull request.
  const steps = RELEASE_STEPS.map(s => (s.pr ? { name: s.name, state: 'done', note: [] }
    : Boolean(s.main) === onMain ? stepOf(s, jobs, run, now)
      : { name: s.name, state: onMain ? 'ahead' : 'done', note: [] }));
  // A finished run that failed where no step shows it: the first step not done takes the blame.
  if (run.status === 'completed' && run.conclusion !== 'success' && !steps.some(s => s.state === 'failed')) {
    const first = steps.find(s => s.state !== 'done');
    if (first) Object.assign(first, { state: 'failed', note: [`the run ${line(run.conclusion) || 'stopped'} · `, linked('Open the run', run.html_url)] });
  }
  return { version: line(version), url: href(run.html_url), steps, live: steps.some(s => s.running === true) };
}
