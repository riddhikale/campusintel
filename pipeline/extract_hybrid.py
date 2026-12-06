from pipeline.extract_rules import canon_branch


def _key(r):
    return (canon_branch(r["branch"]), r["academic_year"], r["metric"])


def merge(llm_rows, rule_rows):
    """Keep every LLM row; add rule-based rows for items the LLM did not return."""
    seen = {_key(r) for r in llm_rows}
    return llm_rows + [r for r in rule_rows if _key(r) not in seen]