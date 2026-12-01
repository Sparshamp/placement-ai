"""
experiments/selectors/_common.py
-----------------------------------
Small helpers shared by every mastery-aware selector.

PERFORMANCE NOTE (read before touching this file): pick_question_with_fallback
used to re-filter the question_pool DataFrame with pandas boolean masks on
EVERY call. Profiled at real scale (269 concepts, 1,385 questions,
Engineering Mathematics category): this cost ~1.66ms/call and accounted for
~84% of a full select() call's total time -- by far the dominant cost in
the whole selection pipeline, well above the DAG-scanning operations. See
the review in the conversation this was fixed in for the full profiling
breakdown.

Fix: build a QuestionIndex ONCE per (question_pool, practice_category) --
plain dict lookups by concept_id and (concept_id, difficulty) -- and reuse
it across every select() call in that run. The exact same 3-stage fallback
semantics are preserved (concept+difficulty -> concept, any difficulty ->
any unseen question in category), and candidate selection is still uniform
random among the currently-eligible set.

ONE CAVEAT: candidate selection now uses Python's `random.choice` instead
of pandas' `.sample()`, which draws from numpy's RNG. Both are uniform
random, so the STATISTICAL behavior is identical, but the two draw from
different RNG streams -- a fixed seed will NOT reproduce byte-for-byte the
same sequence of picks as the old pandas-based version. Verify equivalence
via aggregate metrics over many students (e.g. mean roc_auc/brier across
500+ simulated students, both versions), not via a literal step-by-step
trace diff. See the review discussion for the full verification protocol.
"""
"""

import random
from collections import defaultdict
from typing import Optional, Set, Dict, List, Tuple

import pandas as pd

# Cache keyed by (id(question_pool_dataframe), practice_category). Keying on
# object identity is intentional and safe for this offline, single-process,
# single-threaded research harness: each experiment run builds its
# question_pool DataFrame once (in experiments/data.py) and reuses the same
# object for the whole run, so id() is stable for the run's lifetime. This
# is NOT safe to reuse as-is in a long-lived multi-process server (object
# ids can be reused after garbage collection) -- if this code is ever
# ported into the live API, build the index explicitly once per session
# and pass it through instead of relying on id()-based memoization.
_INDEX_CACHE: Dict[Tuple[int, str], "QuestionIndex"] = {}


class QuestionIndex:
    '''O(1)-average lookup structure for one (question_pool, practice_category)
    pair, built once and reused for every question selection in a run.'''

    __slots__ = ("by_concept_difficulty", "by_concept", "all_ids", "rows")

    def __init__(self, category_pool: pd.DataFrame):
        self.by_concept_difficulty: Dict[Tuple[str, str], List[str]] = defaultdict(list)
        self.by_concept: Dict[str, List[str]] = defaultdict(list)
        self.all_ids: List[str] = []
        self.rows: Dict[str, pd.Series] = {}

        for _, row in category_pool.iterrows():
            qid = str(row["question_id"])
            self.rows[qid] = row
            self.all_ids.append(qid)
            concept_id = row.get("concept_id")
            difficulty = row.get("difficulty")
            if concept_id is not None:
                self.by_concept[concept_id].append(qid)
                if difficulty is not None:
                    self.by_concept_difficulty[(concept_id, difficulty)].append(qid)

    def pick(self, concept_id: str, difficulty: Optional[str], exclude_ids: Set[str]) -> Optional[pd.Series]:
        '''awaitSame 3-stage cascade as the original pandas-filtering version:
        1. exact concept + difficulty match
        2. exact concept, any difficulty
        3. any not-yet-seen question in the practice_category at all
        '''
        if difficulty:
            candidates = [q for q in self.by_concept_difficulty.get((concept_id, difficulty), ()) if q not in exclude_ids]
            if candidates:
                return self.rows[random.choice(candidates)]

        candidates = [q for q in self.by_concept.get(concept_id, ()) if q not in exclude_ids]
        if candidates:
            return self.rows[random.choice(candidates)]

        candidates = [q for q in self.all_ids if q not in exclude_ids]
        if not candidates:
            return None
        return self.rows[random.choice(candidates)]


def _get_or_build_index(question_pool: pd.DataFrame, practice_category: str) -> QuestionIndex:
    key = (id(question_pool), practice_category)
    index = _INDEX_CACHE.get(key)
    if index is None:
        category_pool = question_pool[question_pool["practice_category"] == practice_category]
        index = QuestionIndex(category_pool)
        _INDEX_CACHE[key] = index
    return index


def clear_question_index_cache():
    '''Call between independent experiment runs if you ever reuse the same
    DataFrame object across runs with different data (not needed in the
    normal scripts/run_experiments.py flow, where a fresh DataFrame is
    loaded per invocation) -- included so tests can reset cleanly.'''
    _INDEX_CACHE.clear()


def pick_question_with_fallback(
    question_pool: pd.DataFrame,
    concept_id: str,
    practice_category: str,
    difficulty: Optional[str],
    exclude_ids: Set[str],
) -> Optional[pd.Series]:
    '''Same public signature and behavior as before -- callers (mastery_based.py,
    rule_based.py) need no changes. Internally now backed by QuestionIndex.'''
    index = _get_or_build_index(question_pool, practice_category)
    return index.pick(concept_id, difficulty, exclude_ids)and
"""
"""
experiments/selectors/_common.py
-----------------------------------
Small helpers shared by every mastery-aware selector.

PERFORMANCE NOTE (read before touching this file): pick_question_with_fallback
used to re-filter the question_pool DataFrame with pandas boolean masks on
EVERY call. Profiled at real scale (269 concepts, 1,385 questions,
Engineering Mathematics category): this cost ~1.66ms/call and accounted for
~84% of a full select() call's total time -- by far the dominant cost in
the whole selection pipeline, well above the DAG-scanning operations. See
the review in the conversation this was fixed in for the full profiling
breakdown.

Fix: build a QuestionIndex ONCE per (question_pool, practice_category) --
plain dict lookups by concept_id and (concept_id, difficulty) -- and reuse
it across every select() call in that run. The exact same 3-stage fallback
semantics are preserved (concept+difficulty -> concept, any difficulty ->
any unseen question in category), and candidate selection is still uniform
random among the currently-eligible set.

ONE CAVEAT: candidate selection now uses Python's `random.choice` instead
of pandas' `.sample()`, which draws from numpy's RNG. Both are uniform
random, so the STATISTICAL behavior is identical, but the two draw from
different RNG streams -- a fixed seed will NOT reproduce byte-for-byte the
same sequence of picks as the old pandas-based version. Verify equivalence
via aggregate metrics over many students (e.g. mean roc_auc/brier across
500+ simulated students, both versions), not via a literal step-by-step
trace diff. See the review discussion for the full verification protocol.
"""

import random
from collections import defaultdict
from typing import Optional, Set, Dict, List, Tuple

import pandas as pd

# Cache keyed by (id(question_pool_dataframe), practice_category). Keying on
# object identity is intentional and safe for this offline, single-process,
# single-threaded research harness: each experiment run builds its
# question_pool DataFrame once (in experiments/data.py) and reuses the same
# object for the whole run, so id() is stable for the run's lifetime. This
# is NOT safe to reuse as-is in a long-lived multi-process server (object
# ids can be reused after garbage collection) -- if this code is ever
# ported into the live API, build the index explicitly once per session
# and pass it through instead of relying on id()-based memoization.
_INDEX_CACHE: Dict[Tuple[int, str], "QuestionIndex"] = {}


class QuestionIndex:
    """O(1)-average lookup structure for one (question_pool, practice_category)
    pair, built once and reused for every question selection in a run."""

    __slots__ = ("by_concept_difficulty", "by_concept", "all_ids", "rows")

    def __init__(self, category_pool: pd.DataFrame):
        self.by_concept_difficulty: Dict[Tuple[str, str], List[str]] = defaultdict(list)
        self.by_concept: Dict[str, List[str]] = defaultdict(list)
        self.all_ids: List[str] = []
        self.rows: Dict[str, pd.Series] = {}

        for _, row in category_pool.iterrows():
            qid = str(row["question_id"])
            self.rows[qid] = row
            self.all_ids.append(qid)
            concept_id = row.get("concept_id")
            difficulty = row.get("difficulty")
            if concept_id is not None:
                self.by_concept[concept_id].append(qid)
                if difficulty is not None:
                    self.by_concept_difficulty[(concept_id, difficulty)].append(qid)

    def has_unseen(self, concept_id: str, exclude_ids: Set[str]) -> bool:
        """True if at least one not-yet-seen question exists for this
        concept specifically (ignores difficulty and ignores the stage-3
        any-question-in-category fallback). Used by focus-mode selectors
        to decide "has this concept run out of material" BEFORE calling
        pick(), since pick()'s own fallback would otherwise silently hand
        back a question from a totally different concept and mask the
        fact that the focus concept is exhausted."""
        return any(q not in exclude_ids for q in self.by_concept.get(concept_id, ()))

    def pick(self, concept_id: str, difficulty: Optional[str], exclude_ids: Set[str]) -> Optional[pd.Series]:
        """Same 3-stage cascade as the original pandas-filtering version:
        1. exact concept + difficulty match
        2. exact concept, any difficulty
        3. any not-yet-seen question in the practice_category at all
        """
        if difficulty:
            candidates = [q for q in self.by_concept_difficulty.get((concept_id, difficulty), ()) if q not in exclude_ids]
            if candidates:
                return self.rows[random.choice(candidates)]

        candidates = [q for q in self.by_concept.get(concept_id, ()) if q not in exclude_ids]
        if candidates:
            return self.rows[random.choice(candidates)]

        candidates = [q for q in self.all_ids if q not in exclude_ids]
        if not candidates:
            return None
        return self.rows[random.choice(candidates)]


def _get_or_build_index(question_pool: pd.DataFrame, practice_category: str) -> QuestionIndex:
    key = (id(question_pool), practice_category)
    index = _INDEX_CACHE.get(key)
    if index is None:
        category_pool = question_pool[question_pool["practice_category"] == practice_category]
        index = QuestionIndex(category_pool)
        _INDEX_CACHE[key] = index
    return index


def clear_question_index_cache():
    """Call between independent experiment runs if you ever reuse the same
    DataFrame object across runs with different data (not needed in the
    normal scripts/run_experiments.py flow, where a fresh DataFrame is
    loaded per invocation) -- included so tests can reset cleanly."""
    _INDEX_CACHE.clear()


def pick_question_with_fallback(
    question_pool: pd.DataFrame,
    concept_id: str,
    practice_category: str,
    difficulty: Optional[str],
    exclude_ids: Set[str],
) -> Optional[pd.Series]:
    """Same public signature and behavior as before -- callers (mastery_based.py,
    rule_based.py) need no changes. Internally now backed by QuestionIndex."""
    index = _get_or_build_index(question_pool, practice_category)
    return index.pick(concept_id, difficulty, exclude_ids)


def has_unseen_question(
    question_pool: pd.DataFrame,
    practice_category: str,
    concept_id: str,
    exclude_ids: Set[str],
) -> bool:
    """Concept-specific "is there anything left to ask here" check -- see
    QuestionIndex.has_unseen. Used by focus-mode selectors only."""
    index = _get_or_build_index(question_pool, practice_category)
    return index.has_unseen(concept_id, exclude_ids)
