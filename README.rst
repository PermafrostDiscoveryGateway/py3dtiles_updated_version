Shom Tiler
##########

Ce projet est un *fork* de py3dtiles, adapté aux besoins du shom.

Dev env
=======

Ubuntu
------

Création d'un environnement virtuel pour installer l'outil :

```
python3 -m venv .venv
source .venv/bin/activate
pip install ".[shom]"
```

Vérification :

```
which tethys_tiler
tethys_tiler --help
```

Exécution de l'outil :

```
tethys_tiler --overwrite --input-conn "postgresql://postgres:postgres@localhost:5432/shom2" --input-schema "sonde_decoupe" --output-conn "postgresql://postgres:postgres@localhost:5432/shom2" --output-schema "public" --output-table "sonde"
```

Les arguments suivants sont requis : `--input-conn`, `--input-schema`, `--output-conn`, `--output-schema`, `--output-table`.

L'argument `--overwrite` permet de recréer la table de sortie.

L'argument `--max-tile-size` permet de changer le nombre de point maximum dans chaque tuile.

Des tests unitaires ont été développés.

Les tests s'appuient sur le fichier d'environnement `tests/.test.env`. Des valeurs par défaut sont assignés, pensez à les modifer si besoin (**les paramètres de connexion**).

Ce fichier contient 5 variables d'environnement :

- `` :
- `PYTEST_INPUT_CONN` : paramètres de connexion à la base de données en entrée
- `PYTEST_INPUT_SCHEMA` : schéma de la base de données en entrée qui contient les tables de multipoints. Ce schéma sera créé et de la donnée test sera insérée.
- `PYTEST_OUTPUT_CONN` : paramètres de connexion à la base de données de sortie
- `PYTEST_OUTPUT_SCHEMA` : schéma de la base de données de sortie où sera créé la table qui stockera les points au format pg_pointcloud
- `PYTEST_OUTPUT_TABLE` : nom de la table qui stockera les points au format pg_pointcloud

Une fois défini, vous pouvez exécuter vos tests.

```
pip install ".[dev]"
pytest
pytest tests/test_convert.py
```

Nix
---

Pour démarrer les services (y compris la base de donnée): `nix run`.

Pour avoir un shell de développement, y compris le virtualenv python: `nix develop`.

Les variables d'environnement sont placées de telles manières à ce que `psql` et `pytest` se connectent automatiquement au bon cluster (déclaré par `flake.nix`).

Base de donnée
==============

Pour se créer une base de donnée, exécutez `./sql/init_tethys.sql` (`nix run` le fait en créant le cluster).

Pour restaurer les backups, il est conseillé d'utiliser `--single-transaction`. Les backups du shom sont souvent en format custom, à restaurer avec `pg_restore`.

Pour mettre à jour le cache de visu de la table `public.sonde`:

```sql
select visu.update_tiling((select ST_ConvexHull(st_union(patch::geometry)) from sonde));
```
