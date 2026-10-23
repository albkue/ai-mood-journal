# Senior Engineer - platform-redesign (Phase 0 approach)
- 0.1 WIP: review diff for bugs/security, commit on branch; push/merge only with user go-ahead.
- 0.2 Delete SimpleCache and every invalidate_cache call; regression test: two users, equal entry counts, different moods -> different insights.
- 0.3 `app/core/config.py` Settings; auth.py, database.py, main.py read it; validator rejects default or < 32-char secret when ENV=prod.
- 0.4 topic_modeler factory: `llm` only when ALLOW_EXTERNAL_LLM is true, else warn and use gensim.
- 0.5 New secret via `secrets.token_urlsafe(48)`, set in Coolify env by/with the user.
