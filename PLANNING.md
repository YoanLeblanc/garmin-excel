# Planning — Excel → Garmin Connect

Objectif : une appli Windows, utilisable par quelqu'un qui ne connaît rien au
développement, qui lit un fichier Excel de séances de course à pied (un plan
complet comme *Planning Irène.xlsx*, ou une seule séance au même format) et
envoie chaque séance dans Garmin Connect, rangée au bon jour du calendrier.
La montre récupère ensuite les séances toute seule à la synchronisation.

Légende : ✅ fait · 🟡 à faire avec toi · ⬜ plus tard (option)

## Phase 0 — Cadrage ✅
| # | Tâche | État |
|---|-------|------|
| 0.1 | Analyser le fichier Excel (colonnes semaine / date / phase / séance 1-3, texte libre) | ✅ |
| 0.2 | Choisir la technique : Python + bibliothèque `garminconnect` (pas d'API officielle Garmin ouverte aux particuliers) | ✅ |
| 0.3 | Vérifier que la bibliothèque fonctionne sur ce PC (blocage Smart App Control) | ✅ |

## Phase 1 — Lire l'Excel ✅
| # | Tâche | État |
|---|-------|------|
| 1.1 | Trouver la ligne d'en-tête (« séance … », « semaine », « date », « phase ») où qu'elle soit | ✅ |
| 1.2 | Lire chaque séance avec sa semaine, sa date de début de semaine et sa phase | ✅ |
| 1.3 | Accepter un fichier qui ne contient qu'une séance (avec ou sans en-tête) | ✅ |

## Phase 2 — Comprendre le texte des séances ✅
| # | Tâche | État |
|---|-------|------|
| 2.1 | Échauffement / récup / retour au calme : `-10 min échauffement`, `-10 min récup` | ✅ |
| 2.2 | Répétitions : `-5 fois:` suivi des lignes en retrait | ✅ |
| 2.3 | Durées (`1'`, `1'30`, `10 min`, `1h`, `1h10`) et distances (`200m`, `8km`, `semi`) | ✅ |
| 2.4 | Allures cibles (`allure 5'00/km`, `à 5'40`) → plage de ±10 s/km sur la montre | ✅ |
| 2.5 | Séances d'une ligne : `50min`, `10km allure 5'40`, `13km dont 4km à 5'50/km`, `10km EF + 6km à 5'40/km` | ✅ |
| 2.6 | Lignes de titre/commentaire (`Run en début de semaine 40min:`, `OBJECTIF …`) gardées en note | ✅ |
| 2.7 | Signaler clairement toute ligne non comprise (la séance est alors décochée) | ✅ |
| 2.8 | Tests automatiques sur toutes les séances du planning d'Irène | ✅ |

## Phase 3 — Parler à Garmin Connect ✅ (code) / 🟡 (test réel)
| # | Tâche | État |
|---|-------|------|
| 3.1 | Traduire une séance en « entraînement » Garmin (étapes, répétitions, cibles d'allure) | ✅ |
| 3.2 | Connexion e-mail + mot de passe, code de vérification (MFA) si activé | ✅ |
| 3.3 | Mémoriser la connexion (on ne retape pas le mot de passe à chaque fois) | ✅ |
| 3.4 | Envoyer la séance et la placer dans le calendrier Garmin | ✅ |
| 3.5 | Ne pas créer de doublon si on renvoie le même fichier | ✅ |
| 3.6 | **Test réel avec tes identifiants sur UNE séance** | 🟡 |
| 3.7 | Vérifier sur la montre après synchronisation (étapes, allures, répétitions) | 🟡 |

## Phase 4 — Interface très simple ✅
| # | Tâche | État |
|---|-------|------|
| 4.1 | Fenêtre unique : « Choisir le fichier Excel » → aperçu → « Envoyer vers Garmin » | ✅ |
| 4.2 | Aperçu lisible de chaque séance (ce qui sera sur la montre) avec cases à cocher | ✅ |
| 4.3 | Choix des jours de la semaine pour séance 1 / 2 / 3 (par défaut mardi / jeudi / dimanche) | ✅ |
| 4.4 | Messages d'erreur en français compréhensible | ✅ |

## Phase 5 — Installation en un clic ✅
| # | Tâche | État |
|---|-------|------|
| 5.1 | `INSTALLER.bat` : installe Python si absent, les dépendances, et un raccourci sur le Bureau | ✅ |
| 5.2 | Raccourci « Excel vers Garmin » sur le Bureau (pas de fenêtre noire) | ✅ |
| 5.3 | Fichiers modèles : plan complet et séance unique | ✅ |
| 5.4 | Guide utilisateur `README.md` | ✅ |
| 5.5 | Version Mac : `INSTALLER.command` (installe Python officiel si besoin) et appli « Excel vers Garmin » sur le Bureau | ✅ |
| 5.6 | **Tester l'installation sur un vrai Mac** (pas de Mac disponible pour le développement) | 🟡 |

## Phase 6 — Recette avec toi 🟡
| # | Tâche | État |
|---|-------|------|
| 6.1 | Envoyer 1 séance de test, vérifier dans Garmin Connect puis sur la montre | 🟡 |
| 6.2 | Ajuster les choix par défaut (jours, marge d'allure, noms des séances) selon ton retour | 🟡 |
| 6.3 | Envoyer le plan complet | 🟡 |
| 6.4 | Tester l'installation sur le PC d'Irène (si c'est elle qui l'utilisera) | 🟡 |

## Phase 7 — Améliorations possibles ⬜
| # | Tâche | État |
|---|-------|------|
| 7.1 | Export en fichiers `.FIT` à copier sur la montre par câble, sans compte Garmin | ⬜ |
| 7.2 | Autres sports (vélo, natation, renforcement) | ⬜ |
| 7.3 | Cibles en fréquence cardiaque (zones) en plus des allures | ⬜ |
| 7.4 | Colonne « jour » dans l'Excel pour fixer le jour exact de chaque séance | ⬜ |
| 7.5 | Bouton « Supprimer les séances envoyées par l'appli » | ⬜ |

## Choix pris sans toi (modifiables)
- **Jours par défaut** : séance 1 = mardi, séance 2 = jeudi, séance 3 = dimanche (la date de l'Excel est le lundi de la semaine). Modifiables dans la fenêtre.
- **Marge d'allure** : ±10 s/km autour de l'allure écrite (5'00 → 4'50 à 5'10).
- **« EF », « Reprise », « 50min »…** : course sans cible d'allure.
- **« 13km dont 4km à 5'50 »** : 4,5 km facile + 4 km à 5'50 + 4,5 km facile.
- **« SEMI »** : une étape de 21,1 km sans cible (la ligne « OBJECTIF … » devient une note).
- **Nom dans Garmin** : `S01-2 Reprise · 5x1'` (semaine-séance, phase, résumé) ; le texte d'origine est mis en description.
- **Doublons** : si une séance du même nom existe déjà dans Garmin, elle n'est pas renvoyée.
- **Technique** : Python + Tkinter (inclus dans Python) — pas de `.exe`, car Smart App Control bloque les exécutables non signés sur ce PC.
