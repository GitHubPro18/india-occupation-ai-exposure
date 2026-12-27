# Indian occupations in ESCO and O*NET, with AI exposure

Maps six occupations from India's NCO 2015 to ESCO v1.2.1 and O*NET-SOC codes,
and reports two published measures of AI exposure for each.

- `memo.md`: results, judgement calls and limits
- `india_skills_ai.py`: reads titles and scores from the sources and prints them
- `test_india_skills_ai.py`: offline tests

## Run

Needs Python 3.9 or later and curl. No third-party packages.

```
python india_skills_ai.py
python -m unittest test_india_skills_ai
```

The mappings and confidence values are judgements, not computed results.

## AI use

Claude (Claude Code) looked up the codes, wrote the code and tests, and drafted
the memo.
