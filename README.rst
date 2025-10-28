Shom Tiler
##########

Ce projet est un *fork* de py3dtiles, adapté aux besoins du shom.

Dev env
=======

Ubuntu
------

TODO

Nix
---

Pour démarrer les services (y compris la base de donnée): `nix run`.

Pour avoir un shell de développement, y compris le virtualenv python: `nix develop`.

Base de donnée
==============

Pour se créer une base de donnée, exécutez `./sql/init_tethys.sql` (`nix run` le fait en créant le cluster).

Pour restaurer les backups, il est conseillé d'utiliser `--single-transaction`. Les backups du shom sont souvent en format custom, à restaurer avec `pg_restore`.

Pour mettre à jour le cache de visu de la table `public.sonde`:

```sql
select visu.update_tiling((select ST_ConvexHull(st_union(patch::geometry)) from sonde));
```
