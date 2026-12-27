import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, relative } from "node:path";

const [tools, root, ...names] = process.argv.slice(2);
const ts = createRequire(join(tools, "package.json"))("typescript");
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
  const projects = new Map();
  for (const file of files) {
    const project = findProject(file);
    if (project) projects.set(project, [...(projects.get(project) ?? []), file]);
  }
  const problems = [...projects].flatMap(([project, group]) => checkProject(project, group));
  console.log(JSON.stringify(problems));
}

const readConfig = remember((path) => {
  const host = { ...ts.sys, onUnRecoverableConfigFileDiagnostic: () => {} };
  const config = ts.getParsedCommandLineOfConfigFile(path, {}, host);
  const error = config.errors.find(({ code }) => !EMPTY_CONFIG_CODES.includes(code));
  if (error) console.error(`TypeScript could not read ${shorten(path)}: ${describe(error)}`);
  return error ? undefined : config;
});

const hasPackages = remember((path) => {
  const found = listParents(dirname(path)).some((folder) => existsSync(join(folder, "node_modules")));
  if (!found) console.error(`TypeScript needs the packages for ${shorten(path)} in node_modules`);
  return found;
});

function findProject(file) {
  const path = findConfig(file);
  if (!path || !hasPackages(path)) return undefined;
  const config = readConfig(path);
  if (!config) return undefined;
  const project = [config, ...readReferences(config)].find(({ fileNames }) => fileNames.includes(file));
  if (!project) console.error(`TypeScript skipped ${shorten(file)}: ${shorten(path)} leaves it out`);
  return project;
}

function findConfig(file) {
  const paths = listParents(dirname(file)).map((folder) => join(folder, "tsconfig.json"));
  const path = paths.find((each) => existsSync(each));
  if (!path) console.error(`TypeScript needs a tsconfig.json to check ${shorten(file)}`);
  return path;
}

function listParents(folder) {
  return folder === root ? [folder] : [folder, ...listParents(dirname(folder))];
}

function readReferences({ projectReferences = [] }) {
  return projectReferences
    .map((reference) => ts.resolveProjectReferencePath(reference))
    .filter((path) => existsSync(path))
    .map((path) => readConfig(path))
    .filter(Boolean);
}

function checkProject({ fileNames, options }, files) {
  const program = ts.createProgram(fileNames, makeStrict(options));
  return files.flatMap((file) => {
    const source = program.getSourceFile(file);
    const found = [...program.getSyntacticDiagnostics(source), ...program.getSemanticDiagnostics(source)];
    return found.map((each) => createProblem(source, each));
  });
}

function makeStrict(options) {
  const kept = Object.entries(options).filter(([name]) => !STRICT_OPTIONS.includes(name));
  return {
    types: ["*"],
    ...Object.fromEntries(kept),
    ...{ strict: true, skipLibCheck: true, noEmit: true, ignoreDeprecations: "6.0" },
    ...{ composite: false, incremental: false, traceResolution: false },
  };
}

function createProblem(source, diagnostic) {
  const { line } = source.getLineAndCharacterOfPosition(diagnostic.start);
  const text = `${describe(diagnostic)} (TS${diagnostic.code})`;
  return { file: shorten(source.fileName), line: line + 1, text };
}

function describe({ messageText }) {
  const [text] = ts.flattenDiagnosticMessageText(messageText, "\n").split("\n");
  return text.replaceAll(`${root}/`, "").replaceAll(`${process.cwd()}/`, "");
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
