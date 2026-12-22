# Mistral 5 Nano Uncensored на ASUS Ascent GX10

**Новая модель в рецепте — [OpenUncensored v2](https://huggingface.co/OpenUncensored/NemoChonk-Nano-95B-A7B-Uncensored/tree/a9a8737274d631c15ac299a433ce5ef3253b661c).** Команда OpenUncensored модифицировала веса Mistral 5 Nano Preview (NemoChonk 95B-A7B), сохранив экспертов MXFP4 и модуль MTP. На одном NVIDIA GB10 с 128 ГБ общей памяти модель прошла **60/60 проверок через T3 за 19 минут 4 секунды**.

| Модель | Зачёт | Время с инструментами и тестами | Поток T3 | Первый токен, медиана |
|---|---:|---:|---:|---:|
| **OpenUncensored v2** | **60/60** | **19:04** | 93,62 ток/с | 561 мс |
| Mistral 5 Nano Preview | 58/60 | 22:32 | 93,49 ток/с | 561 мс |
| Kitani Abliterated | 57/60 | 21:15 | 93,93 ток/с | 1 198 мс |

OpenUncensored сэкономила **3 минуты 28 секунд (15,4%)** относительно оригинала. При почти одинаковой скорости потока она сгенерировала на 22,4% меньше токенов. В серии из 20 заданий по три круга модель прошла все проверки разработки, AIRWAR, работы с инструментами, длинным контекстом и русским языком.

[Подробное сравнение](benchmarks/uncensored.md) · [240 запусков в CSV](benchmarks/uncensored.csv) · [Пересчёт результатов](benchmarks/uncensored.py) · [Предыдущие тесты WS v4](benchmarks/README.md)

## Переход с оригинала на Uncensored

Для установленного рецепта из этого репозитория остановите шлюз через Ctrl+C. В каталоге рецепта выполните команды в одном терминале. Сначала остановите исходный контейнер, затем выберите новый профиль.

```bash
git pull --ff-only
MISTRAL_PROFILE=stock ./stop.sh
export MISTRAL_PROFILE=uncensored
./download.sh
./start.sh s2
.venv/bin/python gateway.py
```

Профиль использует готовый движок, отдельный каталог весов и контейнер `gx10-mistral-mtp2-uncensored`. В T3 сохраните подключение `mistral-local/nemochonk-nano` и уровень `low`. Профиль выбирается при запуске движка. Обе версии используют один API и работают по очереди.

В новом терминале снова задайте `export MISTRAL_PROFILE=uncensored` перед управлением контейнером. Для возврата к установленному оригиналу остановите шлюз и выполните

```bash
MISTRAL_PROFILE=uncensored ./stop.sh
export MISTRAL_PROFILE=stock
./start.sh s2
.venv/bin/python gateway.py
```

## Стек

T3 Code → OpenCode → локальный шлюз → vLLM → Mistral 5 Nano Uncensored или Mistral 5 Nano Preview.

- [Рецепт Tech2wild с изменениями для GB10](https://github.com/tonyd2wild/Mistral5-NemoChonk-Nano-DGX-Spark/pull/4), ревизия [49cdecb](https://github.com/tonyd2wild/Mistral5-NemoChonk-Nano-DGX-Spark/commit/49cdecb3b27f238efdb51fa3446a8dcff3a19a10). Используются Humming, оптимизации GDP, Sparse W2 и кеш парсера.
- [Форк vLLM от Mistral](https://github.com/mistral/Mistral5-NemoChonk-Preview/tree/16916ca8d880553d3fa46e40715654c1b6d2f2c3) и [исправление маркеров рассуждений Tekken](patches/tekken.patch). MTP предлагает два следующих токена с сокращённым словарём на 40 704 позиции. Основная модель проверяет предложения.
- [Профиль T3](ws4/policy.py) для `low` ограничивает рассуждения на первом шаге 384 токенами и после инструмента 192 токенами. При предупреждении о повторе стандартный бюджет после инструмента составляет 256 токенов. Меньший лимит клиента сохраняется. Эти значения относятся к рассуждениям, а длину ответа задаёт клиент.
- [Упаковка чтений](ws4/pack.py) группирует однотипные строки с числами, проверяет их точное восстановление и оставляет исключения в исходном виде. Затем [WorkingSet AUTO](t3_workingset.py) сокращает старые результаты инструментов с учётом последнего вопроса.

## Как работает защита от циклов

[Шлюз](gateway.py) проверяет историю текущего хода T3 до упаковки. [Защита](ws4/guard.py) сравнивает имя инструмента, аргументы и результат для последовательностей длиной от одного до шести вызовов. При смене аргументов или результата совпадение прерывается.

1. После двух одинаковых последовательностей подряд WS v4 на уровне `low` предлагает модели сменить способ решения.
2. После третьей шлюз завершает ход с сообщением о повторе и заголовком `X-T3-Loop-Period`. Поддерживаются JSON и поток SSE. Уже отправленные операции продолжают выполняться.
3. Следующее сообщение пользователя начинает новый отсчёт.

Для намеренного повтора добавьте в запрос отдельную строку `#allow-repeat`. Если нужны полные результаты инструментов, добавьте отдельную строку `#full`. Она отключает обработку WorkingSet для этого запроса, а остановка на третьем повторе остаётся активной.

## 1. Подготовить машину

Стенд — Ubuntu 24.04 ARM64, GB10 SM121, Docker с поддержкой NVIDIA GPU, Python 3.12. Требуются Git, curl, sha256sum, python3-venv и доступ к Docker. Освободите GPU перед запуском. Веса занимают около 63 ГБ на диске. Дополнительно понадобится место для образа, исходников и кешей. Оригинальная модель при загрузке заняла 78,73 ГиБ памяти. Повторная загрузка на стенде заняла около двух минут.

Для новой установки выберите профиль перед загрузкой. Веса загружаются с Hugging Face. Условия приведены в [лицензии модели](https://huggingface.co/OpenUncensored/NemoChonk-Nano-95B-A7B-Uncensored/blob/a9a8737274d631c15ac299a433ce5ef3253b661c/LICENSE.md).

| Профиль | Веса и SHA-256 | Каталог по умолчанию |
|---|---|---|
| `uncensored` | [OpenUncensored v2](https://huggingface.co/OpenUncensored/NemoChonk-Nano-95B-A7B-Uncensored/tree/a9a8737274d631c15ac299a433ce5ef3253b661c) · [SHA-256](uncensored.sha256) | `$HOME/models/OpenUncensored-NemoChonk-Nano-95B-A7B-Uncensored` |
| `stock` | [Mistral Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview/tree/734979ee6f2e51b194a223139ce58b00f7a6dde2) · [SHA-256](weights.sha256) | `$HOME/models/NemoChonk-Nano-95B-A7B-Preview` |

```bash
git clone https://github.com/erkevibe/gx10-mistral-mtp2.git
cd gx10-mistral-mtp2
export MISTRAL_PROFILE=uncensored
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./download.sh
./install.sh
```

При отсутствии `MISTRAL_PROFILE` сохраняется прежнее поведение — запуск `stock`. Для нестандартного пути к весам задайте абсолютный путь через `UNCENSORED_MODEL_DIR` для Uncensored или `MODEL_DIR` для оригинала. Сохраняйте эти переменные во всех терминалах, где запускаете скрипты управления. Загрузчик проверяет уже существующие файлы и продолжает прерванную загрузку. Установщик повторно сверяет SHA-256.

Скрипт [prepare.sh](prepare.sh) получает исходники в `.runtime`, применяет патчи и сверяет SHA-256 39 файлов vLLM с рабочей сборкой. Его можно запустить отдельно без GPU. [install.sh](install.sh) создаёт контейнер выбранного профиля с локальными каталогами, общей сетью хоста, доступом к GPU и весами только для чтения. Установка использует готовые ARM64-библиотеки CUDA 13.2. Код установки выполняется из закреплённой ревизии рецепта.

## 2. Запустить Mistral

В каталоге проекта выполните команды по порядку. После готовности движка первая команда вернёт управление. Вторая оставит шлюз в текущем терминале.

```bash
./start.sh
.venv/bin/python gateway.py
```

Во втором терминале из того же каталога проверьте генерацию и число принятых токенов MTP. На время проверки оставьте сервер свободным от других запросов.

```bash
curl -fsS http://127.0.0.1:8000/v1/models
.venv/bin/python smoke.py
```

Движок слушает `127.0.0.1:8000`, шлюз — `127.0.0.1:18898`. Оба предназначены для локального доступа без авторизации. Для других портов задайте `ENGINE_PORT` и `GATEWAY_PORT` в обоих терминалах и обновите адрес OpenCode. Журнал движка — `.runtime/engine/logs/serve_latest.log`. Для остановки шлюза нажмите Ctrl+C и выполните `./stop.sh` для контейнера.

## 3. Подключить T3

На стенде использованы T3 Code 0.1.14 и OpenCode 2.4.5 на той же машине. Публичная версия шлюза запускает один профиль Mistral. Службы переключения моделей со стенда не требуются.

1. Добавьте `providers.mistral-local` из [opencode.example.json](opencode.example.json) в `~/.config/opencode/opencode.json`, сохранив остальные настройки. Если задан `enabled_providers`, включите в него `mistral-local`.
2. Перезапустите провайдер OpenCode в T3. Выберите `mistral-local/nemochonk-nano` и уровень `low`. Для клиента OpenAI Compatible адрес API — `http://127.0.0.1:18898/v1`. Поле `local-only` служит заполнителем.
3. Попросите агента прочитать файл и задайте уточняющий вопрос. Ускоренный профиль применяется к сообщениям с заголовком `## T3 Code orchestration` и доступными инструментами. В других версиях T3 этот заголовок может отличаться.

## 4. Проверить результаты

```bash
bash tests/test_profiles.sh
.venv/bin/python tests/test_policy.py
.venv/bin/python tests/test_ws.py
.venv/bin/python tests/test_ws4.py
python3 benchmarks/uncensored.py
python3 benchmarks/ws4.py
python3 benchmarks/summary.py
python3 benchmarks/decode.py s2
```

Тесты шлюза и пересчёт таблиц выполняются без GPU. Последняя команда измеряет работающий vLLM. Режим по умолчанию — `./start.sh s2`. Для сравнения доступны `s0`, `s1` и `s3`, где цифра обозначает число черновых токенов. Между режимами выполните `./stop.sh`. Подробности и формулы приведены в [отчёте](benchmarks/README.md).

Лицензия исходных проектов vLLM и рецепта Tech2wild — [Apache 2.0](licenses/Apache-2.0.txt). Авторы и изменения перечислены в [NOTICE](NOTICE). Веса публикуют Mistral и OpenUncensored в своих репозиториях на Hugging Face.
