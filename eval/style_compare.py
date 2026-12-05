"""Answer style check (Jiaqi, 2026-12-05): run a few everyday questions through the chat and print the answers.

    uv run python eval/style_compare.py [--kids]   # needs LLM_API_KEY; run on two commits to compare styles
"""
from css_voicebot.conversation import Conversation, respond

QUESTIONS = [
    ("en", "What do I need to know about Swiss health insurance?"),
    ("en", "What do I need to know about Swiss health insurance?"),   # same question again: wording should vary
    ("de", "Ich habe eine Rechnung von 800 Franken bekommen und bin echt gestresst, ich verstehe das alles nicht."),
    ("en", "I'm a student and just moved to Basel. What do I have to do about health insurance?"),
    ("de", "Meine Franchise ist 2500, ich hatte einen Unfall und jetzt kommt eine Rechnung über 4000 Franken. Was zahle ich?"),
    ("fr", "Je ne comprends rien à ma facture, c'est trop compliqué sur l'appli."),
]

if __name__ == "__main__":
    import sys
    kids = "--kids" in sys.argv   # kid mode: simpler, playful wording
    for lang, q in QUESTIONS:
        a = respond(Conversation(kids=kids), q, ui_lang=lang)
        print(f"\n## [{lang}] {q}\n({a.intent}, {len(a.text.split())} words)\n{a.text}")
