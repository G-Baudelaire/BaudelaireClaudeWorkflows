import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, relative } from "node:path";

const [tools, root, oldRoot, changedList, ...names] = process.argv.slice(2);
const ts = createRequire(join(tools, "package.json"))("typescript");
const changedNames = readFileSync(changedList, "utf8").split("\n").filter(Boolean);
const changed = new Set(changedNames.map((name) => join(root, name)));
const leftOut = [];
const EMPTY_CONFIG_CODES = [18002, 18003];
const STRICT_OPTIONS = [
  "alwaysStrict",
  "noImplicitAny",
  "noImplicitThis",
  "strictBindCallApply",
  "strictBuiltinIteratorReturn",
  "strictFunctionTypes",
  "strictNullChecks",
  "strictPropertyInitialization",
  "useUnknownInCatchVariables",
];

function main() {
  const files = names.map((name) => join(root, name)).filter((file) => existsSync(file));
  const projects = [...groupByProject(files)];
  const current = projects.flatMap(([project, group]) => listProblems(createProgram(project), group));
  const old = current.length ? projects.flatMap(([project, group]) => listOldProblems(project, group)) : [];
  console.log(JSON.stringify({ current, old, leftOut }));
}

function groupByProject(files) {
  const projects = new Map();
  for (const file of files) {
    const project = findProject(file);
    if (project) projects.set(project, [...(projects.get(project) ?? []), file]);
  }
  return projects;
}

function findProject(file) {
  const path = findConfig(file);
  if (!path || !hasPackages(path)) return undefined;
  const config = readConfig(path);
  if (!config) return undefined;
  const project = listProjects(config).find(({ fileNames }) => fileNames.includes(file));
  if (project) return project;
  if (createProgram(config).getSourceFile(file)) return config;
  leftOut.push(`TypeScript skipped ${shorten(file)}: ${shorten(path)} leaves it out`);
  return undefined;
}

function findConfig(file) {
  const path = findNearest("tsconfig.json", file);
  if (!path) console.error(`TypeScript needs a tsconfig.json to check ${shorten(file)}`);
  return path;
}

function findNearest(name, file) {
  return listNearby(name, file).find((path) => existsSync(path));
}

function listNearby(name, file) {
  const folder = dirname(file);
  return [join(folder, name), ...(folder === root ? [] : listNearby(name, folder))];
}

const hasPackages = remember((path) => {
  const wanted = ["node_modules", ...listPackages(path).map((name) => join("node_modules", name))];
  const found = wanted.every((name) => findNearest(name, path));
  if (!found) console.error(`TypeScript needs the packages for ${shorten(path)} in node_modules`);
  return found;
});

function listPackages(path) {
  const manifest = findNearest("package.json", path);
  if (!manifest) return [];
  const { dependencies, devDependencies } = JSON.parse(readFileSync(manifest, "utf8"));
  return Object.keys({ ...dependencies, ...devDependencies });
}

const readConfig = remember((path) => {
  const host = { ...ts.sys, onUnRecoverableConfigFileDiagnostic: () => {} };
  const config = ts.getParsedCommandLineOfConfigFile(path, {}, host);
  const error = config.errors.find(({ code }) => !EMPTY_CONFIG_CODES.includes(code));
  if (error) console.error(`TypeScript could not read ${shorten(path)}: ${describe(error)}`);
  return error ? undefined : config;
});

function listProjects(config, seen = new Set()) {
  if (!config || seen.has(config)) return [];
  seen.add(config);
  const paths = (config.projectReferences ?? []).map((each) => ts.resolveProjectReferencePath(each));
  const configs = paths.filter((path) => existsSync(path)).map((path) => readConfig(path));
  return [config, ...configs.flatMap((each) => listProjects(each, seen))];
}

const createProgram = remember(({ fileNames, options }) => ts.createProgram(fileNames, makeStrict(options)));

function makeStrict(options) {
  const kept = Object.entries(options).filter(([name]) => !STRICT_OPTIONS.includes(name));
  return {
    types: ["*"],
    noUncheckedSideEffectImports: false,
    ...Object.fromEntries(kept),
    ...{ strict: true, noCheck: false, skipLibCheck: false, ignoreDeprecations: "6.0" },
    ...{ noEmit: true, composite: false, incremental: false, traceResolution: false },
  };
}

function listProblems(program, files) {
  const sources = files.map((file) => program.getSourceFile(file)).filter(Boolean);
  return sources.flatMap((source) => {
    const found = [...program.getSyntacticDiagnostics(source), ...program.getSemanticDiagnostics(source)];
    return found.map((each) => createProblem(source, each));
  });
}

function createProblem(source, diagnostic) {
  const { line } = source.getLineAndCharacterOfPosition(diagnostic.start);
  const text = `${describe(diagnostic)} (TS${diagnostic.code})`;
  return { file: shorten(source.fileName), line: line + 1, text };
}

function listOldProblems(project, files) {
  const options = makeStrict(project.options);
  const host = createOldHost(options, createProgram(project));
  const fileNames = project.fileNames.filter((file) => host.fileExists(file));
  return listProblems(ts.createProgram(fileNames, options, host), files);
}

function createOldHost(options, program) {
  const host = ts.createCompilerHost(options);
  const { directoryExists, fileExists, getSourceFile, readFile } = host;
  const reuse = (path) => (changed.has(path) ? undefined : program.getSourceFile(path));
  return Object.assign(host, {
    directoryExists: (path) => directoryExists(path) || directoryExists(locateOld(path)),
    fileExists: (path) => fileExists(changed.has(path) ? locateOld(path) : path),
    readFile: (path) => readFile(changed.has(path) ? locateOld(path) : path),
    getSourceFile: (path, ...rest) => reuse(path) ?? getSourceFile(path, ...rest),
  });
}

function locateOld(path) {
  return path.replace(root, oldRoot);
}

function describe({ messageText }) {
  const [text] = ts.flattenDiagnosticMessageText(messageText, "\n").split("\n");
  return text.replaceAll(`${root}/`, "");
}

function shorten(path) {
  return relative(root, path);
}

function remember(calculate) {
  const results = new Map();
  return (key) => {
    if (!results.has(key)) results.set(key, calculate(key));
    return results.get(key);
  };
}

main();
