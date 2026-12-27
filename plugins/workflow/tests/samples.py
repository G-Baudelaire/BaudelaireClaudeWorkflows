CALL = "    print()\n"
LONG = "def run():\n" + CALL * 11
OLD = "def old(size):\n" + CALL * 40
LONG_TS = "function run() {\n" + "  console.log();\n" * 11 + "}\n"
LOCK = (
    'version = 1\n\n[[package]]\nname = "jinja2"\nversion = "{version}"\n'
    'source = {{ registry = "https://pypi.org/simple" }}\n'
)
OLD_TOKEN = "a=ghp_" + "a8Fk29dLmQ0xZr7TbV5nYc3WjH6sPeU1gK4i"
NEW_TOKEN = "a=ghp_" + "k4Rw81sNpX6vJq2HdB9mTf7ZyC3gLuE5aM0o"
UNTYPED = "import json\n\n{name} = json.loads('1')\n"
READ = "def {name}({path}):\n    with open({path}) as {file}:\n        return json.load({file})\n"
READ_DECK = READ.format(name="read_deck", path="path", file="file")
LOAD_DECK = READ.format(name="load_deck", path="deck_path", file="handle")
ADD = "def add(a, b):\n    return a + b\n"

OLD_SETTINGS = [
    "checks='make lint'",
    "push_checks='make ci'",
    "push_checks=''",
    "checks=make lint",
]
