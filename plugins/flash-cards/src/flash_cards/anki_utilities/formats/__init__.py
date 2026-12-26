r"""The note formats used across the user's decks, as classes that render a note.

A note type fixes the fields; a format is how a fact is laid out inside them. Pick the
format from the kind of fact, fill in its fields, and `Deck.write` produces the deck
JSON that `lint-cards` and `build-apkg` read. Each format is its own module here, and
`examples.py` in this package has one note in each.

| The fact is…                                                | Format            |
| ----------------------------------------------------------- | ----------------- |
| Something to do with code or a command                      | TaskToCode        |
| A behaviour, reason, rule or pitfall                        | ConceptQuestion   |
| Two or more things that get confused                        | Contrast          |
| What a piece of code evaluates to                           | PredictOutput     |
| A transformation best seen as data before and after         | WorkedExample     |
| A mathematical definition or formula                        | FormalDefinition  |
| Why a short mathematical claim holds                        | ShortProof        |
| A command, shortcut or symbol and what it means, both ways  | TermMeaning       |
| A particle, suffix or grammar pattern                       | GrammarPoint      |
| A Korean word or phrase and its translation, both ways      | KoreanVocab       |
| A command's arguments and flags, or a set of operators      | OptionTable       |
| An algorithm or syntax template                             | CodeSkeleton      |
| A set of properties, conditions or costs                    | PropertyList      |
| A short statement whose wording helps recall                | SentenceCloze     |

Text fields hold card HTML (inline `<code>`, `<b>`, MathJax `\(...\)`). Fields named
`code`, `output`, `synopsis` or `term` hold plain text and are escaped and laid out for
you. In cloze formats, mark each blank `{{like this}}` (or `{{answer::hint}}`); blanks
are numbered c1, c2, … in reading order.
"""

from .code_skeleton import CodeSkeleton
from .concept_question import ConceptQuestion
from .contrast import Contrast
from .deck import Deck
from .formal_definition import FormalDefinition
from .format import Format
from .grammar_point import GrammarPoint
from .korean_vocab import KoreanVocab
from .option_table import OptionTable
from .predict_output import PredictOutput
from .property_list import PropertyList
from .sentence_cloze import SentenceCloze
from .short_proof import ShortProof
from .task_to_code import TaskToCode
from .term_meaning import TermMeaning
from .worked_example import WorkedExample

__all__ = [
    "CodeSkeleton",
    "ConceptQuestion",
    "Contrast",
    "Deck",
    "FormalDefinition",
    "Format",
    "GrammarPoint",
    "KoreanVocab",
    "OptionTable",
    "PredictOutput",
    "PropertyList",
    "SentenceCloze",
    "ShortProof",
    "TaskToCode",
    "TermMeaning",
    "WorkedExample",
]
