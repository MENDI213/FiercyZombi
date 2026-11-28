# Git LFS для больших файлов FiercyZombi

GitHub блокирует отдельные файлы больше 100 MiB в обычном Git. Если TACZ-пак,
ресурспак или другой файл больше этого размера, его нужно хранить через Git LFS.
Не нужно переводить в LFS весь каталог `mods/` без необходимости: отслеживай
только большие файлы или типы архивов, которые действительно могут превышать лимит.

## Установка Git LFS

В Windows установи Git LFS с официального сайта: https://git-lfs.com/ . Затем в
терминале внутри локального репозитория выполни:

```powershell
git lfs install
```

## Примеры для больших архивов TaCZ

Если все архивы в `tacz/` должны храниться через LFS:

```powershell
git lfs track "tacz/**/*.zip"
git lfs track "tacz/**/*.7z"
git lfs track "tacz/**/*.rar"
```

Для одного большого файла (например, JAR или конкретного архива) лучше добавить
только его точный путь:

```powershell
git lfs track "mods/имя-большого-мода.jar"
```

Для больших ZIP в ресурс-паках или шейдерах:

```powershell
git lfs track "resourcepacks/**/*.zip"
git lfs track "shaderpacks/**/*.zip"
```

Команды обновят `.gitattributes`. Сохрани существующие правила в `.gitattributes` —
не заменяй файл целиком. После этого добавь `.gitattributes` в commit вместе с
файлами.

## Что делает GitHub Actions

Workflow настроен с `actions/checkout` и `lfs: true`, поэтому получает настоящие
бинарные файлы, а не LFS pointer-файлы. Все LFS-файлы публикуются как Release assets
с именем `<sha256>.bin`, даже если они меньше 90 MiB. Лаунчер скачивает такой asset
и проверяет размер и SHA-256. Это не заставляет игроков расходовать Git LFS
bandwidth при установке сборки.

Не коммить LFS pointer вручную и не выключай LFS download в workflow.
Если скрипт сообщает `выглядит как Git LFS pointer`, проверь, что объект загружен
в Git LFS и checkout workflow использует `lfs: true`.

## Квоты GitHub

Для GitHub Free и Pro сейчас указано по 10 GiB бесплатного LFS-хранилища и
10 GiB скачивания за расчётный период. Превышение квоты может блокировать LFS,
если у аккаунта не настроен оплачиваемый бюджет. Перед добавлением нескольких
гигабайт TACZ-архивов проверь Billing → Usage. Источник: GitHub Docs —
https://docs.github.com/en/billing/concepts/product-billing/git-lfs

GitHub Free/Pro ограничивает размер одного LFS-файла 2 GiB. Файлы большего размера
необходимо делить на несколько архивов. Источник: GitHub Docs —
https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage
