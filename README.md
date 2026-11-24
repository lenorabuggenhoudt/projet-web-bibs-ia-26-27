# projet-web-bibs-ia-26-27
Projet Web M2 BIBS-IA

Groupe 3 : Nathan BOISRON , Lénora BUGGENHOUDT , Axel DAGNAUD , Nour ETTAYEB

## Commande à réaliser pour lancer le projet

1. Créer un environnement virtuel et l'activer
2. Installer les dépendances du projet avec la commande : `pip install -r requirements.txt`
*Il faut se placer dans le dossier projet-web-bibs-ia-26-27/plasmidForge avant de lancer les commandes suivantes :*
3. Réaliser les migrations avec les commandes : `python manage.py makemigrations connexion` et `python manage.py makemigrations simulator`
4. Appliquer les migrations avec les commandes : `python manage.py migrate connexion` et `python manage.py migrate simulator`
5. Créer un super utilisateur avec la commande : `python manage.py createsuperuser`
6. Téléchager les données fournies avec la commande : `python manage.py load_data `
7. Ajouter la montée en charge avec la commande : `python manage.py generate_data`
8. Lancer l'application avec la commande : `python manage.py runserver`

