# Видео-подкаст, интервью, ток-шоу, сцена, селфи (урок 12)

Ролик выглядит как кусок подкаста, зритель принимает его за контент. Конспект урока: `../AI generation/ai-kreativ-challenge/urok-12/lesson.md`. Код: `podcast.py`, `podcast_request.py`, `podcast_assemble.py`, `presets/podcast.json`.

Живой образец 04.11.2026: `out-vif/podcast-l12/POD-7076ba019832/POD-7076ba019832-final.mp4`, 23 с, 60 кредитов.

## Весь путь

```powershell
python vif.py podcast capabilities
python vif.py podcast plan --brief docs/examples/podcast-brief.json --out out-vif/podcast
python vif.py podcast show --file out-vif/podcast/POD-<sha>/plan.json
python vif.py podcast lint --file out-vif/podcast/POD-<sha>/plan.json
python vif.py podcast frames --file out-vif/podcast/POD-<sha>/plan.json --batch-id BS-20261104-50 --reviewer max --evidence "слова Max" --names cam_A,cam_B
python factory.py gen --batch out/BS-20261104-50 --confirm-images 2
python vif.py podcast voices --file out-vif/podcast/POD-<sha>/plan.json --out out-vif/podcast
python vif.py podcast animatic --file plan.json --frames frames.json --voices voices.json --hook "Why the spam calls never stop" --cta "Start the free check" --out out-vif/podcast
python vif.py podcast script-approve --brief brief.json --reviewer max --evidence "слова Max"
python vif.py podcast assets --dest assets.json --frame cam_A=a.png --frame cam_B=b.png --origin "own:generated chatgpt_imagegen BS-…" --reviewer max --evidence "слова Max"
python vif.py podcast package --file plan.json --assets assets.json --out out-vif/podcast
python vif.py podcast package --file plan.json --assets assets.json --reviews reviews.json --out out-vif/podcast
python vif.py cost --batch out-vif/podcast/LESSON-<id>
python vif.py submit --batch out-vif/podcast/LESSON-<id> --confirm-credits N --note "слова Max"
python vif.py wait --batch out-vif/podcast/LESSON-<id>
python vif.py fetch --batch out-vif/podcast/LESSON-<id>
python vif.py podcast assemble --file plan.json --clips clips.json --hook "Why the spam calls never stop" --cta "Start the free check" --out out-vif/podcast
python vif.py podcast qa --file out-vif/podcast/POD-<sha>/assembly.json --plan plan.json
python vif.py podcast sheet --video final.mp4 --dest sheet.jpg
python vif.py podcast last-frame --clip clip.mp4 --dest last.png
```

## Как устроено

Бриф: `format` (`podcast`, `interview`, `talk_show`, `stage`, `selfie`), `setting`, `model`, `production`, `people`, `turns`. Пример — [podcast-brief.json](examples/podcast-brief.json).

**`production`:**
- `turns` (по умолчанию): одна реплика = один клип с крупного плана этого человека, камера стоит, режем при монтаже. Так выглядят настоящие нарезки, лицо держит первый кадр, платишь только за речь. Решение Claude 04.11 после живой пробы.
- `series` (как в уроке): в одном клипе несколько реплик и камер, следующий клип начинается с настоящего последнего кадра предыдущего (`podcast last-frame`).

**Реплики.** Утверждает Max (`script-approve`), до этого план в статусе `awaiting_script_approval` и платного запроса не будет. Проверяются линтером досье по ролям (`podcast lint`), запрещено выдавать актёра за эксперта или клиента: «I tried», звания, отзывы. Free только у реплики с ролью `cta`.

**Кадры.** По подписке, 0 кредитов: `plan.json → assets` содержит готовые промпты комнаты, общего плана и крупных планов. Человек смотрит кадры до денег (`podcast assets`).

**Модели и цены** (проверено 04.11.2026, 720p): Kling 3.0 — 2 кр./с; Seedance 2.0 — 4,5; Seedance 2.5 — 7; Intone — 9 (минимум 28, платный провод ещё не подключён: CLI не принимает `character_images` файлами). Kling 3.0 по умолчанию: речь на пробе распознана дословно, голос одного человека между клипами держится (A 121–129 Гц, B 188–190 Гц).

**Черновик без денег.** `podcast voices` + `podcast animatic`: кадры, голос Microsoft, плашка, субтитры. Видно ритм и вид до оплаты. Microsoft иногда отвечает `NoAudioReceived`, команда повторяет сама.

**Деньги.** `podcast package` пишет обычные планы `LESSON-*`, дальше `cost` и `submit --confirm-credits N` по «go» Max на сумму. Сначала 1–2 клипа на пробу, потом остальные. Запрос сверяется с планом перед отправкой: подмена текста, кадра, длительности отказывается (`podcast_request.validate_item`).

**Монтаж.** `podcast assemble` распознаёт речь каждого клипа, сверяет с утверждённой репликой, режет по последнему слову, ставит подписи с написанием из реплики. Расхождение речи — отказ с номером клипа. Созвучия бренда (`PerseProtect`) — `vif_qa.HOMOPHONES`. `--screen` заменяет картинку на репликах `cta`, звук остаётся.

**Проверка.** `podcast qa` читает подписи и плашку с кадров. Голос и губы слушает человек: машина это не подтверждает.

## HeyGen

Урок советует приложение HeyGen video-podcast-v2 (2 персонажа, сценарий, 16:9 и 9:16, 1 минута бесплатно). Claude не заводит аккаунты: это ручной путь Max.

## Тесты

`python -m unittest factory.tests.test_podcast factory.tests.test_podcast_request factory.tests.test_podcast_assemble`
