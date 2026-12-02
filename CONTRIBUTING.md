# PFE ÔÇö Cabas ­ƒº║

Projet de fin d'├®tudes sur la pr├®carit├® alimentaire ├®tudiante.

**Cabas** est une application web (puis mobile) qui aide les ├®tudiants d'├Äle-de-France ├á trouver les aides alimentaires pr├¿s de chez eux et ├á bien manger avec un petit budget.

---

## Sommaire

0. [Bien d├®marrer avec Git](#0-bien-d├®marrer-avec-git)
1. [Le projet](#1-le-projet)
2. [Cahier des charges](#2-cahier-des-charges)
3. [Architecture technique](#3-architecture-technique)
4. [Organisation Git](#4-organisation-git)
5. [Workflow de travail](#5-workflow-de-travail)
6. [Conventions de commit](#6-conventions-de-commit)
7. [R├¿gles d'├®quipe](#7-r├¿gles-d├®quipe)
8. [Sources](#8-sources)

---

## 0. Bien d├®marrer avec Git

### Installer Git

- **Windows** : t├®l├®charger sur [git-scm.com](https://git-scm.com/downloads) (garder les options par d├®faut, ├ºa installe aussi *Git Bash*).
- **macOS** : `xcode-select --install` dans le terminal, ou `brew install git`.
- **Linux** : `sudo apt install git`.

V├®rifier que c'est install├® :

```bash
git --version
```

### Configurer son identit├® (une seule fois)

Ces infos apparaissent sur chacun de tes commits. Utilise **le m├¬me e-mail que ton compte GitHub** :

```bash
git config --global user.name "Pr├®nom Nom"
git config --global user.email "ton.email@exemple.com"
git config --global init.defaultBranch main
```

### Avoir acc├¿s au d├®p├┤t

1. Cr├®er un compte sur [github.com](https://github.com) si ce n'est pas d├®j├á fait.
2. Envoyer son pseudo GitHub ├á l'├®quipe pour ├¬tre ajout├® comme **collaborateur** du d├®p├┤t [Jachriso/PFE](https://github.com/Jachriso/PFE).
3. Accepter l'invitation re├ºue par e-mail (ou dans les notifications GitHub).

### Cloner le projet

Cloner = t├®l├®charger le d├®p├┤t sur ton ordinateur, avec tout son historique. Place-toi dans le dossier o├╣ tu veux ranger le projet, puis :

```bash
git clone https://github.com/Jachriso/PFE.git
cd PFE
```

> ­ƒÆí ├Ç la premi├¿re commande `push`, GitHub te demandera de te connecter. Sur Windows, une fen├¬tre de connexion s'ouvre automatiquement. Sinon, cr├®e un **token** dans *GitHub ÔåÆ Settings ÔåÆ Developer settings ÔåÆ Personal access tokens* et utilise-le ├á la place du mot de passe.

> ÔÜá´©Å ├ëvite de cloner le projet dans un dossier synchronis├® (OneDrive, Google Drive, iCloud) : la synchronisation peut corrompre le dossier `.git`. Pr├®f├¿re par exemple `C:\dev\` ou `~/dev/`.

### R├®cup├®rer la branche `dev`

Apr├¿s le clone, tu es sur `main`. Comme tout le travail part de `dev` :

```bash
git checkout dev
git pull origin dev
```

V├®rifier o├╣ tu en es ├á tout moment :

```bash
git status        # sur quelle branche je suis, quels fichiers ont chang├®
git branch -a     # liste des branches locales et distantes
git log --oneline # historique des commits
```

### Cr├®er ta premi├¿re branche

```bash
git checkout -b feature/front-page-accueil-prenom
```

Ensuite, suis le [workflow de travail](#5-workflow-de-travail) ­ƒæç

### Les commandes ├á conna├«tre

| Commande | ├Ç quoi ├ºa sert |
|---|---|
| `git clone <url>` | T├®l├®charger le d├®p├┤t la premi├¿re fois |
| `git status` | Voir l'├®tat de ses fichiers et sa branche actuelle |
| `git checkout <branche>` | Changer de branche |
| `git checkout -b <branche>` | Cr├®er une branche et s'y placer |
| `git pull` | R├®cup├®rer les derni├¿res modifications du d├®p├┤t distant |
| `git add <fichier>` / `git add .` | Pr├®parer des fichiers pour le prochain commit |
| `git commit -m "message"` | Enregistrer les modifications pr├®par├®es |
| `git push` | Envoyer ses commits sur GitHub |
| `git merge <branche>` | Int├®grer une autre branche dans la branche actuelle |
| `git stash` / `git stash pop` | Mettre de c├┤t├® ses modifs pour changer de branche, puis les r├®cup├®rer |

> ­ƒÆí Si tu pr├®f├¿res une interface graphique : l'onglet *Source Control* de VS Code ou [GitHub Desktop](https://desktop.github.com) font tout ├ºa en quelques clics.

---

## 1. Le projet

### Pourquoi ?

Un questionnaire men├® en septembre 2026 aupr├¿s de 151 ├®tudiants montre que :

| Constat | Chiffre |
|---|---|
| Ne connaissent aucune aide alimentaire pr├¿s de chez eux | **74 %** (28 sur 38 r├®pondants ├á la question) |
| Ont d├®j├á eu recours ├á une aide | 18,5 % |
| Frein n┬░1 : manque d'infos sur les lieux et dates | 43 % |
| Frein n┬░2 : honte ou sentiment d'ill├®gitimit├® | 39 % |
| Se disent en pr├®carit├® / en pr├®sentent au moins un signe | 5 % / **26 %** |
| D├®pensent moins de 200 Ôé¼ par mois pour manger | 63 % |
| Sautent des repas au moins un jour par mois | 50 % |
| Attentes : meal prep / guide courses / carte des magasins solidaires | 66 % / 43 % / 42 % |

> ÔÜá´©Å Seuls 38 r├®pondants sur 151 ont r├®pondu ├á la question sur la connaissance des aides : le chiffre de 74 % est ├á manier avec prudence.

### Objectifs

1. **Recenser** en un seul endroit les aides alimentaires accessibles aux ├®tudiants ├á Paris et en ├Äle-de-France (lieux, horaires, conditions).
2. **Aider chaque ├®tudiant ├á savoir s'il est concern├®**, sans jugement, pour lever le frein de l'ill├®gitimit├®.
3. **Donner des outils concrets** pour bien manger avec peu : budget, meal prep, promotions.

### Cible

├ëtudiants de 18 ├á 25 ans en ├Äle-de-France (97 % des r├®pondants), en particulier ceux qui vivent seuls (30 % ont un profil fragile, contre 26 % en moyenne).

| Persona | Situation | Ce qui le bloque | Ce que l'appli lui apporte |
|---|---|---|---|
| **L├®a**, 20 ans, seule en studio | Budget < 100 Ôé¼, parents + petit job, saute des repas chaque semaine | Ne se sent pas ┬½ assez pauvre ┬╗, ne sait pas o├╣ aller | Quiz rassurant, carte des ├®piceries solidaires avec horaires |
| **Karim**, 22 ans, en colocation | Budget 100 ├á 200 Ôé¼, cuisine souvent, courses au plus proche | Manque de temps et d'id├®es, finit par grignoter | Meal prep hebdo, liste de courses, promos |
| **Emma**, 19 ans, chez ses parents | Budget 100 ├á 200 Ôé¼, cuisine rarement | Aucune notion du co├╗t r├®el des repas | Outil budget, recettes simples, anti-gaspi |

Derri├¿re ces profils :
- 55 % des ├®tudiants seuls et 56 % des colocataires sautent des repas, contre 46 % de ceux qui vivent en famille.
- Parmi les profils fragiles, 77 % veulent du meal prep et 41 % une plateforme de dons entre ├®tudiants (24 % chez les autres).

---

## 2. Cahier des charges

### Nom et identit├® visuelle

**Nom retenu : Cabas.** Court, facile ├á retenir, il ├®voque les courses et le march├® sans parler de pr├®carit├®, pour ne pas faire fuir les ├®tudiants qui se sentent ill├®gitimes.

> ├Ç v├®rifier : marque ├á l'INPI, nom dans les stores, domaine (ex. `cabas.app` ou `getcabas.fr` si `cabas.fr` est pris).

| ├ël├®ment | Choix |
|---|---|
| Couleur principale | Vert sauge `#3E7C59` |
| Couleur d'accent | Abricot `#F4A259` (boutons, promos, alertes douces) |
| Fond | Cr├¿me `#FFF8EC` |
| Texte | Anthracite `#1F2937` |
| Typographies | Poppins (titres), Inter (texte), sur Google Fonts |
| Illustrations | Aplats simples d'aliments, pas de photos de files d'attente |
| Ton | Tutoiement, bienveillant, sans jugement : ┬½ coup de pouce ┬╗ plut├┤t que ┬½ aide sociale ┬╗ |

### Arborescence et parcours

Le site compte un accueil et 5 rubriques. **La carte des aides est la page centrale**, vers laquelle m├¿nent le quiz et l'accueil.

```mermaid
flowchart LR
    A[Accueil] --> Q[Quiz pr├®carit├®]
    A --> C[Carte des aides]
    A --> B[Budget]
    Q --> R[R├®sultat] --> C
    C --> F[Fiche du lieu] --> I[Itin├®raire / inscription]
    B --> M[Meal prep] --> P[Promotions]
```

**Parcours prioritaire :** accueil ÔåÆ quiz ÔåÆ r├®sultat ÔåÆ aides accessibles sur la carte ÔåÆ fiche du lieu ÔåÆ itin├®raire ou inscription.

### Pages et fonctionnalit├®s

Chaque page r├®pond ├á un r├®sultat du questionnaire et renvoie vers la carte des aides quand c'est pertinent.

#### ­ƒÅá Accueil
- Phrase d'accroche sans jugement + 3 entr├®es : ┬½ Est-ce que j'ai droit ├á un coup de pouce ? ┬╗, ┬½ Trouver une aide pr├¿s de chez moi ┬╗, ┬½ Bien manger avec peu ┬╗.
- Champ code postal ou g├®olocalisation ÔåÆ carte filtr├®e.
- Bandeau ┬½ Cette semaine ┬╗ : prochaines distributions et 3 bons plans.

#### ÔØô Quiz ┬½ Suis-je en pr├®carit├® alimentaire ? ┬╗
*Objectif : lever le frein ┬½ honte ou ill├®gitimit├® ┬╗ (39 %) et l'├®cart entre 5 % qui se disent pr├®caires et 26 % qui en ont les signes.*
- 8 questions oui/non inspir├®es de l'├®chelle FIES de la FAO + 3 questions de contexte (budget, statut boursier, logement).
- R├®sultat en 3 niveaux : ┬½ ├ça va ┬╗, ┬½ Reste vigilant ┬╗, ┬½ Tu as droit ├á un coup de pouce ┬╗.
- Aides propos├®es selon les r├®ponses (ex. boursier ÔåÆ aide sp├®cifique du Crous) + lien vers l'assistante sociale du Crous.
- **Anonyme** : aucune r├®ponse enregistr├®e, tout est calcul├® sur l'appareil. Mention claire que ce n'est pas un diagnostic.

#### ­ƒôì ├ëpiceries solidaires et aides
*Objectif : r├®pondre aux 74 % qui ne connaissent aucune aide et au frein n┬░1 (43 %).*
- Carte + liste filtrables par type (├®picerie solidaire, distribution gratuite, repas Crous ├á petit prix, anti-gaspi), ville/arrondissement, jour d'ouverture et conditions (boursier, sur rendez-vous, sans condition).
- Fiche par lieu : adresse, horaires, conditions, documents ├á apporter, prix, inscription, date de derni├¿re v├®rification.
- Bloc ┬½ Comment ├ºa se passe ? ┬╗ avec t├®moignages d'├®tudiants, pour d├®dramatiser.
- Aides financi├¿res : aide ponctuelle du Crous, bourse, APL.

#### ­ƒÆ░ G├®rer son budget
*Objectif : 63 % vivent avec moins de 200 Ôé¼ par mois pour manger.*
- Calculateur : revenus ÔêÆ charges fixes = reste ├á vivre ÔåÆ budget nourriture conseill├® par semaine et par repas.
- Suivi des d├®penses de courses sur le mois, avec alerte si le rythme d├®passe le budget.
- Fiches astuces : liste de courses, achat en gros, marques distributeur, cong├®lation, restes.

#### ­ƒì▒ Meal prep
*Objectif : fonctionnalit├® la plus demand├®e (66 %, 77 % chez les profils fragiles).*
- Menus de la semaine g├®n├®r├®s selon le budget (20, 30, 40 Ôé¼), le temps dispo (42 % ont 15 ├á 30 min), l'├®quipement (24 % n'ont pas de four) et le r├®gime (halal, v├®g├®tarien, allergies).
- Liste de courses automatique avec co├╗t estim├®.
- Conseils de conservation pour petits frigos.
- Astuces de la communaut├®, mod├®r├®es.

#### ­ƒÅÀ´©Å Promotions et bons plans
*Objectif : 45 % choisissent d├®j├á le magasin le moins cher, un tiers utilise Too Good To Go.*
- Bons plans de la semaine par enseigne proche (hard discount, march├®s en fin de matin├®e).
- Applis anti-gaspi et r├®ductions ├®tudiantes.
- Comparatif de prix d'un panier type par enseigne.
- Mise ├á jour manuelle au d├®but ; automatisation plus tard, sous r├®serve des CGU des enseignes.

### Recensement des aides (Paris et ├Äle-de-France)

Au moins 8 dispositifs sont ouverts aux ├®tudiants d'├®coles priv├®es comme l'ECE. Le plus simple : le **repas Crous ├á 1 Ôé¼**, ouvert ├á tous les ├®tudiants depuis le 4 mai 2026.

> ÔÜá´©Å Ce tableau est la base de d├®part de la carte. Horaires et adresses changent souvent : **chaque fiche doit ├¬tre rev├®rifi├®e aupr├¿s de l'organisme avant la mise en ligne.**

| Dispositif | Type | O├╣ et quand | Conditions | Acc├¿s |
|---|---|---|---|---|
| Repas Crous ├á 1 Ôé¼ | Repas ├á petit prix | Restaurants et certaines caf├®t├®rias Crous, une fois par service | Carte ├®tudiante (alternants, doctorants et services civiques inclus) | Compte Izly actif |
| Aides sp├®cifiques du Crous | Aide financi├¿re ponctuelle ou annuelle | Service social du Crous | Situation sociale difficile, ├®valuation par un assistant social | RDV en ligne avec un assistant social |
| Linkee | Distribution gratuite | Paris 13e (lun. 18h30-20h), 18e (mar. 18h-19h15), 20e (jeu. 18h30-20h) ; aussi Pantin, Saint-Denis, Nanterre, Cergy, Versailles, Saint-Quentin | Tous les ├®tudiants, boursiers ou non | Billet dat├® sur HelloAsso ou appli b├®n├®ficiaire |
| Cop1 Solidarit├®s ├®tudiantes | Distribution gratuite | MIE Bastille, 50 rue des Tournelles, 75003 : ven. 18h30-20h30, sam. 12h30-16h30 | Justificatif de statut ├®tudiant | Inscription par e-mail avec certificat de scolarit├® |
| Restos du c┼ôur (avec Crous et Ville de Paris) | Distribution gratuite | Crous, 8 rue Francis de Croisset, 75018 : mar. 19h-21h | ├ëtudiants r├®sidant ├á Paris, sous conditions de ressources | Entretien sur place avec justificatifs |
| Secours populaire | Distribution gratuite | Antenne Bayet, 75013 : mar. 12h-16h, ven. 11h-14h (tous ├®tudiants) ; Jussieu, 75005 : jeu. 11h-14h (├®tudiants du campus) | Tout statut | Sans RDV ou par e-mail |
| AGOR├å (FAGE) | ├ëpicerie solidaire | Campus, dont Paris-Saclay ; d'autres signal├®es ├á Paris 13e et 18e, Orsay, Versailles-Saint-Quentin, Nanterre (liste 2024) | Crit├¿res sociaux, dossier anonyme | Prix jusqu'├á 90 % moins chers qu'en magasin |
| Autres ├®piceries solidaires | ├ëpicerie solidaire | Crim├®e (75019), ├ëpi'Sol (75005), Cop1 Aubervilliers, Sceaux, Palaiseau (liste 2024, ├á rev├®rifier) | Variables selon le lieu | ├Ç confirmer lieu par lieu |

**├Ç ajouter lors de la collecte :** ├®piceries solidaires de quartier (r├®seau ANDES), applis anti-gaspi (Too Good To Go, Phenix) et dispositifs propres ├á l'ECE (├á demander au service vie ├®tudiante).

### Exigences transverses

- ­ƒô▒ **Mobile d'abord** : site responsive, installable sur l'├®cran d'accueil (PWA), l├®ger pour les petits forfaits data.
- ­ƒöÆ **Anonymat et RGPD** : aucun compte obligatoire ; quiz et budget calcul├®s sur l'appareil ; pas de donn├®es de sant├® envoy├®es au serveur ; mentions l├®gales et politique de confidentialit├®.
- ÔÖ┐ **Accessibilit├®** : contrastes et tailles de texte conformes au RGAA, navigation au clavier, textes simples.
- Ô£à **Fiabilit├® des infos** : date de derni├¿re v├®rification sur chaque lieu ; bouton ┬½ Signaler une info fausse ┬╗ ; relecture mensuelle par l'├®quipe.
- ­ƒøá´©Å **Back-office simple** : ajout et modification des aides, promos et recettes sans toucher au code (admin Wagtail).
- ­ƒîì **Langues** : fran├ºais d'abord, anglais ensuite pour les ├®tudiants internationaux.

### MVP et feuille de route

- **MVP : accueil + carte des aides + quiz.** C'est la r├®ponse directe aux 74 % qui ne connaissent aucune aide, et cela demande surtout de la collecte d'infos, peu de d├®veloppement.
- **Phase 2 : budget et meal prep**, car les menus demandent des relev├®s de prix et des recettes test├®es.
- Dates ├á caler sur les jalons du PFE.

### Indicateurs de succ├¿s

Crit├¿re principal : faire passer la part d'├®tudiants qui connaissent au moins une aide de **26 % ├á plus de 60 %**, mesur├®e par un second questionnaire aupr├¿s des m├¬mes promotions.

| Indicateur | Cible | Mesure |
|---|---|---|
| Connaissance d'au moins une aide | > 60 % (26 % aujourd'hui) | Questionnaire de suivi |
| Quiz pr├®carit├® compl├®t├®s | 150 le premier mois | Compteur anonyme |
| Clics ┬½ Itin├®raire ┬╗ ou ┬½ S'inscrire ┬╗ sur une fiche | 1 visiteur sur 5 | Statistiques de visite sans cookie |
| Menus meal prep t├®l├®charg├®s | 100 le premier mois | Compteur anonyme |
| Satisfaction | ÔëÑ 4 sur 5 | Mini-sondage en fin de parcours |

### Points ouverts

- [ ] Nom d├®finitif et v├®rification INPI / nom de domaine
- [ ] V├®rifier le type de compte AWS ├®tudiant et chiffrer la production avec AWS Pricing Calculator
- [ ] Qui v├®rifie et met ├á jour les fiches d'aides chaque mois ?
- [ ] Partenariats possibles : Crous, Linkee, Cop1, service vie ├®tudiante de l'ECE
- [ ] Source des prix pour les menus et le comparatif (relev├®s manuels ou donn├®es ouvertes)
- [ ] Validation du quiz par un professionnel (assistant social ou di├®t├®ticien)

---

## 3. Architecture technique

**D├®cision : Django pour le back** (API, base de donn├®es, back-office, comptes) **et React (Vite + TypeScript) pour le front.** Django g├¿re mieux les contenus ├®ditoriaux, les r├┤les et les comptes sur le long terme ; le front reste un site statique, donc le passage en appli mobile avec Capacitor ne change rien.

> Supabase a ├®t├® envisag├® puis ├®cart├® : les textes riches, la validation ├®ditoriale et des r├¿gles d'acc├¿s test├®es en Python y sont moins naturels.

### Stack

| Brique | Choix | R├┤le |
|---|---|---|
| Front | React + Vite + TypeScript, React Router, TanStack Query | Pages de l'appli, appels ├á l'API, cache |
| Style | Tailwind CSS + shadcn/ui | Interface mobile d'abord, accessible |
| PWA | vite-plugin-pwa | Installation sur l'├®cran d'accueil, fiches consultables hors ligne |
| API | Django + Django REST Framework, drf-spectacular | Endpoints REST document├®s en OpenAPI ; client TypeScript g├®n├®r├® pour le front |
| Base de donn├®es | PostgreSQL (+ PostGIS plus tard) | Contenus, comptes, historique ; recherche des aides par distance |
| Back-office | Wagtail (bas├® sur Django) | Textes riches, images, brouillons, validation, historique des versions |
| Comptes (├®tape 2) | django-allauth en mode headless | E-mail et connexion sociale, pr├®vu pour SPA et applis mobiles |
| Autorisations | Groupes et permissions Django + filtrage par propri├®taire | R├┤les de l'├®quipe, donn├®es perso visibles par leur seul propri├®taire |
| Carte | Leaflet + OpenStreetMap, API Adresse de l'IGN | Carte des aides et recherche d'adresse, gratuites |
| H├®bergement | AWS : S3 + CloudFront (front), ECS Fargate + RDS (Django) | Tout chez un seul fournisseur, avec les acc├¿s ├®tudiants pour la d├®mo |
| Mobile (├®tape 3) | Capacitor | Emballe le build React en appli iOS et Android |

### Structure du d├®p├┤t

Un seul d├®p├┤t GitHub avec deux dossiers principaux :

```
PFE/
Ôö£ÔöÇÔöÇ backend/            # Django + DRF + Wagtail
Ôö£ÔöÇÔöÇ frontend/           # React + Vite + TypeScript
Ôö£ÔöÇÔöÇ infra/              # Terraform ou AWS CDK (├á cr├®er)
Ôö£ÔöÇÔöÇ .github/workflows/  # Int├®gration continue (GitHub Actions)
Ôö£ÔöÇÔöÇ docker-compose.yml  # Django + PostgreSQL en local
ÔööÔöÇÔöÇ README.md
```

### Lancer le projet en local

> ­ƒÜº ├Ç compl├®ter quand le code sera en place. Principe pr├®vu :

```bash
# Back : Django + PostgreSQL avec une seule commande
docker compose up

# Front : dans un autre terminal
cd frontend
npm install
npm run dev
```

Les secrets (cl├® Django, identifiants de la baseÔÇª) vont dans un fichier `.env`, **jamais commit├®**.

### H├®bergement sur AWS

Le front est servi en fichiers statiques sur S3 derri├¿re CloudFront, Django tourne en conteneurs sur ECS Fargate et la base sur RDS PostgreSQL. **Un seul domaine** sert le site, l'API et l'admin : pas de probl├¿me de CORS et des cookies de connexion simples.

```mermaid
flowchart LR
    U[Utilisateur] --> CF[CloudFront + WAF]
    CF -- "/" --> S3[S3 : site React]
    CF -- "/api, /cms" --> ALB[Load Balancer]
    subgraph VPC
        ALB --> ECS[ECS Fargate : Django]
        ECS --> RDS[(RDS PostgreSQL)]
    end
    ECS --> S3M[S3 : m├®dias]
```

Seuls CloudFront et le Load Balancer sont expos├®s ; la base reste dans des sous-r├®seaux priv├®s.

<details>
<summary><b>Services AWS n├®cessaires</b> (cliquer pour d├®plier)</summary>

| Service AWS | R├┤le dans Cabas | ├ëtape |
|---|---|---|
| Route 53 | Nom de domaine et DNS | 1 |
| Certificate Manager (ACM) | Certificats HTTPS ; celui de CloudFront doit ├¬tre cr├®├® en `us-east-1` | 1 |
| CloudFront | Point d'entr├®e unique et cache : `/` vers S3, `/api` et `/cms` vers le Load Balancer | 1 |
| AWS WAF | Filtrage et limite de requ├¬tes, notamment sur le formulaire de signalement | 1 (optionnel) |
| S3 (site) | Build React et PWA, bucket priv├® lu par CloudFront seul | 1 |
| S3 (m├®dias) | Images envoy├®es dans Wagtail, via django-storages | 1 |
| VPC | Sous-r├®seaux publics (Load Balancer) et priv├®s (conteneurs, base) | 1 |
| Application Load Balancer | R├®partit le trafic vers les conteneurs Django et v├®rifie leur sant├® | 1 |
| ECS Fargate | Fait tourner Django (Gunicorn) en conteneurs, sans serveur ├á administrer | 1 |
| ECR | Registre des images Docker de Django | 1 |
| RDS PostgreSQL | Base de donn├®es avec PostGIS, sauvegardes automatiques | 1 |
| Secrets Manager | Cl├® secr├¿te Django, identifiants de la base | 1 |
| CloudWatch | Logs, m├®triques et alarmes | 1 |
| AWS Budgets | Alerte d├¿s que la d├®pense d├®passe un seuil | 1 |
| IAM | R├┤les ├á droits minimaux ; d├®ploiement depuis GitHub Actions par OIDC, sans cl├® stock├®e | 1 |
| EventBridge Scheduler | T├óches planifi├®es : rappel de rev├®rification des fiches, fin des promos | 2 |
| Amazon SES | E-mails de confirmation de compte et de r├®initialisation | 2 |
| Amazon SNS | Notifications push de l'appli mobile | 3 |

</details>

### Environnements

| Environnement | O├╣ | Usage |
|---|---|---|
| Local | Docker Compose (Django, PostgreSQL) sur chaque poste | D├®veloppement |
| D├®mo | Compte AWS ├®tudiant | Jalons PFE : ressources lanc├®es avant la d├®mo, coup├®es apr├¿s pour ├®conomiser les cr├®dits |
| Production | Compte AWS d├®di├®, r├®gion Paris (`eu-west-3`) | Lancement public ; donn├®es des ├®tudiants h├®berg├®es en France |

Toute l'infra est d├®crite en code (Terraform ou AWS CDK) pour ├¬tre recr├®├®e ├á l'identique d'un compte ├á l'autre.

> ­ƒÆí Proposition : la branche `dev` alimente la pr├®-production (d├®mo) et `main` la production.

**Points ├á v├®rifier :**
- Le type de compte ├®tudiant. Si c'est un **AWS Academy Learner Lab** : sessions de 4 h qui arr├¬tent les ressources, cr├®dits limit├®s, r├®gions `us-east-1` et `us-west-2` seulement, et certains services (CloudFront, Route 53, ECS) peuvent ├¬tre restreints.
- Le co├╗t de la NAT Gateway, souvent le premier poste d'un petit VPC : ├á comparer avec des VPC endpoints.
- Le co├╗t mensuel de production, ├á estimer avec AWS Pricing Calculator.

### Gestion des contenus (Wagtail)

- **Donn├®es structur├®es** (lieux, horaires, recettes, prix, promos) : mod├¿les Django, ├®dit├®s dans Wagtail avec des formulaires et des contr├┤les (horaires coh├®rents, champs obligatoires).
- **Contenus ├®ditoriaux** (guides budget et meal prep, ┬½ Comment ├ºa se passe ? ┬╗, FAQ) : pages Wagtail avec un ├®diteur par blocs.
- **Circuit de publication** : un r├®dacteur cr├®e un brouillon, un mod├®rateur relit et publie ; chaque version est gard├®e et peut ├¬tre restaur├®e.
- **├Ç pr├®voir** : aper├ºu avant publication avec `wagtail-headless-preview` ; texte riche renvoy├® en HTML par l'API pour ├¬tre affich├® par React.
- **Anglais plus tard** : traduction avec `wagtail-localize`.

### R├┤les et autorisations

| R├┤le | Peut | ├ëtape |
|---|---|---|
| Visiteur anonyme | Lire les contenus publi├®s, faire le quiz et le budget sur son appareil, envoyer un signalement | 1 |
| R├®dacteur | Cr├®er et modifier des brouillons de fiches, recettes et promos | 1 |
| Mod├®rateur | Relire, publier, traiter les signalements | 1 |
| Administrateur | G├®rer les comptes de l'├®quipe et la configuration | 1 |
| ├ëtudiant connect├® | Sauvegarder menus, budget et lieux favoris ; voir, exporter et supprimer ses donn├®es | 2 |

**R├¿gles :** chaque donn├®e personnelle a un propri├®taire, l'API ne renvoie que les objets de l'utilisateur connect├®, et **chaque r├¿gle d'acc├¿s a son test automatique d├¿s la premi├¿re route.**

### Trois ├®tapes, sans rien jeter

1. **Site public sans compte** : API en lecture seule + envoi de signalements ; quiz et budget calcul├®s et gard├®s sur l'appareil.
2. **Espace personnel** : allauth en mode headless (session pour le site web, jetons pour l'appli) ; au premier login, les donn├®es gard├®es sur l'appareil sont import├®es dans le compte.
3. **Appli mobile** : Capacitor emballe le m├¬me build React, qui s'authentifie avec les jetons d'allauth.

> ÔÜá´©Å R├¿gle ├á tenir d├¿s le d├®part : **le front reste 100 % statique** (pas de rendu c├┤t├® serveur) et **tout passe par l'API Django.**

### Mod├¿le de donn├®es de d├®part

| Mod├¿le | Contenu principal | Qui ├®crit |
|---|---|---|
| `Lieu` | Nom, type, adresse, coordonn├®es, conditions, lien d'inscription, date de v├®rification | R├®dacteurs |
| `Horaire` | Lieu, jour, heure de d├®but et de fin | R├®dacteurs |
| `AideFinanciere` | Nom, organisme, conditions, d├®marche | R├®dacteurs |
| `Recette` | Titre, temps, co├╗t estim├®, ├®quipement, r├®gimes, ├®tapes | R├®dacteurs |
| `Ingredient` et `Prix` | Ingr├®dient, prix relev├®, enseigne, date | R├®dacteurs |
| `Promo` | Enseigne, produit, prix, dates de validit├® | R├®dacteurs |
| `PageGuide` | Pages ├®ditoriales Wagtail (budget, meal prep, FAQ) | R├®dacteurs, publi├®es par un mod├®rateur |
| `Signalement` | Lieu concern├®, message, statut | Visiteurs ; trait├® par un mod├®rateur |
| *├ëtape 2 :* `Utilisateur`, `MenuSauvegarde`, `Budget`, `Favori` | Donn├®es perso li├®es ├á un propri├®taire | ├ëtudiant connect├® |

### Co├╗ts

| Poste | Co├╗t | Quand |
|---|---|---|
| Front : S3 + CloudFront | Faible ├á petit trafic | D├¿s maintenant |
| Back : ECS Fargate, Load Balancer, RDS | Poste principal, ├á chiffrer avec AWS Pricing Calculator ; cr├®dits ├®tudiants pour la d├®mo, 0 Ôé¼ en local | Avant la premi├¿re d├®mo en ligne |
| Nom de domaine | Environ 10 ├á 15 Ôé¼ par an | Avant la d├®mo |
| Comptes d├®veloppeur des stores | ~99 $/an (Apple), 25 $ une fois (Google) | Seulement ├á l'├®tape mobile |

---

## 4. Organisation Git

### Branches principales

| Branche | R├┤le | Qui y pousse ? |
|---|---|---|
| `main` | **Projet final, stable, sans bug.** C'est la version qu'on pr├®sente. | Personne directement : uniquement via un merge de `dev` valid├® par l'├®quipe. |
| `dev` | **Branche d'int├®gration.** On y merge les fonctionnalit├®s termin├®es pour tester la version presque finale. | Personne directement : uniquement via des Pull Requests. |

```
main  ÔùÅÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔùÅÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔùÅ   (versions stables)
       \                       /              /
dev     ÔùÅÔöÇÔöÇÔöÇÔöÇÔùÅÔöÇÔöÇÔöÇÔöÇÔùÅÔöÇÔöÇÔöÇÔöÇÔùÅÔöÇÔöÇÔöÇÔöÇÔöÇÔöÇÔùÅÔöÇÔöÇÔöÇÔöÇÔùÅÔöÇÔöÇÔöÇÔöÇÔùÅÔöÇÔöÇÔöÇÔöÇÔùÅ     (int├®gration / tests)
              \    /     \   /       \  /
feature        ÔùÅÔöÇÔöÇÔùÅ       ÔùÅÔöÇÔùÅ         ÔùÅÔùÅ           (branches de travail)
```

### Nommer une branche de travail

Chaque branche part de `dev` et son nom indique **le type**, **la zone**, **le but** et **la personne** qui travaille dessus :

```
<type>/<zone>-<but>-<pr├®nom>
```

- Tout en **minuscules**, mots s├®par├®s par des **tirets** `-`, **sans accents ni espaces**.
- Le but doit ├¬tre court et parlant (2 ├á 4 mots).

**Types :**

| Type | Utilisation |
|---|---|
| `feature` | Nouvelle fonctionnalit├® ou nouvelle page |
| `fix` | Correction de bug |
| `style` | Design, CSS, mise en page (sans changer la logique) |
| `refactor` | R├®organisation du code sans changer le comportement |
| `docs` | Documentation (README, commentairesÔÇª) |
| `data` | Ajout ou mise ├á jour des donn├®es (lieux, promos, recettesÔÇª) |
| `config` | Configuration du projet, d├®pendances, CI |

**Zones :**

| Zone | P├®rim├¿tre |
|---|---|
| `front` | Dossier `frontend/` : pages, composants, PWA |
| `back` | Dossier `backend/` : mod├¿les, API, Wagtail |
| `infra` | AWS, Terraform/CDK, Docker, GitHub Actions |
| `full` | Touche au front et au back (ex. nouvel endpoint + page qui l'utilise) |

**Exemples :**

```
feature/front-quiz-precarite-jade
feature/back-api-lieux-karim
feature/front-carte-aides-lea
feature/full-signalement-info-emma
fix/front-filtre-arrondissement-jade
style/front-page-accueil-emma
data/back-epiceries-paris-karim
config/infra-docker-compose-jade
docs/readme-jade
```

---

## 5. Workflow de travail

### 1. Partir de `dev` ├á jour

```bash
git checkout dev
git pull origin dev
git checkout -b feature/front-quiz-precarite-jade
```

### 2. Travailler et committer r├®guli├¿rement

```bash
git add .
git commit -m "feat(quiz): ajoute les 8 questions FIES"
git push -u origin feature/front-quiz-precarite-jade
```

### 3. Rester ├á jour avec `dev` pendant le travail

Si `dev` a boug├® pendant que tu travailles :

```bash
git checkout dev
git pull origin dev
git checkout feature/front-quiz-precarite-jade
git merge dev
```

R├®sous les conflits ├®ventuels **sur ta branche**, jamais sur `dev`.

### 4. Ouvrir une Pull Request vers `dev`

- Sur GitHub : **base = `dev`**, compare = ta branche.
- D├®cris ce que tu as fait et comment tester.
- L'int├®gration continue (GitHub Actions) doit passer : lint, tests `pytest-django` et build du front.
- Si tu as modifi├® l'API : le sch├®ma OpenAPI et le client TypeScript r├®g├®n├®r├® font partie de la PR.
- **Au moins une autre personne** relit et approuve avant le merge.
- Une fois merg├®e, supprime la branche.

### 5. Mettre `main` ├á jour

Quand `dev` est stable et test├® par l'├®quipe (par exemple avant un rendu ou une d├®mo) :

- Ouvrir une Pull Request **`dev` ÔåÆ `main`**.
- Toute l'├®quipe v├®rifie que tout fonctionne.
- Merge, puis ├®ventuellement un tag de version :

```bash
git checkout main
git pull origin main
git tag v1.0
git push origin v1.0
```

### Bug urgent sur `main` ?

Cr├®er une branche `fix/...` depuis `main`, la merger dans `main` **et** dans `dev` pour ne pas perdre la correction.

---

## 6. Conventions de commit

Format :

```
<type>(<partie concern├®e>): <description courte au pr├®sent>
```

| Type | Exemple |
|---|---|
| `feat` | `feat(carte): ajoute le filtre par jour d'ouverture` |
| `fix` | `fix(budget): corrige le calcul du reste ├á vivre` |
| `style` | `style(accueil): applique les couleurs de la charte` |
| `refactor` | `refactor(quiz): d├®coupe le calcul du score` |
| `test` | `test(api): v├®rifie qu'un ├®tudiant ne voit que ses favoris` |
| `docs` | `docs: compl├¿te le README` |
| `data` | `data(lieux): ajoute les ├®piceries du 13e` |
| `chore` | `chore: met ├á jour les d├®pendances` |

Un commit = une modification coh├®rente. ├ëvite les `git commit -m "modifs"` ­ƒÖé

---

## 7. R├¿gles d'├®quipe

**Git**
- ÔØî **Jamais de push direct sur `main` ni sur `dev`**, tout passe par une Pull Request.
- Ô£à Toujours cr├®er sa branche **depuis `dev` ├á jour**.
- Ô£à Une branche = **un sujet** = **une personne** (si on est deux, on met les deux pr├®noms : `feature/front-carte-aides-jade-karim`).
- Ô£à On teste sa branche en local **avant** d'ouvrir la PR.
- Ô£à Au moins **une relecture** par un autre membre avant de merger dans `dev`.
- Ô£à On supprime les branches une fois merg├®es.
- ­ƒÆ¼ En cas de doute ou de conflit compliqu├® : on en parle ├á l'├®quipe avant de forcer quoi que ce soit (pas de `git push --force` sur une branche partag├®e).

**Technique**
- ­ƒÉ│ Docker Compose lance Django et PostgreSQL en local **avec une seule commande**.
- ­ƒô£ **Le sch├®ma OpenAPI fait foi** entre front et back ; le client TypeScript est r├®g├®n├®r├® ├á chaque changement d'API.
- ­ƒñû Int├®gration continue (GitHub Actions) : lint, tests `pytest-django` et build du front ├á chaque push.
- ­ƒöÉ Secrets dans des variables d'environnement (`.env` en local, Secrets Manager sur AWS), **jamais dans le code**.
- ­ƒº¬ Chaque r├¿gle d'acc├¿s de l'API a son test automatique.
- ­ƒÄ¿ **Maquettes Figma valid├®es avant de coder** chaque page.

> ­ƒÆí Conseil : sur GitHub, dans *Settings ÔåÆ Branches*, activer une r├¿gle de protection sur `main` et `dev` (┬½ Require a pull request before merging ┬╗ + ┬½ Require status checks to pass ┬╗) pour rendre ces r├¿gles automatiques.

---

## 8. Sources

- Repas ├á 1 Ôé¼ pour tous les ├®tudiants ├á partir du 4 mai 2026 ÔÇö Au Futur
- Food distribution for students ÔÇö Universit├® Paris Cit├®
- Aides du Crous ÔÇö Sorbonne Universit├®
- AGOR├å ÔÇö FAGE
- Linkee
- Aide alimentaire en r├®gion parisienne ÔÇö Diplomeo, septembre 2024
- Food Insecurity Experience Scale ÔÇö FAO
- Questionnaire PFE sur les habitudes alimentaires, 151 r├®ponses, septembre 2026
