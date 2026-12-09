# Excel vers Garmin — mode d'emploi

Cette appli prend un fichier Excel de séances de course à pied et les met dans
ton calendrier **Garmin Connect**. Ta montre les récupère ensuite toute seule.

## 1. Installation (une seule fois)

1. Copie le dossier `garmin-excel` où tu veux (par exemple dans *Documents*).
2. Double-clique sur **`INSTALLER.bat`**.
   - Si Python n'est pas sur l'ordinateur, il est installé automatiquement.
   - Une fenêtre noire affiche la progression ; attends « Installation terminée ! ».
3. Une icône **« Excel vers Garmin »** apparaît sur le Bureau.

> Si Windows affiche « Windows a protégé votre ordinateur », clique sur
> *Informations complémentaires* puis *Exécuter quand même*.

## 2. Utilisation

1. Double-clique sur **« Excel vers Garmin »** sur le Bureau
   (ou fais glisser ton fichier Excel sur l'icône).
2. **Choisir le fichier…** : prends ton fichier Excel.
   La liste des séances apparaît. À droite : ce qui sera sur la montre.
3. Choisis les jours : séance 1 le *mardi*, séance 2 le *jeudi*, séance 3 le *dimanche*
   (modifiable). La date de l'Excel doit être le **lundi** de la semaine.
4. Coche ou décoche les séances (clic sur la case ☑ / ☐).
   - Les séances déjà passées sont décochées.
   - Une séance **en rouge** contient une ligne que l'appli n'a pas comprise :
     corrige-la dans l'Excel puis rouvre le fichier.
5. **Se connecter…** : e-mail et mot de passe Garmin Connect (une seule fois :
   la connexion est mémorisée). Si Garmin envoie un code par e-mail/SMS, l'appli le demande.
6. **Envoyer vers Garmin Connect**.
7. Sur le téléphone, ouvre l'appli Garmin Connect et synchronise la montre.
   Les séances sont dans *Entraînement > Calendrier* et sur la montre le jour prévu.

Si tu renvoies le même fichier, l'appli repère les séances déjà envoyées
(même nom) et te demande si tu veux les renvoyer.

## 3. Écrire les séances dans Excel

Modèles prêts à copier dans le dossier `modeles` :
`modele_planning.xlsx` (plan sur plusieurs semaines, avec une feuille d'aide)
et `modele_une_seance.xlsx` (une seule séance).

Colonnes : `semaine`, `date` (le lundi), `phase`, `séance 1`, `séance 2`, `séance 3`.
Seules les colonnes « séance » sont obligatoires. Une cellule = une séance.

```
-10 min échauffement
-5 fois:
       -1' allure 5'00/km
       -1' de récup active
-10 min récup
```

| Tu écris | Sur la montre |
|---|---|
| `-10 min échauffement` | Échauffement 10 min |
| `-15 min 5'40/km` | 15 min à 5'30–5'50/km (marge ±10 s) |
| `-6 fois:` + lignes décalées | Répéter 6 fois |
| `6x1000m à 5'25/km / 1'30 récup` | Répéter 6 fois 1 km + 1'30 récup |
| `-10 min récup` (en dernier) | Retour au calme 10 min |
| `50min`, `1h10`, `8km` | Course libre |
| `10km allure 5'40` | 10 km à 5'40 |
| `13km dont 4km à 5'50/km` | 4,5 km facile + 4 km à 5'50 + 4,5 km facile |
| `10km EF + 6km à 5'40/km` | 10 km libre puis 6 km à 5'40 |
| `SEMI` / `MARATHON` | 21,1 km / 42,2 km |
| Ligne finissant par `:` ou commençant par `Objectif` | Note (pas une étape) |

Durées : `1'`, `1'30`, `10 min`, `1h`. Distances : `200m`, `8km`.

## 4. En cas de souci

| Message | Que faire |
|---|---|
| Connexion refusée | Vérifie e-mail et mot de passe sur connect.garmin.com |
| Trop d'essais | Garmin bloque un moment : attends une heure |
| Fichier ouvert dans Excel | Ferme le fichier dans Excel et recommence |
| Séance en rouge | La ligne en cause est affichée à droite : réécris-la comme dans le tableau ci-dessus |

Le détail technique des erreurs est enregistré dans
`%APPDATA%\ExcelVersGarmin\erreurs.log` (utile pour la personne qui t'aide).

**Se déconnecter** efface la connexion mémorisée sur cet ordinateur.
Le mot de passe, lui, n'est jamais enregistré.
