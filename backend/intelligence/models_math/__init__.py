"""Pure, deterministic math for Learning Intelligence.

No Django, no database, no LLM calls: every function here is a plain computation that
can be unit-tested and replayed. Each module carries a MODEL_VERSION that is stored next
to every value it produces (docs/intelligence/UNIFIED_SPECIFICATION.md §6).
"""
