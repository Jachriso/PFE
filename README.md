# Cabas

Application web et mobile qui permet aux étudiants de commander leurs repas de la semaine.
Un traiteur professionnel cuisine des plats de 5 portions. Les étudiants les retirent en point
relais. Budget visé : 200 € par mois maximum.

Projet de fin d'études, ECE Paris, 2026-2027. Le moteur de recommandation reprend la formule de
notre projet précédent, StudEat (dossier [`studeat/`](studeat/)).

---

## Ce que fait l'appli

Trois profils. Chacun a sa page d'accueil et ses onglets. Le blocage est fait par l'API
(réponse 403), pas seulement en cachant les onglets.

| Profil | Page d'accueil | Onglets | Commande ? |
|---|---|---|---|
| Étudiant | `/semaine` | Ma semaine · Mes commandes · Profil | Oui, lui seul |
| Traiteur | `/prestataire` | Commandes reçues · Profil | Non |
| Administrateur | `/admin` | Administration · Profil | Non |

**Étudiant** (appli web, PWA installable, appli Android / iOS)

- Compte : inscription, connexion, mot de passe oublié.
- Profil rempli une fois : régime, allergies (les 14 allergènes réglementaires), goûts, point relais.
- « Ma semaine » : 8 à 10 plats classés pour lui, au même prix fixe, allergènes affichés sur chaque plat.
  Les plats incompatibles avec son régime ou ses allergies ne peuvent pas être commandés.
- Commande en 3 écrans : choisir ses plats, choisir un jour de retrait par plat et le point relais,
  payer.
- Après le paiement : récapitulatif avec un code de retrait.
- « Mes commandes » : suivi en 4 étapes (commandé, confirmé, prêt, retiré), notes des plats
  retirés, « Signaler un problème ».

**Traiteur** (espace dans l'appli)

- Commandes reçues par jour de retrait et par point relais : plats à préparer, étudiants à servir
  avec leur code de retrait.
- Boutons « Prêt » puis « Remis » sur chaque plat. Exports CSV (bon de production, liste de remise).

**Administrateur** (page Administration de l'appli, puis back-office Wagtail `/cms/`)

- Une seule connexion : la session de l'appli ouvre le back-office. Lien « Retour au site » dans
  le back-office.
- Tableau de bord de la semaine : commandes, plats, payé par les étudiants, payé au traiteur,
  différence pour Cabas ; production par jour de retrait ; tableau « Commandes et argent » (étudiant,
  traiteur, point relais, jours de retrait, payé, coût, différence) ; liste de remise ; exports CSV
  (production, remise, commandes et argent).
- Récapitulatif par étudiant (toutes les semaines), avec export CSV.
- Gestion des comptes, menus, plats, allergènes, traiteurs, points relais, commandes, signalements.
- Pages éditoriales (À propos, FAQ, mentions légales).

### Règles de commande

| Règle | Détail |
|---|---|
| Carte | **8 à 10 plats par menu**, dont au moins 4 végétariens. Un menu enregistré sans plat est rempli tout seul par roulement : 2 viande, 2 poisson, 4 végétariens, en commençant par ceux qui n'ont pas été proposés depuis le plus longtemps. |
| Plats | **3 plats maximum** par étudiant (15 repas), 5 portions par plat. |
| Prix | **Prix fixe**, le même pour tous les plats (15 € le plat par défaut, soit 3 €/repas), réglé dans back-office > Catalogue > Barème des prix. Chaque plat garde son coût réel, payé au traiteur (« prix payé au traiteur », calculé depuis les ingrédients). La différence est suivie commande par commande. |
| Date limite | 7 jours avant le premier retrait. Vérifiée à l'enregistrement du menu dans le back-office. |
| Jours de retrait | 2 ou 3 par menu. L'étudiant choisit un jour par plat. Un plat se conserve 3 jours au réfrigérateur. |
| Paiement | **De démonstration** : aucun service de paiement n'est appelé. Le formulaire carte est vérifié dans le navigateur et n'est jamais envoyé au serveur : aucun numéro de carte en base ni dans les journaux. |
| Commande payée | Elle ne se modifie plus. Elle s'annule jusqu'à la date limite (paiement remboursé), puis se repasse. |
| Seuil | **Aucun par défaut** (0) : le menu part toujours chez le traiteur et Cabas paie la différence au lancement. On peut encore mettre un seuil sur un menu : en dessous, menu et commandes annulés, paiements remboursés. Pas de limite de plats par traiteur non plus (champ « plats maximum » laissé vide). |
| Clôture | Faite toute seule à l'ouverture des pages une fois la date limite passée, ou avec `python manage.py close_menus`. |
| Budget | Prix par repas affiché, et total du mois face au plafond de 200 € (`CABAS_MONTHLY_BUDGET`). Un dépassement est signalé, il ne bloque pas. |

Le code de ces règles : [`backend/ordering/services.py`](backend/ordering/services.py) et
[`backend/ordering/models.py`](backend/ordering/models.py).

---

## Architecture

Stack retenue en septembre (document « Décisions projet Cabas »), adaptée au modèle avec prestataire.

```
  Appli web (React + Vite, PWA)          Appli mobile (même build React, Capacitor)
            │  cookie de session + CSRF             │  jeton X-Session-Token
            └──────────────────┬────────────────────┘
                               ▼
        Django + Django REST Framework (API JSON, schéma OpenAPI)
        django-allauth headless (comptes)  ·  Wagtail (back-office /cms/)
                               │
                               ▼
               PostgreSQL (SQLite possible en local)
```

| Brique | Choix |
|---|---|
| API | Django 5.2 LTS, Django REST Framework, drf-spectacular (OpenAPI) |
| Comptes | django-allauth en mode headless : session pour le web, jeton pour l'appli mobile |
| Back-office et contenus | Wagtail 8 |
| Base de données | PostgreSQL (Docker), SQLite par défaut pour démarrer sans rien installer |
| Front | React 19, Vite, TypeScript, TanStack Query, React Router, Tailwind CSS 4, composants façon shadcn/ui |
| Client d'API | Types TypeScript générés depuis le schéma OpenAPI (`openapi-typescript` + `openapi-fetch`) |
| Carte et adresses | Leaflet + OpenStreetMap, API Adresse de la Géoplateforme (IGN) |
| Mobile | PWA installable, et Capacitor pour Android / iOS |

Règle conservée : le front est 100 % statique, tout passe par l'API Django.

---

## Démarrage rapide

Prérequis : **Python 3.12**, **Node.js** en version LTS (26 ou 24 ; 22.22 minimum), Git. Docker Desktop seulement
pour PostgreSQL (facultatif).

### 1. Backend (terminal 1)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS / Linux : source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo            # données de démonstration
python manage.py runserver
```

### 2. Frontend (terminal 2)

```powershell
cd frontend
npm install
npm run dev
```

Ouvrir **http://localhost:5173**. En développement, Vite transmet à Django l'API, les comptes
et le back-office (`/api`, `/_allauth`, `/cms`, `/static`, `/media`, `/documents`,
`/django-admin`) : le navigateur ne voit qu'une seule adresse, donc une seule connexion.

| Adresse | Contenu |
|---|---|
| http://localhost:5173 | L'appli (étudiant, traiteur, administrateur) |
| http://localhost:5173/cms/ | Back-office Wagtail, avec la même connexion que l'appli |
| http://localhost:8000/api/docs/ | Documentation interactive de l'API |

Toujours passer par `localhost:5173` pour le back-office. Sur `localhost:8000/cms/` ou
`127.0.0.1`, le navigateur n'envoie pas le cookie de l'appli et Wagtail redemande une connexion.
En production, la même règle s'applique : l'appli et ces chemins doivent être servis sur un seul
domaine.

### Comptes de démonstration

Créés par `python manage.py seed_demo`, tous avec le mot de passe `cabas-demo-2026`
(modifiable avec `--password` ou la variable `CABAS_DEMO_PASSWORD`).

| Profil | E-mail | Arrive sur |
|---|---|---|
| Étudiant | `etudiant@cabas.local` | Ma semaine |
| Traiteur | `prestataire@cabas.local` | Commandes reçues |
| Administrateur | `admin@cabas.local` | Administration, puis le back-office sans se reconnecter |

La démo contient 16 recettes (7 viande, 3 poisson, 6 végétariennes ; 8 à 10 par menu), 4 points
relais fictifs, 24 étudiants fictifs et 6 menus :

| Menu | À quoi il sert |
|---|---|
| 3 semaines passées | Commandes retirées et notées (une semaine avec seulement 2 commandes : cuisinée quand même). |
| 1 semaine confirmée | Retraits dans les prochains jours : pour tester « Prêt » puis « Remis ». |
| 1 menu ouvert | 3 jours de retrait : pour commander et payer. |
| 1 brouillon | Rempli par roulement (8 plats), à publier depuis le back-office. |

Pour payer, le bouton « Remplir avec une carte de test » remplit le formulaire.
`python manage.py seed_demo --reset` efface les données métier et recrée la démo.

### Avec PostgreSQL

```powershell
docker compose up -d db               # depuis la racine du dépôt
copy backend\.env.example backend\.env
```

Dans `backend/.env`, décommenter `DATABASE_URL=postgres://cabas:cabas@localhost:5432/cabas`, puis
relancer `python manage.py migrate` et `python manage.py seed_demo`.

### Si Windows bloque une commande

| Problème | Solution |
|---|---|
| `Activate.ps1` : « l'exécution de scripts est désactivée » | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, une seule fois |
| `pip` tente de compiler un paquet et échoue | Utiliser Python 3.12 : `py -3.12 -m venv .venv` |
| La page affiche « Le menu ne s'est pas chargé » | Django n'est pas lancé : terminal 1, `python manage.py runserver` |
| Le menu est vide | Lancer `python manage.py seed_demo`, ou publier un menu dans `/cms/` |

---

## Appli mobile (Android / iOS)

La PWA s'installe déjà depuis le navigateur du téléphone (« Ajouter à l'écran d'accueil »).
Pour une vraie appli, Capacitor emballe le même build React :

```powershell
cd frontend
npm run cap:sync                      # build du front en mode mobile (dossier dist/)
npx cap add android                   # une seule fois : crée le projet Android (dossier android/)
npm run cap:sync                      # à refaire après chaque changement du front
npm run cap:android                   # ouvre Android Studio, puis Run sur un émulateur
```

Android Studio est requis (iOS : un Mac avec Xcode, `npm install @capacitor/ios@^8` puis
`npx cap add ios`). En développement, Django répond en http : après `npx cap add android`, ajouter
`android:usesCleartextTraffic="true"` dans la balise `<application>` de
`android/app/src/main/AndroidManifest.xml`.

L'appli appelle Django sur `http://10.0.2.2:8000`, l'adresse de l'ordinateur vue depuis l'émulateur
Android. Pour un vrai téléphone sur le même Wi-Fi, créer `frontend/.env.mobile` avec la ligne
`VITE_API_URL=http://<IP de l'ordinateur>:8000`, lancer `python manage.py runserver 0.0.0.0:8000`
et ajouter cette IP à `DJANGO_ALLOWED_HOSTS` dans `backend/.env`. L'appli mobile s'authentifie avec un jeton de session
allauth (`X-Session-Token`), sans cookie.

---

## La recommandation

Le modèle NLGCL de StudEat avait appris sur 200 000 recettes Food.com. Cabas propose 8 à 15 plats
par semaine et n'a aucune note au démarrage : un modèle collaboratif n'aurait rien à apprendre.
On garde donc la formule de score de StudEat et on la calcule sur les goûts des plats
(recommandation par le contenu), ce qui marche dès le premier étudiant :

```
score = 0,7 × cosinus(vecteur étudiant, vecteur plat) + 0,3 × popularité du plat
```

- vecteur plat : ses goûts (riz, épicé, cuisine indienne...) ;
- vecteur étudiant : les goûts cochés dans son profil, plus la moyenne des plats notés 4-5, moins
  la moitié de la moyenne des plats notés 1-2 (le « fold-in » de StudEat) ;
- popularité : portions commandées sur 8 semaines et notes, en log puis ramenée entre 0 et 1 ;
- règles d'abord : régime et allergies excluent un plat ; ensuite -0,15 au-dessus du budget par
  repas, -0,30 pour un plat noté 1-2, +0,10 pour un plat noté 4-5 ;
- nouvel étudiant sans goût ni note : popularité seule.

Code : [`backend/reco/engine.py`](backend/reco/engine.py), tests : `backend/reco/tests.py`.
Quand Cabas aura quelques milliers de notes, le modèle collaboratif de StudEat pourra remplacer la
partie cosinus, avec la même formule.

---

## Tests et vérifications

```powershell
cd backend
python manage.py test                 # 68 tests : rôles, commande, paiement, suivi, prix fixe, récapitulatifs, recommandation, back-office

cd frontend
npm run lint
npm run build                         # vérifie aussi les types TypeScript
```

Intégration continue : `ci/github-actions.yml` lance ces vérifications sur GitHub Actions à chaque
push, avec PostgreSQL. Pour l'activer, copier ce fichier dans `.github/workflows/ci.yml`.

### Après une modification de l'API

Le front utilise des types générés depuis le schéma de l'API. Après un changement de modèle,
serializer ou vue :

```powershell
cd backend
python manage.py makemigrations       # si un modèle a changé
python manage.py spectacular --file schema.yml
cd ..\frontend
npm run gen:api                       # régénère src/api/schema.d.ts
```

---

## Structure du dépôt

```
backend/                Django
  config/               réglages, URL, extension OpenAPI du jeton mobile, fabriques de test
  accounts/             utilisateur (e-mail), profil étudiant, /api/me, /api/options,
                        permissions par profil (permissions.py)
  catalogue/            prestataires, plats, allergènes, goûts
  ordering/             points de collecte, menus de la semaine, commandes, notes, signalements,
                        règles de commande (services.py), back-office Wagtail (wagtail_hooks.py),
                        commande seed_demo
  reco/                 moteur de recommandation
  cms/                  pages éditoriales Wagtail et /api/pages, habillage du back-office
                        (couleurs, logo, lien « Retour au site »)
  schema.yml            schéma OpenAPI (source des types du front)
frontend/               React + Vite
  src/api/              client typé, comptes (allauth), requêtes TanStack Query
  src/components/       interface (cabas, étiquette de plat, carte, formulaire de profil...)
  src/pages/            accueil, connexion, ma semaine, commandes, profil, traiteur,
                        administration, pages
  capacitor.config.ts   appli mobile
docker-compose.yml      PostgreSQL de développement
ci/github-actions.yml   intégration continue (à copier dans .github/workflows/)
studeat/                ancien projet de recommandation (StudEat), conservé pour référence
```

---

## Hors V1, prochaines étapes

- Vrai paiement par carte avec Stripe (Checkout + webhook). Aujourd'hui le paiement est simulé.
- E-mails : confirmation d'adresse, rappel avant la date limite, commande prête.
- Connexion unique vers le back-office depuis l'appli mobile (elle s'authentifie par jeton, sans
  cookie : aujourd'hui la connexion unique ne concerne que le web).
- Plusieurs prestataires la même semaine (un par zone).
- Déploiement prévu en septembre : front sur S3 + CloudFront, Django sur ECS Fargate, RDS PostgreSQL
  (plan B : Vercel + Render).
- Aperçu headless des pages Wagtail dans l'appli.
