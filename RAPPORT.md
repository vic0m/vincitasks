# Rapport de TP – CI/CD M1

Nom(s) : Mathis BOULOU — équipe : @vic0m, @lucascoulombel95100-hue, @LeBunnysh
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

**Amélioration (PR #12).** Au premier essai, le test de fumée affichait `curl: (56) Recv failure: Connection reset by peer`. Ce n'était pas un échec : gunicorn n'avait pas fini de démarrer, et le deuxième essai réussissait. Pour lever l'ambiguïté, le script affiche désormais chaque essai (`Essai 1/20 : l'application démarre…`) puis la version confirmée (`OK : version … en ligne (essai 2)`), sans changer son comportement :

![Test de fumée amélioré](docs/captures/jour2-etape7-smoke-test-ameliore.png)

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

### Partie A – Chasse aux secrets et durcissement

```
 Poste développeur                    GitHub (PR et main)                          Production
 ─────────────────                    ───────────────────                          ──────────
 git commit                           push / PR                                    deploy.sh
   │                                    │                                            │
   ▼                                    ▼                                            ▼
 hook pre-commit gitleaks ──refus──▶  Push protection (secret scanning) ──refus    docker run -e SECRET_KEY
   │                                    │                                            ▲
   ▼                                    ▼                                            │
 commit créé                          CI (lint, tests) + Security (gitleaks)       secret de l'environnement
                                        │      check obligatoire avant fusion       production (GitHub)
                                        ▼
                                      Scan complet hebdomadaire et manuel (tout l'historique)
                                      Dependabot : PR hebdomadaires (pip, actions, docker)
```

### 1. Inventaire des secrets (étape 1)

Commandes lancées à la racine du dépôt :

```
docker run --rm -v "${PWD}:/repo" zricethezav/gitleaks:latest git /repo -v   # gitleaks 8.30 (scoop absent du poste)
python -m bandit -r app wsgi.py
```

![gitleaks sur l'historique](docs/captures/jour3-etape1-gitleaks.png)

![bandit avant correction](docs/captures/jour3-etape1-bandit.png)

Les trois valeurs suspectes sont dans `app/config.py`, introduites au commit `4f3377a` (code de départ) :

| Fichier et ligne | Règle | Vrai secret ou faux positif ? | Justification |
|---|---|---|---|
| `app/config.py:10` (`STORAGE_SECRET_ACCESS_KEY`) | gitleaks `generic-api-key`, bandit B105 | **Vrai secret** | Clé secrète d'accès au stockage : 40 caractères aléatoires (entropie 5,13). Avec l'identifiant de la ligne 9, elle donne un accès complet au stockage. |
| `app/config.py:9` (`STORAGE_ACCESS_KEY_ID`) | gitleaks `aws-access-token` (version 8.24 de l'action CI seulement) | **Vrai secret** (sensibilité moindre) | Identifiant de clé au format AWS (`AKIA…`). Seul, il ne permet pas de s'authentifier, mais il fait partie de la paire de clés et révèle le compte. Il doit être révoqué avec la clé secrète. |
| `app/config.py:8` (`SECRET_KEY`) | bandit B105 (non détecté par gitleaks) | **Vrai secret** | Clé Flask qui signe les cookies de session. La connaître permet de forger une session valide. Sa valeur est lisible, donc d'entropie faible, ce qui explique que gitleaks ne la voie pas. |

**Les deux outils ne trouvent pas la même chose, et c'est normal :**

| | gitleaks | bandit (B105) |
|---|---|---|
| Méthode | Expressions régulières par type de secret (AWS, GitHub, clés génériques…) et calcul d'entropie | Analyse de l'arbre syntaxique Python : chaîne littérale affectée à une variable dont le nom évoque un mot de passe (`*KEY*`, `*SECRET*`, `*PASSWORD*`) |
| Périmètre | **Tout l'historique Git**, tous les types de fichiers | **Uniquement les fichiers Python actuels** |
| Trouve ici | La clé secrète (l. 10) ; l'identifiant AWS (l. 9) selon la version | `SECRET_KEY` (l. 8) et la clé secrète (l. 10) |
| Manque ici | `SECRET_KEY` : valeur lisible, entropie trop faible | L'identifiant AWS (nom de variable `…_ID`, pas « secret ») ; et tout secret supprimé du code mais encore dans l'historique |

Les outils sont donc **complémentaires**. On observe aussi que **la version de l'outil change le résultat** : gitleaks 8.24 (utilisé par l'action CI) détecte l'identifiant `AKIA…`, gitleaks 8.30 (lancé en local) ne le détecte pas. Il faut épingler la version et ne pas considérer un scan vide comme une preuve absolue.

> bandit signale aussi B608 (requête SQL construite par concaténation, `routes.py:69`), B506 (`yaml.load` non sûr, `routes.py:77`) et B104 (écoute sur toutes les interfaces). Ces anomalies relèvent de l'analyse statique (règle R4 de la PSSI) et sont traitées dans la partie B.

### 2. Procédure de remédiation (étape 2)

Procédure que l'équipe appliquerait si ces secrets étaient réels, **dans cet ordre** :

1. **Révoquer immédiatement** (moins de 24 h, PSSI R1), avant même de toucher au code. Il faut désactiver la paire de clés de stockage chez le fournisseur et changer la `SECRET_KEY` Flask, ce qui invalide toutes les sessions en cours. Le dépôt est public : on considère le secret comme **déjà compromis** dès sa publication, car des robots analysent GitHub en continu.
2. **Créer de nouveaux secrets** et les ranger dans un gestionnaire de secrets (ici, les secrets d'environnement GitHub ; en entreprise, un coffre type Vault ou un gestionnaire cloud). Ils ne sont **jamais** mis dans le code (R7).
3. **Prévenir** le RSSI (incident de sécurité, traçabilité), le responsable de l'application et l'équipe. Si des données personnelles ont pu être exposées, le DPO décide d'une éventuelle notification à la CNIL sous 72 h.
4. **Vérifier qu'aucun usage frauduleux n'a eu lieu.** Pour la clé de stockage, on consulte les journaux d'accès du fournisseur (par exemple CloudTrail) **depuis la date du commit** (2026-11-30). On recherche les appels depuis des adresses IP inconnues, les lectures massives, les créations de ressources, et on vérifie la facturation. Pour la `SECRET_KEY`, on cherche dans les journaux applicatifs des sessions anormales. En cas d'usage suspect, la procédure d'incident complète s'applique.
5. **Corriger le code** : on lit les secrets dans des variables d'environnement, et on ajoute les protections préventives (gitleaks en CI et en pre-commit, push protection).
6. **Documenter** : on ajoute l'empreinte du secret révoqué dans `.gitleaksignore`, avec la date de révocation, et on rédige un post-mortem.

**Faut-il réécrire l'historique Git (`git filter-repo`, BFG) ?**

| Avantages | Risques et inconvénients | Ce que ça ne résout pas |
|---|---|---|
| Le secret disparaît des futurs clones. Le scan complet redevient propre sans liste d'exclusion. | Il faut un **push forcé** sur `main`, interdit par notre ruleset. Tous les SHA changent : les clones et les branches de l'équipe sont cassés, et les tags, releases et images liés aux anciens commits perdent leur lien. GitHub conserve aussi des copies, les anciennes PR ou les commits accessibles par leur SHA, jusqu'à une purge demandée au support. | **Le secret est déjà compromis** : les forks, les clones, les caches et les robots l'ont peut-être déjà récupéré. Seule la **révocation** neutralise le risque. |

**Décision :** on ne réécrit pas l'historique. On révoque, on documente dans `.gitleaksignore` et on empêche la récidive. La réécriture ne se justifierait que pour un dépôt privé, très peu cloné, et toujours **en plus** de la révocation.

### 3. Externalisation des secrets (étape 3)

- `app/config.py` lit chaque valeur avec `os.environ.get("NOM", "")`. Il n'y a plus aucune valeur sensible dans le code, et bandit ne signale plus de B105.
- Un secret d'environnement `SECRET_KEY` a été créé dans l'environnement **production**. Sa valeur est aléatoire (`secrets.token_urlsafe(48)`), générée localement et envoyée directement à GitHub avec `gh secret set … --env production`, sans être ni affichée ni copiée.
- Dans `cd.yml` (job `deploy-production`) et `rollback.yml`, on a ajouté `SECRET_KEY: ${{ secrets.SECRET_KEY }}` dans `env:`. Le secret n'est accessible qu'aux jobs qui déclarent `environment: production`, c'est-à-dire après approbation.
- Dans `scripts/deploy.sh`, on utilise `docker run … -e SECRET_KEY …` **sans valeur** : Docker reprend la variable du job, donc la valeur n'apparaît ni dans la ligne de commande ni dans les journaux. GitHub masque de toute façon les secrets dans les logs.
- Les 9 tests passent toujours : la configuration de test ne dépend d'aucun secret.

![Secret SECRET_KEY de l'environnement production](docs/captures/jour3-etape3-secret-production.png)

### 4. gitleaks en CI et en pre-commit (étape 4)

**Workflow `security.yml`, job `secrets` :** déclenché sur les PR vers `main`, sur les push sur `main`, chaque lundi (`schedule`) et à la main (`workflow_dispatch`). `fetch-depth: 0` récupère tout l'historique. Le job dispose des droits `contents: read` et `pull-requests: write`, ce dernier servant uniquement à commenter la ligne fautive d'une PR.

![Check gitleaks sur la PR #13](docs/captures/jour3-etape4-pr-gitleaks.jpg)

**Le job échoue-t-il alors que les secrets ont été retirés ? Oui, lors d'un scan complet.** Retirer une ligne crée un **nouveau** commit, mais l'ancien commit `4f3377a` existe toujours et contient le secret. Avec `fetch-depth: 0`, gitleaks parcourt tout l'historique et le retrouve. Sur une PR, l'action n'analyse que les commits de la PR, ce qui explique que la PR #13 soit verte. En revanche, le scan complet manuel a échoué :

![Scan complet en échec](docs/captures/jour3-etape4-scan-complet-echec.jpg)

Ce premier scan complet a révélé l'identifiant `aws-access-token` (ligne 9), que gitleaks 8.30 n'avait pas détecté en local (voir section 1). Les deux empreintes des secrets **révoqués** ont été ajoutées dans `.gitleaksignore`, avec leur date (PR #13 puis PR #27) :

```
# STORAGE_SECRET_ACCESS_KEY (app/config.py) - révoquée le 2026-12-02, remplacée par une variable d'environnement
4f3377afca7c5e9459b486e1aac79d4cb94cd302:app/config.py:generic-api-key:10

# STORAGE_ACCESS_KEY_ID (app/config.py) - identifiant de la même paire de clés, révoqué le 2026-12-02
4f3377afca7c5e9459b486e1aac79d4cb94cd302:app/config.py:aws-access-token:9
```

L'empreinte contient le **commit**, le fichier, la règle et la ligne. Elle n'ignore que **cette** occurrence : si le même secret, ou un autre, réapparaît dans un nouveau commit, l'alerte se déclenche à nouveau. C'est plus sûr que d'exclure un fichier entier.

![Scan complet après .gitleaksignore](docs/captures/jour3-etape4-scan-complet-ok.jpg)

**Hook pre-commit.** `.pre-commit-config.yaml` déclare le hook `gitleaks` (v8.30.1), installé avec `pre-commit install`. On a essayé de commiter un faux jeton `ghp_` suivi de 36 caractères : le commit est **refusé** (règle `github-pat`), et le secret ne quitte jamais le poste.

![Commit du faux jeton refusé](docs/captures/jour3-etape4-precommit-refuse.png)

> Le hook est une protection **locale et contournable** (`git commit --no-verify`, ou hook non installé). Lors d'un premier essai, le hook n'était pas installé et le commit est passé. Il a été annulé avant tout push. C'est pourquoi la CI (contrôle obligatoire) et la push protection côté serveur restent indispensables.

**Secret scanning et push protection** sont activés sur le dépôt (`gh api repos/vic0m/vincitasks` : `secret_scanning: enabled`, `secret_scanning_push_protection: enabled`). GitHub refuse un push contenant un jeton reconnu, par exemple un jeton GitHub, AWS ou Slack, **avant** qu'il n'atteigne le dépôt.

![Secret scanning et push protection](docs/captures/jour3-etape4-secret-scanning.png)

**Défense en profondeur obtenue :** hook pre-commit (poste), puis push protection (serveur), puis gitleaks sur chaque PR (check), puis scan complet hebdomadaire (historique).

### 5. Durcissement des workflows (étape 5)

| Mesure | Mise en œuvre | Pourquoi |
|---|---|---|
| `permissions: {}` au niveau du workflow | Les 4 workflows (`ci`, `cd`, `rollback`, `security`). `ci.yml` avait `contents: read` global et a été corrigé. Chaque job déclare ses droits : `contents: read`, plus `packages: write` pour le build, `packages: read` pour les déploiements, `contents: write` uniquement pour `release`, `pull-requests: write` pour gitleaks. | Moindre privilège (R7) : si une étape est compromise, le jeton `GITHUB_TOKEN` ne permet que ce dont ce job a besoin. |
| `persist-credentials: false` | Sur **tous** les `actions/checkout` : aucun job ne fait de `git push`. Le job `release` passe par `gh` avec `GH_TOKEN`, sans checkout. | Par défaut, le jeton est écrit dans `.git/config` et reste lisible par toutes les étapes suivantes, y compris le code des dépendances. |
| Épinglage par SHA | **Toutes** les actions, pas seulement checkout et setup-python : `actions/checkout@11d5960a… # v4.4.0`, `actions/setup-python@a26af69b… # v5.6.0`, `upload-artifact`, `docker/*`, `gitleaks-action`. | Un tag (`v4`) est mobile : si le dépôt de l'action est compromis, il peut pointer vers du code malveillant. Un SHA complet est immuable. La version en commentaire garde la lisibilité et permet à Dependabot de proposer les mises à jour. |
| Pas de `${{ github.event… }}` dans `run:` | Vérifié par recherche : la seule occurrence (`github.event.head_commit.author.name`) est passée par `env:` puis lue avec `"$AUTHOR"`. | Un titre de PR, un nom de branche ou un message de commit est contrôlé par l'attaquant. Injecté dans `run:`, il est interprété par le shell : c'est une **injection de commande**. Via `env:`, ce n'est qu'une donnée. |

![PR #13 : 5 checks verts](docs/captures/jour3-etape5-pr-checks.jpg)

### 6. Dependabot (étape 6)

`.github/dependabot.yml` surveille `pip`, `github-actions` et `docker`, avec une fréquence hebdomadaire et des préfixes de commit conventionnels (`chore(deps)`, `ci(deps)`). Dès la fusion, Dependabot a ouvert **13 PR**, toutes avec la CI et gitleaks verts. **Aucune n'a été fusionnée.**

![PR Dependabot](docs/captures/jour3-etape6-dependabot.jpg)

| Écosystème | PR ouvertes | Analyse |
|---|---|---|
| pip | gunicorn 22.0.0 → 27.0.1, PyYAML 6.0.2 → 6.0.4, Jinja2 3.1.4 → 3.1.6, pytest 8.3.3 → 9.2.0, ruff 0.7.4 → 0.17.6 | Jinja2 et gunicorn corrigent des vulnérabilités connues, donc ce sont des mises à jour **prioritaires** au titre de la règle R3. pytest et ruff ne sont que des outils de développement : ils ne sont pas livrés en production, et ruff peut ajouter de nouvelles règles de lint. |
| github-actions | checkout 4 → 7, setup-python 5 → 7, setup-buildx 3 → 4, login 3 → 4, metadata 5 → 6, build-push 6 → 7, gitleaks-action 2 → 3 | Montées de version **majeures** : il faut relire les notes de version, car les entrées et le comportement peuvent changer. Elles règlent aussi l'avertissement « Node.js 20 is deprecated ». Dependabot conserve le format SHA + commentaire. |
| docker | `python:3.12-slim` → `3.15-slim` | Changement de version de Python : il faut d'abord vérifier la compatibilité des dépendances. La CI ne teste aujourd'hui que 3.11 et 3.12. |

Les PR Dependabot passent par les mêmes contrôles que les PR humaines : CI, gitleaks et revue d'un code owner. Une mise à jour ne peut pas atteindre la production sans revue (R2).

`requests==2.31.0` n'a pas reçu de PR, alors qu'il est concerné par des CVE connues. Dependabot limite le nombre de PR ouvertes simultanément (5 par écosystème par défaut). Le scan de dépendances (`pip-audit`, partie B) prendra le relais pour garantir R3.

### 7. Correspondance avec la PSSI après la partie A

| Règle | État | Preuve |
|---|---|---|
| R1 – aucun secret, révocation sous 24 h | ✅ | Secrets externalisés et révoqués (documentés dans `.gitleaksignore`), gitleaks en pre-commit, en PR et en scan complet, push protection |
| R2 – revue distincte de l'auteur | ✅ (Jour 1-2) | Ruleset et code owners, approbation de l'environnement production avec Prevent self-review |
| R3 – pas de vulnérabilité haute ou critique | 🟡 en cours | Dependabot ouvre les PR. Le contrôle bloquant (`pip-audit`) vient en partie B. |
| R4 – analyse de sécurité à chaque modification | 🟡 en cours | gitleaks bloquant sur chaque PR. Le SAST bloquant (bandit) vient en partie B. |
| R7 – moindre privilège, secrets dans un coffre | ✅ | `permissions: {}` et droits par job, `persist-credentials: false`, secret d'environnement GitHub |

### 8. Difficultés rencontrées

- **Commit avant l'installation du hook.** Le faux jeton a d'abord été commité, car `pre-commit install` n'avait pas été lancé. Le commit, resté local, a été annulé (`git reset`) avant tout push. Leçon : le hook dépend de chaque poste, seule la CI garantit le contrôle.
- **PR impossible à créer.** Le premier push de la branche ne contenait que le commit de test. Les vrais fichiers n'étaient pas commités, la branche était identique à `main` et `gh pr create` refusait. Il a fallu commiter les fichiers du TP, puis repousser.
- **Résultat différent selon la version de gitleaks.** Le scan local (8.30) ne trouvait qu'un secret, le scan CI (8.24) en a trouvé un second. Il a fallu une seconde PR (#27) pour compléter `.gitleaksignore`.
- **`.gitleaksignore` renommé** pendant l'inventaire (pour voir les secrets masqués) et oublié sous le nom `.gitleaksignore.bak`. Il a été remis en place avant le commit.

### Partie B – Pipeline de sécurité

### 9. Workflow `security.yml` complété (étape 7)

**Déclencheurs :** push sur `main`, pull_request vers `main`, `schedule` hebdomadaire (`cron: "0 6 * * 1"`, le lundi à 6 h UTC) et `workflow_dispatch`. Le scan planifié détecte les **nouvelles** CVE publiées sur un code qui, lui, n'a pas changé.

Les 5 jobs tournent **en parallèle**, sans `needs`, pour que chacun donne son verdict même si un autre échoue :

| Job (nom du check) | Outil | Configuration | Bloquant ? | Règle PSSI |
|---|---|---|---|---|
| `secrets` – Secrets (gitleaks) | gitleaks | Partie A, tout l'historique (`fetch-depth: 0`) | Oui | R1 |
| `sast` – SAST (Semgrep) | Semgrep (conteneur `semgrep/semgrep`) | `semgrep scan --config p/python --config p/owasp-top-ten --sarif --output semgrep.sarif`, puis `github/codeql-action/upload-sarif` (permission `security-events: write`) | Non (rapport dans Code scanning) | R4 |
| `bandit` – SAST (Bandit) | Bandit | `bandit -r app wsgi.py --severity-level medium` | Oui | R4 (moyenne et plus = bloquant) |
| `sca` – SCA (pip-audit + Trivy) | pip-audit et Trivy | `pip-audit -r requirements.txt`, puis `trivy-action` avec `scan-type: fs`, `severity: HIGH,CRITICAL`, `ignore-unfixed: true`, `exit-code: "1"` | Oui | R3 |
| `image` – Image (Trivy + SBOM) | Trivy | `docker build`, scan de l'image (mêmes seuils), SBOM `format: cyclonedx` archivé avec `upload-artifact` (`retention-days: 90`) | Oui | R5, R6, R10 |

**Choix de mise en œuvre :**
- **Moindre privilège (R7) :** `permissions: {}` au niveau du workflow. Chaque job n'a que `contents: read`, sauf `sast` (`security-events: write`) et `secrets` (`pull-requests: write`). Toutes les actions sont épinglées par SHA, y compris `trivy-action` et `codeql-action`, et chaque checkout a `persist-credentials: false`.
- **`if: ${{ !cancelled() }}`** sur le second outil du job `sca` et sur la génération du SBOM : si pip-audit ou le scan d'image échoue, on obtient quand même le rapport Trivy et le SBOM. Le job reste rouge, mais aucune preuve n'est perdue.
- **Semgrep non bloquant :** sans l'option `--error`, Semgrep rend le code 0 même avec des résultats. Ses alertes vont dans **Security › Code scanning**, où elles sont suivies (ouvertes, corrigées, rejetées avec justification). Le blocage SAST est assuré par Bandit.
- **Dépôt SARIF ignoré pour Dependabot :** ses PR reçoivent un jeton en lecture seule, l'envoi du SARIF y échouerait systématiquement.

### 10. Contrôles obligatoires et résultats sur le code actuel (étape 8)

Les quatre checks `Secrets (gitleaks)`, `SAST (Bandit)`, `SCA (pip-audit + Trivy)` et `Image (Trivy + SBOM)` ont été ajoutés aux **status checks requis** du ruleset `protection-main`, en plus du lint et des tests. La liste de contournement reste vide.

![Checks requis du ruleset](docs/captures/jour3-etape8-checks-requis.jpg)

**Lancement sur le code actuel** (fusion de la PR #30, commit `01118d6`) : le workflow **échoue**, comme attendu. Secrets et Semgrep sont verts, Bandit, SCA et Image sont rouges.

![Run Security en échec sur main](docs/captures/jour3-etape8-run-echec.jpg)

**Problèmes détectés :**

| Outil | Règle ou CVE | Fichier / composant | Sévérité |
|---|---|---|---|
| Bandit | B608 `hardcoded_sql_expressions` (injection SQL) | `app/routes.py:69` | Moyenne (confiance faible) |
| Bandit | B506 `yaml_load` (désérialisation non sûre) | `app/routes.py:77` | Moyenne (confiance haute) |
| Bandit | B104 `hardcoded_bind_all_interfaces` | `wsgi.py:6` | Moyenne (confiance moyenne) |
| Semgrep | `python.flask.security.injection.tainted-sql-string` | `app/routes.py:69` | Error |
| Semgrep | `python.lang.security.deserialization.avoid-pyyaml-load` | `app/routes.py:77` | Error |
| Semgrep | `python.flask.security.audit.app-run-param-config.avoid_app_run_with_bad_host` | `wsgi.py:6` | Warning |
| Semgrep | `package_managers.dependabot.dependabot-missing-cooldown` (×3) | `.github/dependabot.yml:4`, `:12`, `:20` | Warning |
| pip-audit | PYSEC-2026-2151 | `flask` 3.0.3 (corrigé en 3.1.3) | Non fournie par pip-audit |
| pip-audit | PYSEC-2026-1860, -2044, -2045, -2046, -2320, -3417, -4312 | `werkzeug` 3.0.3 (tout corrigé en 3.1.9) | Non fournie |
| pip-audit | PYSEC-2026-1471, -1472, -1475 | `jinja2` 3.1.4 (corrigé en 3.1.6) | Non fournie |
| pip-audit | PYSEC-2026-1872, -1873, -2275 | `requests` 2.31.0 (corrigé en 2.33.0) | Non fournie |
| Trivy (fs) | aucune vulnérabilité HIGH ou CRITICAL corrigeable | `requirements.txt` | – |
| Trivy (image) | CVE-2026-124851 (divulgation d'information, tampon non initialisé) | paquet Debian `libzstd1` 1.5.7+dfsg-1 (corrigé en 1.5.7+dfsg-1+deb13u1), image de base `python:3.12-slim` (Debian 13.8) | **HIGH** |

Au total : **3 alertes Bandit, 6 alertes Semgrep, 14 vulnérabilités distinctes** dans 4 dépendances Python (pip-audit en affiche 25 lignes, car certaines apparaissent en double sous plusieurs identifiants), et **1 CVE HIGH** dans l'image.

**Onglet Security › Code scanning :** les 6 alertes Semgrep y sont ouvertes sur `main`, avec leur fichier et leur ligne. Elles restent visibles et suivies tant qu'elles ne sont pas corrigées ou rejetées avec une justification.

![Alertes Code scanning](docs/captures/jour3-etape8-code-scanning.jpg)

Le SBOM CycloneDX est archivé avec le run, 90 jours (R6, R10) :

![SBOM archivé](docs/captures/jour3-etape8-sbom-artefact.jpg)

**Le blocage fonctionne.** Une PR ouverte (ici la mise à jour Dependabot de gunicorn) affiche les nouveaux checks comme **Required**, et la fusion est bloquée :

![PR bloquée par les checks requis](docs/captures/jour3-etape8-pr-bloquee.jpg)

**Analyse :**
- **Bandit et Semgrep confirment les mêmes trois failles de code**, aux mêmes lignes : injection SQL, `yaml.load` et écoute sur `0.0.0.0`. L'injection SQL est la plus grave, car `q` vient directement de l'URL (`/tasks/search?q=…`) : un attaquant peut lire ou modifier toute la base. `yaml.load` avec `yaml.Loader` permet d'instancier des objets Python arbitraires, ce qui peut aller jusqu'à l'exécution de code à distance, via la route `/tasks/import`.
- **Faux négatif de Bandit :** `wsgi.py` lance `app.run(…, debug=True)`. Le débogueur Werkzeug permet d'exécuter du code depuis le navigateur. Bandit a une règle pour ça (B201, sévérité haute), mais elle ne se déclenche que si le fichier importe `flask` directement. Ici l'application vient de `create_app()`, donc Bandit ne la voit pas. Semgrep signale bien la ligne, mais pour l'hôte. Ce bloc ne sert qu'en développement, puisque l'image lance gunicorn, mais il doit être corrigé. **Aucun outil seul n'est exhaustif.**
- **pip-audit et Trivy ne sont pas d'accord :** 14 vulnérabilités pour l'un, 0 pour l'autre sur le même `requirements.txt`. pip-audit interroge la base PyPA/OSV et **bloque quelle que soit la sévérité**. Trivy utilise sa propre base et ne retient que HIGH et CRITICAL avec correctif, ce qui correspond exactement à R3. pip-audit est donc plus strict que la PSSI. C'est acceptable, puisque les correctifs existent tous, mais une dérogation (R8) pourrait être nécessaire si une montée de version était impossible.
- **La faille de l'image ne vient pas de notre code**, mais de l'image de base. Corriger le code ne suffit pas : il faut reconstruire régulièrement l'image sur une base à jour. Le scan hebdomadaire et les PR Dependabot `docker` servent à ça (R5).

**Pistes de correction pour la partie C :**
- requête paramétrée (`… WHERE title LIKE ?`, avec `f"%{q}%"` en paramètre) ;
- `yaml.safe_load` ;
- `wsgi.py` limité à `127.0.0.1` et sans `debug=True` ;
- montée de version de Flask, Werkzeug, Jinja2 et requests (les PR Dependabot existent déjà en partie) ;
- reconstruction de l'image sur une base corrigée ;
- `cooldown` dans `dependabot.yml`.

### 11. Correspondance avec la PSSI après la partie B

| Règle | État | Preuve |
|---|---|---|
| R1 – aucun secret | ✅ | gitleaks requis sur chaque PR, plus le scan hebdomadaire |
| R3 – pas de vulnérabilité haute ou critique corrigeable | ✅ contrôle en place, ❌ non conforme aujourd'hui | pip-audit et Trivy requis : 14 vulnérabilités Python et 1 CVE HIGH dans l'image bloquent la livraison |
| R4 – analyse à chaque modification, moyenne et plus bloquante | ✅ contrôle en place, ❌ non conforme aujourd'hui | Bandit requis : 3 anomalies moyennes. Semgrep en complément dans Code scanning. |
| R5 – image minimale, non root, analysée | ✅ | `python:3.12-slim`, UID 10001 (Jour 2), scan Trivy requis |
| R6 – SBOM par version | 🟡 partiel | SBOM CycloneDX produit à chaque run. Il reste à le joindre à chaque release (partie C). |
| R10 – preuves conservées 90 jours | ✅ | SBOM et rapports archivés 90 jours |

Le pipeline **applique désormais automatiquement** la PSSI, et c'est précisément pour ça que `main` est bloquée : plus aucune modification ne peut être fusionnée tant que les failles détectées ne sont pas corrigées.

### 12. Difficultés rencontrées (partie B)

- **Ordre des opérations.** Une fois les quatre checks requis, **toute** PR est bloquée, y compris une PR qui ne modifie que la documentation, puisque Bandit, SCA et Image échouent sur le code de `main`. La PR de ce rapport (#31) n'a donc pu être fusionnée qu'après les corrections de la section 13. En entreprise, on introduirait un nouveau contrôle bloquant en deux temps : d'abord en mode rapport, le temps de corriger l'existant, puis en mode bloquant.
- **Résultats divergents entre outils** (pip-audit et Trivy, Bandit et Semgrep) : il a fallu comprendre les bases de données et les seuils de chacun avant de conclure.

### 13. Correction des failles (PR #32)

Pour débloquer `main` sans contourner les contrôles (la liste de contournement reste vide), toutes les anomalies bloquantes ont été corrigées dans une PR dédiée, soumise aux mêmes checks et à la même revue :

| Problème | Correction | Test de non-régression |
|---|---|---|
| Injection SQL, `routes.py:69` (Bandit B608, Semgrep `tainted-sql-string`) | Requête paramétrée : `WHERE title LIKE ?` avec `f"%{q}%"` en paramètre. La saisie est traitée comme une donnée, jamais comme du SQL. | `test_search_injection_sql` : `?q=' OR '1'='1` renvoie une liste vide au lieu de toutes les tâches |
| `yaml.load`, `routes.py:77` (Bandit B506, Semgrep `avoid-pyyaml-load`) | `yaml.safe_load`, qui ne construit que des types simples. Un YAML invalide ou qui n'est pas une liste renvoie une erreur 400. | `test_import_yaml_refuse_objet_python` : la balise `!!python/object/apply:os.system` est refusée (400). `test_import_yaml` : un import normal fonctionne. |
| `wsgi.py:6`, `0.0.0.0` et `debug=True` (Bandit B104, Semgrep, faux négatif B201) | Le serveur de développement écoute sur `127.0.0.1`, sans le débogueur Werkzeug. La production utilise gunicorn (Dockerfile), qui n'est pas concerné. | – |
| 14 vulnérabilités pip-audit | Flask 3.0.3 → **3.1.3**, Werkzeug 3.0.3 → **3.1.9**, Jinja2 3.1.4 → **3.1.6**, requests 2.31.0 → **2.34.2** | Les 12 tests passent avec les nouvelles versions |
| CVE-2026-124851, `libzstd1` (Trivy image, HIGH) | `apt-get upgrade` dans l'étape finale du Dockerfile : on applique les correctifs Debian publiés après la construction de l'image `python:3.12-slim`, puis on nettoie le cache apt. | Scan Trivy local : 0 vulnérabilité HIGH ou CRITICAL |
| `dependabot-missing-cooldown` ×3 (Semgrep) | `cooldown: default-days: 7` : Dependabot attend 7 jours avant de proposer une nouvelle version, le temps qu'une version piégée soit détectée et retirée. Une première tentative à 5 jours a été refusée par Semgrep, qui a commenté la PR : la valeur recommandée est d'au moins 7 jours. | – |

**Résultat :** sur la PR #32, les **9 checks sont verts** (lint, 2 tests, gitleaks, Semgrep, Bandit, pip-audit + Trivy, Trivy image + SBOM). Après fusion, le workflow Security est **entièrement vert sur `main`** :

![Security vert sur main après corrections](docs/captures/jour3-etape8-security-vert.jpg)

Les 6 alertes Semgrep sont fermées automatiquement (« closed as fixed ») dans Code scanning, et il ne reste aucune alerte ouverte. `main` est de nouveau conforme aux règles R1, R3, R4 et R5.

![Alertes Code scanning corrigées](docs/captures/jour3-etape8-alertes-corrigees.jpg)

> Remarque de processus : le commit qui a porté le délai à 7 jours a **annulé les approbations** déjà données sur la PR #32 (règle « dismiss stale approvals » du Jour 1), et les 3 commentaires de Semgrep devaient être **résolus** avant la fusion (règle « conversation resolution »). Les binômes ont donc relu et ré-approuvé la version finale : c'est la règle R2 appliquée jusqu'au bout.

**Limite :** `apt-get upgrade` rend la construction moins reproductible, puisque deux constructions à des dates différentes peuvent installer des versions différentes. L'alternative propre est de reconstruire sur une image de base plus récente, épinglée par digest. Dependabot (écosystème `docker`) proposera ces mises à jour chaque semaine.

### Partie C – Remédiation, non-régression et conformité

### 14. Correction du code et tests de non-régression (étape 9)

Les corrections elles-mêmes ont été faites dès la partie B (PR #32, section 13), parce que les checks rendus obligatoires bloquaient toutes les PR. La partie C les formalise sur la branche `fix/securite`. Les tests de sécurité sont regroupés dans **`tests/test_security.py`**, un test au moins par faille :

| Faille | Test de non-régression | Ce qu'il vérifie |
|---|---|---|
| Injection SQL (`/tasks/search`) | `test_recherche_injection_sql_ne_renvoie_rien` | `?q=' OR '1'='1` ne renvoie **aucune** tâche |
| Injection SQL | `test_recherche_apostrophe_ne_provoque_pas_d_erreur` | une apostrophe (`L'audit`) est traitée comme une donnée : réponse 200, sans erreur SQL |
| Désérialisation YAML (`/tasks/import`) | `test_import_yaml_refuse_objet_python` | `!!python/object/apply:os.system` est **refusé (400)** |
| Désérialisation YAML | `test_import_yaml_refuse_document_non_liste` | un document qui n'est pas une liste est refusé (400) |
| Serveur de développement | `test_serveur_dev_sans_debug` | l'appel `app.run(...)` de `wsgi.py` n'a pas `debug=True`. Le test lit l'arbre syntaxique du fichier (`ast`), sans démarrer le serveur. |
| Serveur de développement | `test_serveur_dev_pas_sur_toutes_les_interfaces` | `app.run(...)` n'écoute pas sur `0.0.0.0` |

**Méthode « test d'abord » : échec puis succès.** Les tests ont été exécutés sur le **code d'origine** (commit `01118d6`, avant la PR #32, dans un `git worktree` séparé), puis sur le code corrigé.

Sur le code d'origine, **les 6 tests échouent** :

```
>       assert resp.get_json() == []
E       AssertionError: assert [{'done': Fal...fidentielle'}] == []     ← l'injection renvoie toutes les tâches
>       assert client.post("/tasks/import", data=charge).status_code == 400
E       assert 201 == 400                                               ← os.system a été EXÉCUTÉ
E       AssertionError: assert True is not True                         ← debug=True
E       AssertionError: assert '0.0.0.0' not in ('0.0.0.0', '::')       ← écoute sur toutes les interfaces
FAILED tests/test_security.py::test_recherche_injection_sql_ne_renvoie_rien
FAILED tests/test_security.py::test_recherche_apostrophe_ne_provoque_pas_d_erreur
FAILED tests/test_security.py::test_import_yaml_refuse_objet_python
FAILED tests/test_security.py::test_import_yaml_refuse_document_non_liste
FAILED tests/test_security.py::test_serveur_dev_sans_debug
FAILED tests/test_security.py::test_serveur_dev_pas_sur_toutes_les_interfaces
6 failed in 0.45s
```

Sur le code corrigé, **toute la suite passe** (10 tests fonctionnels et 6 tests de sécurité) :

```
................                                                         [100%]
16 passed in 0.32s
```

Le cas de l'import YAML est le plus parlant. Sur l'ancien code, le test reçoit **201** : la charge `os.system('echo VULNERABLE')` a réellement été exécutée sur la machine de test. C'est une exécution de code à distance, démontrée par un simple test unitaire.

Ces tests font partie de la CI (`Tests (Python 3.11)` et `Tests (Python 3.12)`, checks requis sur `main`). Si une faille est réintroduite, la fusion est bloquée, même si les outils d'analyse statique la manquent, comme Bandit l'a fait pour `debug=True`.

### 15. Mise à jour des dépendances (étape 10)

| Paquet | Avant | Après | Vulnérabilités corrigées (pip-audit) |
|---|---|---|---|
| Flask | 3.0.3 | **3.1.3** | PYSEC-2026-2151 |
| Werkzeug | 3.0.3 | **3.1.9** | 7 (PYSEC-2026-1860, -2044, -2045, -2046, -2320, -3417, -4312) |
| Jinja2 | 3.1.4 | **3.1.6** | 3 (PYSEC-2026-1471, -1472, -1475) |
| requests | 2.31.0 | **2.34.2** | 3 (PYSEC-2026-1872, -1873, -2275) |
| gunicorn, PyYAML | 22.0.0, 6.0.2 | inchangés | aucune vulnérabilité connue |

Vérifications : `pip-audit -r requirements.txt` renvoie **« No known vulnerabilities found »**, et les 16 tests passent. Les versions ont été choisies avec pip-audit (version minimale corrigée) et l'index PyPI (dernière version de la même branche majeure). Les PR Dependabot qui changent de version majeure, comme gunicorn 27 ou pytest 9, sont volontairement laissées ouvertes : elles demandent une revue des changements cassants et ne corrigent aucune faille détectée.

### 16. Documenter une exception : `.trivyignore` (étape 11)

**Aucune vulnérabilité réelle ne reste sans correctif applicable :** après les corrections, Trivy ne remonte aucune faille HIGH ou CRITICAL, ni dans les dépendances ni dans l'image. Le fichier `.trivyignore` contient donc une **exception fictive**, avec l'identifiant inexistant `CVE-0000-00001`, qui sert uniquement à démontrer le format :

```
# Identifiant   : CVE-0000-00001 (fictif)
# Composant     : libexemple 1.2.3 (paquet Debian de l'image python:3.12-slim)
# Sévérité      : HIGH
# Justification : correctif publié en amont mais pas encore disponible dans Debian 13 ;
#                 la fonction vulnérable n'est jamais appelée par VinciTasks.
# Compensation  : scan hebdomadaire ; Dependabot (docker) proposera l'image corrigée.
# Validé par    : RSSI VinciTasks (fictif), le 2026-12-02
# Expiration    : 2027-01-01 (30 jours, règle R8)
CVE-0000-00001 exp:2027-01-01
```

- **L'expiration est appliquée automatiquement par Trivy** (`exp:AAAA-MM-JJ`) : après le 2027-01-01, l'entrée est ignorée, la faille est de nouveau signalée et le pipeline redevient bloquant. Une dérogation ne peut donc pas devenir permanente par oubli (R8).
- Le fichier est passé explicitement aux deux scans Trivy (`trivyignores: .trivyignore`). Comme toute modification du dépôt, un ajout d'exception passe par une PR relue par un code owner, ce qui trace la validation (R2).
- Format vérifié en local : Trivy lit le fichier sans erreur, et le scan de l'image reste à 0.

**Limite :** le champ « Validé par » n'est qu'un commentaire, GitHub ne vérifie pas que le RSSI a réellement validé l'exception. Pour l'imposer, il faudrait ajouter le RSSI comme code owner de `.trivyignore` et de `.gitleaksignore` dans `CODEOWNERS`.

### 17. Matrice de conformité PSSI (étape 12)

| Règle | Contrôle automatisé | Où dans le pipeline | Preuve produite | Limite ou risque résiduel |
|---|---|---|---|---|
| **R1** Aucun secret, révocation sous 24 h | gitleaks (historique complet), hook pre-commit gitleaks, secret scanning et push protection GitHub | Poste (pre-commit), push (push protection), PR et `main` (job `secrets`, **requis**), scan complet chaque lundi | Logs et SARIF gitleaks, alertes Secret scanning, `.gitleaksignore` daté | Le hook est contournable (`--no-verify`, non installé). Un secret de faible entropie (`SECRET_KEY` lisible) échappe à gitleaks. **La révocation sous 24 h reste une procédure humaine**, non automatisée. |
| **R2** Revue par une personne distincte, approbation tracée avant déploiement | Ruleset `protection-main` (PR obligatoire, approbation d'un code owner, dismiss stale approvals, conversations résolues, bypass vide), environnement `production` (required reviewers et prevent self-review) | Fusion dans `main`, job `deploy-production` et workflow `rollback.yml` | Historique des reviews de PR, journal des déploiements de l'environnement (qui a approuvé, quand) | Une approbation de complaisance reste possible. La qualité de la relecture n'est pas mesurable. |
| **R3** Aucune vulnérabilité haute ou critique corrigeable en production | pip-audit (toutes sévérités) et Trivy fs (HIGH et CRITICAL, `ignore-unfixed`), Dependabot | Job `sca` (**requis**), scan hebdomadaire, PR Dependabot | Logs pip-audit et Trivy, PR Dependabot | **Une CVE publiée après le déploiement** n'est détectée que par le scan du lundi, et ne bloque que les futures PR : l'image déjà en production n'est pas reconstruite automatiquement. Les bases de vulnérabilités divergent selon les outils (section 10). |
| **R4** Analyse de sécurité à chaque modification, moyenne et plus bloquante | Bandit (`--severity-level medium`), Semgrep (`p/python`, `p/owasp-top-ten` et la règle maison `.semgrep/flask-debug.yml`), tests de `tests/test_security.py` | Jobs `bandit` (**requis**) et `sast` (rapport), jobs de tests (**requis**) | Logs Bandit, alertes **Security › Code scanning** (SARIF), résultats pytest | **Semgrep n'est pas bloquant**, donc une alerte « Error » de Semgrep seule ne bloque pas. Faux négatifs prouvés (Bandit B201). L'analyse statique ne voit pas les failles de logique métier. |
| **R5** Image minimale maintenue, sans root, analysée avant publication | Trivy image (HIGH et CRITICAL), `python:3.12-slim` et `apt-get upgrade`, `USER 10001` dans le Dockerfile | Job `image` (**requis**) sur chaque PR | Logs Trivy image, `docker inspect` (UID 10001, Jour 2) | **Le scan est fait par `security.yml`, pas par `cd.yml`** : l'image publiée sur GHCR est reconstruite séparément. Elle est issue du même commit, mais n'est pas scannée elle-même. Aucun contrôle automatique ne vérifie l'absence de root. **Proposition :** scanner l'image construite dans `cd.yml`, avant le push, et ajouter un test qui vérifie `User != root`. |
| **R6** SBOM produit et conservé pour chaque version livrée | Trivy `format: cyclonedx` | Job `image` à chaque run | Artefact `sbom-cyclonedx`, conservé 90 jours | **Partielle** : le SBOM est lié au run de sécurité, pas à la release. Il expire après 90 jours alors qu'une version peut rester en production plus longtemps. **Proposition :** générer le SBOM dans `cd.yml` et l'attacher à la release GitHub (`gh release upload`), voire comme attestation de l'image (`cosign attest`). |
| **R7** Moindre privilège des pipelines, secrets dans un coffre | `permissions: {}` puis droits par job, `persist-credentials: false`, actions épinglées par SHA, secret d'environnement `SECRET_KEY` | Les 4 workflows, environnement `production` | Fichiers de workflow (revus par un code owner), secrets visibles par nom seulement dans l'environnement `production` | Les secrets d'environnement GitHub ne sont pas un vrai coffre : pas de rotation automatique ni de journal d'accès détaillé. **Proposition :** un coffre (Vault ou gestionnaire cloud) avec fédération OIDC, sans secret stocké dans GitHub. |
| **R8** Dérogation justifiée, validée par le RSSI, 30 jours maximum | `.trivyignore` avec `exp:` (expiration appliquée par Trivy), `.gitleaksignore` | Jobs `sca` et `image`, job `secrets` | Fichiers d'exception versionnés, PR de l'exception | **Partielle** : la validation RSSI n'est qu'un commentaire, et `.gitleaksignore` n'a pas d'expiration. Aucune exception n'existe pour Bandit (`# nosec` pas encadré). **Proposition :** RSSI en code owner des fichiers d'exception, et une règle Semgrep qui interdit `# nosec` sans référence de dérogation. |
| **R9** Tests de sécurité dynamiques en recette avant la production | **Non couverte** | – | – | Aucun DAST aujourd'hui : seul un test de fumée (`/health`) tourne en recette. **Proposition :** ajouter dans `cd.yml`, entre `deploy-recette` et `deploy-production`, un job **OWASP ZAP baseline** (`zaproxy/action-baseline`) contre l'application de recette, bloquant sur les alertes moyennes ou plus. La production en dépend (`needs`), et le rapport ZAP est archivé 90 jours. |
| **R10** Journaux et preuves conservés au moins 90 jours | Rétention des journaux et artefacts du dépôt réglée sur **90 jours** (vérifié par l'API : `"days": 90`), `retention-days: 90` sur le SBOM | Réglage du dépôt, et tous les workflows | Journaux Actions, artefacts, SARIF dans Code scanning, historique des PR | **90 jours est aussi le maximum** pour un dépôt public : les preuves disparaissent ensuite. Supprimer un run efface ses preuves. **Proposition :** exporter les preuves (SBOM, SARIF, rapports) vers un stockage externe immuable (bucket avec verrouillage d'objets) pour un audit au-delà de 90 jours. |

**Synthèse :**
- **R1, R2, R3, R4, R5, R7 et R10** sont couvertes automatiquement, avec les limites indiquées.
- **R6 et R8** sont **partielles**.
- **R9 n'est pas couverte** : c'est le sujet du DAST (Jour 4).

### 18. Bonus réalisé : règle Semgrep personnalisée

Le fichier `.semgrep/flask-debug.yml` interdit `debug=True` (`app.run(..., debug=True)`, `app.debug = True`, `app.config["DEBUG"] = True`), avec la sévérité ERROR et la référence CWE-489. Il est chargé par le job `sast` (`--config .semgrep/`).

Il **comble le faux négatif de Bandit** (section 10) : Bandit ne signalait pas `debug=True`, parce que `wsgi.py` n'importe pas `flask` directement. Vérification en local : la règle détecte la ligne 6 de l'**ancien** `wsgi.py` et ne signale rien sur le nouveau.

Les deux autres bonus ne sont pas réalisés : CodeQL avec `security-extended`, et la signature de l'image avec cosign en mode sans clé. Cosign répondrait à la limite R5 et R6 sur l'intégrité de l'image livrée.

### 19. Revue finale du Jour 3 (2026-12-02)

**Vérifications automatiques sur `main`** (commit `ee19799`, fusion de la PR #34) :

| Vérification | Résultat |
|---|---|
| `pytest` (10 tests fonctionnels et 6 tests de sécurité) | ✅ 16 passed |
| `ruff check .` | ✅ All checks passed |
| `bandit -r app wsgi.py --severity-level medium` | ✅ aucune anomalie (et plus aucun B105) |
| `pip-audit -r requirements.txt` | ✅ No known vulnerabilities found |
| gitleaks sur tout l'historique (avec `.gitleaksignore`) | ✅ no leaks found |
| Workflow **Security** sur `main` (5 jobs) | ✅ success |
| Workflow **CI** sur `main` | ✅ success |
| Security › Code scanning | ✅ 0 alerte ouverte (6 « closed as fixed ») |
| Security › Secret scanning | ✅ 0 alerte ouverte |
| Ruleset `protection-main` | ✅ 7 checks requis, liste de contournement vide |
| `permissions: {}` au niveau des 4 workflows | ✅ |
| `persist-credentials: false` | ✅ 11 checkouts sur 11 |
| Actions épinglées par SHA de commit complet | ✅ toutes, aucune exception |
| `${{ github.event… }}` dans un `run:` | ✅ aucun : la seule occurrence est dans un `env:` (`cd.yml`) |
| SBOM CycloneDX archivé | ✅ artefact `sbom-cyclonedx`, expiration au 2027-03-02 (90 jours) |

**Correspondance avec la grille d'évaluation :**

| Critère | Où dans le dépôt | Sections du rapport |
|---|---|---|
| Inventaire des secrets et procédure de remédiation (révocation d'abord, historique) | `app/config.py` (historique, commit `4f3377a`) | 1, 2 |
| Secrets externalisés, gitleaks en CI (historique complet) et en pre-commit | `app/config.py`, `scripts/deploy.sh`, `security.yml` (job `secrets`), `.pre-commit-config.yaml`, `.gitleaksignore` | 3, 4 |
| Workflows durcis : permissions par job, épinglage SHA, persist-credentials | `.github/workflows/*.yml` | 5 |
| `security.yml` : SAST avec SARIF, Bandit, SCA, scan d'image, SBOM archivé | `security.yml` (jobs `sast`, `bandit`, `sca`, `image`) | 9 |
| Contrôles obligatoires sur `main` et liste argumentée des problèmes détectés | ruleset `protection-main` | 10 |
| Failles corrigées avec tests de non-régression (échec puis succès) | `app/routes.py`, `wsgi.py`, `requirements.txt`, `Dockerfile`, `tests/test_security.py` | 13, 14, 15 |
| Matrice de conformité PSSI complète, limites identifiées | `.trivyignore`, `RAPPORT.md` | 16, 17 |

**Points d'attention restants :**
- **Mise en production des corrections.** Aucun déploiement en production n'a abouti depuis la PR #12 (Jour 2). Les CD suivants ont été annulés ou attendent encore l'approbation, parce que plusieurs fusions se sont succédé dans la journée. Tant que le dernier CD n'est pas approuvé par un binôme, la production tourne avec l'ancien code, vulnérable, et sans `SECRET_KEY` : **R3 n'est donc respectée qu'après cette approbation.** C'est la limite de R2 vue sous un autre angle : l'approbation humaine protège la production, mais elle peut aussi retarder un correctif de sécurité. Pour un correctif de sécurité, il faudrait une procédure d'approbation accélérée, avec plusieurs approbateurs disponibles et des notifications (voir l'exercice d'incident du Jour 2).
- **PR Dependabot ouvertes (11).** Ce sont des montées de version majeure (gunicorn 27, pytest 9, ruff 0.17, actions `checkout` v7, `setup-python` v7, `docker/*`, `gitleaks-action` v3). Elles ne corrigent aucune faille détectée et demandent une revue des changements cassants : elles sont volontairement laissées ouvertes, conformément à la consigne.
- **Dépréciations annoncées dans les journaux.** « Node.js 20 is deprecated » (actions en v4/v5/v6) et « CodeQL Action v3 will be deprecated in December 2026 ». La consigne impose `upload-sarif@v3`. Les PR Dependabot des actions préparent déjà la migration.

## Jour 4 – DAST, non-régression, performance du pipeline
