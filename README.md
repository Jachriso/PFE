# Cabas

Application web et mobile qui permet aux étudiants de commander leurs repas de la semaine.
Les commandes de tous les étudiants sont regroupées et envoyées à un traiteur (prestataire externe),
qui cuisine en grande quantité. Les étudiants récupèrent leurs plats dans un point de collecte
ou se les font livrer.

Projet de fin d'études, ECE Paris, 2026-2027. Le moteur de recommandation reprend la formule de
notre projet précédent, StudEat (dossier [`studeat/`](studeat/)).

---

## Ce que fait la V1

**Étudiant** (appli web, PWA installable, appli Android / iOS)

- Compte réutilisable : inscription, connexion, mot de passe oublié.
- Profil rempli une fois : régime, allergies (les 14 allergènes réglementaires), goûts, budget
  par semaine, nombre de repas, point de collecte ou adresse de livraison.
- Menu de la semaine classé pour lui, avec la raison de chaque recommandation
  (« Vous aimez : poulet, riz », « Vous l'avez noté 5/5 »). Les plats incompatibles avec son
  régime ou ses allergies sont écartés et ne peuvent pas être commandés.
- Bouton « Composer ma semaine » : remplit le cabas avec les meilleurs plats, dans son budget.
- Commande avant la date limite, modifiable ou annulable jusque-là. Point de collecte ou livraison
  à domicile (avec frais).
- Historique des commandes avec suivi, notes des plats reçus (elles améliorent les
  recommandations suivantes) et « Signaler un problème ».

**Prestataire** (espace dans l'appli)

- Commande groupée de chaque semaine : portions par plat et par point de collecte, liste de remise
  des sacs, exports CSV (bon de production, liste de remise).

**Administrateur** (back-office Wagtail, `/cms/`)

- Tableau de bord de la semaine : commandes, portions, montant, production par plat, liste de
  remise, exports CSV, plats sous 3/5, signalements à traiter.
- Gestion des menus de la semaine, plats, prestataires, points de collecte, commandes (filtres,
  export), étudiants inscrits et comptes, signalements, notes.
- Pages éditoriales (À propos, FAQ, mentions légales) avec brouillons et historique, affichées
  dans l'appli.

Le paiement se fait à la remise dans cette V1. Le paiement par carte (Stripe) est prévu : les
commandes ont déjà un statut de paiement et une référence de paiement.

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

Ouvrir **http://localhost:5173**. En développement, Vite transmet `/api` et `/_allauth` à Django :
le navigateur ne voit qu'une seule adresse.

| Adresse | Contenu |
|---|---|
| http://localhost:5173 | L'appli (étudiant, prestataire) |
| http://localhost:8000/cms/ | Back-office Wagtail (administrateurs) |
| http://localhost:8000/api/docs/ | Documentation interactive de l'API |

### Comptes de démonstration

Créés par `python manage.py seed_demo`, tous avec le mot de passe `cabas-demo-2026`
(modifiable avec `--password` ou la variable `CABAS_DEMO_PASSWORD`).

| Profil | E-mail | Où se connecter |
|---|---|---|
| Étudiant | `etudiant@cabas.local` | l'appli |
| Prestataire | `prestataire@cabas.local` | l'appli, onglet « Prestataire » |
| Administrateur | `admin@cabas.local` | `/cms/` (et l'appli) |

La démo contient 14 plats, 4 points de collecte fictifs, un menu ouvert, deux semaines passées
(avec commandes et notes de 24 étudiants fictifs) et un menu en brouillon.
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
python manage.py test                 # 30 tests : API, règles de commande, recommandation, back-office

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
  accounts/             utilisateur (e-mail), profil étudiant, /api/me, /api/options
  catalogue/            prestataires, plats, allergènes, goûts
  ordering/             points de collecte, menus de la semaine, commandes, notes, signalements,
                        règles de commande (services.py), back-office Wagtail (wagtail_hooks.py),
                        commande seed_demo
  reco/                 moteur de recommandation
  cms/                  pages éditoriales Wagtail et /api/pages
  schema.yml            schéma OpenAPI (source des types du front)
frontend/               React + Vite
  src/api/              client typé, comptes (allauth), requêtes TanStack Query
  src/components/       interface (cabas, étiquette de plat, carte, formulaire de profil...)
  src/pages/            accueil, connexion, ma semaine, commandes, profil, prestataire, pages
  capacitor.config.ts   appli mobile
docker-compose.yml      PostgreSQL de développement
ci/github-actions.yml   intégration continue (à copier dans .github/workflows/)
studeat/                ancien projet de recommandation (StudEat), conservé pour référence
```

---

## Hors V1, prochaines étapes

- Paiement par carte avec Stripe (Checkout + webhook qui passe la commande en « payée »).
- E-mails : confirmation d'adresse, rappel avant la date limite, commande prête.
- Créneaux de retrait par étudiant et deuxième remise dans la semaine (conservation 3 jours).
- Plusieurs prestataires la même semaine (un par zone).
- Déploiement prévu en septembre : front sur S3 + CloudFront, Django sur ECS Fargate, RDS PostgreSQL
  (plan B : Vercel + Render).
- Aperçu headless des pages Wagtail dans l'appli.
