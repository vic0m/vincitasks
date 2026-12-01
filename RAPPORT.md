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

Objectif : chaque fusion dans `main` produit une image Docker versionnée, déployée automatiquement en recette, puis en production après approbation, avec une procédure de retour arrière éprouvée.

Chaîne mise en place :

```
push main / tag v*.*.*
      │
      ▼
[Build & push image] ──► ghcr.io/vic0m/vincitasks (tags sha-xxxxxxx + 1.x.y)
      │  sorties : version + image@sha256:…
      ▼
[Déploiement recette] ── déploiement par digest + test de fumée
      │
      ▼
[Déploiement production] ── ⏸ approbation du binôme ── digest + test de fumée + résumé
      │  (tags uniquement)
      ▼
[Release GitHub] ── notes de version générées
```

### 1. Dockerfile (étape 1)

| Exigence | Mise en œuvre | Intérêt |
|---|---|---|
| Multi-stage | Étape `build` qui installe les dépendances dans `/install`, l'image finale fait seulement `COPY --from=build /install /usr/local` | Les outils d'installation et les caches pip ne sont pas dans l'image livrée : image plus petite, surface d'attaque réduite. |
| Image `python:3.12-slim` | `FROM python:3.12-slim` (dans les deux étapes) | Debian allégée : ≈ 8 fois plus petite que l'image complète (voir ci-dessous). |
| Utilisateur non root | `useradd --uid 10001` puis `USER 10001` | Une compromission de l'application ne donne pas les droits root dans le conteneur. |
| gunicorn sur le port 8000 | `CMD ["gunicorn", "-b", "0.0.0.0:8000", "wsgi:app"]` | Serveur WSGI de production à la place du serveur de développement de Flask. |
| `APP_VERSION` | `ARG APP_VERSION` recopié dans `ENV APP_VERSION` | La version est injectée au build par le pipeline et renvoyée par `/health`, ce qui permet au test de fumée de vérifier la version déployée. |
| Base SQLite dans `/tmp` | `ENV VINCITASKS_DB=/tmp/vincitasks.db` | L'utilisateur non root n'a pas le droit d'écrire dans `/app`. |
| HEALTHCHECK | appel de `/health` en Python (curl n'existe pas dans l'image slim) | Docker sait si l'application est vivante (`healthy` / `unhealthy`). |
| Cache des couches | `COPY requirements.txt` + `pip install` **avant** `COPY app`, et `ARG APP_VERSION` placé tard | Une modification du code ou de la version ne réinstalle pas les dépendances. |

Le `.dockerignore` exclut `.git`, `.github`, `.venv`, `tests`, `*.db`, les caches, `docs`, `scripts` et `RAPPORT.md` : le contexte de build est plus léger, et aucun fichier inutile ou sensible n'entre dans l'image.

### 2. Test local et tailles d'images (étape 2)

`/health` renvoie `{"status":"ok","version":"0.0.1-local"}`, et `docker exec vt id` affiche `uid=10001(appuser)`. Après 30 s, `docker ps` affiche le conteneur `(healthy)`.

![Health et utilisateur non root](docs/captures/jour2-etape2-health-uid.png)

| Image | Base | Taille |
|---|---|---|
| `vincitasks:local` | `python:3.12-slim` | **196 Mo** |
| `vincitasks:full` | `python:3.12` | **1,62 Go** |

L'image slim est **≈ 8 fois plus petite**. Concrètement : téléchargement et déploiement plus rapides (donc un retour arrière plus rapide), moins de stockage dans le registre, et surtout beaucoup moins de paquets système, donc moins de vulnérabilités potentielles (compilateurs, outils réseau, bibliothèques inutiles à l'exécution).

![Comparaison des tailles](docs/captures/jour2-etape2-tailles-images.png)

### 3. Publication de l'image sur GHCR (étape 3)

Workflow `.github/workflows/cd.yml`, déclenché sur `push` dans `main` et sur les tags `v*.*.*`. Job `image` :

- `docker/setup-buildx-action@v3`, puis connexion à `ghcr.io` avec `secrets.GITHUB_TOKEN` (jeton éphémère généré par GitHub pour chaque run, **aucun secret en clair**) ;
- `docker/metadata-action@v5` qui calcule les tags `type=sha` (`sha-xxxxxxx`) et `type=semver,pattern={{version}}` (`1.0.0`) ;
- `docker/build-push-action@v6` avec `APP_VERSION=${{ steps.meta.outputs.version }}` en build-arg ;
- cache de build `cache-from: type=gha` / `cache-to: type=gha,mode=max` : les couches sont conservées entre les runs.

![Tags de l'image sur GHCR](docs/captures/jour2-etape4-package-tags.png)

### 4. Permissions minimales par job

`permissions: {}` au niveau du workflow : aucun droit par défaut. Chaque job reçoit uniquement ce dont il a besoin.

| Job | Permissions | Justification |
|---|---|---|
| `image` | `contents: read`, `packages: write` | Lire le code et publier l'image. |
| `deploy-recette`, `deploy-production`, `rollback` | `contents: read`, `packages: read` | Récupérer les scripts et **lire** l'image : ces jobs ne peuvent pas publier ni modifier une image. |
| `release` | `contents: write` | Créer la release GitHub. C'est le seul job qui peut écrire dans le dépôt. |

Les valeurs dynamiques (image, version, auteur) passent par des variables `env:` et non par `${{ }}` directement dans les `run:`, ce qui évite les injections de commande.

### 5. Première version : tag et digest (étape 4)

Le tag `v1.0.0` a produit l'image `ghcr.io/vic0m/vincitasks:1.0.0`, de digest :

```
ghcr.io/vic0m/vincitasks@sha256:4644b9520f363618be0045ed7e141af3db3aafc0e78ccc97df21349259da88c6
```

![Digest de l'image 1.0.0](docs/captures/jour2-etape4-digest.png)

**Tag ou digest ?** Un tag (`1.0.0`) est une étiquette lisible mais **mutable** : on peut la déplacer vers une autre image, volontairement ou par erreur. Un digest (`sha256:…`) est l'empreinte cryptographique du contenu de l'image : il est **immuable**, et déployer par digest garantit d'exécuter exactement l'image qui a été construite et testée.

### 6. Environnements recette et production (étape 5)

| Environnement | Règles de protection |
|---|---|
| `recette` | Aucun reviewer. Déploiement autorisé uniquement depuis `main` et les tags `v*`. |
| `production` | **Required reviewers** : @lucascoulombel95100-hue, @LeBunnysh. **Prevent self-review** activé : la personne qui déclenche le déploiement ne peut pas l'approuver. Déploiement autorisé uniquement depuis `main` et les tags `v*`. |

Une branche de fonctionnalité ne peut donc jamais déployer, même en recette, et aucun déploiement en production n'a lieu sans un second regard humain.

![Environnement production](docs/captures/jour2-etape5-env-production.png)

### 7. Déploiement par digest et test de fumée (étapes 6-7)

- Le job `image` expose deux sorties : `version` et `image` = `ghcr.io/vic0m/vincitasks@sha256:…` (référence immuable construite à partir de la sortie `digest` de build-push-action).
- `deploy-recette` (`needs: image`, `environment: recette`) et `deploy-production` (`needs: [image, deploy-recette]`, `environment: production`) déploient **la même image par digest** : « construite une fois, déployée partout ».
- `scripts/smoke-test.sh` interroge `/health` jusqu'à 20 fois et **vérifie que la version renvoyée est celle attendue**. Le déploiement échoue si une autre version répond.
- `.gitattributes` (`*.sh text eol=lf`) empêche Windows d'enregistrer les scripts en CRLF, ce qui ferait échouer bash sur le runner Linux.
- La production écrit un résumé dans `$GITHUB_STEP_SUMMARY` (image, version, commit, auteur) : chaque déploiement est traçable.

Après la fusion dans `main`, l'image et la recette sont passées automatiquement, puis la production s'est mise en attente d'approbation :

![Attente d'approbation](docs/captures/jour2-etape7-attente-approbation.png)

Après l'approbation du binôme :

![Résumé du déploiement](docs/captures/jour2-etape7-resume-deploiement.png)

### 8. Release automatique v1.1.0 (étape 8)

Le job `release` s'exécute uniquement sur les tags (`if: startsWith(github.ref, 'refs/tags/v')`), **après** une production réussie, avec la seule permission `contents: write`. Il lance `gh release create "$GITHUB_REF_NAME" --generate-notes --verify-tag`. Les releases v1.0.0 et v1.1.0 ont été créées automatiquement.

![Release v1.1.0](docs/captures/jour2-etape8-release-v1.1.0.png)

**Pourquoi v1.1.0 est un incrément mineur.** Selon SemVer (MAJEUR.MINEUR.CORRECTIF), on incrémente le **mineur** quand on ajoute une fonctionnalité **rétrocompatible**. Le champ `priority` est optionnel, avec la valeur par défaut `normale` : les clients existants de l'API continuent de fonctionner sans modification. Un changement cassant (champ rendu obligatoire, route supprimée) aurait imposé une 2.0.0, et une simple correction de bug une 1.0.1.

> Remarque : dans notre dépôt, le champ priorité a été fusionné au Jour 1, avant la conteneurisation. Les tags v1.0.0 et v1.1.0 pointent donc sur le même commit, et les notes de v1.1.0 sont presque vides. Les deux images restent distinctes (`APP_VERSION` = 1.0.0 ou 1.1.0), ce qui a permis de vérifier le retour arrière par la version renvoyée par `/health`.

### 9. Workflow de retour arrière (étape 9)

`.github/workflows/rollback.yml` :

- déclenché à la main (`workflow_dispatch`) avec une entrée **obligatoire** `version` ;
- exécuté dans l'environnement `production`, donc **soumis à la même approbation** qu'un déploiement ;
- tire `ghcr.io/vic0m/vincitasks:<version>`, avec un **échec explicite** si l'image n'existe pas ;
- convertit le tag en digest (`RepoDigests`) avant de déployer, puis lance le test de fumée avec la version demandée et écrit un résumé.

Aucune reconstruction n'a lieu : on redéploie une image déjà construite et déjà testée.

Vérification de l'échec explicite avec une version inexistante (`9.9.9`) :

```
##[error]L'image ghcr.io/vic0m/vincitasks:9.9.9 n'existe pas : retour arrière impossible
```

![Rollback vers une version inexistante](docs/captures/jour2-etape10-rollback-version-inexistante.png)

### 10. Exercice d'incident : retour de 1.1.0 à 1.0.0 (étape 10)

| Moment | Heure |
|---|---|
| Décision de revenir à la 1.0.0 | **11:56:28** |
| Lancement du workflow « Rollback production » | 11:56:35 |
| Approbation par @LeBunnysh, démarrage du job | 11:58:35 |
| Image 1.0.0 tirée et déployée par digest | 11:58:48 |
| **Test de fumée réussi** (version `1.0.0` confirmée) | **11:58:50** |

**Temps de restauration mesuré : 2 min 22 s.**

![Rollback en attente d'approbation](docs/captures/jour2-etape10-rollback-attente.png)
![Résumé du retour arrière](docs/captures/jour2-etape10-rollback-resume.png)

**Analyse.** Sur 2 min 22 s :
- ≈ **2 min 00 (85 %)** d'attente de l'approbation humaine ;
- ≈ **15 s** de travail technique (préparation du runner, checkout, connexion, tirage de l'image, déploiement, test de fumée) ;
- ≈ 7 s entre la décision et le lancement.

Le goulot d'étranglement n'est pas technique, il est **organisationnel**. La partie technique est déjà rapide parce qu'on ne reconstruit rien et que l'image slim est légère.

**Deux idées pour réduire ce temps :**
1. **Réduire l'attente d'approbation**, qui représente 85 % du temps : une astreinte avec plusieurs approbateurs disponibles (déjà deux reviewers possibles), des notifications en temps réel (Slack, mobile), voire une procédure d'urgence où un retour arrière vers une version **déjà validée en production** est pré-autorisé, avec une revue a posteriori.
2. **Automatiser la détection et le déclenchement** : un rollback automatique dès qu'une sonde ou la supervision (taux d'erreur, `/health`) détecte une anomalie après un déploiement, ou un déploiement *blue/green* où l'ancienne version reste en marche et où le retour arrière se réduit à rebasculer le trafic, en quelques secondes et sans tirer d'image.

### 11. Difficultés rencontrées

- **Fichiers fusionnés dans la mauvaise PR.** Un `git add .` a ajouté tous les fichiers du Jour 2 (Dockerfile, workflows, scripts) dans la PR #10, prévue uniquement pour le `CODEOWNERS`. Le livrable est complet, mais l'historique est moins lisible et la revue a porté sur une PR plus large que son titre. Leçon : faire des `git add <fichier>` ciblés et relire `git status` avant chaque commit.
- **`CODEOWNERS` et workflows.** Le dossier `.github/workflows/` n'était attribué qu'à l'auteur des PR, qui ne peut pas approuver son propre travail. Le binôme a été ajouté comme code owner des workflows avant de les modifier.
- **Prevent self-review.** La personne qui déclenche le déploiement (fusion ou tag) ne peut pas l'approuver : il faut organiser qui fusionne et qui approuve.

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
