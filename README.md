# Города в Minecraft Bedrock, 1:1

Карты реальных городов для Minecraft Bedrock (айфон, `.mcworld`). Один блок равен одному метру.
Основа: [Arnis 3.6.0](https://github.com/louis-e/arnis), который собирает мир из OpenStreetMap и данных о рельефе.

## Города

| Область | Что внутри | Размер мира |
| --- | --- | --- |
| [`belgrade-pilot`](docs/belgrade-pilot.md) | Трг републике, Кнез Михаилова, Калемегдан | 11,6 МБ |
| [`irkutsk-pilot`](docs/irkutsk-pilot.md) | Сквер Кирова, Нижняя набережная | 5,9 МБ |

## Сборка

1. Положить `arnis-mac-universal` из [релиза v3.6.0](https://github.com/louis-e/arnis/releases/tag/v3.6.0) в `bin/`. Контрольную сумму проверяет `scripts/check-arnis.sh`.
2. Скачать данные: `scripts/build.sh belgrade-pilot prewarm`
3. Собрать мир из кэша: `scripts/build.sh belgrade-pilot`
4. Проверить мир: `uv run tools/verify.py belgrade-pilot`. Посмотреть на кусок мира без игры: `uv run tools/render.py`.

Результат: `out/<область>/<область>.mcworld`. Папки `bin/`, `cache/`, `out/` и файлы `.mcworld` в репозиторий не попадают.

## Новый город

Скопировать файл из `areas/` под новым именем и поменять в нём границы, точку появления, имя мира и ориентиры для проверки. Дальше те же шаги сборки.

## Данные и лицензии

Картографические данные © участники [OpenStreetMap](https://www.openstreetmap.org/copyright), лицензия ODbL. Arnis распространяется по Apache-2.0.
