# Rapport de TP – CI/CD M1

Nom(s) : <à compléter> (binôme avec @lucascoulombel95100-hue)
Dépôt : https://github.com/vic0m/vincitasks

## Jour 1 – Contrôle des changements et premier pipeline

### Règles de protection choisies et justification

Ruleset `protection-main`, statut **Active**, cible : branche par défaut (`main`).

| Règle | Risque couvert |
|---|---|
| Restrict deletions | Empêche la suppression accidentelle ou malveillante de la branche de production. |
| Block force pushes | Empêche de réécrire l'historique de `main` et d'effacer le travail déjà fusionné. |
| Require a pull request before merging (1 approbation) | Aucun code n'arrive sur `main` sans avoir été relu par une autre personne. |
| Dismiss stale approvals on new commits | Un commit ajouté après l'approbation doit être relu à nouveau, sinon on pourrait faire valider un code puis le modifier. |
| Require review from Code Owners | Le responsable désigné dans `CODEOWNERS` (par exemple pour `.github/workflows/`) valide obligatoirement les changements de sa zone. |
| Require conversation resolution | On ne peut pas fusionner en ignorant une remarque de relecture. |
| Bypass list vide | Personne, même l'administrateur du dépôt, ne peut contourner les règles. |

### Preuve du refus de push direct (capture)

![Push direct refusé (GH013)](docs/captures/etape4-push-refuse.png)

### Durée du pipeline avant / après cache

<à compléter aux étapes 8 et 11>

### Difficultés rencontrées

- Le ruleset était actif mais **sans branche cible** : il ne protégeait rien, et deux commits de test ont été poussés directement sur `main`. Corrigé en ajoutant la cible « Default branch », puis les deux commits ont été annulés par `git revert` via une PR (#2). Leçon : toujours vérifier qu'un contrôle fonctionne réellement.
- Le fichier `CODEOWNERS` contenait des pseudos GitHub inexistants, donc le binôme n'était pas reconnu comme Code Owner. Pour fusionner la correction (« œuf et poule » : GitHub lit le CODEOWNERS de `main`), la règle Code Owners a été désactivée temporairement puis réactivée.

## Jour 2 – Build, versionnement et déploiement continu

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
