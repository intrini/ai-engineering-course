"""Индекс строится по записям оригинальных JSON с сохранением ссылок."""

import json
import re
from functools import lru_cache
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer

ROOT = Path(__file__).parent / "data"


class Index:
    def __init__(self, root=ROOT):
        self.rows = []
        for path in sorted((root / "corpus").glob("*.json")):
            doc = json.loads(path.read_text(encoding="utf-8"))
            for entry in doc["records"]:
                self.rows.append(
                    {
                        "id": doc["doc_id"],
                        "title": doc["title"],
                        "date": doc["date"],
                        "section": entry["section"],
                        "codes": doc["equipment"],
                        "body": entry["text"],
                    }
                )
        self.encoder = TfidfVectorizer(
            analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True
        )
        self.index = self.encoder.fit_transform(
            [r["title"] + " " + r["body"] for r in self.rows]
        )

    def search(self, topic, code="", kind="REGL"):
        scores = (self.index @ self.encoder.transform([topic]).T).toarray().ravel()
        matches = []
        for i in scores.argsort()[::-1]:
            row = self.rows[i]
            if not row["id"].startswith(kind + "-"):
                continue
            if kind != "REGL" and code not in row["codes"]:
                continue
            if kind == "REGL":
                if scores[i] < 0.16 or not re.match(r"\d+\.\d+\s", row["section"]):
                    continue
                if "останов" in row["section"].casefold():
                    continue
            section = row["section"].split(" ")[0] if kind == "REGL" else ""
            body = row["body"]
            if kind == "CARD":
                body = next(
                    (t for t in body.splitlines() if t.startswith("Статус:")), ""
                )
            elif kind == "INC":
                body = " ".join(
                    line
                    for line in body.splitlines()
                    if line.startswith(("Дата:", "Описание:", "Устранение:"))
                )
            else:
                lines = [
                    line.strip(" -#*") for line in body.splitlines() if line.strip()
                ]
                body = (
                    " ".join(
                        line
                        for line in lines
                        if re.search(r"срок|в течение|минут|рабочего дня", line, re.I)
                    )
                    or lines[0]
                )
            if body:
                matches.append(
                    {
                        "source": row["id"],
                        "section": section,
                        "date": row["date"],
                        "text": body,
                        "score": round(float(scores[i]), 3),
                    }
                )
            if len(matches) == 1:
                break
        return matches


@lru_cache(maxsize=1)
def index():
    return Index()


def documents(code):
    return {
        "card": index().search("Карточка оборудования статус " + code, code, "CARD"),
        "history": index().search("Запись журнала инцидентов " + code, code, "INC"),
    }


def rules(query, code):
    if re.search(r"насос", query, re.I) or code == "НМ-205":
        topic = "Срок устранения критичных неисправностей насосного оборудования"
    elif re.search("инцидент|сообщ|зафикс|отклонен", query, re.I):
        topic = "Сообщение об инциденте. В течение какого времени должно поступить сообщение"
    else:
        return []
    return index().search(topic)
