# Города в Minecraft Bedrock, 1:1

Карты реальных городов для Minecraft Bedrock (айфон, `.mcworld`). Один блок равен одному метру.
Основа: [Arnis 3.6.0](https://github.com/louis-e/arnis), который собирает мир из OpenStreetMap и данных о рельефе.

## Города

| Область | Что внутри | Размер мира |
| --- | --- | --- |
| [`belgrade-pilot`](docs/belgrade-pilot.md) | Трг републике, Кнез Михаилова, Калемегдан | 7,6 МБ |
| [`irkutsk-pilot`](docs/irkutsk-pilot.md) | Сквер Кирова, Нижняя набережная | 3,9 МБ |

## Сборка

1. Положить `arnis-mac-universal` из [релиза v3.6.0](https://github.com/louis-e/arnis/releases/tag/v3.6.0) в `bin/`. Контрольную сумму проверяет `scripts/check-arnis.sh`.
2. Скачать данные: `scripts/build.sh belgrade-pilot prewarm`
3. Собрать мир из кэша: `scripts/build.sh belgrade-pilot`. Около 25 секунд.
4. Проверить мир: `uv run tools/verify.py belgrade-pilot`. Посмотреть на улицы без игры: `uv run tools/render.py`.

Результат: `out/<область>/<область>.mcworld`. Папки `bin/`, `cache/`, `out/` и файлы `.mcworld` в репозиторий не попадают.

Что делает сборка:

| Шаг | Скрипт | Результат |
| --- | --- | --- |
| Чинит данные OSM и выпрямляет стены вдоль блоков | `tools/fix_osm.py`, `tools/straighten.py` | `osm-fixed.json` |
| Строит город | Arnis | `arnis.mcworld` |
| Сглаживает перепады полублоками | `tools/smooth.py` | |
| Ставит вывески, террасы, машины, памятники | `tools/details.py` | |
| Сохраняет мир под именем из файла области | `tools/finish.py` | `<область>.mcworld` |

## Новый город

Скопировать файл из `areas/` под новым именем и поменять в нём границы, точку появления, имя мира и ориентиры для проверки. Границы задаются одним из двух способов:

- `CENTER`, `ROTATION`, `FRAME`: мир повёрнут так, чтобы главные улицы шли вдоль блоков. Пример: `areas/belgrade-pilot.env`.
- `BBOX`: без поворота, если улицы и так идут по сторонам света. Пример: `areas/irkutsk-pilot.env`.

Дальше те же шаги сборки.

## Данные и лицензии

Картографические данные © участники [OpenStreetMap](https://www.openstreetmap.org/copyright), лицензия ODbL. Arnis распространяется по Apache-2.0.
