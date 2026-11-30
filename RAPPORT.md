# Rapport de TP – CI/CD M1

Nom(s) : <à compléter> — équipe : @vic0m, @lucascoulombel95100-hue, @LeBunnysh
Dépôt : https://github.com/vic0m/vincitasks

## Jour 1 – Contrôle des changements et premier pipeline

### 1. Règles de protection de `main` et justification

Ruleset `protection-main`, statut **Active**, cible : branche par défaut (`main`).

| Règle | Risque couvert |
|---|---|
| Restrict deletions | Empêche la suppression accidentelle ou malveillante de la branche de production. |
| Block force pushes | Empêche de réécrire l'historique de `main` et d'effacer le travail déjà fusionné. |
| Require a pull request before merging (1 approbation) | Aucun code n'arrive sur `main` sans avoir été relu par une autre personne. |
| Dismiss stale approvals on new commits | Un commit ajouté après l'approbation doit être relu à nouveau ; sinon on pourrait faire valider un code puis le modifier. |
| Require review from Code Owners | Le responsable désigné dans `CODEOWNERS` valide obligatoirement les changements de sa zone (ex. `.github/workflows/`). |
| Require conversation resolution | On ne peut pas fusionner en ignorant une remarque de relecture. |
| Require status checks to pass (`Lint (ruff)`, `Tests (Python 3.11)`, `Tests (Python 3.12)`) | Du code qui ne passe pas le lint ou les tests ne peut pas atteindre `main`. |
| Require branches to be up to date | Les checks sont validés sur le code tel qu'il sera après fusion, pas sur une base périmée. |
| Bypass list vide | Personne, même l'administrateur du dépôt, ne peut contourner les règles. |

Fichiers de contribution : `.github/CODEOWNERS` (relecteurs désignés automatiquement) et `.github/pull_request_template.md` (Pourquoi / Quoi / Comment tester / Impact sécurité).

Preuve que les règles s'appliquent aux PR (merge bloqué sans approbation, puis fusion après approbation du binôme) :

![PR bloquée sans approbation](docs/captures/etape3-pr-bloquee-sans-approbation.png)
![PR approuvée puis fusionnée](docs/captures/etape3-pr-approuvee-fusionnee.png)
![PR du rapport approuvée par un code owner](docs/captures/etape6-pr-rapport-approuvee.png)

### 2. Preuve du refus de push direct (étape 4)

Un `git push` direct sur `main` est refusé par GitHub (`GH013: Repository rule violations`) :

![Push direct refusé (GH013)](docs/captures/etape4-push-refuse.png)

### 3. Premier pipeline (étapes 7-8)

Workflow `.github/workflows/ci.yml` déclenché sur `push` et `pull_request` vers `main`, avec des permissions minimales (`contents: read`).

- Durée totale du job `test` : **≈ 9 s** (exécution complète : 12 s)
- Durée de l'étape `pip install` : **≈ 3 s**

![Pipeline dans le terminal](docs/captures/etape8-pipeline-terminal.png)
![Pipeline dans l'interface Actions](docs/captures/etape8-pipeline-web.png)

### 4. Analyse d'un échec volontaire (étape 9)

`test_health` a été modifié pour attendre `"status" == "ko"`. Le pipeline passe au rouge et la PR affiche une croix rouge.

Ligne des logs qui donne la cause :

```
FAILED tests/test_tasks.py::test_health - AssertionError: assert 'ok' == 'ko'
1 failed, 8 passed
```

![CI en échec](docs/captures/etape9-ci-echec.png)
![Cause de l'échec dans les logs](docs/captures/etape9-cause-echec-logs.png)

La modification a ensuite été annulée avec `git revert HEAD` (pas de réécriture d'historique), et le pipeline est repassé au vert :

![Retour au vert](docs/captures/etape9-retour-au-vert.png)

**Combien de temps entre le push et la détection de l'échec ?** Environ **30 secondes** (commit à 13:41:26, échec du run à 13:42:00, run de 23 s).

**Pourquoi c'est important ?** Plus le retour est rapide, plus le développeur corrige tant qu'il a encore le contexte en tête, sans être passé à une autre tâche. Un retour lent pousse à empiler des commits par-dessus une erreur, ou à fusionner avant d'avoir le résultat. Avec un pipeline obligatoire et rapide, l'erreur est arrêtée avant `main`, et elle ne bloque ni n'impacte le reste de l'équipe. C'est exactement ce qui a manqué lors des deux incidents de production du mois dernier.

### 5. Industrialisation du pipeline (étapes 10, 11, 13)

- Job **`Lint (ruff)`** : analyse statique du code.
- Job **`Tests (Python …)`** : dépend de `lint` (`needs: lint`), exécuté en **matrice Python 3.11 et 3.12** (`fail-fast: false`).
- **Artefact JUnit** : `rapport-tests.xml` archivé avec `actions/upload-artifact@v4` et `if: always()` (même en cas d'échec), avec un nom par version de Python (`rapport-tests-3.11`, `rapport-tests-3.12`).
- **Permissions minimales** : `contents: read`.
- **`concurrency`** : `group: ci-${{ github.ref }}` + `cancel-in-progress: true`, ce qui annule l'exécution en cours quand un nouveau commit arrive sur la même branche et évite de gaspiller des minutes CI.
- **Badge CI** en tête du README.

![Jobs lint et matrice de tests](docs/captures/etape10-jobs-lint-matrice.png)

### 6. Durée du pipeline avant / après cache (étape 11)

Cache pip activé dans `actions/setup-python@v5` (`cache: pip`, `cache-dependency-path: requirements-dev.txt`).

| Durée de `pip install` | Lint (ruff) | Tests 3.11 | Tests 3.12 | Run complet |
|---|---|---|---|---|
| Sans cache | 12 s | 5 s | 3 s | 38 s |
| Cache, 1er passage | 4 s | 3 s | 4 s | 36 s |
| Cache, 2e passage | 2 s | 2 s | 2 s | 31 s |

![Cache pip restauré](docs/captures/etape11-cache-pip.png)

**Analyse :**
- Au **1er passage**, le cache est vide (`Cache not found`) et il est enregistré en fin de job. Il n'y a donc pas de vrai gain, sauf pour `Tests (Python 3.12)`, qui a réutilisé le cache que `Lint (ruff)` venait d'enregistrer (même OS, même version de Python, même `requirements-dev.txt` = même clé). L'écart avec « sans cache » vient surtout de la variabilité du réseau des runners.
- Au **2e passage**, les trois jobs affichent `Cache restored successfully` et `pip install` tombe à **≈ 2 s** partout. pip ne télécharge plus les paquets.
- Le gain absolu est faible ici (7 dépendances légères), mais sur un projet réel avec des centaines de dépendances il se compte en minutes à chaque exécution : boucle de retour plus courte et moins de minutes CI consommées.
- La clé de cache contient le hash de `requirements-dev.txt`, donc toute modification des dépendances invalide automatiquement le cache. On n'installe jamais une version périmée.

### 7. Checks obligatoires et blocage d'une PR en échec (étape 12)

`Lint (ruff)`, `Tests (Python 3.11)` et `Tests (Python 3.12)` sont des **status checks obligatoires** dans le ruleset, avec « Require branches to be up to date ».

Preuve avec la PR #8 (test volontairement cassé) : les deux jobs de test échouent, ils sont marqués *Required*, et le bouton **Merge est grisé**.

![Merge bloqué par les checks](docs/captures/etape12-merge-bloque-checks.png)

Même avec **2 approbations**, la fusion reste impossible tant que les checks sont rouges. La revue humaine ne suffit pas à contourner le pipeline :

![Merge bloqué malgré 2 approbations](docs/captures/etape12-merge-bloque-malgre-approbations.png)

La PR #8 a ensuite été fermée sans fusion.

### 8. Difficultés rencontrées

- **Ruleset sans branche cible.** Le ruleset était « Active » mais sa liste de branches ciblées était vide : il ne protégeait rien, et deux commits de test ont été poussés directement sur `main`. Corrigé en ajoutant la cible « Default branch », puis les deux commits ont été annulés par `git revert` via la PR #2. Leçon : un contrôle de sécurité doit toujours être testé, ne pas se contenter de le configurer.
- **Pseudos invalides dans `CODEOWNERS`.** Le binôme n'était pas reconnu comme Code Owner (GitHub signalait « Unknown owner »). Corrigé dans la PR #2.
- **Problème de l'œuf et la poule avec `CODEOWNERS`.** GitHub applique le `CODEOWNERS` de la branche cible (`main`), pas celui de la PR. Pour fusionner la correction, et pour la PR du workflow (dont `.github/workflows/` n'était attribué qu'à l'auteur, qui ne peut pas approuver sa propre PR), la règle « Require review from Code Owners » a été désactivée temporairement puis réactivée aussitôt. Aucun bypass administrateur (`--admin`) n'a été utilisé.
- **PR « priorité » (#3).** Le code a été livré dans un seul commit, sans préfixe Conventional Commits, et l'approbation n'était pas accompagnée d'un commentaire. Les PR suivantes ont utilisé les préfixes `ci:`, `test:`, `docs:`.
- **Syntaxe PowerShell.** `gh run rerun <ID>` échoue car `<` est un opérateur réservé en PowerShell : il faut taper l'identifiant réel du run.

## Jour 2 – Build, versionnement et déploiement continu

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
