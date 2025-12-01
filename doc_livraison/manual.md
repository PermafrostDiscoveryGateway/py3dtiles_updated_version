---
title: Livraison v1 de tethys_tiler
subtitle: Accord-cadre 21AC12
tags: shom
use_bulletpoints: true
numbersections: true
version: 1.1
section-own-page: true
---

# Contexte

Le SHOM a contacté Oslandia et Hytech Imaging, titulaires de l'accord-cadre 21AC12, autour de 3 problématiques distinctes :

1. Limiter la consommation de RAM du pipe d'implémentation des sondes dans la BDD de stockage Tethys
1. Modifier la technique de compression des patchs
1. Lecture des points PGpointclouds dans QGIS

Oslandia est responsable de l'implémentation et de la livraison de la proposition 1. Cette proposition consiste à développer un utilitaire de conversion et de tuilage des nuages de points provenant du système CARIS, dénommé `tethys_tiler` dans la suite de ce document.

## Rappel de la solution proposée

Oslandia propose donc de changer le découpage pour suivre une grille fixe, pourquoi pas la grille TMS. D'après les tests du SHOM, le filtre PDAL `splitter` n'est pas satisfaisant en terme de consommation mémoire. On abandonnera donc le pipeline PDAL pour écrire un outil à façon pour faire ce tuilage.

Nous adapterons le code de tuilage afin qu'il prenne en compte ce nouveau découpage et qu'il génère des niveaux supplémentaires si besoin.

Le code de visualisation devra être vérifié et amendé, ainsi que la structure de la base.

## Rappel des Livrables

### Nouvelle chaîne de segmentation

Cette chaîne de traitement remplacera deux étapes actuelles :

- la fonction `sonde_pc.transform_aggregate_to_pg`
- le pipeline pdal qui transfère le résultat de cette fonction dans `support.maj_sonde`.

Elle prendra donc en entrée :

- des informations de connexion à la base source
- des informations de connexion à la base cible
- un nom de schéma postgresql

Elle retournera une table contenant des patchs pg_pointcloud en sortie, segmentés de façon géographique.

**Livraison** :

- le code source
- une doc de mise en place
- le résultat de la compilation pour windows (64 bits).

### Tuilage et mise à jour

Les fonctions de tuilage `visu.update_tiling` et visu `visu.sondes` seront adaptées à la nouvelle organisation des patchs.

**Livraison** : des patchs sur le code sql d'origine.

### Mise à jour

Une évaluation de la nécessité de mettre à jour la base sera effectué. Le cas échéant, un script de mise à jour sera livré.

**Livraison** : une requête sql.

### Certificat d'innocuité

Un certificat d'innocuité selon le modèle en [Annexe 1 : modèle de certificat d'innocuité] sera produit pour tous les logiciels produits.

# Résultats et implémentations

## Implémentation et écart par rapport à la proposition

### Grille de Tuilage dynamique

L'écart principal par rapport à la proposition concerne la phrase suivante :

> Oslandia propose donc de changer le découpage pour suivre une grille fixe, pourquoi pas la grille TMS.

Lors de nos tests, il est apparu que suivre une grille statique (par exemple TMS 3857) n'apportait pas de plus-value notable tout en complexifiant l'implémentation. Le découpage se fait donc en sous-volume de l'extent totale en entrée de la conversion. On suit donc une subdivision fixe, mais par rapport à la "bounding box" des patchs en entrée.

Le tuilage reste dynamique : on ne génère pas nécessairement des patchs de même niveau de zoom selon les zones. Ce niveau de zoom dépend de la densité de points à cet endroit.

### Configuration du nombre de points par tuile

À la demande du SHOM, une fonctionnalité supplémentaire a été ajoutée : un paramètre permettant de régler la taille maximale des patchs (en nombre de points).

### Multi-processing

Nous avons fait le choix d'adapter et d'utiliser l'algorithme de tuilage du projet open-source [py3dtiles](https://py3dtiles.org). Un des avantages de cette utilisation est qu'on profite du multiprocessing "gratuitement".

## Évaluation du code de tuilage

Après étude, il s'avère que le code de tuilage est compatible avec la nouvelle découpe de patch. Aucune modification n'est donc nécessaire.

## Évaluation du code de visu

Après étude, le code de visualisation est compatible avec la nouvelle découpe de patch. Aucune modification n'est donc nécessaire.


# Documentation d'installation

Télécharger, décompresser et copier le dossier de la livraison sur le disque de la machine cible. Ce dossier contient un exécutable et un sous-dossier contenant toutes les dépendances nécessaires à son exécution.

# Documentation d'utilisation

L'exécutable `tethys_tiler` est un outil en ligne de commande. L'aide est disponible avec la commande `tethys_tiler --help` (cf \nameref{annexe1}) . Le synopsis d'une utilisation typique est :

```sh
tethys_tiler \
    --input-conn "postgresql://user:pass@localhost:15436/tethys_source" \
    --input-schema sonde_decoupe \
    --output-conn "postgresql://user:pass@localhost:15436/tethys_cible" \
    --output-schema public \
    --output-table sonde
```

Cette commande transformera toutes les colonnes `geom` des tables multipoint présentes dans le schéma `sonde_decoupe` dans la base `tethys_source`. Elles génèrera des patchs avec un PCID égal à 1, qu'elle stockera dans `public.sonde` (colonne `patch`) de la base `tethys_cible`.

Il est possible de personnaliser le `pcid` avec `--output-pcid` et le nom de la colonne de sortie avec `--output-column`.

La forme de la `connection string` est `postgresql://<user>:<pass>@<host>:<port>/<dbname>`.

Si il y a un besoin de reprojection, les arguments `--srs_in`, et `--srs_out` peuvent être utilisés.

La taille maximale des points peut être spécifiée avec `--max-tile-size`.

# Annexe

## Annexe 1 : aide de tethys_tiler {#annexe1}

```sh
usage: tethys_tiler [-h] --input-conn INPUT_CONN --input-schema INPUT_SCHEMA --output-conn OUTPUT_CONN --output-schema OUTPUT_SCHEMA --output-table OUTPUT_TABLE [--output-pcid OUTPUT_PCID] [--output-column OUTPUT_COLUMN]
                    [--max-tile-size MAX_TILE_SIZE] [--tmp TMP] [--overwrite] [--jobs JOBS] [--cache_size CACHE_SIZE] [--srs-out SRS_OUT] [--srs-in SRS_IN] [--benchmark BENCHMARK] [--extra-fields EXTRA_FIELDS] [--color_scale COLOR_SCALE]
                    [--force-srs-in] [--disable-processpool] [--pyproj-always-xy] [--verbose]

Read/write 3dtiles files

options:
  -h, --help            show this help message and exit
  --input-conn INPUT_CONN
                        Input postgresql connection string. The format expected is postgresql://user:password@host:port/database. (default: None)
  --input-schema INPUT_SCHEMA
                        Input schema containing multipoint tables. (default: None)
  --output-conn OUTPUT_CONN
                        Output postgresql connection string. The format expected is postgresql://user:password@host:port/database. (default: None)
  --output-schema OUTPUT_SCHEMA
                        Output schema containing tables with points in pg_pointcloud format. (default: None)
  --output-table OUTPUT_TABLE
                        Output table containing points in pg_pointcloud format. (default: None)
  --output-pcid OUTPUT_PCID
                        pcid of the generated pgpointcloud patches (default: 1)
  --output-column OUTPUT_COLUMN
                        Name of the column containing the patches in the output table (default: patch)
  --max-tile-size MAX_TILE_SIZE, -s MAX_TILE_SIZE
                        Maximum number of points in a tile (default: 20000)
  --tmp TMP             The folder where the temporary files will be written. (default: ./tmp)
  --overwrite           Delete and recreate the ouput table if it already exists. WARNING: be careful, there will be no confirmation! (default: False)
  --jobs JOBS           The number of parallel jobs to start. Default to the number of cpu. (default: 16)
  --cache_size CACHE_SIZE
                        Cache size in MB. Default to available memory / 10. (default: 2786)
  --srs-out SRS_OUT     SRS to convert the output with (numeric part of the EPSG code) (default: None)
  --srs-in SRS_IN       Override input SRS (numeric part of the EPSG code) (default: None)
  --benchmark BENCHMARK
                        Print summary at the end of the process (default: None)
  --extra-fields EXTRA_FIELDS
                        Extra field names present in source data to include in resulting tileset. All input files *must* have this fields, with the same data type. (default: None)
  --color_scale COLOR_SCALE
                        Force color scale (default: None)
  --force-srs-in        Force the input srs even if the srs in the input files are different. CAUTION, use only if you know what you are doing. (default: False)
  --disable-processpool
                        Disables using a process pool when writing 3D tiles. Useful for running in environments lacking shared memory. (default: False)
  --pyproj-always-xy    When converting from a CRS to another, pass the `always_xy` flag to pyproj. This is useful if your data is in a CRS whose definition specifies an axis order other than easting/northing, but your data still have the easting
                        component in the first field (often named X or longitude). See https://pyproj4.github.io/pyproj/stable/gotchas.html#axis-order-changes-in-proj-6 for more information. (default: False)
  --verbose, -v
```
