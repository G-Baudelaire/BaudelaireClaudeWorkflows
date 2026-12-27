import ast
import hashlib
import os
import sqlite3
import subprocess
import sys
import textwrap
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from functools import cache
from importlib.util import decode_source
from itertools import batched
from operator import attrgetter
from pathlib import Path

import numpy as np
from onnxruntime import InferenceSession
from tokenizers import Tokenizer

CUT_OFF = 0.75
MOST_MATCHES = 3
BATCH_SIZE = 8
MOST_TOKENS = 1024
DOWNLOADS = Path(__file__).parents[1] / "standards" / "tools" / "downloads.txt"


@dataclass(frozen=True)
class Function:
    path: str
    name: str
    first: int
    last: int
    code: str

    def __str__(self):
        return f"{self.path}:{self.first} {self.name}"

    def overlaps(self, other):
        apart = self.last < other.first or other.last < self.first
        return self.path == other.path and not apart


type Pair = tuple[float, Function, Function]


def main(tools, database_path, commit=None):
    queries, pairs = search(tools, database_path, commit)
    print(f"Similar functions: {len(pairs)} pairs, from {len(queries)} functions")
    for score, function, match in pairs:
        print(f"{score:.2f} {function} ~ {match}")


def search(
    tools: str | Path, database_path: str | Path, commit: str | None = None
) -> tuple[list[Function], list[Pair]]:
    functions = list_functions()
    queries = find_new(functions, commit) if commit else functions
    if not queries:
        return [], []
    codes = sorted({each.code for each in functions}, key=len)
    vectors_by_code = load_vectors(tools, database_path, codes)
    return queries, find_pairs(queries, functions, vectors_by_code)


def list_functions():
    options = ["--cached", "--others", "--exclude-standard"]
    paths = sorted(set(list_files("ls-files", *options)))
    files = [Path(path) for path in paths if not os.path.islink(path)]
    return parse_all((str(file), file.read_bytes()) for file in files if file.is_file())


def find_new(functions, commit):
    changed = list_files("diff", "--name-only", "--no-renames", commit)
    changed += list_files("ls-files", "--others", "--exclude-standard")
    current = [each for each in functions if each.path in changed]
    old = list_old_functions(commit)
    added = subtract(current, old, attrgetter("path", "code"))
    removed = subtract(old, current, attrgetter("path", "code"))
    return subtract(added, removed, attrgetter("code"))


def list_old_functions(commit):
    options = ["--name-only", "--no-renames", "--diff-filter=a", commit]
    paths = list_files("diff", *options)
    return parse_all((path, run_git("show", f"{commit}:{path}")) for path in paths)


def subtract(functions, others, get_key):
    remaining = Counter(map(get_key, others))
    kept = []
    for function in functions:
        if remaining[get_key(function)]:
            remaining[get_key(function)] -= 1
        else:
            kept.append(function)
    return kept


def list_files(command, *options):
    output = run_git(command, "-z", *options, "--", "*.py")
    return [os.fsdecode(name) for name in output.split(b"\0") if name]


def run_git(*arguments):
    return subprocess.run(["git", *arguments], check=True, capture_output=True).stdout


def parse_all(sources):
    return [each for source in sources for each in parse_functions(*source)]


def parse_functions(path, content):
    try:
        source = decode_source(content)
        nodes = list(ast.walk(ast.parse(source)))
    except (SyntaxError, ValueError, RecursionError):
        return []
    kinds = (ast.FunctionDef, ast.AsyncFunctionDef)
    found = [node for node in nodes if isinstance(node, kinds)]
    wanted = [node for node in found if not node.name.startswith("test_")]
    return [create_function(path, source, node) for node in wanted]


def create_function(path, source, node):
    code = textwrap.dedent(ast.get_source_segment(source, node, padded=True))
    return Function(path, node.name, node.lineno, node.end_lineno, code)


def find_pairs(queries, functions, vectors_by_code):
    vectors = np.stack([vectors_by_code[each.code] for each in functions])
    pairs = {}
    for query in queries:
        scores = vectors @ vectors_by_code[query.code]
        for score, match in find_matches(query, functions, scores):
            pairs.setdefault(frozenset((query, match)), (score, query, match))
    return sorted(pairs.values(), key=lambda pair: -pair[0])


def find_matches(query, functions, scores):
    ranked = [index for index in np.argsort(-scores) if scores[index] >= CUT_OFF]
    others = [index for index in ranked if not query.overlaps(functions[index])]
    return [(scores[index], functions[index]) for index in others[:MOST_MATCHES]]


def load_vectors(tools, database_path, codes):
    model = next(line for line in DOWNLOADS.open() if "/model.onnx" in line)
    keys = {code: create_key(model, code) for code in codes}
    with closing(sqlite3.connect(database_path, autocommit=True)) as database:
        database.execute("CREATE TABLE IF NOT EXISTS vectors (key PRIMARY KEY, vector)")
        saved = {key for (key,) in database.execute("SELECT key FROM vectors")}
        missing = [code for code in codes if keys[code] not in saved]
        for code, vector in create_vectors(tools, missing):
            database.execute("REPLACE INTO vectors VALUES (?, ?)", (keys[code], vector))
        vectors = dict(database.execute("SELECT key, vector FROM vectors"))
    return {code: np.frombuffer(vectors[keys[code]], np.float32) for code in codes}


def create_key(model, code):
    return hashlib.sha256((model + code).encode()).hexdigest()


def create_vectors(tools, codes):
    if not codes:
        return
    session, tokenizer = load_model(tools)
    for batch in batched(codes, BATCH_SIZE):
        rows = run_model(session, tokenizer.encode_batch(list(batch)))
        yield from zip(batch, (row.tobytes() for row in rows))


@cache
def load_model(tools):
    session = InferenceSession(f"{tools}/model.onnx")
    tokenizer = Tokenizer.from_file(f"{tools}/tokenizer.json")
    tokenizer.enable_truncation(MOST_TOKENS)
    tokenizer.enable_padding()
    return session, tokenizer


def run_model(session, encodings):
    tokens = np.array([each.ids for each in encodings])
    mask = np.array([each.attention_mask for each in encodings])
    inputs = {"input_ids": tokens, "attention_mask": mask}
    (output, *_) = session.run(None, inputs)
    totals = (output * mask[:, :, None]).sum(axis=1)
    return (totals / np.linalg.norm(totals, axis=1, keepdims=True)).astype(np.float32)


if __name__ == "__main__":
    main(*sys.argv[1:])
