FiercyZombi setup kit

Скопируй СОДЕРЖИМОЕ этого архива в корень https://github.com/MENDI213/FiercyZombi
(ветка main), сохранив существующие папки mods, resourcepacks и shaderpacks.
Новые файлы добавятся рядом, пустые config/tacz/defaultconfigs/kubejs/datapacks
будут созданы автоматически.

1. Проверь fiercy-pack.json: сейчас Minecraft 1.21.1, NeoForge 21.1.268, Java 21.
2. Commit + push.
3. GitHub -> Actions -> Build Fiercy manifest. Дождись зелёного workflow.
4. В корне появится fiercy-manifest.json.
5. После этого установку FiercyZombi можно запускать из раздела FiercyCity.

В GitHub Settings -> Actions -> General включи Read and write permissions для workflow,
если Actions не сможет закоммитить обновлённый manifest.

Большие файлы: до 90 MiB используются GitHub Raw, файлы 90 MiB–2 GiB
автоматически публикуются GitHub Actions как отдельные Release assets. Файл
свыше 2 GiB нужно разделить на несколько архивов.


Большие файлы больше 100 MiB:
- GitHub блокирует такие файлы в обычном Git.
- Установи Git LFS и настрой точечные шаблоны/пути командой git lfs track.
- См. GIT_LFS_GUIDE_RU.md.
- GitHub Actions получает реальные файлы через checkout lfs: true и публикует
  их как Release assets с именем SHA-256; launcher скачивает Release asset, не LFS pointer.
- На GitHub Free/Pro бесплатная квота Git LFS — 10 GiB хранения и 10 GiB
  скачивания за расчётный период; проверь актуальный расход и бюджет в Billing.
- GitHub Free/Pro ограничивает размер одного LFS-файла 2 GB; генератор оставляет
  небольшой запас и не принимает файлы от 2 000 000 000 байт.
