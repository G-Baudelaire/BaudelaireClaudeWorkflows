import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import { basename, resolve } from "node:path";

const SHELLS = ["bash", "dash", "sh", "zsh"];
const PREFIX =
  /^(!|\{|command|do|elif|else|env|exec|if|nice|nohup|sudo|then|time|timeout|until|while|-.*|[\d.]+[smhd]?|\w+=[^]*)$/;
const MOVES_HEAD = /^(am|checkout|cherry-pick|commit|merge|pull|rebase|reset|revert|switch)$/;
const PLAIN_TEXT = [/([^\s;&|()<>"'\\`$]+)/y, /'([^']*)'/y, /\\\n()/y, /\\([^]?)/y];
const QUOTED_TEXT = [/([^"\\`$]+)/y, /\\\n()/y, /\\(["\\`$])/y, /(\\)/y];
const KNOWN_OUTPUT = {
  "git branch --show-current": "HEAD",
  "git rev-parse --abbrev-ref HEAD": "HEAD",
  "git rev-parse --show-toplevel": ".",
};
const GIT_OPTIONS = ["-C", "-c", "--attr-source", "--config-env", "--git-dir", "--namespace", "--work-tree"];
const PUSH_OPTIONS = ["-o", "--exec", "--push-option", "--receive-pack", "--recurse-submodules", "--repo"];

function main() {
  const { cwd, tool_input: input } = JSON.parse(readFileSync(0, "utf8"));
  const commands = readScript(createReader(input.command), cwd);
  const earlier = commands.slice(0, commands.findLastIndex(sendsCode) + 1);
  const moves = earlier.filter(({ name }) => MOVES_HEAD.test(name));
  const pushes = commands.filter(sendsCode);
  const facts = [...moves.map(({ name }) => ["after", name]), ...pushes.flatMap(describePush)];
  facts.forEach(([kind, value]) => console.log(`${kind}\t${value.replaceAll("\n", " ")}`));
}

function createReader(text) {
  return { text, position: 0, heredocs: [] };
}

function readScript(reader, folder, end) {
  const script = { folder, words: [], commands: [] };
  while (reader.position < reader.text.length && !(end && take(reader, end))) readToken(reader, script);
  endCommand(script);
  return script.commands;
}

function take(reader, pattern) {
  pattern.lastIndex = reader.position;
  const found = pattern.exec(reader.text);
  if (found) reader.position = pattern.lastIndex;
  return found;
}

function readToken(reader, script) {
  if (take(reader, /([^\S\n]|\\\n|#.*)+/y)) return;
  if (take(reader, /<<-?(?!<)[ \t]*/y)) readHeredocName(reader, script);
  else if (take(reader, /\d*(&>>?|[<>]+[&|]?)[ \t]*/y)) readWord(reader, script);
  else if (take(reader, /\w+\+?=\(/y)) readArray(reader, script);
  else if (take(reader, /\(/y)) script.commands.push(...readScript(reader, script.folder, /\)/y));
  else if (take(reader, /\n/y)) endLine(reader, script);
  else if (take(reader, /[;&|)]/y)) endCommand(script);
  else script.words.push(readWord(reader, script));
}

function readHeredocName(reader, script) {
  const name = readWord(reader, script);
  if (!SHELLS.includes(basename(script.words[0] ?? ""))) reader.heredocs.push(name);
}

function readWord(reader, script) {
  let word = "";
  for (let part = ""; part !== undefined; part = readPart(reader, script)) word += part;
  return word;
}

function readPart(reader, script) {
  if (take(reader, /"/y)) return readQuoted(reader, script);
  return takeText(reader, PLAIN_TEXT) ?? readSubstitution(reader, script) ?? takeText(reader, [/('[^]*)/y]);
}

function readQuoted(reader, script) {
  let text = "";
  while (reader.position < reader.text.length && !take(reader, /"/y)) {
    text += takeText(reader, QUOTED_TEXT) ?? readSubstitution(reader, script);
  }
  return text;
}

function takeText(reader, patterns) {
  for (const pattern of patterns) {
    const found = take(reader, pattern);
    if (found) return found[1];
  }
  return undefined;
}

function readSubstitution(reader, script) {
  return readBackticks(reader, script) ?? readParentheses(reader, script);
}

function readBackticks(reader, script) {
  const text = take(reader, /`((?:[^`\\]|\\[^])*)`/y)?.[1];
  if (text === undefined) return undefined;
  const inner = createReader(text.replace(/\\([`\\$])/g, "$1"));
  script.commands.push(...readScript(inner, script.folder));
  return KNOWN_OUTPUT[text.trim()] ?? `\`${text}\``;
}

function readParentheses(reader, script) {
  const start = reader.position;
  const opening = take(reader, /\$\(|`|\$/y)?.[0];
  if (opening !== "$(") return opening;
  script.commands.push(...readScript(reader, script.folder, /\)/y));
  const text = reader.text.slice(start, reader.position);
  return KNOWN_OUTPUT[text.slice(2, -1).trim()] ?? text;
}

function readArray(reader, script) {
  const array = { ...script, words: [] };
  while (reader.position < reader.text.length && !take(reader, /\s*\)/y)) {
    if (!take(reader, /\s+/y)) readToken(reader, array);
  }
}

function endLine(reader, script) {
  endCommand(script);
  reader.heredocs.splice(0).forEach((name) => skipHeredoc(reader, name));
}

function skipHeredoc(reader, name) {
  let { position } = reader;
  for (const line of reader.text.slice(position).split("\n")) {
    if (line.trim() === name || line.trim().startsWith(`${name})`)) {
      reader.position = position + line.indexOf(name) + name.length;
      return;
    }
    position += line.length + 1;
  }
}

function endCommand(script) {
  const words = script.words.splice(0);
  const start = words.findIndex((word, index) => !PREFIX.test(word) && words[index - 1] !== "-u");
  if (start < 0) return;
  const [program, ...rest] = words.slice(start);
  if (["cd", "pushd"].includes(program)) script.folder = enter(script.folder, findFolder(rest));
  if (basename(program) === "git") script.commands.push(readGit(script.folder, words.slice(0, start), rest));
}

function enter(folder, name) {
  return resolve(folder, name.replace(/^~(?=\/|$)/, homedir()));
}

function findFolder(words) {
  return words.find((word) => !/^-[-PLe]/.test(word)) ?? "~";
}

function readGit(start, prefixes, words) {
  const options = [...readVariables(prefixes), ...readOptions(words, GIT_OPTIONS)];
  const list = (wanted) => options.filter(([name]) => name === wanted).map(([, value]) => value);
  const folder = list("-C").reduce(enter, start);
  const [folders, repositories] = [["", ...list("--work-tree")], list("--git-dir")];
  const [name, ...rest] = words;
  return { name, ...readArguments(rest), folders: enterEach(folder, folders), repositories: enterEach(folder, repositories) };
}

function readVariables(prefixes) {
  const names = { GIT_DIR: "--git-dir", GIT_WORK_TREE: "--work-tree" };
  return prefixes.map((word) => [names[word.split("=")[0]], word.slice(word.indexOf("=") + 1)]);
}

function readOptions(words, withValues) {
  const options = [];
  while (words[0]?.startsWith("-")) {
    const [name, ...joined] = words.shift().split("=");
    const isSeparate = !joined.length && withValues.includes(name);
    options.push([name, isSeparate ? (words.shift() ?? "") : joined.join("=")]);
  }
  return options;
}

function enterEach(folder, names) {
  return names.map((name) => enter(folder, name));
}

function readArguments(words) {
  const [flags, names] = [[], []];
  while (words.length) {
    flags.push(...readOptions(words, PUSH_OPTIONS).map(([name]) => name));
    names.push(...words.splice(0, 1));
  }
  return { flags, refs: names.slice(names[1] === "tag" ? 2 : 1) };
}

function sendsCode({ name, flags, refs }) {
  const deletes = flags.some((flag) => flag === "--delete" || /^-[a-np-z]*d/i.test(flag));
  return name === "push" && !deletes && !(refs.length && refs.every((ref) => /^:./.test(ref)));
}

function describePush({ flags, refs, folders, repositories }) {
  const every = [...flags, ...refs].filter((each) => ["--all", "--branches", "--mirror", ":", "+:"].includes(each));
  const sources = refs.filter((ref) => !/^\+?:/.test(ref)).map((ref) => ref.replace(/^\+/, "").split(":")[0]);
  return [
    ...folders.map((folder) => ["folder", folder]),
    ...repositories.map((folder) => ["repository", folder]),
    ...every.map((name) => ["every", name]),
    ...flags.filter((flag) => flag === "--tags").map((flag) => ["tags", flag]),
    ...sources.map((ref) => ["ref", ref]),
  ];
}

main();
