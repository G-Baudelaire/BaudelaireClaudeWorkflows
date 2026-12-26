from . import (
    CodeSkeleton,
    ConceptQuestion,
    Contrast,
    FormalDefinition,
    Format,
    GrammarPoint,
    KoreanVocab,
    OptionTable,
    PredictOutput,
    PropertyList,
    SentenceCloze,
    ShortProof,
    TaskToCode,
    TermMeaning,
    WorkedExample,
)

TASK_TO_CODE = TaskToCode(
    task="Give a column an alias in the output",
    code="""
SELECT o.date AS order_date, c.name AS customer
  FROM customers c
  JOIN orders o ON o.customer_id = c.id;
""",
    extra="An alias can't be used in <code>WHERE</code> (it can in <code>ORDER BY</code>).",
    tags=["sql::select"],
)

CONCEPT_QUESTION = ConceptQuestion(
    question="Kadane's algorithm: why is initialising <code>best = 0</code> a bug?",
    answer="For an all-negative array it returns 0 instead of the largest (least negative) element.",
    extra="Initialise with <code>numbers[0]</code> or &minus;∞. <code>best = 0</code> is only correct when an empty subarray is allowed.",
    tags=["dsa::algo::kadane", "dsa::ds::array"],
)

CONTRAST = Contrast(
    items={
        "<code>COUNT(col)</code>": "rows where col is not NULL",
        "<code>COUNT(*)</code>": "all rows",
    },
    tags=["sql::aggregation"],
)

PREDICT_OUTPUT = PredictOutput(
    code="""
int arr[3] = {1, 2, 3};
int* ptr = arr;
*(ptr + 1) += 5;
ptr++;
*ptr = *(ptr - 1) + 5;
std::println("{} {} {}", arr[0], arr[1], arr[2]);
""",
    output="1 6 3",
    explanation="The second write reads <code>arr[0]</code> (which is still 1) and stores 6 into <code>arr[1]</code> again.",
    tags=["cpp::pointers"],
)

WORKED_EXAMPLE = WorkedExample(
    question="In <code>pd.melt</code>, what does <code>value_vars</code> do?",
    answer="It names the columns to <b>unpivot into rows</b>. If omitted, every column not in <code>id_vars</code> is melted.",
    example_input="df = pd.DataFrame({'id': [1, 2], 'Q1': [10, 40], 'Q2': [20, 50]})",
    example_call="pd.melt(df, id_vars='id', value_vars=['Q1'])",
    example_output="""
   id variable  value
0   1       Q1     10
1   2       Q1     40
""",
    gotcha="a column in neither <code>id_vars</code> nor <code>value_vars</code> (here <code>Q2</code>) is <b>dropped</b>.",
    tags=["pandas::reshape::melt"],
)

FORMAL_DEFINITION = FormalDefinition(
    question=r"When is a subgroup \(N \leq G\) normal?",
    definition=r"When it is closed under conjugation: \(gng^{-1} \in N\) for all \(g \in G\), \(n \in N\). Written \(N \trianglelefteq G\).",
    extra="Every subgroup of an abelian group is normal.",
    tags=["maths::group-theory"],
)

SHORT_PROOF = ShortProof(
    question="In a category, why is every split monic monic?",
    argument=r"If \(r \circ m = \mathrm{id}\) and \(m \circ f_1 = m \circ f_2\), then \(f_1 = r \circ m \circ f_1 = r \circ m \circ f_2 = f_2\).",
    key_move=r"Apply the retraction to both sides to cancel \(m\).",
    tags=["maths::category-theory"],
)

TERM_MEANING = TermMeaning(
    term="Ctrl+z",
    meaning="Suspend the running command",
    extra="Sends SIGTSTP. Resume with <code>fg</code> or <code>bg</code>.",
    tags=["bash::readline"],
)

GRAMMAR_POINT = GrammarPoint(
    pattern="로 / 으로",
    meaning="By means of / towards",
    rule="로 after a vowel or ㄹ, 으로 after other consonants.",
    example="카드로 할게요. (I'll pay by card.)",
    tags=["korean::particles::case"],
)

KOREAN_VOCAB = KoreanVocab(
    english="Eye",
    korean="눈 [body]",
    extra="눈 also means snow.",
    tags=["korean::vocabulary::body"],
)

OPTION_TABLE = OptionTable(
    synopsis="ln [options] {{<target>}} {{<link_name>}}",
    options={"-s": "symbolic link", "-f": "replace existing link"},
    extra="Without <code>-s</code> you get a hard link, which can't cross filesystems or point at a directory.",
    tags=["bash::files"],
)

CODE_SKELETON = CodeSkeleton(
    label="Kadane's algorithm",
    code="""
best = current = numbers[0]
for number in numbers[1:]:
    {{current = max(number, current + number)}}
    {{best = max(best, current)}}
return best
""",
    tags=["dsa::algo::kadane", "dsa::ds::array"],
)

PROPERTY_LIST = PropertyList(
    lead_in="Linked-list queue",
    items=["Enqueue at the {{tail}}.", "Dequeue from the {{head}}."],
    extra="Keep both head and tail pointers. Dequeuing from the tail of a singly linked list would be O(n).",
    tags=["dsa::ds::linked-list", "dsa::ds::queue"],
)

SENTENCE_CLOZE = SentenceCloze(
    text=r"Under composition, \(\mathrm{End}(X)\) is a {{monoid}} and \(\mathrm{Aut}(X)\) is a {{group}}.",
    extra=r"\(\mathrm{End}(X)\) is not a group because endomorphisms need not be invertible.",
    tags=["maths::morphisms"],
)

EXAMPLES: list[Format] = [
    TASK_TO_CODE,
    CONCEPT_QUESTION,
    CONTRAST,
    PREDICT_OUTPUT,
    WORKED_EXAMPLE,
    FORMAL_DEFINITION,
    SHORT_PROOF,
    TERM_MEANING,
    GRAMMAR_POINT,
    KOREAN_VOCAB,
    OPTION_TABLE,
    CODE_SKELETON,
    PROPERTY_LIST,
    SENTENCE_CLOZE,
]
