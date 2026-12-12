import json
from functools import lru_cache

from module_08.setup_model import MODEL


@lru_cache(maxsize=1)
def engine():
    from llama_cpp import Llama

    if not MODEL.is_file():
        raise FileNotFoundError("Выполните python -m module_08.setup_model")
    return Llama(
        model_path=str(MODEL),
        n_ctx=4096,
        n_threads=6,
        n_threads_batch=6,
        seed=42,
        verbose=False,
    )


def plan(query, facts, options):
    from llama_cpp import LlamaGrammar

    grammar = LlamaGrammar.from_string(
        "root ::= " + " | ".join(json.dumps(x) for x in options), verbose=False
    )
    prompt = (
        "Задача: "
        + query
        + "\nФакты: "
        + json.dumps(facts, ensure_ascii=False)
        + "\nДопустимые шаги: "
        + ", ".join(options)
    )
    reply = engine().create_chat_completion(
        messages=[
            {
                "role": "system",
                "content": "Ты диспетчер. Выбери один следующий шаг с учётом уже полученных фактов. status — оперативный учёт, documents — карточка и инциденты, rules — регламент, finish — закончить сбор сведений. Верни имя действия.",
            },
            {"role": "user", "content": prompt},
        ],
        grammar=grammar,
        temperature=0,
        max_tokens=12,
    )
    return reply["choices"][0]["message"]["content"].strip(), reply["usage"][
        "total_tokens"
    ]
