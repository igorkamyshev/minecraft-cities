# Иркутск в Minecraft Bedrock, 1:1

Карта реального Иркутска для Minecraft Bedrock (айфон, `.mcworld`). Один блок равен одному метру.
Основа: [Arnis 3.6.0](https://github.com/louis-e/arnis), который собирает мир из OpenStreetMap и данных о рельефе.

## Сборка

1. Положить `arnis-mac-universal` из [релиза v3.6.0](https://github.com/louis-e/arnis/releases/tag/v3.6.0) в `bin/`. Контрольную сумму проверяет `scripts/check-arnis.sh`.
2. Скачать данные в `cache/`: `scripts/build.sh pilot prewarm`
3. Собрать мир из кэша: `scripts/build.sh pilot`
4. Проверить мир: `uv run tools/verify.py pilot`. Посмотреть на кусок мира без игры: `uv run tools/render.py`.

Результат: `out/pilot/irkutsk-pilot.mcworld`. Границы областей лежат в `areas/*.env`.

`bin/`, `cache/`, `out/` и `.mcworld` в репозиторий не попадают.

## Этапы

1. Пилот, около 1 км²: сквер Кирова, Спасская церковь, Богоявленский собор, Нижняя набережная. Собран, [результаты проверки](docs/stage-1.md).
2. Знаковые здания с настоящими помещениями, каждое отдельным скриптом.
3. Весь центр, около 12 км².
4. Весь город, около 300 км².

## Данные и лицензии

Картографические данные © участники [OpenStreetMap](https://www.openstreetmap.org/copyright), лицензия ODbL. Arnis распространяется по Apache-2.0.
