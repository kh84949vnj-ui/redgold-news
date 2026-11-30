// Board agenda items -> lines an anchor can read.
//
// Agenda titles are written for the record ("Approval of Purchase for Dual
// Enrollment Textbooks for the Spring 2027 Semester for Jimmy Carter ECHS,
// presented by …"). This turns them into a plain phrase and a sentence, and
// adds a [SIMPLIFY] note when the phrase is still long.

const PREFIXES = [
  [/^consider and take (possible )?action (to|on) /i, "whether to "],
  [/^approval to /i, "whether to "],
  [/^approval of /i, "whether to approve "],
  [/^recognition of /i, "a recognition of "],
  [/^report on /i, "a report on "],
  [/^announcement of /i, "an announcement of "],
  [/^discussion (of|on) /i, "a discussion of "],
  [/^discuss /i, "a discussion of "],
  [/^update on /i, "an update on "],
];

/** "Approval of Purchase for X, presented by Y" -> "whether to approve the purchase for X" */
export function plainItem(text) {
  let t = String(text)
    .replace(/,?\s*(presented by|item lead:).*/i, "")       // who presents it
    .replace(/\s*\((texas )?government code[^)]*\)/gi, "")  // legal citations
    .replace(/\s*\([^)]*\)\s*$/, "")                         // trailing (dates)
    .replace(/[\s.:-]+$/, "")
    .trim();
  for (const [re, lead] of PREFIXES) {
    if (re.test(t)) {
      let rest = t.replace(re, "");
      if (lead.endsWith("approve ") && /^(purchase|memorandum|change order|agreement|contract|report|renewal|policy|budget|donation)/i.test(rest)) {
        rest = "the " + rest;
      }
      return lead + plainCase(rest);
    }
  }
  return "the " + plainCase(t.replace(/^the\s+/i, ""));
}

// Record-keeping words that agendas capitalize but people don't say that way.
// Names, acronyms (SAT, TELPAS, ECHS) and anything else stay as written.
const COMMON = new Set(("purchase purchases approval books book recommended library report reports renewal " +
  "license licenses order change memorandum understanding project services service replacement renovation " +
  "renovations field plan plans semester year exam textbooks program programs support professional development " +
  "instructional additional district-wide districtwide exterior door doors gate numbering signage window film " +
  "resistant quotation through purchasing cooperative cooperatives contract contracts agreement policy update " +
  "budget transfer amendments open period tax collectors' recognition observance improvement campus targeted " +
  "goals benchmark aligned action recommendations time use tracker self-assessment instrument architectural " +
  "entry hardening key cores cooling tower crew cab passenger van sports complex baseball users user special " +
  "education department's department appraiser called meeting recognitions student students school").split(" "));

function plainCase(s) {
  // A common word right after a name-like capitalized word is part of the
  // name ("National School Psychologist Week"), so it keeps its capital.
  const words = s.split(" ");
  const isName = (w) => /^[A-Z][a-z'-]*$/.test(w) && !COMMON.has(w.toLowerCase());
  return words.map((w, i) => (COMMON.has(w.toLowerCase()) && /^[A-Z][a-z'-]*$/.test(w) && !(i > 0 && isName(words[i - 1]))
    ? w.toLowerCase() : w)).join(" ");
}

function sayTime(t) {
  const m = String(t || "").match(/(\d{1,2}):(\d\d) ([AP])M/i);
  if (!m) return t;
  return `${m[1]}${m[2] === "00" ? "" : ":" + m[2]} ${m[3].toLowerCase()}.m.`;
}

/** "Wednesday, November 18, 6:00 PM" -> {day: "Wednesday", time: "6 p.m."} */
export function meetingWhen(when) {
  const day = String(when).split(",")[0].trim();
  const time = sayTime(String(when).split(",").pop().trim());
  return { day, time };
}

function meetingIntro(meeting) {
  const { day, time } = meetingWhen(meeting.when);
  const end = time.endsWith(".") ? "" : ".";
  const title = String(meeting.title || "").trim();
  if (/^(regular|special|called)/i.test(title) || /workshop/i.test(title)) {
    return `The school board meets ${day} at ${time}${end}`;
  }
  return `The school board's ${title.replace(/\s*meeting$/i, "").toLowerCase()} meets ${day} at ${time}${end}`;
}

/**
 * The sentence(s) for one checked item. `first` = no other item from this
 * meeting is in the script yet, so this one opens with the meeting time.
 * item === null means "just mention the meeting" (agenda not posted).
 */
export function boardLine(meeting, item, first) {
  if (!item) return `${meetingIntro(meeting)} The agenda will be posted on BoardBook.`;
  const phrase = plainItem(item.text);
  const long = phrase.split(/\s+/).length > 16 ? " [SIMPLIFY: put this in your own words]" : "";
  return first
    ? `${meetingIntro(meeting)} One thing on the agenda is ${phrase}.${long}`
    : `The board will also look at ${phrase}.${long}`;
}

// ---------------------------------------------------------------- summary
// Several checked items from one meeting become one short paragraph that
// groups them by kind ("Board members will recognize A, B and C. They'll also
// vote on four items, including D and E.") instead of one line per item.

const MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December";
const NUMBERS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
const KINDS = [
  { kind: "recognize", re: /^recognition of /i },
  { kind: "vote", re: /^(approval (of|to)|consider and take (possible )?action (to|on)) /i },
  { kind: "report", re: /^report on |\breport$/i },
];

function cleanTitle(text) {
  return String(text)
    .replace(/,?\s*(presented by|item lead:).*/i, "")
    .replace(/\s*\((texas )?government code[^)]*\)/gi, "")
    .replace(/\s*\([^)]*\)\s*$/, "")
    .replace(/[\s.:-]+$/, "")
    .trim();
}

/** Drop dates, "in observance of …", how it's bought and which school year. */
function trimTail(s) {
  const out = s
    .replace(new RegExp(`(\\S)\\s*[-–,]?\\s+(${MONTHS})\\b.*$`, "i"), "$1")
    .replace(/\s+in observance of .*$/i, "")
    .replace(/\s+(through|via|by the) .*$/i, "")
    .replace(/\s+for the (spring|fall|summer) \d{4} semester\b/i, "")
    .replace(/\s+for the \d{4}[-–]\d{2,4} (school )?year.*$/i, "")
    .replace(/\s+quotation\b.*$/i, "")
    .replace(/[\s,.:-]+$/, "")
    .trim();
  return out || s;
}

/** One item -> {kind, subject}: what goes in the summary sentence. */
function summaryPart(item) {
  const t = cleanTitle(item.text);
  const kind = (KINDS.find((k) => k.re.test(t)) || { kind: "other" }).kind;
  if (kind === "recognize") return { kind, subject: plainCase(trimTail(t.replace(/^recognition of /i, ""))) };
  if (kind === "report") {
    const rest = trimTail(t).replace(/\s*:.*$/, "");
    return { kind, subject: /^report on /i.test(rest) ? "a " + plainCase(rest) : "the " + plainCase(rest) };
  }
  if (kind === "vote") {
    let rest = trimTail(t.replace(KINDS[1].re, ""));
    const mou = rest.match(/^memorandum of understanding (between .+? and (.+?)|with (.+?))( for .*)?$/i);
    if (mou) rest = "an agreement with " + (mou[2] || mou[3]);
    else if (/^memorandum of understanding /i.test(rest)) rest = rest.replace(/^memorandum of understanding /i, "an agreement ");
    else if (/^purchase (for|of) /i.test(rest)) rest = "buying " + rest.replace(/^purchase (for|of) /i, "");
    else if (/ purchase$/i.test(rest)) return { kind, subject: "buying " + plainCase(rest.replace(/ purchase$/i, "")) + "s" };
    else if (/^change order /i.test(rest)) rest = "a " + rest;
    return { kind, subject: plainCase(rest) };
  }
  return { kind, subject: plainItem(item.text) };
}

function joinAnd(list) {
  return list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}`;
}

function countWord(n) {
  return NUMBERS[n] || String(n);
}

function clause(kind, subjects) {
  const n = subjects.length;
  // Recognitions are short names, so up to three; anything else names two.
  const max = kind === "recognize" ? 3 : 2;
  let named = n > max ? subjects.slice(0, 2) : subjects;
  // "buying A and buying B" -> "buying A and B"
  if (named.length > 1 && named.every((s) => s.startsWith("buying "))) named = named.map((s, i) => (i ? s.slice(7) : s));
  const more = n <= max ? joinAnd(named)
    : kind === "recognize" ? joinAnd([...named, `${countWord(n - 2)} others`])
    : `${countWord(n)} items, including ${joinAnd(named)}`;
  if (kind === "recognize") return `recognize ${more}`;
  if (kind === "vote") return `vote on ${more}`;
  if (kind === "report") return `hear ${more}`;
  return `look at ${more}`;
}

/**
 * One paragraph for all checked items of one meeting, grouped by kind.
 * `items` are the checked agenda items in agenda order; null means
 * "just mention the meeting" (agenda not posted yet).
 */
export function boardSummary(meeting, items) {
  const real = (items || []).filter(Boolean);
  if (!real.length) return `${meetingIntro(meeting)} The agenda will be posted on BoardBook.`;
  const groups = new Map();
  for (const it of real) {
    const { kind, subject } = summaryPart(it);
    if (!groups.has(kind)) groups.set(kind, []);
    if (!groups.get(kind).includes(subject)) groups.get(kind).push(subject);
  }
  const order = ["recognize", "vote", "report", "other"].filter((k) => groups.has(k));
  const starts = ["Board members will", "They'll also", "Plus, they'll", "And they'll"];
  const sentences = order.map((k, i) => `${starts[i]} ${clause(k, groups.get(k))}.`);
  const long = sentences.some((s) => s.split(/\s+/).length > 24) ? " [SIMPLIFY: put this in your own words]" : "";
  return `${meetingIntro(meeting)} ${sentences.join(" ")}${long}`;
}

/** Stable key for a checkbox. */
export function itemKey(meeting, item) {
  return `${meeting.url}#${item ? item.number : "meeting"}`;
}
