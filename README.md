# projet-web-bibs-ia-26-27

Projet Web M2 BIBS-IA (Paris-Saclay) - **PlasmidForge**

Dépôt : https://github.com/lenorabuggenhoudt/projet-web-bibs-ia-26-27

Groupe 3 : Nathan BOISRON , Lénora BUGGENHOUDT , Axel DAGNAUD , Nour ETTAYEB

## Présentation

PlasmidForge est une application web qui met l'outil InSillyClo de l'Institut
Pasteur à disposition d'une communauté de biologistes. Elle permet de gérer des
collections de plasmides, de rechercher un plasmide selon plusieurs critères,
de lancer des campagnes de simulation d'assemblage Golden Gate et de récupérer
les plasmides produits.

## Prérequis

- Python 3.13 ou supérieur (testé sous 3.13 et 3.14)
- Les dépendances listées dans `requirements.txt`

## Commande à réaliser pour lancer le projet

1. Créer un environnement virtuel et l'activer
 ```
 python -m venv .venv
 source .venv/bin/activate
 ```
2. Installer les dépendances du projet avec la commande : 
```
pip install -r requirements.txt
```
*Il faut se placer dans le dossier __projet-web-bibs-ia-26-27/plasmidForge__ avant de lancer les commandes suivantes :*

3. Réaliser les migrations avec les commandes :
```
python manage.py makemigrations
python manage.py makemigrations connexion
python manage.py makemigrations simulator
```
4. Appliquer les migrations avec les commandes : 
```
python manage.py migrate
python manage.py migrate connexion
python manage.py migrate simulator
```
5. Créer un super utilisateur avec la commande :
```
python manage.py createsuperuser
```
6. Téléchager les données fournies avec la commande : 
```
python manage.py load_data
```
*Importe le contenu de `data_web/` : 211 plasmides répartis en quatre collections (pMISC, pMYTK, pYS, pYTK), les templates de campagne et les tables de correspondance. Comptez une à deux minutes.*

7. Ajouter la montée en charge avec la commande : 
```
python manage.py generate_data
```
8. Lancer l'application avec la commande :
```
python manage.py runserver
```
__L'application est accessible sur http://127.0.0.1:8000/__

## Structure du projet

Le projet Django `plasmidForge` est découpé en trois applications :

- `connexion` - comptes, authentification par e-mail, gestion des équipes
- `simulator` - plasmides, collections, templates, correspondances, campagnes,
  moteur de recherche et simulations
- `designer` - création de patrons de templates de campagne
