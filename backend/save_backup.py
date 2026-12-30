"""Saves the AI's reading of our sample notices, for when both AIs are at their limit.

    python save_backup.py

Run it again after changing the prompt in reader.py or a notice in samples/. It needs the AI keys.
Then check the values it prints before you commit samples/backup_answers.json.
"""

import json

import try_reader  # noqa: F401  (loads backend/.env)

import ai
import reader
import store


def main() -> None:
    saved = {}
    for path in sorted(store.SAMPLES.glob("notice_v*.pdf")):
        notice = reader.read_pdf(path.read_bytes())
        prompt = reader.make_prompt(notice)
        answer = ai.ask_json(prompt, use_cache=False, needs="fields")
        saved[ai.question_key(prompt)] = {key: value for key, value in answer.items() if key != "_provider"}
        print(path.name, f"({answer['_provider']})")
        for field, detail in answer["fields"].items():
            print(f"  {field}: {detail and detail.get('value')}")
    ai.BACKUP.write_text(json.dumps(saved, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
