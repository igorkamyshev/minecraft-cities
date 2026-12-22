# Белград в Minecraft Bedrock, 1:1

Карта реального Белграда для Minecraft Bedrock (айфон, `.mcworld`). Один блок равен одному метру.
Основа: [Arnis 3.6.0](https://github.com/louis-e/arnis), который собирает мир из OpenStreetMap и данных о рельефе.

Проект начинался с Иркутска, его пилот тоже собирается: область `irkutsk-pilot`.

## Сборка

1. Положить `arnis-mac-universal` из [релиза v3.6.0](https://github.com/louis-e/arnis/releases/tag/v3.6.0) в `bin/`. Контрольную сумму проверяет `scripts/check-arnis.sh`.
2. Скачать данные: `scripts/build.sh belgrade-pilot prewarm`
3. Собрать мир из кэша: `scripts/build.sh belgrade-pilot`
4. Проверить мир: `uv run tools/verify.py belgrade-pilot`. Посмотреть на кусок мира без игры: `uv run tools/render.py`.

Результат: `out/belgrade-pilot/belgrade-pilot.mcworld`. Области описаны в `areas/*.env`.

`bin/`, `cache/`, `out/` и `.mcworld` в репозиторий не попадают.

## Пилоты

- [Белград](docs/belgrade-pilot.md): Трг републике, Кнез Михаилова, Калемегдан
- [Иркутск](docs/irkutsk-pilot.md): сквер Кирова, Нижняя набережная

## Данные и лицензии

Картографические данные © участники [OpenStreetMap](https://www.openstreetmap.org/copyright), лицензия ODbL. Arnis распространяется по Apache-2.0.
