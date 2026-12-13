# Помощник смены ПромТеха

Один запуск обрабатывает один запрос мастера. Консоль показывает выбранные моделью шаги и расход токенов. Сменный лист содержит источники. Запись в учебный журнал требует отдельного подтверждения.

Используются оригинальные данные модуля 8. Программа работает локально, не подключается к оборудованию и не отправляет результаты преподавателю. Реальный ключ API не нужен.

## Быстрый старт

Для клонирования проекта из GitHub откройте PowerShell и выполните команды в папке, где ещё нет каталога promtech-final.

~~~powershell
git clone --branch final-project --single-branch https://github.com/intrini/ai-engineering-course.git promtech-final
Set-Location promtech-final
~~~

Если проект скачан архивом, откройте PowerShell в распакованной папке с файлом requirements.txt. Подробности архитектуры и сценарии защиты описаны в [записке к проекту](module_08/REPORT.md).

Нужен 64-разрядный Python 3.11 для Windows. При первом запуске установите зависимости и загрузите [веса Qwen2.5 1.5B](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) размером 1,12 ГБ. Скрипт проверяет контрольную сумму. Если в каталоге уже есть подготовленная .venv с моделью, переходите к запуску.

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install --only-binary llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu llama-cpp-python==0.3.2
.\.venv\Scripts\python.exe -m module_08.setup_model
~~~

Если py не находит интерпретатор, используйте полный путь к python.exe версии 3.11 для первой команды. Модель и окружение не входят в ZIP.

## Запуск

~~~powershell
.\.venv\Scripts\python.exe -m module_08.assistant --case H
~~~

В конце программа покажет факты и запросит отдельное «да» или «нет». Учебный процесс MCP запускается и завершается автоматически. Каждый результат сохраняется в отдельном каталоге outbox. Файлы shift.md и trace.json содержат сменный лист и трассу. При согласии сервер пишет ticket.json, при отказе хост сохраняет refusal.json.

Другие варианты запуска из той же папки

~~~powershell
.\.venv\Scripts\python.exe -m module_08.assistant --case A
.\.venv\Scripts\python.exe -m module_08.assistant --case F
.\.venv\Scripts\python.exe -m module_08.assistant --query "Какой срок устранения критичных неисправностей насосов по регламенту?"
~~~

Без аргументов программа ждёт ввод с клавиатуры. При отсутствии данных уточните один код из реестра. Демо предназначено для учебного компьютера без внешней системы учёта. Идентификаторы заявок локальные.

## Проверка и защита

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q module_08
.\.venv\Scripts\python.exe -m module_08.verify
~~~

В pytest планировщик заменён детерминированным выбором, а MCP и поиск работают реально. В verify участвует Qwen, программно подставляются только решения оператора для H и H-no. Повторный запуск создаёт новые пакеты в outbox.

[Записка](module_08/REPORT.md) · [Результаты A–H](module_08/examples/README.md) · [Сменный лист КМ-101](module_08/examples/H/shift.md) · [Трасса решения](module_08/examples/H/trace.json)
