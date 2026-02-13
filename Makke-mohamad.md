# TP – Stockage : Modes d’accès
**Cours : Systèmes Distribués – ENSTA (2026)**

---

## Objectif

Ce TP vise à comparer plusieurs modes de stockage de données :
- la mémoire vive (RAM),
- le système de fichiers,
- un cache distribué (Memcached).

La comparaison est réalisée à l’aide de mesures de temps de lecture et d’écriture.
La validité des données est vérifiée en manipulant des fichiers images afin de
s’assurer de l’absence de corruption lors des opérations de stockage.

---

## Environnement

- Ubuntu via WSL  
- Python 3  
- Memcached  
- Librairies : Pillow, pymemcache  
- Environnement virtuel Python  

---

## Principe général

Le programme charge une image depuis le disque et la lit sous forme de **bytes**.
Cette représentation binaire permet de stocker exactement les mêmes données
quel que soit le support utilisé (RAM, disque ou cache).

Les données relues sont ensuite réutilisées pour vérifier que le contenu n’a
pas été modifié par le mode de stockage choisi.

---

## Stockage sur disque (FS)

Dans cette partie, les données binaires de l’image sont écrites dans un fichier
sur le système de fichiers, puis relues immédiatement après.

Les opérations de lecture et d’écriture sont encapsulées dans une classe dédiée,
afin d’isoler la logique de stockage et de faciliter la mesure des performances.

**Résultats observés :**
- Écriture : ~0.12 ms  
- Lecture : ~0.02 ms  

La lecture très rapide s’explique par le *Page Cache* du système d’exploitation :
après un premier accès, les données sont conservées en mémoire vive, ce qui
réduit fortement le temps de lecture lors des accès suivants.

---

## Stockage en mémoire (RAM)

Le stockage en RAM consiste à conserver les données directement dans une structure
Python en mémoire vive.

Ce mode ne nécessite aucun accès disque ni communication réseau, ce qui explique
les temps d’accès extrêmement faibles observés.

**Résultats observés :**
- Écriture : ~0.0014 ms  
- Lecture : ~0.0018 ms  

Ce mode offre les meilleures performances, mais les données sont perdues lorsque
le programme s’arrête.

---

## Cache distribué (Memcached)

Memcached est utilisé comme cache distribué clé/valeur accessible via une interface
client-serveur.

Les données sont envoyées au service Memcached lors de l’écriture, puis récupérées
via leur clé lors de la lecture. Le coût de communication explique des temps plus
élevés que pour la RAM locale.

**Résultats observés :**
- Écriture : ~15.9 ms  
- Lecture : ~10.0 ms  

Un test d’expiration est également effectué afin de vérifier que les clés sont
supprimées automatiquement après une durée donnée.

---

## Politique LRU

Afin de limiter l’utilisation mémoire du cache, une politique de remplacement
**Least Recently Used (LRU)** est implémentée.

Lorsque le nombre maximal de clés autorisé est dépassé, les clés les moins
récemment utilisées sont automatiquement supprimées.

- Capacité maximale : 5 clés  
- Suppression lors du dépassement : 2 clés  

Ce mécanisme permet de conserver en priorité les données les plus fréquemment
utilisées.

---

## Comparaison

| Mode | Latence | Persistance |
|-----|--------|-------------|
| RAM | Très faible | Non |
| Système de fichiers | Moyenne | Oui |
| Memcached | Faible | Non |
| Memcached + LRU | Faible | Non |

Les images relues après chaque opération sont identiques à l’originale, ce qui
confirme la non-corruption des données.

---

## Conclusion

Ce TP met en évidence les compromis entre performance et persistance selon le mode
de stockage utilisé.  
La RAM offre des performances optimales mais sans persistance, le système de fichiers
garantit la durabilité des données, tandis que Memcached permet un compromis efficace
en combinant rapidité d’accès et gestion contrôlée de la mémoire grâce à la politique
LRU.
