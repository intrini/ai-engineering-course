# Данные модуля 4

Папка data исключена из Git в исходном шаблоне курса. Перед запуском ветки скопируйте module_04/data из выданного преподавателем module_04.zip. В локальном архиве практик данные уже включены.

В активированном окружении Python 3.11 из module_04 выполните `python ingestion.py --embedded`, затем `python rag_assistant.py --embedded --case` и `python evaluate_rag.py --embedded`. Ключ GigaChat загружается из .env в корне проекта. Для перебора добавьте --sweep, для конфликта --conflict. Каждая оценка использует токены.
